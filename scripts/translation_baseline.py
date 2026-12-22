"""离线估算合成样例的提示词开销，不发送请求。运行 python scripts/translation_baseline.py。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from llm_client import bind_request_context
from prompts import (
    build_batch_user_prompt, build_system_prompt, build_ui_system_prompt,
    build_ui_user_prompt, build_user_prompt,
)
from token_budget import count_tokens, estimate_messages_tokens, tokenizer_mode
from translator import _submit_translations_tools


def common_prefix(a: str, b: str) -> str:
    """返回两个字符串的最长公共前缀。"""
    limit = min(len(a), len(b))
    i = 0
    while i < limit and a[i] == b[i]:
        i += 1
    return a[:i]


def measure(content_type, size, extract):
    rows = [dict(original_text=f'Welcome to Harbor, [player]! {i}', character='a')
            for i in range(size)]
    with bind_request_context(extra={'term_extract': extract, 'stage': content_type}):
        system = build_ui_system_prompt if content_type == 'ui' else build_system_prompt
        from prompts import batch_messages
        messages = batch_messages(system('Harbor → 港口'), build_batch_user_prompt(
            rows, None, content_type), content_type)
        return estimate_messages_tokens(messages, _submit_translations_tools())


def measure_prefix(content_type, extract):
    """测量同任务不同批次（不同条数、正文、上下文、术语表）下的公共前缀。"""
    rows_a = [dict(original_text=f'Welcome to Harbor, [player]! {i}', character='a')
              for i in range(20)]
    rows_b = [dict(original_text=f'Meet Alice at Market, [player]! {i}', character='b')
              for i in range(5)]
    ctx_a = [dict(original_text='Morning.', translated_text='早上好。', character='a')]
    ctx_b = [dict(original_text='Evening.', translated_text='晚上好。', character='b')]
    style = '轻松日常，口语化，避免书面腔'
    chars = '人名对照表：\n  Alice → 爱丽丝'
    with bind_request_context(extra={'term_extract': extract, 'stage': content_type}):
        if content_type == 'ui':
            sys_a = build_ui_system_prompt('Harbor → 港口', style_guide=style,
                                           characters_text=chars)
            sys_b = build_ui_system_prompt('Market → 集市', style_guide=style,
                                           characters_text=chars)
            single_a = build_ui_user_prompt('Start Game', context_before=ctx_a,
                                            context_hint='title menu')
            single_b = build_ui_user_prompt('Load Save', context_before=ctx_b,
                                            context_hint='pause menu')
        else:
            sys_a = build_system_prompt('Harbor → 港口', character_profile='角色A：急躁',
                                        style_guide=style, characters_text=chars)
            sys_b = build_system_prompt('Market → 集市', character_profile='角色B：冷静',
                                        style_guide=style, characters_text=chars)
            single_a = build_user_prompt('Welcome!', character='a', context_before=ctx_a)
            single_b = build_user_prompt('Goodbye!', character='b', context_before=ctx_b)
        user_a = build_batch_user_prompt(rows_a, ctx_a, content_type)
        user_b = build_batch_user_prompt(rows_b, ctx_b, content_type)
        tools_a = json.dumps(_submit_translations_tools(), ensure_ascii=False, sort_keys=True)
        tools_b = json.dumps(_submit_translations_tools(), ensure_ascii=False, sort_keys=True)
        from prompts import batch_messages
        first = batch_messages(sys_a, user_a, content_type, style)
        second = batch_messages(sys_b, user_b, content_type, style)
        sys_a, user_a = (row['content'] for row in first)
        sys_b, user_b = (row['content'] for row in second)
    sys_prefix = common_prefix(sys_a, sys_b)
    user_prefix = common_prefix(user_a, user_b)
    single_prefix = common_prefix(single_a, single_b)
    tools_same = tools_a == tools_b
    tools_tokens = count_tokens(tools_a) if tools_same else 0
    return {
        'task': content_type,
        'terms': extract,
        'tools_identical': tools_same,
        'tools_tokens': tools_tokens,
        'system_common_chars': len(sys_prefix),
        'system_common_tokens': count_tokens(sys_prefix),
        'batch_user_common_chars': len(user_prefix),
        'batch_user_common_tokens': count_tokens(user_prefix),
        'single_user_common_chars': len(single_prefix),
        'single_user_common_tokens': count_tokens(single_prefix),
        'batch_total_common_tokens': tools_tokens + count_tokens(sys_prefix) + (count_tokens(user_prefix) if sys_a == sys_b else 0),
    }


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
    return {**{k: rate([u.get(k) for u in usage]) for k in ('input', 'hit', 'write', 'uncached', 'miss', 'output', 'reasoning')},
            'calls': rate([1] * len(events)),
            'retry_fraction': (sum(e.get('attempt', 1) > 1 for e in events) / len(events)
                               if events else None),
            'send_ms': rate([e.get('duration_ms') for e in events]),
            'cost': rate([e.get('cost') for e in events])}


def check_catalog():
    """校验每个注册模板的离线样例，CI 只输出编号与估算数，不输出正文。"""
    import prompt_store
    from prompt_preview import preview_request
    from prompt_protocols import protected_entries

    samples = {pid: d.default_text for pid, d in prompt_store.REGISTRY.items()}
    samples.update({pid: row[2] for pid, row in protected_entries().items()})
    if set(prompt_store.DEFAULT_TEXTS) != set(prompt_store.REGISTRY):
        raise ValueError('存在未注册的默认提示词')
    for pid, text in samples.items():
        result = preview_request(pid, text)
        if (result['warnings'] or '[[' in json.dumps(result['messages'])
                or not (result['messages'] or result['tools'])):
            raise ValueError(f'离线预览校验失败 {pid}')
        print(pid, result['input_tokens'], result['prefix_tokens'])


if __name__ == '__main__':
    if '--catalog' in sys.argv:
        check_catalog()
    print(json.dumps({'tokenizer': tokenizer_mode(), 'sample': 'harbor-v2',
                      'cases': [dict(task=kind, size=n, terms_on=measure(kind, n, True),
                                     terms_off=measure(kind, n, False))
                                for kind in ('dialogue', 'ui') for n in (1, 20, 50)]
                                + list(auxiliary()),
                      'prefixes': [measure_prefix(kind, extract)
                                   for kind in ('dialogue', 'ui')
                                   for extract in (True, False)]}))
