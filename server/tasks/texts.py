from contextlib import nullcontext
from typing import Optional

from pydantic import BaseModel

from llm_client import FatalAPIError, RequestCancelledError, RetryExhaustedError, StreamInterruptedError
from services.transfer_progress import counted, subprogress, tracked
from token_budget import SingleItemOverflowError
from ..jobs.scope import capture
from ..model_admission import check_selection, preserve_selection
from ..target_prompts import checked
from ..errors import ApiError
from ..state import AppState


def _service(state: AppState):
    check_selection(state)
    if hasattr(state, 'require_model_ready'):
        state.require_model_ready()
    if not state.translation_service:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置翻译器（模型配置）')
    return state.translation_service


def _freeze_job_context(state: AppState, *, skipped: set[int] | None = None):
    """在任务启动瞬间冻结项目翻译选项与模型配置，运行期间切换配置不影响在途任务。"""
    from translate_options import parse_options
    from translation_service import TranslationService

    check_selection(state)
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
            async def recheck(content_type, batch):
                pending = await _pending_batch(state, content_type, batch)
                if skipped is not None and len(pending) != len(batch):
                    kept = {row['id'] for row in pending}
                    skipped.update(row['id'] for row in batch if row['id'] not in kept)
                return pending

            frozen_svc.recheck_batch = recheck
            return frozen_svc, opts, True
        except ApiError:
            raise
        except Exception as exc:
            raise ApiError(500, 'MODEL_FREEZE_FAILED', '无法锁定翻译配置，请检查模型后重新发起') from exc
    return _service(state), opts, False


def _rehydrate_items(db, content_type: str, items: list) -> list:
    """仅补齐同一原文且仍未译的条目，保留原顺序，绝不把人工译文当作重译基线。"""
    rows = {row['id']: row for row in db.get_selected_texts(content_type, [it['id'] for it in items])}
    out = []
    for it in items:
        row = rows.get(it['id'])
        if not row or row['is_translated'] or (row['translated_text'] or '').strip():
            continue
        if row['original_text'] != it.get('original_text'):
            raise ApiError(409, 'SCOPE_CHANGED', '待译原文已变化，请重新核对范围')
        if it.get('reason'):
            row['reason'] = it['reason']
        out.append(row)
    return out


async def _pending_batch(state, content_type, batch):
    """规划期间可能有人工保存。保留原条目快照，避免覆盖写入条件。"""
    return await state.db_call(state.db.filter_untranslated_items, content_type, batch)


async def _check_dialogue_prerequisites(state: AppState, *, include_names=True):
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
        examples = f'（{", ".join(unanalyzed[:5])}）' if include_names else ''
        warnings.append(f'还有 {len(unanalyzed)} 个角色未分析{examples}，'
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


def _overflow_message(item, exc):
    return (f'单条超限 #{item["id"]}，需要 {exc.needed_tokens} Tokens，'
            f'可用 {max(0, exc.available_tokens)} Tokens，缺口 {exc.deficit_tokens} Tokens')


def _summary(action: str, saved: int, total: int, pending: int) -> str:
    skipped = total - saved - pending
    detail = f'，跳过 {skipped} 条' if skipped else ''
    return f'{action} {saved} 条{detail}，剩余暂存 {pending} 条'


def _log_stopped_batch(job, stage, batch, exc):
    # 只有服务明确返回的写入结果才可计数，不能按模型已返回的条目推断。
    saved = getattr(exc, 'saved_results', None)
    detail = f'，本批已保存 {len(saved)}/{len(batch)}' if saved is not None else ''
    job.emit_log(f'{stage}中止{detail}，不再发送后续批次')


async def _log_remaining_stash(job, state, content_type, scope_ids):
    """提前退出时只读核对原范围，统计失败不能掩盖中断原因。"""
    try:
        recs = await _prune_failed_batches(state, content_type, readonly=True)
        count = sum(it['id'] in scope_ids for rec in recs for it in rec['items'])
    except Exception:
        job.emit_log('未能核对剩余暂存数量，请查看失败条目')
    else:
        job.emit_log(f'本次范围剩余暂存 {count} 条')


def _translation_stop_message(stage, exc, *, unstarted=None):
    """只有主翻译循环有尚未进入失败列表的后续批次。"""
    if isinstance(exc, RetryExhaustedError):
        cause = f'{stage}失败，网络重试预算已耗尽。'
    else:
        cause = f'{stage}请求中断或首包超时。服务端可能仍在处理，请先确认请求状态，避免重复计费。'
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
    skipped = set()
    frozen_svc, frozen_opts, owns_svc = _freeze_job_context(state, skipped=skipped)

    async def body(job):
        completed_ids: set = set()

        def committed(results):
            if results and hasattr(job, 'registry'):
                job.registry.app_db.record_completed(job.id, results.keys())
            completed_ids.update(results)

        service = frozen_svc
        try:
            if content_type == 'dialogue':
                for warning in await _check_dialogue_prerequisites(state, include_names=False):
                    job.emit_log(warning)
            total_items = len(items)
            scope_ids = {it['id'] for it in items}
            counted(job.emit_progress, '正在翻译', 0, total_items)
            if owns_svc:
                service.on_sub_batch = job.emit_stage
            remaining = list(items)
            processed_ids: set = set()
            consecutive_empty = 0
            batch_no = 0
            stream_interrupted_err: Optional[str] = None
            use_dynamic = hasattr(service, 'plan_next_batch')
            strategy = '动态分批' if use_dynamic else '预先分批'
            job.emit_log(f'共 {total_items} 条待译，按{strategy}翻译（启动配置已冻结）')
            preplanned = None if use_dynamic else list(await service.prepare_batches(items, content_type))

            while (remaining if use_dynamic else preplanned):
                job.check_cancelled()
                if use_dynamic:
                    try:
                        batch = await service.plan_next_batch(
                            remaining, content_type, opts=frozen_opts)
                    except SingleItemOverflowError as exc:
                        bad = remaining.pop(0)
                        processed_ids.add(bad['id'])
                        err_text = _overflow_message(bad, exc)
                        job.emit_log(err_text)
                        await state.db_call(
                            state.db.add_failed_batch, content_type,
                            [{'id': bad['id'],
                              'original_text': bad.get('original_text', ''),
                              'character': bad.get('character', ''),
                              'reason': err_text}],
                            f'单条超限 #{bad["id"]}')
                        job.emit_progress(
                            .8 * len(processed_ids) / max(1, total_items),
                            f'已处理 {len(processed_ids)}/{total_items}，成功 {len(completed_ids)}，'
                            f'待重试 {len(processed_ids - completed_ids - skipped)}')
                        continue
                    if not batch:
                        break
                    remaining = remaining[len(batch):]
                else:
                    batch = preplanned.pop(0)
                planned = {item['id'] for item in batch}
                batch = await _pending_batch(state, content_type, batch)
                skipped.update(planned.difference(item['id'] for item in batch))
                processed_ids.update(skipped)
                if not batch:
                    job.emit_progress(.8 * len(processed_ids) / max(1, total_items),
                                      f'已处理 {len(processed_ids)}/{total_items}，跳过 {len(skipped)} 条')
                    continue
                batch_no += 1
                job.emit_log(f'第 {batch_no} 批，开始翻译 {len(batch)} 条')
                try:
                    results = await _call_translate_batch(
                        service, batch, content_type, opts=frozen_opts)
                except (RequestCancelledError, FatalAPIError) as exc:
                    _log_stopped_batch(job, f'第 {batch_no} 批', batch, exc)
                    raise
                except (StreamInterruptedError, RetryExhaustedError) as exc:
                    saved_partial = getattr(exc, 'saved_results', None) or {}
                    if saved_partial:
                        committed(saved_partial)
                    processed_ids.update(it['id'] for it in batch)
                    job.emit_progress(.8 * len(processed_ids) / max(1, total_items),
                                      f'已处理 {len(processed_ids)}/{total_items}，已保存 {len(completed_ids)} 条')
                    unstarted = len(remaining) if use_dynamic else sum(map(len, preplanned))
                    job.emit_log(f'第 {batch_no} 批，成功 {len(saved_partial)}/{len(batch)}，'
                                 f'累计已保存 {len(completed_ids)}/{total_items}')
                    stream_interrupted_err = _translation_stop_message(
                        f'第 {batch_no} 批', exc, unstarted=unstarted)
                    job.emit_log(stream_interrupted_err)
                    break

                committed(results)
                processed_ids.update(it['id'] for it in batch)

                stashed_now = len(processed_ids - completed_ids - skipped)
                job.emit_progress(
                    .8 * len(processed_ids) / max(1, total_items),
                    f'已处理 {len(processed_ids)}/{total_items}，成功 {len(completed_ids)}，'
                    f'待重试 {stashed_now}（第 {batch_no} 批，成功 {len(results)}/{len(batch)}）')
                # 连续整批失败熔断
                if not results and not await _pending_batch(state, content_type, batch):
                    continue
                consecutive_empty = consecutive_empty + 1 if not results else 0
                if consecutive_empty >= 5:
                    job.emit_log(f'连续 {consecutive_empty} 批未译出，停止后续批次和自动重试')
                    await _log_remaining_stash(job, state, content_type, scope_ids)
                    raise FatalAPIError(
                        503,
                        f'连续 {consecutive_empty} 批翻译全部失败（每批已自动重试 '
                        '3 次），已中止。请检查模型配置/余额/网络后重新翻译，'
                        '未翻译条目会自动拾起。')

            if stream_interrupted_err:
                await _log_remaining_stash(job, state, content_type, scope_ids)
                raise RuntimeError(stream_interrupted_err)

            # 收尾自动重试：本任务范围内暂存的条目再给一轮动态分批机会
            job.check_cancelled()
            if skipped:
                job.emit_log(f'重新核对后跳过 {len(skipped)} 条')
            job.emit_progress(.8, '正在核对本次范围内仍需重试的条目')
            recs = await _prune_failed_batches(state, content_type)
            touched = {}
            for rec in tracked(recs, subprogress(job.emit_progress, .8, .82), '正在核对失败记录'):
                mine = [it for it in rec['items'] if it['id'] in scope_ids]
                if mine:
                    touched[rec['id']] = (
                        mine,
                        [it for it in rec['items'] if it['id'] not in scope_ids],
                        rec.get('error', ''))
            retry_items = list({it['id']: it for mine, _, _ in touched.values()
                                for it in mine}.values())
            stashed = len(retry_items)
            if retry_items:
                job.emit_log(f'{len(retry_items)} 条未译出，做最后一轮自动重试...')
                hydrated = await state.db_call(_rehydrate_items, state.db, content_type, retry_items)
                retry_results = {}
                retry_interrupted_err = ''
                retry_rem = list(hydrated) if use_dynamic else None
                retry_pre = None if use_dynamic else list(await service.prepare_batches(hydrated, content_type))
                retry_no = 0
                retry_done = set()
                retry_emit = subprogress(job.emit_progress, .82, .97)

                def retried(ids):
                    retry_done.update(ids)
                    counted(retry_emit, '正在自动重试', len(retry_done), len(hydrated))

                retried([])
                while (retry_rem if use_dynamic else retry_pre):
                    job.check_cancelled()
                    if use_dynamic:
                        try:
                            batch = await service.plan_next_batch(
                                retry_rem, content_type, opts=frozen_opts)
                        except SingleItemOverflowError as exc:
                            bad = retry_rem.pop(0)
                            retried([bad['id']])
                            job.emit_log('自动重试仍有' + _overflow_message(bad, exc))
                            continue
                        if not batch:
                            break
                        retry_rem = retry_rem[len(batch):]
                    else:
                        batch = retry_pre.pop(0)
                    planned = [it['id'] for it in batch]
                    batch = await _pending_batch(state, content_type, batch)
                    if not batch:
                        retried(planned)
                        continue
                    retry_no += 1
                    job.emit_log(f'自动重试第 {retry_no} 批，{len(batch)} 条')
                    try:
                        got = await _call_translate_batch(
                            service, batch, content_type,
                            stash_on_failure=False, opts=frozen_opts)
                        retry_results.update(got)
                        committed(got)
                        job.emit_log(f'自动重试第 {retry_no} 批，成功 {len(got)}/{len(batch)}')
                    except (FatalAPIError, RequestCancelledError) as exc:
                        _log_stopped_batch(job, f'自动重试第 {retry_no} 批', batch, exc)
                        raise
                    except (StreamInterruptedError, RetryExhaustedError) as exc:
                        saved_partial = getattr(exc, 'saved_results', None) or {}
                        if saved_partial:
                            retry_results.update(saved_partial)
                            committed(saved_partial)
                        retried(planned)
                        retry_interrupted_err = _translation_stop_message('收尾重试', exc)
                        unstarted = len(retry_rem) if use_dynamic else sum(map(len, retry_pre))
                        job.emit_log(f'自动重试第 {retry_no} 批，成功 {len(saved_partial)}/{len(batch)}，'
                                     f'尚未开始 {unstarted} 条')
                        break
                    except Exception as e:
                        job.emit_log(f'自动重试第 {retry_no} 批失败 {len(batch)} 条，保留在「失败条目」中')
                        state.logger.warning(
                            f'重试批次失败 {len(batch)} 条（{type(e).__name__}）', panel='texts')
                    retried(planned)
                job.emit_progress(.98, '正在更新失败暂存记录...')
                still = await state.db_call(
                    state.db.filter_untranslated_items, content_type,
                    [it for it in hydrated if it['id'] not in retry_results])
                stashed = len(still)
                groups = [(rest, error) for _, rest, error in touched.values() if rest]
                if still:
                    reason = retry_interrupted_err or f'自动重试后仍失败 {len(still)} 条'
                    groups.append(([dict(it, reason=reason, source_job_id=getattr(job, 'id', ''))
                                    for it in still], reason))
                await state.db_call(state.db.replace_failures, content_type, list(touched), groups)
                outcome = '重试全部成功' if len(retry_results) == len(retry_items) else '自动重试成功'
                job.emit_log(_summary(outcome, len(retry_results), len(retry_items), stashed))
                if retry_interrupted_err:
                    job.emit_log(retry_interrupted_err)
                    raise RuntimeError(retry_interrupted_err)
            else:
                job.emit_log('本次范围剩余暂存 0 条，无需自动重试')

            # 注册表保留最后一次满进度的阶段，主循环的待重试数在收尾后已失效。
            job.emit_progress(1.0, _summary('已翻译', len(completed_ids), total_items, stashed))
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


@preserve_selection
async def start_translate_all(rt, content_type: str,
                              scope: Optional[TranslateAllIn] = None):
    """启动「全部翻译」任务（rt 可为 AppState 或定时任务的项目运行时）。

    返回 {'job_id', 'message'?}；无待译内容时 job_id=None。
    """
    _service(rt)
    db = rt.db
    scope = scope or TranslateAllIn()
    if content_type == 'dialogue':
        rows = await rt.db_call(rt.db.get_dialogues_filtered,
                                scope.filter_mode, scope.character,
                                scope.search)
    else:
        rows = await rt.db_call(rt.db.get_ui_texts_filtered,
                                scope.filter_mode, scope.search)
    if rt.db is not db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    items = [r for r in rows if not (r.get('translated_text') or '').strip()]
    if not items:
        return {'job_id': None, 'message': '没有待翻译的内容'}

    # 任务名体现范围，便于顶栏/进度里一眼看出在翻什么
    if scope.character:
        # 角色筛选也可能是引号说话人的原文。只展示与显示名不同的脚本变量。
        variables = await rt.db_call(db.get_variable_map)
        if rt.db is not db:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
        key = scope.character
        prefix = f'{key}，' if key.isidentifier() and key in variables and variables[key] != key else ''
        label = f'翻译角色台词（{prefix}{len(items)} 条）'
    elif scope.filter_mode != 'all' or scope.search:
        label = f'翻译当前筛选（{len(items)} 条）'
    else:
        label = f'全部翻译（{"对话" if content_type == "dialogue" else "字符串"}，{len(items)} 条）'
    return await start_text_rows(rt, content_type, items, label)


@preserve_selection
async def start_text_rows(rt, content_type, items, label, *, page=None):
    db = rt.db
    scope = await rt.db_call(capture, db, rt.current_project, content_type, items)
    if rt.db is not db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    payload = {'content_type': content_type, '_scope': scope,
               '_claim': (rt.current_project, content_type, list(scope['entries']))}
    if page is not None:
        payload['page'] = page
        label += f' · 第 {page + 1} 页'
    kind = 'translate-page' if page is not None else 'translate-all'
    with await checked(rt, content_type + '.system'):
        body = _make_translate_job(rt, content_type, items)
        try:
            check_selection(rt)
            job = rt.jobs.create(f'texts.{kind}.{content_type}', label, payload, body, exclusive=True)
        except Exception:
            body.discard()
            raise
    return {'job_id': job.id}


async def _prune_failed_batches(state: AppState, content_type: str, *, readonly: bool = False) -> list:
    """列出未译条目。只允许占用暂存的任务清理记录，列表浏览不写库。"""
    db = state.db
    recs = await state.db_call(db.list_failed_batches, content_type)
    kept = []
    seen_ids = set()
    # 多次取消/重跑会为同一句留下多份记录。保留最新的失败原因和候选译文，
    # 同时让列表和手动重试只处理一次该条目。
    for rec in reversed(recs):
        untranslated = await state.db_call(
            db.filter_untranslated_items, content_type, rec['items'])
        remaining = []
        for item in untranslated:
            if item['id'] not in seen_ids:
                seen_ids.add(item['id'])
                remaining.append(item)
        if not remaining:
            if not readonly:
                await state.db_call(db.delete_failed_batch, rec['id'])
        else:
            if not readonly and len(remaining) < len(rec['items']):
                await state.db_call(
                    db.update_failed_batch_items, rec['id'], remaining)
            rec['items'] = remaining
            kept.append(rec)
    return list(reversed(kept))


@preserve_selection
async def start_failed_retry(rt, content_type: str, chunk_size: int = 10):
    """启动「失败条目重试」任务（动态分批 + 冻结项目选项与模型配置）"""
    db = rt.db
    chunk_cap = max(1, min(chunk_size, 50))
    guard = (rt.jobs.reserve(f'texts.failed-retry.{content_type}', '准备重试失败条目', rt.current_project)
             if hasattr(rt.jobs, 'reserve') else nullcontext())
    with guard:
        recs = await _prune_failed_batches(rt, content_type)
        if rt.db is not db:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
        if not recs:
            return {'job_id': None, 'message': '没有待核验的失败条目'}
        snapshot = await checked(rt, content_type + '.system')
    skipped: set[int] = set()
    frozen_svc, frozen_opts, owns_svc = _freeze_job_context(rt, skipped=skipped)

    async def body(job):
        service = frozen_svc
        try:
            job.emit_progress(0., '正在核对失败记录...')
            if owns_svc:
                service.on_sub_batch = job.emit_stage
            remaining_map = {rec['id']: rec['items'] for rec in recs}
            all_items = list({it['id']: it for rec in recs for it in rec['items']}.values())
            job.emit_log(f'已核对 {len(recs)} 组失败记录，正在读取 {len(all_items)} 条待译内容')
            hydrated = await rt.db_call(_rehydrate_items, rt.db, content_type, all_items)
            job.emit_log(f'共 {len(hydrated)} 条待核验，按动态分批（单批上限 {chunk_cap} 条）重试')
            failed_ids: set = set()
            saved_ids: set = set()
            processed_ids: set = set()
            retry_interrupted_err = ''
            rem = list(hydrated)
            retry_emit = subprogress(job.emit_progress, .02, .9)
            counted(retry_emit, '正在重试', 0, len(hydrated))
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
                    job.emit_log(_overflow_message(bad, exc))
                    retry_emit(len(processed_ids) / len(hydrated),
                                      f'已核验 {len(processed_ids)}/{len(hydrated)}，超限条目保留在暂存中')
                    continue
                if not sub:
                    break
                rem = rem[len(sub):]
                planned = {it['id'] for it in sub}
                sub = await _pending_batch(rt, content_type, sub)
                processed_ids.update(planned.difference(it['id'] for it in sub))
                if not sub:
                    counted(retry_emit, '正在重试', len(processed_ids), len(hydrated))
                    continue
                batch_no += 1
                job.emit_log(f'第 {batch_no} 批，准备重试 {len(sub)} 条')
                try:
                    results = await service.translate_batch(
                        sub, content_type, stash_on_failure=False, opts=frozen_opts)
                    ok_ids = set(results)
                    saved_ids.update(ok_ids)
                except (FatalAPIError, RequestCancelledError) as exc:
                    _log_stopped_batch(job, f'第 {batch_no} 批重试', sub, exc)
                    raise
                except (StreamInterruptedError, RetryExhaustedError) as exc:
                    saved_partial = getattr(exc, 'saved_results', None) or {}
                    ok_ids = set(saved_partial)
                    saved_ids.update(ok_ids)
                    sub = [it for it in sub if it['id'] not in skipped]
                    failed_ids.update(it['id'] for it in sub if it['id'] not in ok_ids)
                    processed_ids.update(it['id'] for it in sub)
                    # 未执行的剩余条目保留在失败暂存中，绝不误删
                    failed_ids.update(it['id'] for it in rem)
                    counted(retry_emit, '正在重试', len(processed_ids | skipped), len(hydrated))
                    retry_interrupted_err = _translation_stop_message(f'第 {batch_no} 批重试', exc)
                    job.emit_log(f'第 {batch_no} 批重试，成功 {len(ok_ids)}/{len(sub)}，尚未开始 {len(rem)} 条')
                    break
                except Exception:
                    ok_ids = set()
                    job.emit_log(f'第 {batch_no} 批重试失败，保留 {len(sub)} 条')
                sub = [it for it in sub if it['id'] not in skipped]
                processed_ids.update(skipped)
                if not sub:
                    counted(retry_emit, '正在重试', len(processed_ids), len(hydrated))
                    continue
                failed_ids.update(it['id'] for it in sub if it['id'] not in ok_ids)
                processed_ids.update(it['id'] for it in sub)
                retry_emit(
                    len(processed_ids) / max(1, len(hydrated)),
                    f'已核验 {len(processed_ids)}/{len(hydrated)}（第 {batch_no} 批，'
                    f'成功 {len(ok_ids)}/{len(sub)}，累计未译出 {len(failed_ids)} 条）')
            failed_ids.update(item['id'] for item in rem)
            pending = await _pending_batch(rt, content_type, [it for it in hydrated if it['id'] in failed_ids])
            failed_ids = {it['id'] for it in pending}
            for batch_id, remaining in tracked(remaining_map.items(), subprogress(job.emit_progress, .9, .99),
                                               '正在更新失败暂存记录'):
                left = [it for it in remaining if it['id'] in failed_ids]
                if left:
                    await rt.db_call(
                        rt.db.update_failed_batch_items, batch_id, left)
                else:
                    await rt.db_call(rt.db.delete_failed_batch, batch_id)
            # 人工处理的条目也会从暂存中消失，成功数只能取服务实际返回的 ID。
            summary = _summary('重试成功', len(saved_ids), len(all_items), len(failed_ids))
            if retry_interrupted_err:
                job.emit_log(summary)
                job.emit_log(retry_interrupted_err)
                raise RuntimeError(retry_interrupted_err)
            job.emit_progress(1.0, summary)
            return {'retried': len(hydrated), 'failed': len(failed_ids)}
        finally:
            if owns_svc:
                service.close()

    total = sum(len(rec['items']) for rec in recs)
    try:
        with snapshot:
            check_selection(rt)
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


async def start_hints_rebuild(rt):
    """启动「重建字符串上下文」任务（rt 可为 AppState 或项目运行时）"""
    async def body(job):
        from renpy_parser import RenpyParser
        project_dir = rt.project_manager.project_dir(rt.current_project)
        game_root = project_dir / 'game'

        job.emit_log('正在扫描源码以确定界面文本的出处...')

        def report(value, text):
            job.check_cancelled()
            job.emit_progress(value, text)

        hints = await rt.run_sync(
            RenpyParser().locate_ui_string_contexts, str(game_root), subprogress(report, 0., .8))
        job.emit_progress(.8, f'找到 {len(hints)} 条出处，正在匹配并写入界面文本')
        matched = await rt.db_call(rt.db.update_ui_hints, hints, subprogress(report, .8, .99))
        counts = await rt.db_call(rt.db.get_ui_text_count)
        job.emit_progress(1.0, f'命中 {matched}/{counts["total"]} 条，未命中 {counts["total"] - matched} 条')
        return {'matched': matched, 'total': counts['total']}

    job = rt.jobs.create('ui.hints-rebuild', '重建界面文本出处', {'_project': rt.current_project},
                         body, exclusive=True)
    return {'job_id': job.id}
