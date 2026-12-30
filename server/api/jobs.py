"""任务 API：查询/回答/取消/SSE 事件流（db 轮询回放，after_seq 游标）"""
import asyncio
import json
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
from starlette.responses import JSONResponse, Response

from ..deps import get_state, require_project
from ..errors import ApiError
from ..job_history import mark_read_only
from ..jobs import TERMINAL_STATUSES
from ..jobs.activity import MIN_PUSH_INTERVAL
from ..jobs.ownership import request_scope
from ..jobs.registry import without_candidate_previews
from ..state import AppState

router = APIRouter(prefix='/jobs', tags=['jobs'])
_DB_POLL_INTERVAL = 0.15


class AnswerRequest(BaseModel):
    question_id: str
    answer: dict


def _question(row: dict, question: dict, job, response: Response | None = None) -> dict:
    """只对当前任务、原归属和同一道待答题返回内存副本。旧事件也不可信。"""
    if not isinstance(question, dict) or question.get('type') != 'confirm':
        return question
    if (job and job.id == row['id'] and job.preview_question_id
            and (job.owner.project_id, job.owner.generation) == (row['project_id'], row['generation'])):
        original = job.candidate_question(question.get('question_id'))
        if original is not None:
            if response is not None:
                response.headers['Cache-Control'] = 'no-store'
            return original
    payload = question.get('payload')
    public = without_candidate_previews(payload)
    return question if public is payload else {**question, 'payload': public}


def _snapshot(state: AppState, row: dict, response: Response | None = None) -> dict:
    job = state.jobs.get(row['id'])
    live = job and not job.done and row['status'] not in TERMINAL_STATUSES
    if row.get('question'):
        waiting = live and row['status'] == 'waiting_input' and not row.get('history_only')
        row['question'] = _question(row, row['question'], job if waiting else None, response)
    row['cancellable'] = bool(live and job.committed_result is None and not job.abort_event.is_set())
    row['cancelling'] = bool(live and job.cancel_event.is_set())
    row['aborting'] = bool(live and job.abort_event.is_set())
    row['activity_version'] = job.activity_version if job else 0
    return row


async def _record(state: AppState, job_id: str) -> dict:
    scope = request_scope(state)
    row = await state.run_sync(state.app_db.get_job, job_id)
    if not row or any(row[k] != v for k, v in scope.items()):
        raise ApiError(404, 'JOB_NOT_FOUND', '任务不存在或已被清理')
    return row


@router.get('')
async def list_jobs(active: bool = False, limit: Annotated[int, Query(ge=1, le=500)] = 50,
                    state: AppState = Depends(get_state), *,
                    offset: Annotated[int, Query(ge=0, le=2**63-1)] = 0,
                    project_id: Annotated[str | None, Query(min_length=1)] = None,
                    response: Response = None):
    scope = request_scope(state)
    if project_id is not None:
        if scope and scope['project_id'] != project_id:
            return []
        scope['project_id'] = project_id

    def query():
        rows = state.app_db.list_jobs(active_only=active, history=not active,
                                      limit=limit, offset=offset, **scope)
        mark_read_only(state.app_db, rows)
        return rows

    rows = await state.run_sync(query)
    return [_snapshot(state, row, response) for row in rows]


@router.get('/events/replay', include_in_schema=False)
async def replay_jobs(cursor: Annotated[str, Query(
        pattern=r'^[a-zA-Z0-9_-]{1,64}:[0-9]{1,18}(,[a-zA-Z0-9_-]{1,64}:[0-9]{1,18}){0,15}$')],
        state: AppState = Depends(get_state)):
    """工作区短轮询。每批最多 16 个 job_id:after_seq，日志游标与任务快照水位分离。"""
    scope = request_scope(state)
    cursors = {key: int(seq) for key, seq in (item.split(':') for item in cursor.split(','))}
    previews = {key: job.preview_question_id for key in cursors
                if (job := state.jobs.get(key)) and job.preview_question_id}

    def pages():
        batch = [page for key, after in cursors.items()
                 if (page := state.app_db.job_page(key, after, scope)) is not None]
        # 游标追平时数据库通常省略问题。只为有样本的任务补查同一水位的问题 ID。
        for page in batch:
            row = page['snapshot']
            qid = previews.get(row['id'])
            if qid and row['status'] == 'waiting_input' and 'question' not in row:
                current = state.app_db.get_job(row['id'])
                if (current and current['last_seq'] == row['last_seq']
                        and (current['question'] or {}).get('question_id') == qid):
                    row['question'] = current['question']
        mark_read_only(state.app_db, [p['snapshot'] for p in batch])
        return batch

    batch = await state.run_sync(pages)
    for page in batch:
        row = _snapshot(state, page['snapshot'])
        job = state.jobs.get(row['id'])
        page['activity'] = (job.get_activity_snapshot() if job and not job.done
                            and row['status'] == 'running' else None)
    return JSONResponse(batch, headers={'Cache-Control': 'no-store'})


@router.get('/{job_id}')
async def get_job(job_id: str, state: AppState = Depends(get_state), response: Response = None):
    row = await _record(state, job_id)
    if row['status'] in TERMINAL_STATUSES:
        await state.run_sync(mark_read_only, state.app_db, [row])
    return _snapshot(state, row, response)


@router.post('/{job_id}/answer')
async def answer_job(job_id: str, req: AnswerRequest,
                     state: AppState = Depends(get_state)):
    if request_scope(state):
        await _record(state, job_id)
    if not state.jobs.answer(job_id, req.question_id, req.answer):
        raise ApiError(409, 'STALE_QUESTION',
                       '问题已过期或任务不在等待输入（请刷新任务状态）')
    return {'ok': True}


@router.post('/{job_id}/resume')
async def resume_job(job_id: str, state: AppState = Depends(require_project)):
    from ..jobs.scope import remaining
    from ..tasks.texts import start_text_rows, _service
    from ..tasks.names import start_names_all

    job = await _record(state, job_id)
    if (job.get('history_only') or job['owner_kind'] != 'project' or not job['project_id']
            or not job['project'] or job['project'] != state.current_project
            or not isinstance(job['generation'], int) or job['generation'] < 1):
        raise ApiError(409, 'SCOPE_CHANGED', '项目已变化，请打开原项目并核对范围')
    db = state.db
    if not request_scope(state):
        def identity():
            return db.get_meta('translation_project_id'), int(db.get_meta('workspace_generation') or 0)
        if (await state.db_call(identity) != (job['project_id'], job['generation'])
                or state.db is not db):
            raise ApiError(409, 'SCOPE_CHANGED', '项目已变化，请打开原项目并核对范围')
    if job['kind'] == 'export.game':
        from ..tasks.platforms import retry
        return await retry(state, job_id)
    if job['status'] not in ('failed', 'interrupted'):
        raise ApiError(409, 'NOT_RESUMABLE', '仅可恢复失败或中断的翻译任务')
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
    if request_scope(state):
        await _record(state, job_id)
    if not state.jobs.cancel(job_id, immediate=immediate):
        raise ApiError(409, 'NOT_CANCELLABLE', '任务不在运行中（或已结束）')
    return {'ok': True}


@router.get('/{job_id}/events')
async def job_events(job_id: str, after_seq: Annotated[int, Query(ge=0, le=2**63-1)] = 0,
                     state: AppState = Depends(get_state)):
    """SSE 事件流：db 是唯一事实源，按 after_seq 轮询增量拉取。

    终态 status 事件送达后关流；任务记录已终态但终态事件缺失
    （收尾写库失败等）时发兜底 status 关流。"""
    record = await _record(state, job_id)

    def _fmt(ev: dict) -> dict:
        data = ev['data']
        if ev['kind'] == 'question':
            data = _question(record, data, state.jobs.get(job_id))
        return {'event': ev['kind'], 'data': json.dumps(
            {**data, 'seq': ev['seq']}, ensure_ascii=False)}

    def _gap(start: int, end: int, watermark: int) -> dict:
        return _fmt({'kind': 'gap', 'seq': end,
                     'data': {'job_id': job_id, 'from_seq': start, 'to_seq': end,
                              'last_seq': watermark, 'text': '早期记录已清理，仅显示最近的任务记录'}})

    def _is_terminal_status(ev: dict) -> bool:
        return (ev['kind'] == 'status'
                and ev['data'].get('status') in TERMINAL_STATUSES)

    async def gen():
        last = after_seq
        if last > record['last_seq']:
            last = record['last_seq']
            yield {'event': 'gap', 'data': json.dumps(
                {'job_id': job_id, 'reason': 'cursor_ahead', 'last_seq': last})}
        last_activity_ver = -1
        live_job = state.jobs.get(job_id)
        if live_job is not None and not live_job.done:
            last_activity_ver = live_job.activity_version
            snap = live_job.get_activity_snapshot()
            if snap is not None:
                yield {'event': 'activity', 'data': json.dumps(snap, ensure_ascii=False)}

        while True:
            head, events = await state.run_sync(state.app_db.read_replay, job_id, last)
            if not head:
                return
            for ev in events:
                if ev['seq'] > last + 1:
                    yield _gap(last + 1, ev['seq'] - 1, head['last_seq'])
                last = ev['seq']
                yield _fmt(ev)
                if _is_terminal_status(ev):
                    return

            if head['last_seq'] > last:
                yield _gap(last + 1, head['last_seq'], head['last_seq'])
                last = head['last_seq']
            if events:
                continue  # 先读完已落库的进度事件
            live_job = state.jobs.get(job_id)
            # 数据库仍按原频率轮询。模型线程可在这段时间内直接唤醒 SSE。
            deadline = asyncio.get_running_loop().time() + _DB_POLL_INTERVAL
            while (head['status'] not in TERMINAL_STATUSES
                   and live_job is not None and not live_job.done):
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

            if head['status'] not in TERMINAL_STATUSES:
                if live_job is None or live_job.done:
                    await asyncio.sleep(_DB_POLL_INTERVAL)
                continue
            # 记录已终态但终态事件未出现：收尾是「先 update_job 后落事件」，
            # 撞微窗口时多确认两轮（仍无新事件说明事件写库失败）再兜底关流
            for _ in range(2):
                await asyncio.sleep(_DB_POLL_INTERVAL)
                rec = await state.run_sync(state.app_db.get_job, job_id)
                if not rec:
                    return
                if rec['last_seq'] > last:
                    break
            if rec['last_seq'] > last:
                continue
            # 无历史事件的旧记录保留首条兜底序号。其余快照不推进持久游标。
            cursor = {'seq': 1}
            if last or rec['stage_revision']:
                cursor = {k: rec[k] for k in ('last_seq', 'stage_id', 'stage_revision', 'unit',
                                              'completed', 'total', 'overall')}
                cursor['snapshot'] = True
            yield {'event': 'status', 'data': json.dumps(
                {**cursor, 'status': rec['status'], 'progress': rec.get('progress', 0),
                 'stage': rec.get('stage', ''),
                 **{k: rec[k] for k in ('result', 'error') if rec.get(k) is not None}},
                ensure_ascii=False)}
            return

    return EventSourceResponse(gen(), ping=15)
