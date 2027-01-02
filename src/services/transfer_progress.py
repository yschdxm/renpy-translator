"""可复用的传输阶段文字，不改变父任务的进度权重。"""
from collections.abc import Callable
from pathlib import Path
from zipfile import ZipFile
from io import BufferedReader
import shutil
import time
from typing import BinaryIO

Progress = Callable[[float, str], None]
Check = Callable[[], None]


def transfer_stage(label: str, done: int, total: int | None = None) -> str:
    """输入为字节数。总量未知时仅显示实际传输量，不显示百分比。"""
    size = total if total is not None else done
    unit, suffix = ((1 << 20, 'MiB') if size >= 1 << 20 else
                    (1 << 10, 'KiB') if size >= 1 << 10 else (1, 'B'))

    def amount(value):
        return f'{value / unit:.2f}'.rstrip('0').rstrip('.')

    count = amount(done)
    if total is not None:
        limit = amount(total)
        # 大文件只差最后几字节时，两位小数可能把未完成显示为已完成。
        if done < total and count == limit:
            count = f'{float(limit) - .01:.2f}'.rstrip('0').rstrip('.')
        count += '/' + limit
    return f'{label}... ({count} {suffix})'


def subprogress(emit: Progress | None, start: float, end: float) -> Progress | None:
    """把子步骤的 0..1 进度映射进父任务，未订阅时返回 None。"""
    if emit is None:
        return None
    return lambda value, text: emit(start + (end - start) * value, text)


class ByteProgress:
    """按成功处理的字节累计。调用方完成校验、关闭流后才发布终点。"""

    def __init__(self, emit: Progress | None, label: str, total: int):
        self.emit = emit
        self.label = label
        self.total = total
        self.done = self.last = 0
        self.at = time.monotonic()
        if emit and total:
            emit(0., transfer_stage(label, 0, total))

    def advance(self, size: int) -> None:
        """增加本块字节，避免大量小文件反复格式化相同进度。"""
        self.done += size
        if not self.emit or self.done >= self.total:
            return
        now = time.monotonic()
        if self.done - self.last >= 1 << 20 or now - self.at >= .3:
            self.last, self.at = self.done, now
            self.emit(self.done / self.total, transfer_stage(self.label, self.done, self.total))

    def finish(self) -> None:
        """成功结束后报告实测字节数，源大小变化时不伪造计数。"""
        if self.emit:
            self.emit(1., transfer_stage(self.label, self.done, self.done))

    def copy(self, src: BinaryIO, dest: BinaryIO, check: Check) -> None:
        """流由调用方关闭。每块检查取消，读写异常原样传播。"""
        while chunk := src.read(1 << 20):
            check()
            dest.write(chunk)
            self.advance(len(chunk))

    def copy_file(self, src: Path, dest: Path, check: Check) -> None:
        """分块复制到暂存目录，保留源文件时间及权限。"""
        check()
        src, dest = Path(src), Path(dest)
        if dest.exists() and src.samefile(dest):
            raise shutil.SameFileError('源文件与目标文件相同')
        with src.open('rb') as source, dest.open('wb') as output:
            self.copy(source, output, check)
        shutil.copystat(src, dest)


def timed_check(check: Check, emit: Progress | None, value: float, label: str) -> Check:
    """外部命令不提供工作量时显示已用秒数，保持总进度，继续检查取消。"""
    start = time.monotonic()
    last = -1

    def poll():
        nonlocal last
        check()
        elapsed = int(time.monotonic() - start)
        if emit and elapsed != last:
            last = elapsed
            emit(value, f'{label}... ({elapsed} s)')

    poll()
    return poll

def counted(emit: Progress | None, label: str, done: int, total: int) -> None:
    """统一按已完成的文件、记录、批次或页计数，空阶段由调用方跳过。"""
    if emit and total:
        emit(min(1., done / total), f'{label}... ({done}/{total})')


def tracked(items, emit: Progress | None, label: str):
    """迭代成功后才计入进度。遇到异常或提前中止时不发完成事件。"""
    if not emit:
        yield from items
        return
    total = len(items)
    counted(emit, label, 0, total)
    last = time.monotonic()
    stride = max(1, total // 200)
    for i, item in enumerate(items, 1):
        yield item
        now = time.monotonic()
        if i == total or i % stride == 0 or now - last >= .3:
            counted(emit, label, i, total)
            last = now


class _ZipReader(BufferedReader):
    """让标准库继续处理 ZIP 路径、目录、CRC，只计量它实际读取的块。"""

    def read(self, size=-1):
        self.check()
        block = super().read(size)
        self.meter.advance(len(block))
        return block


class ExtractionZip(ZipFile):
    """仅用于解压的只读归档。每次解压都沿用 ZipFile.extract 的路径处理。"""

    def __init__(self, path, emit, label, check):
        super().__init__(path, 'r')
        try:
            self.meter = ByteProgress(emit, label, sum(f.file_size for f in self.infolist()))
        except BaseException:
            self.close()
            raise
        self.check = check

    def open(self, name, mode='r', pwd=None, *, force_zip64=False):
        stream = _ZipReader(super().open(name, mode, pwd, force_zip64=force_zip64))
        stream.check = self.check
        stream.meter = self.meter
        return stream

    def unpack(self, dest):
        for info in self.infolist():
            self.check()
            self.extract(info, dest)
        self.meter.finish()
        return len(self.infolist())
