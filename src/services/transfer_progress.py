"""可复用的传输阶段文字，不改变父任务的进度权重。"""


def transfer_stage(label: str, done: int, total: int | None = None) -> str:
    """输入为字节数。总量未知时仅显示实际传输量，不显示百分比。"""
    size = total if total is not None else done
    unit, suffix = ((1 << 20, 'MiB') if size >= 1 << 20 else
                    (1 << 10, 'KiB') if size >= 1 << 10 else (1, 'B'))

    def amount(value):
        return f'{value / unit:.2f}'.rstrip('0').rstrip('.')

    count = amount(done)
    if total is not None:
        count += '/' + amount(total)
    return f'{label}... ({count} {suffix})'
