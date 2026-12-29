"""任务 API：查询/回答/取消/SSE 事件流（db 轮询回放，after_seq 游标）"""
import asyncio
import json

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from ..deps import get_state, require_project
from ..errors import ApiError
from ..jobs import TERMINAL_STATUSES
from ..jobs.activity import MIN_PUSH_INTERVAL
from ..state import AppState

router = APIRouter(prefix='/jobs', tags=['jobs'])
_DB_POLL_INTERVAL = 0.15


class AnswerRequest(BaseModel):
    question_id: str
    answer: dict


@router.get('')
async def list_jobs(active: bool = False, limit: int = 50,
                    state: AppState = Depends(get_state)):
    return state.app_db.list_jobs(active_only=active, limit=limit)


@router.get('/{job_id}')
async def get_job(job_id: str, state: AppState = Depends(get_state)):
    job = state.app_db.get_job(job_id)
    if not job:
        raise ApiError(404, 'JOB_NOT_FOUND', '任务不存在或已被清理')
    return job


@router.post('/{job_id}/answer')
async def answer_job(job_id: str, req: AnswerRequest,
                     state: AppState = Depends(get_state)):
    if not state.jobs.answer(job_id, req.question_id, req.answer):
        raise ApiError(409, 'STALE_QUESTION',
                       '问题已过期或任务不在等待输入（请刷新任务状态）')
    return {'ok': True}


@router.post('/{job_id}/resume')
async def resume_job(job_id: str, state: AppState = Depends(require_project)):
    from ..jobs.scope import remaining
    from ..tasks.texts import start_text_rows, _service
    from ..tasks.names import start_names_all

    job = state.app_db.get_job(job_id)
    if job and job['kind'] == 'export.game':
        from ..tasks.platforms import retry
        return await retry(state, job_id)
    if not job or job['status'] not in ('failed', 'interrupted'):
        raise ApiError(409, 'NOT_RESUMABLE', '仅可恢复失败或中断的翻译任务')
    db = state.db
    scope = await state.run_sync(state.app_db.job_scope, job_id)
    rows = await state.db_call(remaining, db, state.current_project, scope)
    if state.db is not db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    if not rows:
        return {'job_id': None, 'message': '原范围内没有可重试的未完成条目，已跳过已译或已变更项'}
    if scope['content'] == 'names':
        return await start_names_all(state, scope['mode'], rows=rows)
    _service(state)
    return await start_text_rows(state, scope['content'], rows, f'重试原任务未完成条目（{len(rows)} 条）')


@router.post('/{job_id}/cancel')
async def cancel_job(job_id: str, state: AppState = Depends(get_state), immediate: bool = False):
    if not state.jobs.cancel(job_id, immediate=immediate):
        raise ApiError(409, 'NOT_CANCELLABLE', '任务不在运行中（或已结束）')
    return {'ok': True}


@router.get('/{job_id}/events')
async def job_events(job_id: str, after_seq: int = 0,
                     state: AppState = Depends(get_state)):
    """SSE 事件流：db 是唯一事实源，按 after_seq 轮询增量拉取。

    终态 status 事件送达后关流；任务记录已终态但终态事件缺失
    （收尾写库失败等）时发兜底 status 关流。"""
    record = state.app_db.get_job(job_id)
    if not record:
        raise ApiError(404, 'JOB_NOT_FOUND', '任务不存在或已被清理')

    def _fmt(ev: dict) -> dict:
        return {'event': ev['kind'], 'data': json.dumps(
            {'seq': ev['seq'], **ev['data']}, ensure_ascii=False)}

    def _is_terminal_status(ev: dict) -> bool:
        return (ev['kind'] == 'status'
                and ev['data'].get('status') in TERMINAL_STATUSES)

    async def gen():
        last = after_seq
        last_activity_ver = -1
        live_job = state.jobs.get(job_id)
        if live_job is not None and not live_job.done:
            last_activity_ver = live_job.activity_version
            snap = live_job.get_activity_snapshot()
            if snap is not None:
                yield {'event': 'activity', 'data': json.dumps(snap, ensure_ascii=False)}

        while True:
            events = await state.run_sync(
                state.app_db.get_events, job_id, last)
            terminal_sent = False
            if events and events[0]['seq'] > last + 1:
                yield _fmt({'kind': 'log', 'seq': events[0]['seq'] - 1,
                            'data': {'text': '早期记录已清理，仅显示最近的任务记录'}})
            for ev in events:
                last = ev['seq']
                yield _fmt(ev)
                if _is_terminal_status(ev):
                    # 终态 status 是任务的最后一个事件（收尾时最后落库）
                    terminal_sent = True
            if terminal_sent:
                return

            if events:
                continue  # 先读完已落库的进度事件
            rec = await state.run_sync(state.app_db.get_job, job_id)
            live_job = state.jobs.get(job_id)
            # 数据库仍按原频率轮询。模型线程可在这段时间内直接唤醒 SSE。
            deadline = asyncio.get_running_loop().time() + _DB_POLL_INTERVAL
            while live_job is not None and not live_job.done:
                cur_ver = live_job.activity_version
                if cur_ver != last_activity_ver:
                    last_activity_ver = cur_ver
                    snap = live_job.get_activity_snapshot()
                    if snap is not None:
                        yield {'event': 'activity',
                               'data': json.dumps(snap, ensure_ascii=False)}
                    else:
                        yield {'event': 'activity', 'data': json.dumps(
                            {'job_id': job_id, 'kind': 'clear', 'version': cur_ver},
                            ensure_ascii=False)}

                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    break
                await live_job.wait_activity(last_activity_ver, min(remaining, MIN_PUSH_INTERVAL))

            if not (rec and rec['status'] in TERMINAL_STATUSES):
                if live_job is None:
                    await asyncio.sleep(_DB_POLL_INTERVAL)
                continue
            # 记录已终态但终态事件未出现：收尾是「先 update_job 后落事件」，
            # 撞微窗口时多确认两轮（仍无新事件说明事件写库失败）再兜底关流
            quiet = True
            for _ in range(2):
                await asyncio.sleep(_DB_POLL_INTERVAL)
                more = await state.run_sync(
                    state.app_db.get_events, job_id, last)
                if more:
                    quiet = False
                    break
            if not quiet:
                continue
            yield {'event': 'status', 'data': json.dumps(
                {'seq': last + 1, 'status': rec['status'], 'progress': rec.get('progress', 0),
                 'stage': rec.get('stage', ''),
                 **{k: rec[k] for k in ('result', 'error') if rec.get(k) is not None}},
                ensure_ascii=False)}
            return

    return EventSourceResponse(gen(), ping=15)
