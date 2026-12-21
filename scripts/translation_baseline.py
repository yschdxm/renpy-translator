"""离线估算合成样例的提示词开销，不发送请求。运行 python scripts/translation_baseline.py。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from llm_client import bind_request_context
from prompts import build_system_prompt, build_ui_system_prompt, build_batch_user_prompt
from token_budget import estimate_messages_tokens, tokenizer_mode
from translator import _submit_translations_tools


def measure(content_type, size, extract):
    rows = [dict(original_text=f'Welcome to Harbor, [player]! {i}', character='a')
            for i in range(size)]
    with bind_request_context(extra={'term_extract': extract, 'stage': content_type}):
        system = build_ui_system_prompt if content_type == 'ui' else build_system_prompt
        messages = [{'role': 'system', 'content': system('Harbor → 港口')},
                    {'role': 'user', 'content': build_batch_user_prompt(rows, None, content_type)}]
        return estimate_messages_tokens(messages, _submit_translations_tools())


def auxiliary():
    from types import SimpleNamespace
    from prompts import build_name_system_prompt, build_name_user_prompt
    from services.name_review import _name_review_prompt
    names = SimpleNamespace(names={'1': 'May', '2': 'May'}, values={'1': '梅', '2': '美'})
    for i, line in enumerate(['May, hello!', 'May さん [name]', 'May ' * 200]):
        row = dict(key=str(i), original=line, raw=line, speaker='a', hits=[],
                   candidates=[1, 2], source_lang='ja' if i == 1 else 'en')
        prompt = _name_review_prompt([row], names, 'name_review.initial', False)
        yield dict(task='review', size=1, estimated=estimate_messages_tokens(
            [dict(role='user', content=prompt)]))
    yield dict(task='name', size=1, estimated=estimate_messages_tokens([
        dict(role='system', content=build_name_system_prompt()),
        dict(role='user', content=build_name_user_prompt('May'))]))


def reuse_candidates(requests):
    # 仅做离线重复计数，不保存或复用结果。样本要求包含全部影响翻译的输入。
    required = {'project', 'source', 'target', 'speaker', 'context', 'glossary',
                'config', 'version', 'text'}
    seen = set()
    duplicates = 0
    for row in requests:
        if not required <= row.keys() or row.get('manual') or row.get('force'):
            continue
        key = json.dumps(row, sort_keys=True)
        duplicates += key in seen
        seen.add(key)
    return duplicates


def per_thousand(events, accepted):
    """同一任务及实验组的逐次发送口径。部分缺失的指标不推算。"""
    from usage_accounting import normalized
    usage = [normalized(e.get('usage')) for e in events]
    def rate(values):
        if accepted and values and None not in values:
            return round(sum(values) * 1000 / accepted, 3)
    return {**{k: rate([u[k] for u in usage]) for k in ('input', 'hit', 'miss', 'output')},
            'calls': rate([1] * len(events)),
            'retry_fraction': (sum(e.get('attempt', 1) > 1 for e in events) / len(events)
                               if events else None),
            'send_ms': rate([e.get('duration_ms') for e in events]),
            'cost': rate([e.get('cost') for e in events])}


if __name__ == '__main__':
    print(json.dumps({'tokenizer': tokenizer_mode(), 'sample': 'harbor-v2',
                      'cases': [dict(task=kind, size=n, terms_on=measure(kind, n, True),
                                     terms_off=measure(kind, n, False))
                                for kind in ('dialogue', 'ui') for n in (1, 20, 50)]
                                + list(auxiliary())}))
