"""token_budget 与 usage_rules 的边界、回退、动态分批及变量流追踪测试。"""
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

import token_budget
from llm_client import ContextLengthError
from token_budget import (
    BatchRuntimeTracker,
    SingleItemOverflowError,
    TokenBudget,
    compute_effective_max_tokens,
    count_tokens,
    dedup_identical_candidates,
    estimate_messages_tokens,
    estimate_safety_margin_ratio,
    extract_effective_usage,
    plan_dynamic_batch,
    tokenizer_mode,
    trim_context_to_budget,
)
from usage_rules import DROP, KEEP, UNKNOWN, UsageAnalyzer, _in_fstring_braces, decide_apply_path


def test_token_budget_heuristic_fallback_and_messages_estimate(monkeypatch):
    orig_enc = token_budget._ENC
    orig_failed = token_budget._ENC_FAILED
    try:
        token_budget._ENC = None
        token_budget._ENC_FAILED = False
        monkeypatch.setattr(token_budget.tiktoken, 'get_encoding', lambda _name: (_ for _ in ()).throw(RuntimeError('missing')))
        assert tokenizer_mode() == 'heuristic:chars_div_3'
        assert estimate_safety_margin_ratio() == 0.25
        assert count_tokens('') == 0
        assert count_tokens('abcdef') == 2
    finally:
        token_budget._ENC = orig_enc
        token_budget._ENC_FAILED = orig_failed

    # 覆盖 list content、dict tool_calls 与非 dict message 的 tool_calls
    msgs = [
        {'role': 'user', 'content': [{'type': 'text', 'text': 'hello'}]},
        {'role': 'assistant', 'tool_calls': [{'id': '1', 'function': {'name': 'f', 'arguments': '{}'}}]},
        SimpleNamespace(
            content='reply',
            tool_calls=[SimpleNamespace(function=SimpleNamespace(name='g', arguments='{"a":1}'))],
        ),
    ]
    assert estimate_messages_tokens(msgs, tools=[{'type': 'function'}]) > 20


def test_effective_max_tokens_and_usage_extraction():
    assert compute_effective_max_tokens([], None, window_tokens=1000, requested_max_tokens=None) is None
    assert compute_effective_max_tokens([], None, window_tokens=1000, requested_max_tokens=0) == 0
    assert compute_effective_max_tokens([], None, window_tokens=None, requested_max_tokens=500) == 500
    assert compute_effective_max_tokens([], None, window_tokens=1000, requested_max_tokens=500, independent_output=True) == 500

    clamped = compute_effective_max_tokens([{'role': 'user', 'content': 'hi'}], None, window_tokens=200, requested_max_tokens=500)
    assert 0 < clamped < 200

    with pytest.raises(ContextLengthError):
        compute_effective_max_tokens([{'role': 'user', 'content': 'word ' * 500}], None, window_tokens=100, requested_max_tokens=50)

    # extract_effective_usage
    assert extract_effective_usage(None) == (None, None)
    assert extract_effective_usage({}) == (None, None)
    assert extract_effective_usage({'input_tokens': 10, 'output_tokens': 5, 'reasoning_tokens': 12}) == (10, 12)
    assert extract_effective_usage({
        'prompt_tokens': 10, 'completion_tokens': 8,
        'completion_tokens_details': {'reasoning_tokens': 4},
    }) == (10, 8)
    assert extract_effective_usage({
        'prompt_tokens': 10, 'completion_tokens': 8,
        'completion_tokens_details': {'reasoning_tokens': 20},
    }) == (10, 20)

    err = SingleItemOverflowError(7, 500, 300, detail='请拆分')
    assert err.deficit_tokens == 200 and '请拆分' in str(err)


def test_token_budget_tracker_dynamic_batch_trim_and_dedup():
    tb = TokenBudget(4096)
    assert tb.batch_src_token_budget(independent_output=True) > tb.batch_src_token_budget(independent_output=False)
    assert tb.batch_src_token_budget(declared_max_tokens=0) > 0
    assert 3 <= tb.context_line_count() <= 20
    assert tb.name_batch_size(500) <= 500

    tracker = BatchRuntimeTracker()
    lim_think = tracker.current_limits('m', 'dialogue', 'enabled')
    assert lim_think['item_cap'] == 16 and lim_think['output_ratio'] == 1.6

    # 连续 5 个样本进入 p85 计算，且覆盖放大、少量漏项重置、截断收缩
    for _ in range(2):
        tracker.record('m', 'dialogue', 'default', sent_items=10, missing_items=0, src_tokens=100,
                       usage={'prompt_tokens': 120, 'completion_tokens': 150}, latency_ms=50)
    assert tracker.current_limits('m', 'dialogue', 'default')['item_cap'] > 32
    tracker.record('m', 'dialogue', 'default', sent_items=10, missing_items=1, src_tokens=100,
                   usage={'prompt_tokens': 120, 'completion_tokens': 160})
    assert tracker.current_limits('m', 'dialogue', 'default')['stable_streak'] == 0
    for _ in range(3):
        tracker.record('m', 'dialogue', 'default', sent_items=10, missing_items=0, src_tokens=100,
                       usage={'prompt_tokens': 120, 'completion_tokens': 180})
    assert tracker.current_limits('m', 'dialogue', 'default')['samples'] >= 5
    tracker.record('m', 'dialogue', 'default', sent_items=10, truncated=True, src_tokens=100,
                   usage={'prompt_tokens': 120, 'completion_tokens': 500})
    assert tracker.current_limits('m', 'dialogue', 'default')['truncations'] == 1

    # plan_dynamic_batch
    assert plan_dynamic_batch([], window_tokens=4000, max_output_tokens=1000, fixed_tokens=100, item_tokens_fn=lambda x: 10) == []
    items = [{'id': i, 'file': 'a.rpy' if i < 5 else 'b.rpy'} for i in range(10)]
    batch = plan_dynamic_batch(
        items, window_tokens=10000, max_output_tokens=4000, fixed_tokens=200,
        item_tokens_fn=lambda _x: 20, boundary_key_fn=lambda x: x['file'],
        hard_item_cap=6, tracker=BatchRuntimeTracker(),
    )
    assert len(batch) == 5  # 在 5/6 (83% >= 70%) 处按文件边界切分

    # profile_tokens_fn + independent_output
    batch_indep = plan_dynamic_batch(
        items[:3], window_tokens=10000, max_output_tokens=1000, fixed_tokens=200,
        item_tokens_fn=lambda _x: 20,
        profile_tokens_fn=lambda _x, _seen: 10,
        independent_output=True, tracker=BatchRuntimeTracker(),
    )
    assert len(batch_indep) == 3

    # 首条超限 -> SingleItemOverflowError（对象条目无 dict）
    with pytest.raises(SingleItemOverflowError):
        plan_dynamic_batch(
            [SimpleNamespace(id='obj-1')], window_tokens=500, max_output_tokens=100, fixed_tokens=400,
            item_tokens_fn=lambda _x: 200, tracker=BatchRuntimeTracker(),
        )

    # trim_context_to_budget & dedup_identical_candidates
    assert trim_context_to_budget([], available_tokens=100) == []
    assert trim_context_to_budget([{'original_text': 'hi'}], available_tokens=0) == []
    rows = [{'original_text': f'line {i}'} for i in range(5)]
    kept = trim_context_to_budget(rows, available_tokens=25, prefer_recent=False)
    assert kept and kept[0]['original_text'] == 'line 0'
    reps, groups = dedup_identical_candidates(['a', 'b', 'a'], lambda x: x)
    assert reps == ['a', 'b'] and groups['a'] == ['a', 'a']


def test_usage_rules_disk_scan_fstring_and_edge_cases(tmp_path):
    game_dir = tmp_path / 'game'
    (game_dir / 'images').mkdir(parents=True)
    (game_dir / 'images' / 'skip.rpy').write_text('label x:\n    text "Skip"\n', encoding='utf-8')
    (game_dir / 'ok.rpy').write_text('# comment "Hi"\nlabel s:\n    text "Hi"\n', encoding='utf-8')
    analyzer = UsageAnalyzer(str(game_dir))
    assert 'ok.rpy' in analyzer.files and 'images/skip.rpy' not in analyzer.files

    # _in_fstring_braces 边缘
    assert _in_fstring_braces('foo("x")', 5) is False
    assert _in_fstring_braces('ref"unclosed', 5) is False
    assert _in_fstring_braces('f"abc{x}"', 2) is False
    assert _in_fstring_braces('f"{a{\'b\'}}"', 6) is True

    # 单引号与双引号互换 + 进度回调 + 0 出现点 + 超过 50 处截断
    files = {'a.rpy': ["    text 'SingleQuote'"] + ['    text "Many"' for _ in range(55)]}
    a = UsageAnalyzer('', files=files)
    steps = []
    c1 = SimpleNamespace(raw='"SingleQuote"')
    c2 = SimpleNamespace(raw='"NeverAppears"')
    c3 = SimpleNamespace(raw='"Many"')
    a.classify_all([c1, c2, c3], on_step=lambda d, t: steps.append((d, t)))
    assert c1.static_verdict == KEEP
    assert c2.static_verdict == UNKNOWN and '未找到' in c2.static_reason
    assert c3.static_sites_truncated is True and len(c3.static_sites) == 50
    assert steps and steps[-1][0] == 3


def test_usage_rules_fragment_var_trace_and_symbol_report():
    files = {
        'a.rpy': [
            'define frag_nd = "key_" + suffix',
            '    if frag_nd == "key_a":',
            '        pass',
            'define frag_both = "lbl_" + suffix',
            '    text frag_both',
            '    if frag_both == "lbl_a":',
            '        pass',
            'define mix_v = "Mix"',
            '    $ x = data[mix_v]',
            '    $ y = mystery(mix_v)',
            'define loop_src = "Item"',
            '    $ arr = [loop_src]',
            '    for elem in arr:',
            '        text elem',
            'define deep0 = "D"',
            '    $ deep1 = deep0',
            '    $ deep2 = deep1',
            '    $ deep3 = deep2',
            '    text deep3',
            'define multi = "M"',
            'define multi = "M2"',
            '    text multi',
            'define unused_v = "U"',
            'define cont_lit = "Lit"',
            '    $ lst = ["Lit", "Other"]',
            'def dup_fn(a):',
            '    text a',
            'def dup_fn(a):',
            '    text a',
            'define param_dup = "PD"',
            '    $ dup_fn(param_dup)',
            'define param_miss = "PM"',
            '    $ no_such_fn(param_miss)',
            'def complex_fn(a, b):',
            '    text a',
            'define param_kw = "PK"',
            '    $ complex_fn(a=param_kw)',
            'def empty_fn(a):',
            '    pass',
            'define param_empty = "PE"',
            '    $ empty_fn(param_empty)',
        ],
    }
    a = UsageAnalyzer('', files=files)

    c_frag_nd = SimpleNamespace(raw='"key_"')
    c_frag_both = SimpleNamespace(raw='"lbl_"')
    c_mix = SimpleNamespace(raw='"Mix"')
    c_deep = SimpleNamespace(raw='"D"')
    c_multi = SimpleNamespace(raw='"M"')
    c_unused = SimpleNamespace(raw='"U"')
    c_lit = SimpleNamespace(raw='"Lit"')
    c_dup = SimpleNamespace(raw='"PD"')
    c_miss = SimpleNamespace(raw='"PM"')
    c_kw = SimpleNamespace(raw='"PK"')
    c_empty = SimpleNamespace(raw='"PE"')
    c_append = SimpleNamespace(raw='"Tag"')

    a.files['b.rpy'] = [
        '    $ tags.append("Tag")',
        '    $ arr2 = ["x", "y"]',
        '    $ call_v = "CS"',
        '    call screen call_v',
        '    $ if_v = "IF"',
        '    if if_v:',
        '        pass',
        '    $ re_v = "RE"',
        '    $ re_out = re_v + "!"',
        '    text re_out',
        '    $ lst2 = []',
        '    $ lst2.append(re_v)',
        '    $ s = "HasSuffix"  # trailing comment',
    ]

    c_cs = SimpleNamespace(raw='"CS"')
    c_if = SimpleNamespace(raw='"IF"')
    c_re = SimpleNamespace(raw='"RE"')
    c_suf = SimpleNamespace(raw='"HasSuffix"')

    a.classify_all([
        c_frag_nd, c_frag_both, c_mix, c_deep, c_multi, c_unused,
        c_lit, c_dup, c_miss, c_kw, c_empty, c_append, c_cs, c_if, c_re, c_suf,
    ])
    assert c_frag_nd.static_verdict == DROP and c_frag_nd.static_fragment is True
    assert c_frag_both.static_verdict == UNKNOWN and c_frag_both.static_danger is True
    assert c_mix.static_verdict == UNKNOWN and c_mix.static_danger is True
    assert c_deep.static_verdict == UNKNOWN
    assert c_multi.static_verdict == UNKNOWN
    assert c_unused.static_verdict == UNKNOWN
    assert c_lit.static_verdict == UNKNOWN
    assert c_dup.static_verdict == UNKNOWN
    assert c_miss.static_verdict == UNKNOWN
    assert c_kw.static_verdict == UNKNOWN
    assert c_empty.static_verdict == UNKNOWN
    assert c_append.static_fragment is True
    assert decide_apply_path(SimpleNamespace(kind='fstring')) == 'fstring'

    # trace_symbol_report 含空行/注释跳过与 cap 截断
    many_refs = ['    text sym_x'] * 5
    rep = UsageAnalyzer('', files={'r.rpy': ['', '# sym_x', 'define sym_x = "v"'] + many_refs}).trace_symbol_report('sym_x', cap=3)
    assert len(rep['definitions']) == 1
    assert len(rep['references']) == 3
    assert rep['truncated'] is True
