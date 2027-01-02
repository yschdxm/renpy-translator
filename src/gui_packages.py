"""Window-local, single-use attestations for native file selection and drop."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
from threading import Lock
import time


def bind_package_drop(window, receive):
    """WebView2 同一条消息附带实际文件。禁止从 pywebview 进程级同名路径池取值。"""
    form = window.native
    if sys.platform != 'win32' or form is None:
        return None

    def message(_, args):
        try:
            # 普通 JS 桥消息不解析、不缓存。WebView2 文件对象必须在 UI 线程读取。
            attached = args.get_AdditionalObjects()
            if attached is None:
                return
            raw = args.get_WebMessageAsJson()
            if 'rt-package-drop' not in raw:
                return
            name, payload, marker = json.loads(raw)
            if name != 'pywebviewEventHandler' or marker != 'rt-package-drop':
                return
            data = json.loads(payload)
            event = data['event']
            files = event['dataTransfer']['files']
            objects = list(attached)
            if not 1 <= len(objects) == len(files) <= 1000:
                return
            for item, obj in zip(files, objects):
                if type(obj).__name__ != 'CoreWebView2File':
                    return
                # 覆盖网页传来的任何同名字段，仅信任本次消息中的宿主对象。
                item['pywebviewFullPath'] = str(obj.Path)
            receive(str(args.Source), data['nodeId'], event)
        except Exception:
            # 无法验证的附件由网页的 File 回退处理，不让异常逃逸 GUI 循环。
            return

    try:
        webview = form.webview
        webview.WebMessageReceived += message
    except Exception:
        return None

    def unbind():
        webview.WebMessageReceived -= message

    return unbind


def _snapshot(paths: list[str]) -> dict[str, tuple[int, int, int, int]]:
    if not isinstance(paths, list) or not 1 <= len(paths) <= 1000:
        return {}
    files = {}
    for name in paths:
        if (not isinstance(name, str) or not os.path.isabs(name)
                or name.replace('\\', '/').startswith('//') or name in files):
            return {}
        path = Path(name)
        try:
            info = path.lstat()
        except (OSError, ValueError):
            return {}
        if not stat.S_ISREG(info.st_mode):
            return {}
        files[name] = info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns
    return files


class PackageTickets:
    """One instance per window. Never serialize tickets or source paths to storage."""

    def __init__(self):
        self._pending = {}
        self._lock = Lock()

    def clear(self) -> None:
        """Forget prior documents and all outstanding selections."""
        with self._lock:
            self._pending.clear()

    def issue(self, generation: int, operation: str, paths: list[str]) -> str:
        """Issue a bounded in-memory ticket for this exact native selection."""
        if not isinstance(operation, str) or not re.fullmatch('[0-9a-f]{32}', operation):
            return ''
        snapshot = _snapshot(paths)
        if not snapshot:
            return ''
        ticket = secrets.token_hex(32)
        with self._lock:
            if len(self._pending) >= 32:
                self._pending.pop(next(iter(self._pending)))
            self._pending[ticket] = generation, operation, time.monotonic() + 300, snapshot
        return ticket

    def claim(self, ticket: str, generation: int, operation: str, paths: list[str]) -> bool:
        """Consume even on mismatch. Explicitly removed companions are allowed, never substitutions."""
        if not isinstance(ticket, str):
            return False
        with self._lock:
            item = self._pending.pop(ticket, None)
        if not item or item[:2] != (generation, operation) or item[2] <= time.monotonic():
            return False
        expected = item[3]
        if (not isinstance(paths, list) or not 0 < len(paths) <= len(expected)
                or any(not isinstance(name, str) or name not in expected for name in paths)):
            return False
        selected = set(paths)
        if paths != [name for name in expected if name in selected]:
            return False
        return _snapshot(paths) == {name: expected[name] for name in paths}
