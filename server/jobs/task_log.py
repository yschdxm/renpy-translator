"""进度窗口的本地事件。使用发送时间，回放时不重算，不附带问答或模型输出。"""
import re
import time

from logger import redact

_BATCH = re.compile(r'第 \d+(?:/\d+)? 批')


def entry(category: str, text: str) -> dict:
    """保留旧客户端的 text，时间为服务端当地时间。"""
    text = ' '.join(redact(text).split())
    if category in ('stage', 'detail', 'batch'):
        text = re.sub(r'\.{3}(?= |$)', '…', text)
    if category == 'detail' and _BATCH.search(text):
        category = 'batch'
    return {'time': time.strftime('%H:%M:%S'), 'category': category, 'text': text}


def outcome(event: dict, kind: str = '') -> dict:
    """只汇总已知结果，错误说明仍由错误卡展示。"""
    status = event['status']
    if status != 'succeeded':
        return entry('status', '已取消' if status == 'cancelled' else '失败')
    result = event.get('result')
    if isinstance(result, dict):
        if kind == 'names.prepare' and result.get('state') in ('partial', 'deferred'):
            text = '人名数据部分就绪' if result['state'] == 'partial' else '人名准备已延后'
            return entry('partial', text)
        if kind == 'names.refresh-characters' and type(result.get('total')) is int:
            return entry('status', f"已提取 {result.get('extracted', result['total'])} 个角色")
        if result.get('budget_reached'):
            return entry('partial', '已达到审查预算，停止后续请求')
        if type(result.get('conflicts')) is int and result['conflicts'] > 0:
            return entry('partial', f"撤销时跳过 {result['conflicts']} 项冲突")
        pending = result.get('stashed') or result.get('failed')
        if type(pending) is int and pending > 0:
            return entry('partial', f'部分完成，仍有 {pending} 项未完成')
        for key in ('translated', 'completed'):
            done, total = result.get(key), result.get('total')
            if type(done) is int and type(total) is int:
                if done < total and kind.startswith('texts.translate-') and result.get('stashed') == 0:
                    return entry('status', f'已翻译 {done} 条，跳过 {total - done} 条，剩余暂存 0 条')
                if done < total:
                    return entry('partial', f'部分完成，仍有 {total - done} 项未完成')
                return entry('status', f'已完成 {done}/{total}')
    return entry('status', '已完成')


class Milestones:
    """阶段变化立即显示。连续文件计数按总进度每 5% 或每 10 秒采样。"""

    def __init__(self):
        self.phase = ''
        self.text = ''
        self.value = 0.
        self.at = 0.

    def update(self, value: float, text: str, now: float) -> str:
        """返回需要显示的类别，空串表示略过重复进度。"""
        if not text or text == self.text:
            return ''
        # 批次及角色是独立处理单元，保留每一批的计数。
        batch = _BATCH.search(text) or '（批）... (' in text
        # 保留多轮审查中的轮次和角色名，只合并同一步骤的连续数量变化。
        transfer = re.fullmatch(r'(.+?) \(([\d.]+)(?:/([\d.]+))? (?:MiB|KiB|B|s)\)', text)
        counted = re.fullmatch(r'(.+?) \((\d+)/(\d+)\)', text)
        if counted:
            label, done, total = counted.groups()
            phase = f'{label} {total} {done == total}'
        elif transfer:
            # 分包阶段可能只占总进度 1%。首次获得总量和文件传完都必须推送。
            label, done, total = transfer.groups()
            phase = f'{label} {total} {done == total}'
        else:
            phase = re.sub(r'\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?|(?=\s*(?:MiB|MB|条|个|%)))', '#', text)
        if (not batch and phase == self.phase and value - self.value < .05 - 1e-9
                and now - self.at < 10 and not (value == 1 and self.value < 1)):
            return ''
        self.phase, self.text, self.value, self.at = phase, text, value, now
        return 'batch' if batch else 'stage'
