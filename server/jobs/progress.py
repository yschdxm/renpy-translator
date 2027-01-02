"""结构化阶段。兼容旧回调中有明确单位的计数，不从百分比倒推工作量。"""
import re

_TRANSFER = re.compile(r'\((\d{1,18}(?:\.\d+)?)(?:/(\d{1,18}(?:\.\d+)?))? (B|KiB|MiB)\)$')
_ITEMS = re.compile(r'(?<!\d)(\d{1,18})/(\d{1,18})\s*(条|个文件|个平台包|项)')
_FILES = re.compile(r'(?:复制文件|打包文件|解压文件).*?\((\d{1,18})/(\d{1,18})\)$')
_PROCESSED = re.compile(r'^已处理 (\d{1,18})/(\d{1,18})(?:，|$)')


def stage_fields(kind: str, text: str, stage_id: str, unit: str,
                 completed: int | None, total: int | None) -> dict:
    """返回独立于总进度的阶段计数。未知数量为 None，旧版已舍入的大小不换算成精确字节。"""
    if not stage_id and not unit and completed is None and total is None:
        if match := _TRANSFER.search(text):
            stage_id, unit = 'transfer', 'bytes'
            if match[3] == 'B' and '.' not in match[0]:
                completed = int(match[1])
                total = int(match[2]) if match[2] else None
        elif match := _PROCESSED.match(text):
            unit, completed, total = 'items', int(match[1]), int(match[2])
        elif match := _ITEMS.search(text):
            unit = {'个文件': 'files', '个平台包': 'platforms'}.get(match[3], 'items')
            completed, total = int(match[1]), int(match[2])
        elif match := _FILES.search(text):
            unit, completed, total = 'files', int(match[1]), int(match[2])
    return dict(stage_id=stage_id or kind, unit=unit, completed=completed, total=total)
