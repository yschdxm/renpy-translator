"""文本翻译 API：UI 字符串与对话（分页/编辑/单翻/批翻任务/上下文/风格指南/重建出处）"""
from contextlib import nullcontext
from typing import Annotated, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from db.text_revisions import TextConflict

from ..target_prompts import checked
from ..deps import editing, require_project
from ..model_admission import check_selection
from ..errors import ApiError
from ..operation_store import manual_receipt
from ..state import AppState

from ..tasks.texts import (
    _service,
    _freeze_job_context,
    _rehydrate_items,
    _check_dialogue_prerequisites,
    _call_translate_batch,
    _translation_stop_message,
    _make_translate_job,
    TranslateAllIn,
    start_translate_all,
    start_text_rows,
    _prune_failed_batches,
    start_failed_retry,
    start_hints_rebuild,
)

router = APIRouter(prefix='/current', tags=['texts'])

CONTENT_TYPES = ('ui', 'dialogue')


def _check_ct(content_type: str):
    if content_type not in CONTENT_TYPES:
        raise ApiError(404, 'BAD_TYPE', f'未知内容类型: {content_type}')


# ---- 查询与编辑 ----

@router.get('/texts/{content_type}')
async def list_texts(content_type: str, page: int = 0, size: int = 50,
                     filter_mode: str = 'all', search: str = '',
                     character: str = '',
                     sort_by: str = '', sort_order: str = 'asc',
                     item_id: int | None = None,
                     state: AppState = Depends(require_project)):
    _check_ct(content_type)
    if item_id is not None:
        row = await state.db_call(state.db.editable_text, content_type, item_id)
        return {'rows': [row] if row else [], 'total': int(row is not None)}
    if content_type == 'dialogue':
        rows, total = await state.db_call(
            state.db.get_dialogues_page, page, size, filter_mode, character,
            search, sort_by, sort_order)
    else:
        rows, total = await state.db_call(
            state.db.get_ui_texts_page, page, size, filter_mode, search,
            sort_by, sort_order)
    return {'rows': rows, 'total': total}


class UpdateTextIn(BaseModel):
    translated_text: str
    expected_revision: int | None = Field(None, strict=True, ge=0)
    source_version: str | None = None
    expected_translation: str | None = None
    tl_language: str | None = None


def _require_version() -> ApiError:
    return ApiError(428, 'TEXT_VERSION_REQUIRED', '缺少条目版本，请刷新后重试')


def _text_conflict() -> ApiError:
    return ApiError(409, 'TEXT_CONFLICT', '条目已变化，请刷新后重试')


class ReplaceTextIn(BaseModel):
    find: str = Field(min_length=1)
    replacement: str = ''
    filter_mode: str = 'all'
    search: str = ''
    character: str = ''
    expected_digest: str = ''


@router.post('/texts/{content_type}/replace')
async def replace_texts(content_type: str, req: ReplaceTextIn,
                        state: AppState = Depends(require_project)):
    _check_ct(content_type)
    try:
        with state.jobs.reserve(f'bulk.{content_type}', '替换译文', state.current_project):
            return await state.db_call(state.db.replace_translations,
                                       content_type, **req.model_dump())
    except ValueError as e:
        raise ApiError(409, 'REPLACE_CONFLICT', str(e)) from e


@router.patch('/texts/{content_type}/{item_id}')
async def update_text(content_type: str, item_id: int, req: UpdateTextIn,
                      state: AppState = Depends(require_project)):
    _check_ct(content_type)
    with state.jobs.reserve(f'edit.{content_type}', '保存人工译文', state.current_project):
        if not getattr(state, 'workspace_id', '') and req.model_fields_set == {'translated_text'}:
            update = state.db.update_dialogue if content_type == 'dialogue' else state.db.update_ui_text
            await state.db_call(update, item_id, req.translated_text)
        else:
            if (req.expected_revision is None or not req.source_version
                    or req.expected_translation is None or req.tl_language is None):
                raise _require_version()
            try:
                await state.db_call(state.db.save_manual_translation,
                                    content_type, item_id, receipt=manual_receipt.get(), **req.model_dump())
            except TextConflict as exc:
                raise _text_conflict() from exc
    return {'ok': True}


@router.get('/texts/{content_type}/ids')
async def list_text_ids(content_type: str, filter_mode: str = 'all',
                        search: str = '', character: str = '',
                        state: AppState = Depends(require_project)):
    """当前筛选结果的全部 id（多选「全选筛选结果」用）"""
    _check_ct(content_type)
    return await state.db_call(state.db.text_selection, content_type,
                               filter_mode, search, character)


class ClearTextsIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100000)
    versions: dict[int, str] | None = Field(None, max_length=100000)


@router.post('/texts/{content_type}/clear')
async def clear_texts(content_type: str, req: ClearTextsIn,
                      state: AppState = Depends(require_project)):
    """批量清空所选条目的译文（回到未翻译，便于重翻）"""
    _check_ct(content_type)
    with state.jobs.reserve(f'bulk.{content_type}', '清空译文', state.current_project):
        if req.versions is None and getattr(state, 'workspace_id', ''):
            raise _require_version()
        try:
            cleared = await state.db_call(state.db.clear_translations, content_type, req.ids, req.versions)
        except TextConflict as exc:
            raise _text_conflict() from exc
    return {'cleared': cleared}


@router.get('/texts/{content_type}/characters')
async def list_characters(content_type: str,
                          state: AppState = Depends(require_project)):
    _check_ct(content_type)
    chars = await state.db_call(state.db.get_dialogue_characters)
    var_map = await state.db_call(state.db.get_variable_map)
    return {'characters': chars, 'variable_map': var_map}


@router.get('/texts/{content_type}/{item_id}/context')
async def get_context(content_type: str, item_id: int, n: int = 5,
                      state: AppState = Depends(require_project)):
    _check_ct(content_type)
    before, after = await state.db_call(
        state.db.get_dialogue_context, item_id, content_type, n)
    return {'before': before, 'after': after}


# ---- 翻译 ----

@router.post('/texts/{content_type}/{item_id}/translate')
async def translate_one(content_type: str, item_id: int,
                        state: AppState = Depends(require_project)):
    _check_ct(content_type)
    with state.jobs.claim_one(state.current_project, content_type, item_id):
        service = _service(state)
        if content_type == 'dialogue':
            item = await state.db_call(state.db.get_dialogue, item_id)
        else:
            item = await state.db_call(state.db.get_ui_text, item_id)
        if not item:
            raise ApiError(404, 'NOT_FOUND', f'条目不存在: {item_id}')
        from services.translation_commit import TranslationChanged
        try:
            with await checked(state, content_type + '.system'):
                ok = await service.translate_single(
                    item_id=item_id, content_type=content_type, original_row=item,
                    original_text=item['original_text'],
                    character=item.get('character', '') or '')
        except TranslationChanged as exc:
            raise ApiError(409, 'SCOPE_CHANGED', '条目已变化，请刷新后重试') from exc
        if not ok:
            raise ApiError(502, 'TRANSLATE_FAILED', '翻译失败（详见日志）')
        if content_type == 'dialogue':
            item = await state.db_call(state.db.get_dialogue, item_id)
        else:
            item = await state.db_call(state.db.get_ui_text, item_id)
        return {'translated_text': item['translated_text']}


@router.post('/texts/{content_type}/translate-all')
async def translate_all(content_type: str,
                        req: Optional[TranslateAllIn] = None,
                        state: AppState = Depends(require_project)):
    _check_ct(content_type)
    return await start_translate_all(state, content_type, req)


class TranslateSelectedIn(BaseModel):
    project: str = Field(min_length=1)
    ids: list[Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]] = Field(
        min_length=1, max_length=100000)


@router.post('/texts/{content_type}/translate-selected')
async def translate_selected(content_type: str, req: TranslateSelectedIn,
                             state: AppState = Depends(require_project)) -> dict:
    """仅为当前项目选中的未译条目创建任务。选区失效时拒绝整次提交。"""
    _check_ct(content_type)
    _service(state)
    db = state.db
    if req.project != state.current_project:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    rows = await state.db_call(db.get_selected_texts, content_type, req.ids)
    if db is not state.db or len(rows) != len(req.ids):
        raise ApiError(409, 'SCOPE_CHANGED', '选中条目已变化，请刷新后重新选择')
    items = [row for row in rows if not row['is_translated'] and not (row['translated_text'] or '').strip()]
    if not items:
        return {'job_id': None, 'message': '选中项中没有待翻译的内容'}
    label = f'翻译选中（{"对话" if content_type == "dialogue" else "字符串"}，{len(items)} 条）'
    return await start_text_rows(state, content_type, items, label)


class TranslatePageIn(BaseModel):
    page: int = 0
    size: int = 50
    filter_mode: str = 'all'
    search: str = ''
    character: str = ''


@router.post('/texts/{content_type}/translate-page')
async def translate_page(content_type: str, req: TranslatePageIn,
                         state: AppState = Depends(require_project)):
    _check_ct(content_type)
    _service(state)
    db = state.db
    if content_type == 'dialogue':
        rows, _ = await state.db_call(
            state.db.get_dialogues_page,
            req.page, req.size, req.filter_mode, req.character, req.search)
    else:
        rows, _ = await state.db_call(
            state.db.get_ui_texts_page,
            req.page, req.size, req.filter_mode, req.search)
    if db is not state.db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    items = [r for r in rows if not r.get('translated_text')]
    if not items:
        return {'job_id': None, 'message': '本页没有待翻译的内容'}

    label = f'翻译本页（{"对话" if content_type == "dialogue" else "字符串"}，{len(items)} 条）'
    return await start_text_rows(state, content_type, items, label, page=req.page)


# ---- 失败条目（批次内未译出的暂存） ----


@router.get('/texts/{content_type}/failed-batches')
async def list_failed_items(content_type: str,
                            state: AppState = Depends(require_project),
                            page: int = 0, size: int = 50):
    """暂存的未译出条目（分页扁平列表；已译/已删的条目自动剔除）

    大失败量（数万条）必须分页：全量返回+全量渲染会把前端卡死。
    count=总条数（分页导航/全部重试用），items 仅当前页。
    """
    _check_ct(content_type)
    # 空闲时沿用原有的去重清理。批译正在使用暂存记录时只过滤展示，不能改写批次。
    guard = (state.jobs.reserve(f'failures.{content_type}', '整理失败条目', state.current_project)
             if hasattr(state, 'jobs') else nullcontext())
    try:
        with guard:
            recs = await _prune_failed_batches(state, content_type)
    except ApiError as exc:
        if exc.code != 'JOB_ACTIVE':
            raise
        recs = await _prune_failed_batches(state, content_type, readonly=True)
    items = []
    for rec in recs:
        for it in rec['items']:
            items.append({
                'batch_id': rec['id'],
                'id': it['id'],
                'character': it.get('character', ''),
                'original_text': it.get('original_text', ''),
                'reason': it.get('reason', ''),
                'rejected': it.get('rejected', ''),
                'created_at': rec['created_at'],
            })
    page = max(0, page)
    size = max(1, min(size, 200))
    visible = items[page * size:(page + 1) * size]
    if visible and getattr(state, 'workspace_id', ''):
        current = await state.db_call(state.db.editable_texts, content_type, [it['id'] for it in visible])
        # 失败记录可能早于原文更新。不能给旧候选签发新原文的保存版本。
        visible = [it for it in visible if it['id'] in current and not current[it['id']]['is_translated']]
        for it in visible:
            row = current[it['id']]
            if row['original_text'] != it['original_text']:
                it.update(original_text=row['original_text'], character=row.get('character') or '',
                          rejected='', reason='原句已变化，请刷新')
            for key in ('row_revision', 'source_version', 'translated_text', 'tl_language'):
                it[key] = row[key]
    return {'items': visible, 'count': len(items), 'batch_count': len(recs)}


@router.get('/texts/{content_type}/failed-batches/tasks', include_in_schema=False)
async def failed_task_choices(content_type: str, state: AppState = Depends(require_project)):
    from ..jobs.failed_sources import failed_sources
    _check_ct(content_type)
    records = await _prune_failed_batches(state, content_type, readonly=True)
    return await failed_sources(state, content_type, records)


@router.get('/texts/{content_type}/failed-batches/count')
async def count_failed_items(content_type: str,
                             state: AppState = Depends(require_project)):
    _check_ct(content_type)
    return {'count': await state.db_call(state.db.count_failed_items, content_type)}


class RetryFailedIn(BaseModel):
    chunk_size: int = 10


@router.post('/texts/{content_type}/failed-batches/retry')
async def retry_failed_items(content_type: str,
                             req: Optional[RetryFailedIn] = None,
                             state: AppState = Depends(require_project)):
    """把全部暂存条目按动态分批重新翻译（任务）"""
    _check_ct(content_type)
    chunk_size = req.chunk_size if req is not None else 10
    return await start_failed_retry(state, content_type, chunk_size)


@router.delete('/texts/{content_type}/failed-batches')
async def clear_failed_batches(content_type: str,
                               state: AppState = Depends(require_project)):
    """清空暂存（条目保持未翻译，可被下次全部翻译重新拾起）"""
    _check_ct(content_type)
    with state.jobs.reserve(f'texts.failed-retry.{content_type}', '清空失败条目', state.current_project):
        await state.db_call(state.db.clear_failed_batches, content_type)
    return {'ok': True}


# ---- UI 字符串：重建出处 ----


@router.post('/texts/ui/hints/rebuild')
async def rebuild_hints(state: AppState = Depends(require_project)):
    return await start_hints_rebuild(state)


# ---- 风格指南 ----

@router.get('/style-guide')
async def get_style_guide(state: AppState = Depends(require_project)):
    return await state.db_call(state.db.style_guide_snapshot)


class StyleGuideIn(BaseModel):
    style_guide: str
    expected_revision: int | None = Field(None, strict=True, ge=0)


@router.put('/style-guide')
async def put_style_guide(req: StyleGuideIn,
                          state: AppState = Depends(editing('style.edit', '保存风格指南'))):
    if req.expected_revision is None:
        raise _require_version()
    version = await state.db_call(state.db.save_style_guide, req.style_guide, req.expected_revision)
    if version is None:
        raise _text_conflict()
    return {'ok': True, 'revision': version}


@router.post('/style-guide/generate')
async def generate_style_guide(state: AppState = Depends(require_project)):
    """AI 生成风格指南（同步；采样对话文本）"""
    if not state.translator:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置翻译器（模型配置）')
    with state.jobs.reserve('style.generate', '生成风格指南', state.current_project):
        return await _generate_style_guide(state)


async def _generate_style_guide(state: AppState) -> dict:
    # 采样走 db_call（executor + db_lock）。
    # db.sample_dialogue_texts(limit: int = 30000) -> str：
    #   每个 label 前 3 句 + 随机 50 句，拼成 "角色: 文本" 行，
    #   总长超 limit 字符截断；无对话时返回 ""
    sample = await state.db_call(state.db.sample_dialogue_texts, 30000)
    if not sample:
        raise ApiError(409, 'NO_DIALOGUES', '项目暂无对话文本，无法生成风格指南')
    with await checked(state, 'style_guide'):
        check_selection(state)
        guide = await state.run_sync(state.translator.generate_style_guide, sample)
    if not guide:
        raise ApiError(502, 'GENERATE_FAILED',
                       '风格指南生成失败，模型未返回内容。请稍后重试或检查模型配置')
    return {'style_guide': guide}
