"""事件循环内的窗口通知。队列只存失效提示，活动正文不入队、不写库。"""
import asyncio
from uuid import uuid4


class EventBus:
    def __init__(self):
        self._subs: dict[str, list[asyncio.Queue]] = {}
        self._streams: dict[str, tuple[asyncio.Queue, int, set[str]]] = {}
        self._gaps: set[asyncio.Queue] = set()

    def register(self, queue: asyncio.Queue) -> str:
        """一次连接一个随机编号，断开即失效。"""
        key = uuid4().hex
        self._streams[key] = (queue, 0, set())
        return key

    def select(self, key: str, revision: int, ids: set[str]) -> bool:
        """只接受更新的可见任务集合。首帧由生成器按原连接权限核对。"""
        if key not in self._streams:
            return False
        queue, previous, old = self._streams[key]
        if revision > previous:
            self._streams[key] = (queue, revision, ids)
            for job_id in ids - old:
                self._offer(queue, {'kind': 'activity', 'id': job_id, 'initial': True})
        return True

    def interested(self, key: str, job_id: str) -> bool:
        return key in self._streams and job_id in self._streams[key][2]

    def activity(self, job_id: str) -> None:
        for queue, _, ids in self._streams.values():
            if job_id in ids:
                self._offer(queue, {'kind': 'activity', 'id': job_id})

    def _offer(self, queue: asyncio.Queue, event: dict) -> None:
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            self._gaps.add(queue)

    def consume_gap(self, queue: asyncio.Queue) -> bool:
        if queue not in self._gaps:
            return False
        self._gaps.remove(queue)
        return True

    def subscribe(self, channel: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self._subs.setdefault(channel, []).append(q)
        return q

    def unsubscribe(self, channel: str, q: asyncio.Queue):
        self._gaps.discard(q)
        for key, (queue, _, _) in list(self._streams.items()):
            if queue is q:
                del self._streams[key]
        subs = self._subs.get(channel)
        if subs and q in subs:
            subs.remove(q)
            if not subs:
                del self._subs[channel]

    def publish(self, channel: str, event: dict):
        """事件循环线程内调用；队列满则丢弃（_app 频道是best-effort通知，
        订阅者收到任意一条即触发流程，丢重复事件无害）"""
        for q in self._subs.get(channel, []):
            self._offer(q, event)
