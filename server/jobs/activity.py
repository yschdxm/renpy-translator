"""任务实时 AI 活动状态（纯内存临时态，不写数据库、不进回放历史）。

- 按 (job_id, request_id, attempt, seq) 隔离并发请求，丢弃过期事件
- 单请求仅保留最近 ~200 字符纯文本尾部，去除控制字符/换行/敏感凭据
- 并发时固定展示一条活跃请求，完成或停滞后才切换，严禁交叉拼接
- 首个片段立即推送，同阶段后续片段合并为 50ms 快照，重连只发当前快照
"""
import re
import threading
import time
from typing import Callable, Optional

TAIL_MAX = 200
MIN_PUSH_INTERVAL = 0.05
STALL_SWITCH_SECONDS = 5.0

_ANSI_RE = re.compile(r'\x1b\[[0-9;]*[A-Za-z]')
_CTRL_RE = re.compile(r'[\x00-\x1f\x7f\ud800-\udfff]+')
_SECRET_RE = re.compile(
    r'(?:sk-[A-Za-z0-9_-]{12,}|Bearer\s+[A-Za-z0-9._-]{10,}|'
    r'(?:api[_-]?key|authorization|token)\s*[:=]\s*["\']?[A-Za-z0-9._-]{8,}["\']?)',
    re.I,
)
# 从结构化 JSON 响应尾部提取最新一条译文或判定理由片段
_JSON_SNIPPET_RE = re.compile(
    r'"(?:translation|reason|summary|title|description|relation|faction|decision|action|status)"\s*:\s*"((?:[^"\\]|\\.)*)(?:"|$)', re.S)

TOOL_LABELS = {
    'read_code': '查看源码',
    'search_code': '搜索源码',
    'trace_symbol': '追踪符号',
    'submit_verdicts': '提交判定',
    'submit_translations': '提交译文',
}


def sanitize_preview_text(text: str, max_len: int = TAIL_MAX) -> str:
    """将预览片段清洗为安全单行纯文本，去除控制字符、换行与凭据并保留尾部。"""
    if not text:
        return ''
    cleaned = _ANSI_RE.sub('', str(text))
    cleaned = _CTRL_RE.sub(' ', cleaned)
    cleaned = _SECRET_RE.sub('[已隐藏]', cleaned)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[-max_len:]
    return cleaned


def extract_content_preview(raw_tail: str) -> str:
    """从正文尾部提取可读的译文/理由片段；纯 JSON 骨架时返回空串以便显示接收状态。"""
    if not raw_tail:
        return ''
    matches = list(_JSON_SNIPPET_RE.finditer(raw_tail))
    if matches:
        frag = matches[-1].group(1)
        frag = frag.replace('\\n', ' ').replace('\\"', '"').replace('\\\\', '\\')
        return sanitize_preview_text(frag)
    stripped = raw_tail.lstrip()
    if stripped.startswith(('{', '[', '```')):
        return ''
    return sanitize_preview_text(raw_tail)


def format_tool_label(tool_name: str) -> str:
    name = (tool_name or '').strip()
    if not name:
        return '执行工具'
    return TOOL_LABELS.get(name, f'工具 {sanitize_preview_text(name, 32)}')


class JobActivityState:
    """单个任务的内存级实时活动跟踪器（线程安全）。"""

    def __init__(self, job_id: str, clock: Callable[[], float] = time.monotonic):
        self.job_id = job_id
        self._clock = clock
        self._lock = threading.Lock()
        self._requests: dict[str, dict] = {}
        self._active_req_id: str = ''
        self._version: int = 0
        self._last_published_at: float = 0.0
        self._pending = False
        self._cleared: bool = True

    def _publish_locked(self, now: float):
        self._version += 1
        self._last_published_at = now
        self._pending = False

    @property
    def version(self) -> int:
        with self._lock:
            # 模型可能在节流窗口内输出最后一段后停顿，由 SSE 轮询补发这次变化。
            if self._pending:
                now = self._clock()
                if now - self._last_published_at >= MIN_PUSH_INTERVAL:
                    self._publish_locked(now)
            return self._version

    def flush_pending(self) -> bool:
        """尾帧定时器可能提前唤醒，显式发布尚未送达的快照。"""
        with self._lock:
            if not self._pending:
                return False
            self._publish_locked(self._clock())
            return True

    def update(self, event: dict) -> bool:
        """写入一条请求活动事件；返回是否触发了新快照版本。"""
        if not isinstance(event, dict):
            return False
        req_id = str(event.get('request_id') or 'default')
        attempt = int(event.get('attempt') or 1)
        seq = int(event.get('seq') or 0)
        kind = str(event.get('kind') or '')
        if not kind:
            return False

        now = self._clock()
        wall_now = time.time()

        with self._lock:
            slot = self._requests.get(req_id)
            if slot is None:
                slot = {
                    'request_id': req_id,
                    'attempt': attempt,
                    'seq': 0,
                    'kind': 'waiting',
                    'label': '等待模型响应',
                    'raw_tail': '',
                    'text': '',
                    'started_wall': wall_now,
                    'updated_mono': now,
                    'finished': False,
                }
                self._requests[req_id] = slot
            else:
                # 丢弃过期 attempt 或乱序旧 seq
                if attempt < slot['attempt']:
                    return False
                if attempt == slot['attempt'] and seq > 0 and seq <= slot['seq']:
                    return False
                if attempt > slot['attempt']:
                    slot['attempt'] = attempt
                    slot['seq'] = 0
                    slot['raw_tail'] = ''
                    slot['started_wall'] = wall_now
                    slot['finished'] = False

            if seq > 0:
                slot['seq'] = seq

            if kind == 'done':
                slot['finished'] = True
                slot['raw_tail'] = slot['text'] = ''
                if self._active_req_id == req_id:
                    self._pick_next_active_locked(now)
                self._publish_locked(now)
                return True

            previous_kind = slot['kind']
            previous_label = slot['label']
            if kind == 'waiting':
                slot['kind'] = 'waiting'
                slot['label'] = '等待模型响应'
                slot['raw_tail'] = ''
                slot['text'] = ''
                slot['started_wall'] = wall_now
                slot['updated_mono'] = now
            elif kind == 'heartbeat':
                # 心跳不伪造生成进度，仅在尚无正文时保持等待态
                if slot['kind'] in ('waiting', 'heartbeat'):
                    slot['kind'] = 'heartbeat'
                    slot['label'] = '等待模型响应'
                    slot['text'] = ''
            elif kind == 'thinking':
                piece = str(event.get('text') or '')
                if slot['kind'] != 'thinking':
                    slot['raw_tail'] = ''
                slot['kind'] = 'thinking'
                slot['label'] = '思考'
                slot['raw_tail'] = (slot['raw_tail'] + piece)[-TAIL_MAX * 2:]
                slot['text'] = sanitize_preview_text(slot['raw_tail'])
                slot['updated_mono'] = now
            elif kind == 'thinking_summary':
                piece = str(event.get('text') or '')
                if slot['kind'] != 'thinking_summary':
                    slot['raw_tail'] = ''
                slot['kind'] = 'thinking_summary'
                slot['label'] = '思考摘要'
                slot['raw_tail'] = (slot['raw_tail'] + piece)[-TAIL_MAX * 2:]
                slot['text'] = sanitize_preview_text(slot['raw_tail'])
                slot['updated_mono'] = now
            elif kind == 'thinking_state':
                if slot['kind'] in ('waiting', 'heartbeat', 'thinking_state'):
                    slot['kind'] = 'thinking_state'
                    slot['label'] = '模型思考中'
                    slot['text'] = ''
                    slot['updated_mono'] = now
            elif kind == 'content':
                piece = str(event.get('text') or '')
                if slot['kind'] != 'content':
                    slot['raw_tail'] = ''
                slot['kind'] = 'content'
                slot['raw_tail'] = (slot['raw_tail'] + piece)[-TAIL_MAX * 2:]
                extracted = extract_content_preview(slot['raw_tail'])
                if extracted:
                    slot['label'] = '生成中'
                    slot['text'] = extracted
                else:
                    slot['label'] = '正在接收响应'
                    slot['text'] = ''
                slot['updated_mono'] = now
            elif kind == 'tool':
                tname = str(event.get('tool_name') or event.get('text') or '')
                slot['kind'] = 'tool'
                preview = sanitize_preview_text(event.get('preview') or '')
                slot['label'] = format_tool_label(tname) if preview else '调用工具'
                slot['text'] = preview or format_tool_label(tname)
                slot['updated_mono'] = now
            elif kind in ('retry', 'stage'):
                slot['kind'] = kind
                slot['label'] = '重试中' if kind == 'retry' else '处理中'
                slot['text'] = sanitize_preview_text(str(event.get('text') or ''))
                slot['updated_mono'] = now
            else:
                return False

            self._cleared = False
            # 并发时固定展示一条活跃请求；仅当当前请求完成或停滞超过阈值时切换
            if not self._active_req_id or self._active_req_id not in self._requests:
                self._active_req_id = req_id
            elif self._active_req_id != req_id:
                cur = self._requests[self._active_req_id]
                if cur['finished'] or (now - cur['updated_mono']) >= STALL_SWITCH_SECONDS:
                    self._active_req_id = req_id

            # 首个译名/分析片段不应被刚发出的等待或思考状态限流。
            if self._active_req_id == req_id:
                force_push = (previous_kind != slot['kind'] or previous_label != slot['label']
                              or kind in ('waiting', 'retry', 'stage'))
                if force_push or (now - self._last_published_at) >= MIN_PUSH_INTERVAL:
                    self._publish_locked(now)
                    return True
                self._pending = True
            return False

    def _pick_next_active_locked(self, now: float):
        candidates = [
            s for s in self._requests.values() if not s['finished']
        ]
        if not candidates:
            self._active_req_id = ''
            self._cleared = True
            return
        candidates.sort(key=lambda s: s['updated_mono'], reverse=True)
        self._active_req_id = candidates[0]['request_id']

    def clear(self):
        with self._lock:
            self._requests.clear()
            self._active_req_id = ''
            self._cleared = True
            self._publish_locked(self._clock())

    def snapshot(self) -> Optional[dict]:
        """返回当前活跃请求的只读快照（无活动时返回 None）。"""
        with self._lock:
            if self._cleared or not self._active_req_id:
                return None
            slot = self._requests.get(self._active_req_id)
            if not slot or slot['finished']:
                return None
            return {
                'job_id': self.job_id,
                'request_id': slot['request_id'],
                'attempt': slot['attempt'],
                'seq': slot['seq'],
                'kind': slot['kind'],
                'label': slot['label'],
                'text': slot['text'],
                'started_at': slot['started_wall'],
                'version': self._version,
            }
