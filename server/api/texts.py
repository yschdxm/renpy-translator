"""文本翻译 API：UI 字符串与对话（分页/编辑/单翻/批翻任务/上下文/风格指南/重建出处）"""
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from llm_client import (
    FatalAPIError, RequestCancelledError, RetryExhaustedError,
    StreamInterruptedError,
)
from token_budget import SingleItemOverflowError

from ..deps import require_project
from ..errors import ApiError
from ..jobs.scope import capture
from ..state import AppState

router = APIRouter(prefix='/current', tags=['texts'])

CONTENT_TYPES = ('ui', 'dialogue')


def _check_ct(content_type: str):
    if content_type not in CONTENT_TYPES:
        raise ApiError(404, 'BAD_TYPE', f'未知内容类型: {content_type}')


def _service(state: AppState):
    if hasattr(state, 'require_model_ready'):
        state.require_model_ready()
    if not state.translation_service:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置翻译器（模型配置）')
    return state.translation_service


def _freeze_job_context(state: AppState):
    """在任务启动瞬间冻结项目翻译选项与模型配置，运行期间切换配置不影响在途任务。"""
    from translate_options import parse_options
    from translation_service import TranslationService

    opts = parse_options(state.db.get_meta('translate_options'))
    if hasattr(state, 'build_frozen_translator') and state.translator is not None:
        try:
            frozen_translator, cfg = state.build_frozen_translator()
            frozen_svc = TranslationService(
                translator=frozen_translator,
                db=state.db,
                logger=state.logger,
                max_context_tokens=cfg.max_context,
                max_tokens=cfg.max_tokens,
            )
            return frozen_svc, opts, True
        except ApiError:
            raise
        except Exception as exc:
            raise ApiError(500, 'MODEL_FREEZE_FAILED', '无法锁定翻译配置，请检查模型后重新发起') from exc
    return _service(state), opts, False


def _rehydrate_items(db, content_type: str, items: list) -> list:
    """将 failed_batches 里的精简条目补全库内 file_path/label/line_number/context_hint。"""
    getter = db.get_dialogue if content_type == 'dialogue' else db.get_ui_text
    out = []
    for it in items:
        row = getter(it['id']) if hasattr(db, 'get_dialogue') else None
        if row:
            merged = dict(row)
            if it.get('reason'):
                merged['reason'] = it['reason']
            out.append(merged)
        else:
            out.append(dict(it))
    return out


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


def _call_translate_batch(service, batch, content_type, *,
                          stash_on_failure=True, opts=None):
    """兼容真实 TranslationService（带 opts）与仅实现旧签名的测试桩。"""
    import inspect
    sig = inspect.signature(service.translate_batch)
    kwargs = {}
    if 'stash_on_failure' in sig.parameters:
        kwargs['stash_on_failure'] = stash_on_failure
    if 'opts' in sig.parameters and opts is not None:
        kwargs['opts'] = opts
    return service.translate_batch(batch, content_type, **kwargs)


def _translation_stop_message(stage, exc, *, unstarted=None):
    """只有主翻译循环有尚未进入失败列表的后续批次。"""
    if isinstance(exc, RetryExhaustedError):
        cause = f'{stage}失败，网络重试预算已耗尽（{exc}）。'
    else:
        cause = f'{stage}请求中断或首包超时（{exc}）。服务端可能仍在处理，请先确认请求状态，避免重复计费。'
    message = cause + '翻译任务已停止，成功译文已保存。'
    if unstarted is None:
        return message + '剩余条目已保留在「失败条目」中，请稍后重试。'
    message += '本批未完成的条目已加入「失败条目」，可稍后重试。'
    if unstarted:
        message += f'另有 {unstarted} 条尚未开始，请按原范围重新发起翻译，继续处理未译文本。'
    return message


def _make_translate_job(state: AppState, content_type: str, items: list):
    """批翻译任务体：启动时冻结项目选项与模型配置，逐批动态规划，按唯一完成条目计进度。

    - 每完成一批再按实时消耗规划余项（动态分批，支持长短句、截断收缩与自然边界切分）
    - 单条超限时明确提示条目与容量缺口并暂存，不阻塞其他条目
    - 流中断、首包超时或重试耗尽时保留已校验结果，停止任务并提示如何继续
    """
    frozen_svc, frozen_opts, owns_svc = _freeze_job_context(state)

    async def body(job):
        completed_ids: set = set()

        def committed(results):
            if results and hasattr(job, 'registry'):
                job.registry.app_db.record_completed(job.id, results.keys())
            completed_ids.update(results)

        service = frozen_svc
        try:
            if content_type == 'dialogue':
                for warning in await _check_dialogue_prerequisites(state):
                    job.emit_log(warning)
            total_items = len(items)
            scope_ids = {it['id'] for it in items}
            remaining = list(items)
            processed_ids: set = set()
            consecutive_empty = 0
            batch_no = 0
            stream_interrupted_err: Optional[str] = None
            use_dynamic = hasattr(service, 'plan_next_batch')
            preplanned = None if use_dynamic else list(await service.prepare_batches(items, content_type))
            job.emit_log(f'共 {total_items} 条待译，已启用动态分批（启动配置已冻结）')

            while (remaining if use_dynamic else preplanned):
                job.check_cancelled()
                if use_dynamic:
                    try:
                        batch = await service.plan_next_batch(
                            remaining, content_type, opts=frozen_opts)
                    except SingleItemOverflowError as exc:
                        bad = remaining.pop(0)
                        processed_ids.add(bad['id'])
                        err_text = str(exc)
                        job.emit_log(err_text)
                        await state.db_call(
                            state.db.add_failed_batch, content_type,
                            [{'id': bad['id'],
                              'original_text': bad.get('original_text', ''),
                              'character': bad.get('character', ''),
                              'reason': err_text}],
                            f'单条超限 #{bad["id"]}')
                        job.emit_progress(
                            len(processed_ids) / max(1, total_items),
                            f'已处理 {len(processed_ids)}/{total_items}，成功 {len(completed_ids)}，'
                            f'待重试 {len(processed_ids) - len(completed_ids)}')
                        continue
                    if not batch:
                        break
                    remaining = remaining[len(batch):]
                else:
                    batch = preplanned.pop(0)
                batch_no += 1

                try:
                    results = await _call_translate_batch(
                        service, batch, content_type, opts=frozen_opts)
                except RequestCancelledError:
                    raise
                except (StreamInterruptedError, RetryExhaustedError) as exc:
                    saved_partial = getattr(exc, 'saved_results', None) or {}
                    if saved_partial:
                        committed(saved_partial)
                        processed_ids.update(it['id'] for it in batch)
                    unstarted = len(remaining) if use_dynamic else sum(map(len, preplanned))
                    stream_interrupted_err = _translation_stop_message(
                        f'第 {batch_no} 批', exc, unstarted=unstarted)
                    job.emit_log(stream_interrupted_err)
                    break

                committed(results)
                processed_ids.update(it['id'] for it in batch)

                # 连续整批失败熔断
                consecutive_empty = consecutive_empty + 1 if not results else 0
                if consecutive_empty >= 5:
                    raise FatalAPIError(
                        503,
                        f'连续 {consecutive_empty} 批翻译全部失败（每批已自动重试 '
                        '3 次），已中止。请检查模型配置/余额/网络后重新翻译，'
                        '未翻译条目会自动拾起。')
                stashed_now = len(processed_ids) - len(completed_ids)
                job.emit_progress(
                    len(processed_ids) / max(1, total_items),
                    f'已处理 {len(processed_ids)}/{total_items}，成功 {len(completed_ids)}，'
                    f'待重试 {stashed_now}（第 {batch_no} 批 · {len(batch)} 条）')

            if stream_interrupted_err:
                raise RuntimeError(stream_interrupted_err)

            # 收尾自动重试：本任务范围内暂存的条目再给一轮动态分批机会
            job.check_cancelled()
            recs = await _prune_failed_batches(state, content_type)
            touched = {}
            for rec in recs:
                mine = [it for it in rec['items'] if it['id'] in scope_ids]
                if mine:
                    touched[rec['id']] = (
                        mine,
                        [it for it in rec['items'] if it['id'] not in scope_ids],
                        rec.get('error', ''))
            retry_items = list({it['id']: it for mine, _, _ in touched.values()
                                for it in mine}.values())
            stashed = len(processed_ids) - len(completed_ids)
            if retry_items:
                job.emit_log(f'{len(retry_items)} 条未译出，做最后一轮自动重试...')
                hydrated = await state.db_call(_rehydrate_items, state.db, content_type, retry_items)
                retry_results = {}
                retry_interrupted_err = ''
                retry_rem = list(hydrated) if use_dynamic else None
                retry_pre = None if use_dynamic else list(await service.prepare_batches(hydrated, content_type))
                while (retry_rem if use_dynamic else retry_pre):
                    job.check_cancelled()
                    if use_dynamic:
                        try:
                            batch = await service.plan_next_batch(
                                retry_rem, content_type, opts=frozen_opts)
                        except SingleItemOverflowError as exc:
                            bad = retry_rem.pop(0)
                            job.emit_log(str(exc))
                            continue
                        if not batch:
                            break
                        retry_rem = retry_rem[len(batch):]
                    else:
                        batch = retry_pre.pop(0)
                    try:
                        got = await _call_translate_batch(
                            service, batch, content_type,
                            stash_on_failure=False, opts=frozen_opts)
                        retry_results.update(got)
                        committed(got)
                    except (FatalAPIError, RequestCancelledError):
                        raise
                    except (StreamInterruptedError, RetryExhaustedError) as exc:
                        saved_partial = getattr(exc, 'saved_results', None) or {}
                        if saved_partial:
                            retry_results.update(saved_partial)
                            committed(saved_partial)
                        retry_interrupted_err = _translation_stop_message('收尾重试', exc)
                        job.emit_log(retry_interrupted_err)
                        break
                    except Exception as e:
                        first_line = (str(e).splitlines()
                                      or [type(e).__name__])[0][:120]
                        job.emit_log(
                            f'重试失败 {len(batch)} 条：{first_line}，'
                            '稍后可在「失败条目」中再次重试')
                        state.logger.warning(
                            f'重试批次失败 {len(batch)} 条: {e}', panel='texts')
                still = [it for it in retry_items if it['id'] not in retry_results]
                stashed = len(still)
                groups = [(rest, error) for _, rest, error in touched.values() if rest]
                if still:
                    reason = retry_interrupted_err or f'自动重试后仍失败 {len(still)} 条'
                    groups.append(([dict(it, reason=reason) for it in still], reason))
                await state.db_call(state.db.replace_failures, content_type, list(touched), groups)
                if retry_interrupted_err:
                    raise RuntimeError(retry_interrupted_err)
                if still:
                    job.emit_log(f'{stashed} 条重试后仍未译出，已保留在'
                                 '「失败条目」中（可手动重试/单翻/编辑）')
                else:
                    job.emit_log(f'重试全部成功（{len(retry_items)} 条）')

            return {'translated': len(completed_ids), 'total': total_items,
                    'stashed': stashed}
        finally:
            if owns_svc:
                service.close()
    body.discard = frozen_svc.close if owns_svc else lambda: None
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
    return await start_text_rows(rt, content_type, items, label)


async def start_text_rows(rt, content_type, items, label, *, page=None):
    db = rt.db
    scope = await rt.db_call(capture, db, rt.current_project, content_type, items)
    if rt.db is not db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    payload = {'content_type': content_type, '_scope': scope,
               '_claim': (rt.current_project, content_type, list(scope['entries']))}
    if page is not None:
        payload['page'] = page
    kind = 'translate-page' if page is not None else 'translate-all'
    body = _make_translate_job(rt, content_type, items)
    try:
        job = rt.jobs.create(f'texts.{kind}.{content_type}', label, payload, body, exclusive=True)
    except Exception:
        body.discard()
        raise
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

    label = f'翻译本页（{"对话" if content_type == "dialogue" else "字符串"}，{len(items)} 条）'
    return await start_text_rows(state, content_type, items, label, page=req.page)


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


async def start_failed_retry(rt, content_type: str, chunk_size: int = 10):
    """启动「失败条目重试」任务（动态分批 + 冻结项目选项与模型配置）"""
    db = rt.db
    chunk_cap = max(1, min(chunk_size, 50))
    recs = await _prune_failed_batches(rt, content_type)
    if rt.db is not db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    if not recs:
        return {'job_id': None, 'message': '没有待核验的失败条目'}
    frozen_svc, frozen_opts, owns_svc = _freeze_job_context(rt)

    async def body(job):
        service = frozen_svc
        try:
            remaining_map = {rec['id']: rec['items'] for rec in recs}
            all_items = list({it['id']: it for rec in recs for it in rec['items']}.values())
            hydrated = await rt.db_call(_rehydrate_items, rt.db, content_type, all_items)
            job.emit_log(f'共 {len(hydrated)} 条待核验，按动态分批（单批上限 {chunk_cap} 条）重试')
            failed_ids: set = set()
            processed_ids: set = set()
            retry_interrupted_err = ''
            rem = list(hydrated)
            batch_no = 0
            while rem:
                job.check_cancelled()
                try:
                    sub = await service.plan_next_batch(
                        rem, content_type, opts=frozen_opts, hard_item_cap=chunk_cap)
                except SingleItemOverflowError as exc:
                    bad = rem.pop(0)
                    failed_ids.add(bad['id'])
                    processed_ids.add(bad['id'])
                    job.emit_log(str(exc))
                    continue
                if not sub:
                    break
                rem = rem[len(sub):]
                batch_no += 1
                try:
                    results = await service.translate_batch(
                        sub, content_type, stash_on_failure=False, opts=frozen_opts)
                    ok_ids = set(results)
                except (FatalAPIError, RequestCancelledError):
                    raise
                except (StreamInterruptedError, RetryExhaustedError) as exc:
                    saved_partial = getattr(exc, 'saved_results', None) or {}
                    ok_ids = set(saved_partial)
                    failed_ids.update(it['id'] for it in sub if it['id'] not in ok_ids)
                    processed_ids.update(it['id'] for it in sub)
                    # 未执行的剩余条目保留在失败暂存中，绝不误删
                    failed_ids.update(it['id'] for it in rem)
                    retry_interrupted_err = _translation_stop_message(f'第 {batch_no} 批重试', exc)
                    job.emit_log(retry_interrupted_err)
                    break
                except Exception as exc:
                    ok_ids = set()
                    job.emit_log(f'第 {batch_no} 批重试失败：{str(exc)[:160]}')
                failed_ids.update(it['id'] for it in sub if it['id'] not in ok_ids)
                processed_ids.update(it['id'] for it in sub)
                job.emit_progress(
                    len(processed_ids) / max(1, len(hydrated)),
                    f'已核验 {len(processed_ids)}/{len(hydrated)}（第 {batch_no} 批）')
            failed_ids.update(item['id'] for item in rem)
            for batch_id, remaining in remaining_map.items():
                left = [it for it in remaining if it['id'] in failed_ids]
                if left:
                    await rt.db_call(
                        rt.db.update_failed_batch_items, batch_id, left)
                else:
                    await rt.db_call(rt.db.delete_failed_batch, batch_id)
            if retry_interrupted_err:
                raise RuntimeError(retry_interrupted_err)
            if failed_ids:
                job.emit_log(f'{len(failed_ids)} 条仍未译出，已保留在暂存中')
            else:
                job.emit_log('全部译出，暂存已清空')
            return {'retried': len(hydrated), 'failed': len(failed_ids)}
        finally:
            if owns_svc:
                service.close()

    total = sum(len(rec['items']) for rec in recs)
    try:
        job = rt.jobs.create(
            f'texts.failed-retry.{content_type}',
            f'失败条目重试（{"对话" if content_type == "dialogue" else "字符串"}，'
            f'{total} 条）',
            {'content_type': content_type,
             '_claim': (rt.current_project, content_type, [item['id'] for rec in recs for item in rec['items']])},
            body, exclusive=True)
    except Exception:
        if owns_svc:
            frozen_svc.close()
        raise
    return {'job_id': job.id}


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
