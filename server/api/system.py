"""系统 API：服务关停（run.py --mode stop 用）+ 应用级事件流"""
import asyncio
import json
import signal
import threading
import time

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..errors import ApiError
from sse_starlette.sse import EventSourceResponse

from ..deps import get_state
from ..jobs.ownership import request_scope
from ..state import AppState

router = APIRouter(tags=['system'])

# 应用级事件在事件总线上的固定频道
APP_CHANNEL = '_app'


def _arm_exit_watchdog(seconds: float = 25):
    """优雅退出的最后防线：SIGINT 已发出但 uvicorn/lifespan 偶发悬挂
    （半开连接、残留线程、关库阻塞）时，超时硬退保证进程不残留。
    正常关停（含迁移重启的 finally 链）几秒内完成，进程已退、
    该 daemon 线程随之消失，不会误伤。"""
    def _watchdog():
        time.sleep(seconds)
        import os
        os._exit(0)
    threading.Thread(target=_watchdog, daemon=True).start()


def schedule_restart(state: AppState):
    """延迟自动重启服务（迁移后清理占用文件用）。

    广播 restarting（前端显示「正在重启」而非「服务已停止」并在恢复后
    自动刷新）→ 等当前响应送达 → 写重启标记 → 触发优雅退出。
    run.py 退出前发现标记即以分离进程拉起新服务。
    """
    async def _restart():
        state.bus.publish(APP_CHANNEL,
                          {'seq': 0, 'kind': 'app',
                           'data': {'type': 'restarting'}})
        await asyncio.sleep(1.0)  # 让迁移响应与事件先送达
        flag = state.root / 'data' / 'restart.flag'
        flag.parent.mkdir(parents=True, exist_ok=True)
        flag.write_text('1', encoding='utf-8')

        def _raise():
            time.sleep(0.3)
            signal.raise_signal(signal.SIGINT)

        threading.Thread(target=_raise, daemon=True).start()
        _arm_exit_watchdog()

    asyncio.get_event_loop().create_task(_restart())


@router.post('/shutdown')
async def shutdown(state: AppState = Depends(get_state)):
    """优雅关停服务：先广播 shutdown（此时 SSE 连接还开着），再触发信号。

    注意广播必须在这里做而不能放 lifespan shutdown——uvicorn 会先断开
    客户端连接再执行 lifespan 退出，那时广播谁都收不到。
    """
    state.bus.publish(APP_CHANNEL,
                      {'seq': 0, 'kind': 'app', 'data': {'type': 'shutdown'}})
    await asyncio.sleep(0.5)  # 让 SSE 把事件推出去

    def _raise():
        time.sleep(0.3)  # 让本响应先返回
        # raise_signal 走 Python 信号处理器（Windows 上同样有效），
        # uvicorn 捕获后执行优雅关闭；os.kill(SIGTERM) 在 Windows 是硬杀
        signal.raise_signal(signal.SIGINT)

    threading.Thread(target=_raise, daemon=True).start()
    _arm_exit_watchdog()
    return {'ok': True, 'message': '服务正在停止'}


class Subscription(BaseModel):
    stream: str = Field(pattern='^[a-f0-9]{32}$')
    revision: int = Field(gt=0)
    ids: list[str] = Field(max_length=500)


@router.put('/events/subscriptions', include_in_schema=False)
async def subscribe(req: Subscription, state: AppState = Depends(get_state)) -> dict:
    """仅调整当前连接的筛选，不能通过此接口取回任务数据。"""
    if not state.bus.select(req.stream, req.revision, set(req.ids)):
        raise ApiError(404, 'STREAM_CLOSED', '连接已关闭')
    return {'ok': True}


@router.get('/events')
async def app_events(state: AppState = Depends(get_state), project_id: str | None = None,
                     workspace: bool = False):
    """窗口流按连接权限推送摘要与订阅的临时快照，持久详情按序号补查。"""
    scope = request_scope(state)
    queue = state.bus.subscribe(APP_CHANNEL)

    async def gen():
        key = state.bus.register(queue) if workspace else ''
        sent: dict[str, int] = {}
        try:
            if key:
                yield {'event': 'stream', 'data': json.dumps({'stream': key})}
            while True:
                event = await queue.get()
                if state.bus.consume_gap(queue) and key:
                    sent.clear()
                    # 在发送 gap 之前划定边界。丢弃旧任务摘要，保留配置、重启等应用事件。
                    pending = [event, *(queue.get_nowait() for _ in range(queue.qsize()))]
                    for item in pending:
                        if item['kind'] not in ('job', 'activity'):
                            queue.put_nowait(item)
                    yield {'event': 'gap', 'data': '{}'}
                    continue
                if event['kind'] == 'activity':
                    ident = event['id']
                    job = state.jobs.get(ident)
                    if (not job or job.done or not state.bus.interested(key, ident)
                            or (project_id is not None and job.owner.project_id != project_id)
                            or any(getattr(job.owner, k) != v for k, v in scope.items())):
                        continue
                    if event.get('initial'):
                        sent.pop(ident, None)
                    version = job.activity_version
                    if version <= sent.get(ident, 0):
                        continue
                    sent[ident] = version
                    payload = job.get_activity_snapshot() or dict(job_id=ident, kind='clear', version=version)
                    yield {'event': 'activity', 'data': json.dumps(dict(
                        payload, project_id=job.owner.project_id, generation=job.owner.generation),
                        ensure_ascii=False)}
                    continue
                if event['kind'] == 'job':
                    data = event['data']
                    if data.get('event') == 'status':
                        sent.pop(data['job_id'], None)
                    if project_id is not None and data.get('project_id') != project_id:
                        continue
                    if all(data.get(k) == v for k, v in scope.items()):
                        yield {'event': 'job', 'data': json.dumps(data, ensure_ascii=False)}
                    continue
                yield {'event': 'app',
                       'data': json.dumps(event['data'], ensure_ascii=False)}
                if event['data'].get('type') == 'shutdown':
                    return
        finally:
            state.bus.unsubscribe(APP_CHANNEL, queue)

    return EventSourceResponse(gen(), ping=15)
