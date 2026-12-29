"""进度窗口的本地事件。使用发送时间，回放时不重算，不附带问答或模型输出。"""
import re
import time

from logger import redact


def entry(category: str, text: str) -> dict:
    """保留旧客户端的 text，时间为服务端当地时间。"""
    if category == 'detail' and re.match(r'^(?:自动重试)?第 \d+ 批', text):
        category = 'batch'
    return {'time': time.strftime('%H:%M:%S'), 'category': category,
            'text': ' '.join(redact(text).splitlines()).strip()}


def outcome(event: dict) -> dict:
    """只汇总已知结果，错误说明仍由错误卡展示。"""
    status = event['status']
    if status != 'succeeded':
        return entry('status', '已取消' if status == 'cancelled' else '失败')
    result = event.get('result')
    if isinstance(result, dict):
        pending = result.get('stashed') or result.get('failed')
        if isinstance(pending, int) and pending > 0:
            return entry('partial', f'部分完成，仍有 {pending} 项未完成')
        for key, total in [('translated', 'total'), ('completed', 'total')]:
            if key in result and total in result:
                return entry('status', f'已完成 {result[key]}/{result[total]}')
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
        batch = '（第 ' in text and ' 批' in text
        # 保留多轮审查中的轮次和角色名，只合并同一步骤的连续数量变化。
        phase = re.sub(r'\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?|(?=\s*(?:MiB|MB|条|个|%)))', '#', text)
        if (not batch and phase == self.phase and value - self.value < .05
                and now - self.at < 10 and not (value == 1 and self.value < 1)):
            return ''
        self.phase, self.text, self.value, self.at = phase, text, value, now
        return 'batch' if batch else 'stage'
