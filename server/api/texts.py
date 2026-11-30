"""文本翻译 API：UI 字符串与对话（分页/编辑/单翻/批翻任务/上下文/风格指南/重建出处）"""
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from llm_client import FatalAPIError

from ..deps import require_project
from ..errors import ApiError
from ..state import AppState

router = APIRouter(prefix='/current', tags=['texts'])

CONTENT_TYPES = ('ui', 'dialogue')


def _check_ct(content_type: str):
    if content_type not in CONTENT_TYPES:
        raise ApiError(404, 'BAD_TYPE', f'未知内容类型: {content_type}')


def _service(state: AppState):
    if not state.translation_service:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置翻译器（模型配置）')
    return state.translation_service


# ---- 查询与编辑 ----

@router.get('/texts/{content_type}')
async def list_texts(content_type: str, page: int = 0, size: int = 50,
                     filter_mode: str = 'all', search: str = '',
                     character: str = '',
                     sort_by: str = '', sort_order: str = 'asc',
                     state: AppState = Depends(require_project)):
    _check_ct(content_type)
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
        return await state.db_call(state.db.replace_translations,
                                   content_type, **req.model_dump())
    except ValueError as e:
        raise ApiError(409, 'REPLACE_CONFLICT', str(e)) from e


@router.patch('/texts/{content_type}/{item_id}')
async def update_text(content_type: str, item_id: int, req: UpdateTextIn,
                      state: AppState = Depends(require_project)):
    _check_ct(content_type)
    if content_type == 'dialogue':
        await state.db_call(state.db.update_dialogue, item_id, req.translated_text)
    else:
        await state.db_call(state.db.update_ui_text, item_id, req.translated_text)
    return {'ok': True}


@router.get('/texts/{content_type}/ids')
async def list_text_ids(content_type: str, filter_mode: str = 'all',
                        search: str = '', character: str = '',
                        state: AppState = Depends(require_project)):
    """当前筛选结果的全部 id（多选「全选筛选结果」用）"""
    _check_ct(content_type)
    ids = await state.db_call(state.db.get_ids_filtered, content_type,
                              filter_mode, search, character)
    return {'ids': ids}


class ClearTextsIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100000)


@router.post('/texts/{content_type}/clear')
async def clear_texts(content_type: str, req: ClearTextsIn,
                      state: AppState = Depends(require_project)):
    """批量清空所选条目的译文（回到未翻译，便于重翻）"""
    _check_ct(content_type)
    cleared = await state.db_call(state.db.clear_translations, content_type,
                                  req.ids)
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
    service = _service(state)
    if content_type == 'dialogue':
        item = await state.db_call(state.db.get_dialogue, item_id)
    else:
        item = await state.db_call(state.db.get_ui_text, item_id)
    if not item:
        raise ApiError(404, 'NOT_FOUND', f'条目不存在: {item_id}')
    ok = await service.translate_single(
        item_id=item_id, content_type=content_type,
        original_text=item['original_text'],
        character=item.get('character', '') or '')
    if not ok:
        raise ApiError(502, 'TRANSLATE_FAILED', '翻译失败（详见日志）')
    if content_type == 'dialogue':
        item = await state.db_call(state.db.get_dialogue, item_id)
    else:
        item = await state.db_call(state.db.get_ui_text, item_id)
    return {'translated_text': item['translated_text']}


async def _check_dialogue_prerequisites(state: AppState):
    """返回准备情况提示；已有的人名和画像仍用于翻译，不强制全员完成。"""
    warnings = []
    names = await state.db_call(state.db.get_char_dict_count)
    if names['untranslated'] > 0:
        warnings.append(f'还有 {names["untranslated"]} 个人名未翻译，建议优先补充主要角色人名')
    chars = await state.db_call(state.db.get_characters)
    # 按行 profile_json 精确判断（无显示名角色在 name-key 字典里共享
    # 空键会互相误覆盖）；无显示名角色的展示名回退变量名
    unanalyzed = [(c['display_name'] or c['variable']) for c in chars
                  if not c['is_placeholder'] and not c['profile_json']]
    if unanalyzed:
        warnings.append(f'还有 {len(unanalyzed)} 个角色未分析（{", ".join(unanalyzed[:5])}），'
                        '将使用已有画像和台词上下文翻译')
    return warnings


def _make_translate_job(state: AppState, content_type: str, items: list):
    """批翻译任务体：逐批翻译，批间响应取消

    单批失败（句数不匹配/整批异常）由 service 暂存到 failed_batches 并
    返回空 dict，任务继续后续批次；全部批次跑完后对本任务暂存的条目
    自动重试一轮，仍失败的保留在「失败条目」（可手动重试/单翻）。
    """
    async def body(job):
        service = _service(state)
        if content_type == 'dialogue':
            for warning in await _check_dialogue_prerequisites(state):
                job.emit_log(warning)
        batches = await service.prepare_batches(items, content_type)
        total_items = len(items)
        scope_ids = {it['id'] for it in items}
        done = 0
        stashed = 0
        consecutive_empty = 0  # 连续整批失败计数（熔断用）
        job.emit_log(f'共 {total_items} 条，分 {len(batches)} 批')
        for i, batch in enumerate(batches):
            job.check_cancelled()
            results = await service.translate_batch(batch, content_type)
            stashed += len(batch) - len(results)
            done += len(batch)
            # 连续整批失败熔断：每批内部已重试 3 次，连续 5 批全灭
            # （≈15 次连败）不可能是网络抖动——继续只会把全部剩余条目
            # 暂存成垃圾失败记录。中止任务，未翻译条目下次自动拾起
            consecutive_empty = consecutive_empty + 1 if not results else 0
            if consecutive_empty >= 5:
                from translator import FatalAPIError
                raise FatalAPIError(
                    503,
                    f'连续 {consecutive_empty} 批翻译全部失败（每批已自动重试 '
                    '3 次），已中止。请检查模型配置/余额/网络后重新翻译，'
                    '未翻译条目会自动拾起。')
            job.emit_progress(done / total_items,
                              f'已处理 {done}/{total_items}，成功 {done - stashed}，'
                              f'待重试 {stashed}（第 {i+1}/{len(batches)} 批）')

        # 收尾自动重试：本任务范围内暂存的条目再给一轮机会。
        # stash_on_failure=False——重试成功的直接落库，仍失败的由这里
        # 重新暂存（避免同一批在表里翻倍）
        job.check_cancelled()
        recs = await _prune_failed_batches(state, content_type)
        touched = {}  # batch_id -> (范围内条目, 范围外条目, 原错误摘要)
        for rec in recs:
            mine = [it for it in rec['items'] if it['id'] in scope_ids]
            if mine:
                touched[rec['id']] = (
                    mine,
                    [it for it in rec['items'] if it['id'] not in scope_ids],
                    rec.get('error', ''))
        retry_items = list({it['id']: it for mine, _, _ in touched.values()
                            for it in mine}.values())
        if retry_items:
            job.emit_log(f'{len(retry_items)} 条未译出，做最后一轮自动重试...')
            # 与主流程同一套 token 预算分批：一次性塞全部会超上下文，
            # 失败条目多时重试反而必败
            retry_results = {}
            retry_batches = await service.prepare_batches(
                retry_items, content_type)
            for batch in retry_batches:
                job.check_cancelled()
                try:
                    retry_results.update(await service.translate_batch(
                        batch, content_type, stash_on_failure=False))
                except FatalAPIError:
                    raise
                except Exception as e:  # noqa: BLE001 - 单批重试失败不中断，落入"仍失败"重新暂存
                    first_line = (str(e).splitlines()
                                  or [type(e).__name__])[0][:120]
                    job.emit_log(
                        f'重试失败 {len(batch)} 条：{first_line}，'
                        '稍后可在「失败条目」中再次重试')
                    state.logger.warning(
                        f'重试批次失败 {len(batch)} 条: {e}', panel='texts')
            still = [it for it in retry_items if it['id'] not in retry_results]
            stashed = len(still)
            # 旧记录整体清掉后按需重建：范围外条目原样回写（不跟着被删），
            # 范围内仍失败的重新暂存
            for batch_id in touched:
                await state.db_call(state.db.delete_failed_batch, batch_id)
            for batch_id, (_, rest, error) in touched.items():
                if rest:
                    await state.db_call(
                        state.db.add_failed_batch, content_type, rest,
                        error or f'历史暂存 {len(rest)} 条')
            if still:
                await state.db_call(
                    state.db.add_failed_batch, content_type, still,
                    f'自动重试后仍失败 {len(still)} 条')
            if still:
                job.emit_log(f'{stashed} 条重试后仍未译出，已保留在'
                             '「失败条目」中（可手动重试/单翻/编辑）')
            else:
                job.emit_log(f'重试全部成功（{len(retry_items)} 条）')

        return {'translated': done - stashed, 'total': total_items,
                'stashed': stashed}
    return body


class TranslateAllIn(BaseModel):
    """范围参数：全量 = 缺省值；按筛选/按角色 = 传对应条件（所有页）"""
    filter_mode: str = 'all'
    search: str = ''
    character: str = ''


async def start_translate_all(rt, content_type: str,
                              scope: Optional[TranslateAllIn] = None):
    """启动「全部翻译」任务（rt 可为 AppState 或定时任务的项目运行时）。

    返回 {'job_id', 'message'?}；无待译内容时 job_id=None。
    """
    _service(rt)
    scope = scope or TranslateAllIn()
    if content_type == 'dialogue':
        rows = await rt.db_call(rt.db.get_dialogues_filtered,
                                scope.filter_mode, scope.character,
                                scope.search)
    else:
        rows = await rt.db_call(rt.db.get_ui_texts_filtered,
                                scope.filter_mode, scope.search)
    items = [r for r in rows if not (r.get('translated_text') or '').strip()]
    if not items:
        return {'job_id': None, 'message': '没有待翻译的内容'}

    # 任务名体现范围，便于顶栏/进度里一眼看出在翻什么
    if scope.character:
        label = f'翻译角色台词（{scope.character}，{len(items)} 条）'
    elif scope.filter_mode != 'all' or scope.search:
        label = f'翻译当前筛选（{len(items)} 条）'
    else:
        label = f'全部翻译（{"对话" if content_type == "dialogue" else "字符串"}，{len(items)} 条）'
    job = rt.jobs.create(
        f'texts.translate-all.{content_type}',
        label,
        {'content_type': content_type},
        _make_translate_job(rt, content_type, items),
        exclusive=True)
    return {'job_id': job.id}


@router.post('/texts/{content_type}/translate-all')
async def translate_all(content_type: str,
                        req: Optional[TranslateAllIn] = None,
                        state: AppState = Depends(require_project)):
    _check_ct(content_type)
    return await start_translate_all(state, content_type, req)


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
    if content_type == 'dialogue':
        rows, _ = await state.db_call(
            state.db.get_dialogues_page,
            req.page, req.size, req.filter_mode, req.character, req.search)
    else:
        rows, _ = await state.db_call(
            state.db.get_ui_texts_page,
            req.page, req.size, req.filter_mode, req.search)
    items = [r for r in rows if not r.get('translated_text')]
    if not items:
        return {'job_id': None, 'message': '本页没有待翻译的内容'}

    job = state.jobs.create(
        f'texts.translate-page.{content_type}',
        f'翻译本页（{"对话" if content_type == "dialogue" else "字符串"}，{len(items)} 条）',
        {'content_type': content_type, 'page': req.page},
        _make_translate_job(state, content_type, items))
    return {'job_id': job.id}


# ---- 失败条目（批次内未译出的暂存） ----

async def _prune_failed_batches(state: AppState, content_type: str) -> list:
    """列出暂存批次并顺手自愈：已全部译出的删除、部分译出的回写剩余条目"""
    recs = await state.db_call(state.db.list_failed_batches, content_type)
    kept = []
    seen_ids = set()
    # 多次取消/重跑会为同一句留下多份记录。保留最新的失败原因和候选译文，
    # 同时让列表和手动重试只处理一次该条目。
    for rec in reversed(recs):
        untranslated = await state.db_call(
            state.db.filter_untranslated_items, content_type, rec['items'])
        remaining = []
        for item in untranslated:
            if item['id'] not in seen_ids:
                seen_ids.add(item['id'])
                remaining.append(item)
        if not remaining:
            await state.db_call(state.db.delete_failed_batch, rec['id'])
        else:
            if len(remaining) < len(rec['items']):
                await state.db_call(
                    state.db.update_failed_batch_items, rec['id'], remaining)
            rec['items'] = remaining
            kept.append(rec)
    return list(reversed(kept))


@router.get('/texts/{content_type}/failed-batches')
async def list_failed_items(content_type: str,
                            state: AppState = Depends(require_project),
                            page: int = 0, size: int = 50):
    """暂存的未译出条目（分页扁平列表；已译/已删的条目自动剔除）

    大失败量（数万条）必须分页：全量返回+全量渲染会把前端卡死。
    count=总条数（分页导航/全部重试用），items 仅当前页。
    """
    _check_ct(content_type)
    recs = await _prune_failed_batches(state, content_type)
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
    return {'items': items[page * size:(page + 1) * size],
            'count': len(items), 'batch_count': len(recs)}


@router.get('/texts/{content_type}/failed-batches/count')
async def count_failed_items(content_type: str,
                             state: AppState = Depends(require_project)):
    _check_ct(content_type)
    return {'count': await state.db_call(state.db.count_failed_items, content_type)}


class RetryFailedIn(BaseModel):
    chunk_size: int = 10


async def start_failed_retry(rt, content_type: str, chunk_size: int):
    """启动「失败条目重试」任务（rt 可为 AppState 或项目运行时）"""
    _service(rt)
    chunk_size = max(1, min(chunk_size, 50))
    recs = await _prune_failed_batches(rt, content_type)
    if not recs:
        return {'job_id': None, 'message': '没有待核验的失败条目'}

    async def body(job):
        service = _service(rt)
        remaining_map = {rec['id']: rec['items'] for rec in recs}
        all_items = [it for rec in recs for it in rec['items']]
        chunks = [all_items[i:i + chunk_size]
                  for i in range(0, len(all_items), chunk_size)]
        job.emit_log(f'共 {len(all_items)} 条待核验，'
                     f'分 {len(chunks)} 批（每批 {chunk_size} 条）')
        failed_ids: set = set()
        done = 0
        for i, sub in enumerate(chunks):
            job.check_cancelled()
            results = await service.translate_batch(
                sub, content_type, stash_on_failure=False)
            ok_ids = set(results)
            failed_ids.update(it['id'] for it in sub if it['id'] not in ok_ids)
            done += len(sub)
            job.emit_progress(done / len(all_items),
                              f'已核验 {done}/{len(all_items)}'
                              f'（第 {i+1}/{len(chunks)} 批）')
        for batch_id, remaining in remaining_map.items():
            left = [it for it in remaining if it['id'] in failed_ids]
            if left:
                await rt.db_call(
                    rt.db.update_failed_batch_items, batch_id, left)
            else:
                await rt.db_call(rt.db.delete_failed_batch, batch_id)
        if failed_ids:
            job.emit_log(f'{len(failed_ids)} 条仍未译出，已保留在暂存中')
        else:
            job.emit_log('全部译出，暂存已清空')
        return {'retried': len(all_items), 'failed': len(failed_ids)}

    total = sum(len(rec['items']) for rec in recs)
    job = rt.jobs.create(
        f'texts.failed-retry.{content_type}',
        f'失败条目重试（{"对话" if content_type == "dialogue" else "字符串"}，'
        f'{total} 条）',
        {'content_type': content_type},
        body, exclusive=True)
    return {'job_id': job.id}


@router.post('/texts/{content_type}/failed-batches/retry')
async def retry_failed_items(content_type: str, req: RetryFailedIn,
                             state: AppState = Depends(require_project)):
    """把全部暂存条目拆成小批重新翻译（任务）

    成功的条目直接写库；仍失败的回写暂存，全部译出的批次记录删除。
    """
    _check_ct(content_type)
    return await start_failed_retry(state, content_type, req.chunk_size)


@router.delete('/texts/{content_type}/failed-batches')
async def clear_failed_batches(content_type: str,
                               state: AppState = Depends(require_project)):
    """清空暂存（条目保持未翻译，可被下次全部翻译重新拾起）"""
    _check_ct(content_type)
    await state.db_call(state.db.clear_failed_batches, content_type)
    return {'ok': True}


# ---- UI 字符串：重建出处 ----

async def start_hints_rebuild(rt):
    """启动「重建字符串上下文」任务（rt 可为 AppState 或项目运行时）"""
    async def body(job):
        from renpy_parser import RenpyParser
        project_dir = rt.project_manager.project_dir(rt.current_project)
        game_root = project_dir / 'game'

        job.emit_log('正在扫描源码以确定界面文本的出处...')
        hints = await rt.run_sync(
            RenpyParser().locate_ui_string_contexts, str(game_root))
        matched = await rt.db_call(rt.db.update_ui_hints, hints)
        counts = await rt.db_call(rt.db.get_ui_text_count)
        job.emit_progress(1.0, f'完成: {matched}/{counts["total"]} 条命中')
        return {'matched': matched, 'total': counts['total']}

    job = rt.jobs.create('ui.hints-rebuild', '重建界面文本出处', {}, body)
    return {'job_id': job.id}


@router.post('/texts/ui/hints/rebuild')
async def rebuild_hints(state: AppState = Depends(require_project)):
    return await start_hints_rebuild(state)


# ---- 风格指南 ----

@router.get('/style-guide')
async def get_style_guide(state: AppState = Depends(require_project)):
    text = await state.db_call(state.db.get_meta, 'style_guide', '')
    return {'style_guide': text}


class StyleGuideIn(BaseModel):
    style_guide: str


@router.put('/style-guide')
async def put_style_guide(req: StyleGuideIn,
                          state: AppState = Depends(require_project)):
    await state.db_call(state.db.set_meta, 'style_guide', req.style_guide)
    return {'ok': True}


@router.post('/style-guide/generate')
async def generate_style_guide(state: AppState = Depends(require_project)):
    """AI 生成风格指南（同步；采样对话文本）"""
    if not state.translator:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置翻译器（模型配置）')

    # 采样走 db_call（executor + db_lock）。
    # db.sample_dialogue_texts(limit: int = 30000) -> str：
    #   每个 label 前 3 句 + 随机 50 句，拼成 "角色: 文本" 行，
    #   总长超 limit 字符截断；无对话时返回 ""
    sample = await state.db_call(state.db.sample_dialogue_texts, 30000)
    if not sample:
        raise ApiError(409, 'NO_DIALOGUES', '项目暂无对话文本，无法生成风格指南')
    guide = await state.run_sync(state.translator.generate_style_guide, sample)
    if not guide:
        raise ApiError(502, 'GENERATE_FAILED',
                       '风格指南生成失败，模型未返回内容。请稍后重试或检查模型配置')
    return {'style_guide': guide}
