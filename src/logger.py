"""统一日志系统

日志级别定义：
    DEBUG    - 请求元数据、解析阶段
    INFO     - 翻译完成、项目保存、导出进度
    WARNING  - 翻译失败重试、缺失配置
    ERROR    - API 调用失败、文件读写错误
"""

import hashlib
import json
import logging
import re
import sys
import time
import traceback
import uuid
from collections import deque
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from pathlib import Path

from rt_home import home, log_directories

_trace = ContextVar('diagnostic_trace', default=None)


def begin_trace(trace_id=None):
    return _trace.set((trace_id or uuid.uuid4().hex[:12], deque(maxlen=16)))


def end_trace(token):
    _trace.reset(token)


def trace_id():
    current = _trace.get()
    return current[0] if current else ''


_AUTH = re.compile(r'(?i)(?:\b(?:bearer|basic)\s+|\bsk-)[\w.+=/-]+')
_FIELD = re.compile(
    r"""(?i)(["']?(?:api[_-]?key|(?<=[?&])key|access_token|authorization|password|secret|x-api-key|cookie)["']?\s*[:=]\s*)"""
    r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\r\n&]+)""")


def redact(text):
    return _FIELD.sub(r'\1[已过滤]', _AUTH.sub('[已过滤]', str(text)))


class _TraceFilter(logging.Filter):
    def filter(self, record):
        record.msg = redact(record.getMessage())
        record.args = ()
        current = _trace.get()
        record.trace_id = trace_id() or getattr(record, 'error_id', '') or uuid.uuid4().hex[:12]
        record.steps = []
        if current:
            if record.levelno < logging.ERROR:
                current[1].append(record.msg[:240])
            else:
                record.steps = list(current[1])
        return True


class _FileFormat(logging.Formatter):
    def format(self, record):
        item = dict(uid=uuid.uuid4().hex, ts=datetime.fromtimestamp(record.created).astimezone().isoformat(timespec='milliseconds'),
                    time=self.formatTime(record, '%Y-%m-%d %H:%M:%S'), level=record.levelname,
                    module=record.name, id=record.trace_id, message=record.msg[:4096])
        if getattr(record, 'diagnostic_event', None):
            item['event'] = redact(record.diagnostic_event)[:240]
        if record.steps:
            item['steps'] = record.steps
        if record.exc_info and record.exc_info[0]:
            item['exception'] = record.exc_info[0].__name__
            item['frames'] = [f'{Path(frame.filename).name}:{frame.lineno}:{frame.name}'
                              for frame in traceback.extract_tb(record.exc_info[2])[-30:]]
        return json.dumps(item, ensure_ascii=False)


class _LogFile(logging.FileHandler):
    """当天写 app.log，跨天封存。保留期限按本地日历计算，含今天。"""

    batch_size = 2048
    failure = ''

    def __init__(self, path, days):
        self.days = days
        self.day = date.fromtimestamp(path.stat().st_mtime) if path.exists() else date.today()
        self.generation = uuid.uuid4().hex
        super().__init__(path, encoding='utf-8')
        self.maintain(force=True)

    @staticmethod
    def _saved(path):
        if path.name.startswith('app.log.'):
            return str(date.fromtimestamp(path.stat().st_mtime))
        return path.name[4:14]

    def archives(self, *, expired=False):
        folder = Path(self.baseFilename).parent
        legacy = [folder / f'app.log.{i}' for i in (3, 2, 1)]
        dated = sorted(p for p in folder.glob('app.????-??-??*.log')
                       if re.fullmatch(r'app\.\d{4}-\d{2}-\d{2}(?:\.\d+)?\.log', p.name))
        cutoff = str(date.today() - timedelta(days=self.days - 1))
        return [p for p in legacy + dated if p.is_file() and not p.is_symlink()
                and (self._saved(p) < cutoff) == expired]

    def maintain(self, force=False):
        try:
            self._rotate(force)
        except OSError as exc:
            # 归档受占用时保留当前写入能力，下一次写入再重试。
            self.failure = type(exc).__name__

    def _rotate(self, force):
        today = date.today()
        if today == self.day and not force:
            return
        path = Path(self.baseFilename)
        if self.day != today:
            if self.stream:
                self.stream.close()
                self.stream = None
            if path.exists() and path.stat().st_size:
                target = path.with_name(f'app.{self.day}.log')
                if target.exists():
                    target = path.with_name(f'app.{self.day}.{time.time_ns()}.log')
                path.rename(target)
            self.stream = self._open()
            self.day = today
        self.generation = uuid.uuid4().hex
        for archive in self.archives(expired=True):
            try:
                archive.unlink()
            except OSError as exc:
                self.failure = type(exc).__name__

    def emit(self, record):
        self.maintain()
        super().emit(record)

    def _batch(self, cursor):
        """游标只含代次、剩余归档数和字节偏移。锁内限量读取，锁外解析。"""
        self.maintain()
        path = Path(self.baseFilename)
        match = re.fullmatch(self.generation + r':(\d{1,6}):(\d{1,18})', cursor)
        remaining, start = map(int, match.groups()) if match else (0, 0)
        paths = self.archives() if remaining else []
        active = paths[-remaining] if 0 < remaining <= len(paths) else path
        reset = not match or remaining > len(paths) or start > active.stat().st_size
        if reset:
            paths = self.archives()
            remaining, start = len(paths), 0
        raw = []
        size = 0
        for source in paths[len(paths) - remaining:] + [path]:
            with source.open('rb') as stream:
                stream.seek(start)
                for line in stream:
                    raw.append((start, line))
                    start += len(line)
                    size += len(line)
                    if len(raw) >= self.batch_size or size >= 4 * 1024 * 1024:
                        return raw, reset, f'{self.generation}:{remaining}:{start}', True
            if remaining:
                remaining -= 1
                start = 0
        return raw, reset, f'{self.generation}:0:{start}', False

    def snapshot(self, cursor):
        self.acquire()
        try:
            raw, reset, marker, more = self._batch(cursor)
            days = self.days
            cutoff = date.today() - timedelta(days=days - 1)
        finally:
            self.release()
        entries = []
        for offset, line in raw:
            try:
                row = json.loads(line)
                stamp = datetime.fromisoformat(row['time'])
                if stamp.date() < cutoff:
                    continue
                module = row['module']
                ident = row.get('uid') or hashlib.sha256(str(offset).encode() + line).hexdigest()
                entries.append(dict(id=ident, ts=row.get('ts') or stamp.astimezone().isoformat(),
                                    time=stamp.strftime('%H:%M:%S'), level=row['level'],
                                    panel=module.partition('.')[2], message=redact(row['message'])))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
        return dict(entries=entries, reset=reset, cursor=marker, more=more, retention_days=days)

    def handleError(self, record):
        self.failure = type(sys.exc_info()[1]).__name__


class TranslationLogger:
    """翻译工具统一日志管理器

    用法：
        logger = TranslationLogger()
        logger.info("翻译完成", panel="dialogue")
        logger.debug("API 请求详情", panel="translator")
        logger.error("翻译失败: xxx", panel="names")

    handler 构成：控制台（stdout）+ 轮转文件（数据根 logs/app.log）。
    内存环形缓冲 handler 由 server/state.py 挂接到 _logger（/api/logs 数据源）。
    """

    # 日志格式
    FORMAT = "%(asctime)s [%(levelname)s] %(message)s"
    DATE_FORMAT = "%H:%M:%S"
    # 文件日志带日期与面板名（renpy_translator.<panel>）
    FILE_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    FILE_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

    def __init__(self, level: int = logging.DEBUG, *, root=None, production=None, retention_days=30):
        self.retention_days = retention_days
        self.production = bool(getattr(sys, 'frozen', False)) if production is None else production
        self.verbose = not self.production
        self._logger = logging.getLogger('renpy_translator')
        self._logger.propagate = False
        self._logger.setLevel(level)
        for handler in self._logger.handlers[:]:
            self._logger.removeHandler(handler)
            handler.close()
        # 先记录并脱敏内存上下文，再按环境决定是否输出到控制台。
        context = logging.StreamHandler(sys.stdout)
        context.addFilter(_TraceFilter())
        if self.production:
            context.addFilter(lambda record: False)
        context.setFormatter(logging.Formatter(self.FORMAT, self.DATE_FORMAT))
        self._logger.addHandler(context)
        self.file_handler = None
        self.relocate(root or home())

    def relocate(self, root):
        if self.file_handler:
            self._logger.removeHandler(self.file_handler)
            self.file_handler.close()
        self.file_handler = None
        self.path_error = ''
        for directory in log_directories(root):
            try:
                directory.mkdir(parents=True, exist_ok=True)
                handler = _LogFile(directory / 'app.log', self.retention_days)
            except OSError as exc:
                self.path_error = type(exc).__name__
                continue
            self.file_handler = handler
            self.set_verbose(self.verbose)
            handler.setFormatter(_FileFormat())
            self._logger.addHandler(handler)
            break

    def history(self, cursor: str = '') -> dict:
        """读取保留期内的脱敏记录，游标失效时返回完整快照。"""
        if not self.file_handler:
            raise OSError('应用日志目录不可用')
        return self.file_handler.snapshot(cursor)

    def set_retention(self, days: int) -> None:
        """调整保留天数并立即清理过期归档。"""
        self.retention_days = days
        handler = self.file_handler
        if handler:
            handler.acquire()
            try:
                handler.days = days
                handler.maintain(force=True)
            finally:
                handler.release()

    def set_verbose(self, enabled):
        self.verbose = bool(enabled) or not self.production
        if self.file_handler:
            self.file_handler.setLevel(logging.DEBUG if self.verbose else logging.ERROR)

    def status(self):
        handler = self.file_handler
        return dict(production=self.production, verbose=self.verbose, retention_days=self.retention_days,
                    path=str(Path(handler.baseFilename).parent) if handler else '',
                    warning=(handler.failure if handler else '') or self.path_error)

    def _get_panel_logger(self, panel: str):
        return self._logger.getChild(panel)

    def set_level(self, level: int):
        self._logger.setLevel(level)

    # ---- 便捷方法 ----

    def debug(self, msg: str, panel: str = ""):
        """调试信息 - API 请求/响应详情、解析中间结果"""
        logger = self._get_panel_logger(panel) if panel else self._logger
        logger.debug(msg)

    def info(self, msg: str, panel: str = ""):
        """一般信息 - 翻译完成、项目保存、导出进度"""
        logger = self._get_panel_logger(panel) if panel else self._logger
        logger.info(msg)

    def warning(self, msg: str, panel: str = ""):
        """警告 - 翻译失败重试、缺失配置"""
        logger = self._get_panel_logger(panel) if panel else self._logger
        logger.warning(msg)

    def error(self, msg: str, panel: str = "", *, event: str = ""):
        """错误 - API 调用失败、文件读写错误"""
        logger = self._get_panel_logger(panel) if panel else self._logger
        logger.error(msg, extra={"diagnostic_event": event})

    def exception(self, msg: str, panel: str = ""):
        """异常 - 包含堆栈信息"""
        logger = self._get_panel_logger(panel) if panel else self._logger
        logger.exception(msg)
