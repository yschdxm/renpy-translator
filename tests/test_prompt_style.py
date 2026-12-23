"""内置提示词模板的风格统一、固定前缀前移与契约保护测试。"""
import json

import pytest

import prompt_store
from llm_client import bind_request_context
from prompt_defaults import DEFAULT_TEXTS
from prompts import (
    batch_messages, build_batch_user_prompt, build_system_prompt,
    build_ui_system_prompt, build_ui_user_prompt, build_user_prompt,
)


def _common_prefix(a: str, b: str) -> str:
    n = min(len(a), len(b))
    for i in range(n):
        if a[i] != b[i]:
            return a[:i]
    return a[:n]


@pytest.fixture(autouse=True)
def _isolated_rt_home(monkeypatch, tmp_path):
    monkeypatch.setenv('RT_HOME', str(tmp_path / 'rt-home'))
    prompt_store.reset_state()
    yield
    prompt_store.reset_state()


def test_all_defaults_clean_and_registered():
    assert len(DEFAULT_TEXTS) == 33 + 41
    assert set(DEFAULT_TEXTS) == set(prompt_store.REGISTRY)
    for pid, tpl in DEFAULT_TEXTS.items():
        assert prompt_store.warnings_for(pid, tpl) == [], pid


@pytest.mark.parametrize('pid,first_kwargs,second_kwargs', [
    ('name.analyze_only',
     dict(en_name='Alice', lines_text='Hello.', batch_idx1=1, total_batches=2, style_signals=''),
     dict(en_name='Bob', lines_text='World!', batch_idx1=2, total_batches=3, style_signals='SHORT')),
    ('name.translate_analyze',
     dict(en_name='Alice', lines_text='Hello.', batch_idx1=1, total_batches=2, dict_block='', style_signals=''),
     dict(en_name='Bob', lines_text='World!', batch_idx1=2, total_batches=3, dict_block='D→甲', style_signals='S')),
    ('name.continue',
     dict(en_name='Alice', lines_text='Line 1', batch_idx1=1, total_batches=2, prev_summaries='P1'),
     dict(en_name='Bob', lines_text='Line 2', batch_idx1=2, total_batches=3, prev_summaries='P2')),
    ('name.merge',
     dict(name='Alice', summaries_text='S1'),
     dict(name='Bob', summaries_text='S2')),
    ('style_guide',
     dict(sample='Sample A'),
     dict(sample='Sample B')),
    ('screener.coarse_a',
     dict(items_json=json.dumps([{'id': 1, 'text': 'Play'}], ensure_ascii=False)),
     dict(items_json=json.dumps([{'id': 2, 'text': 'Quit'}], ensure_ascii=False))),
    ('screener.coarse_b',
     dict(items_json=json.dumps([{'id': 1, 'text': 'Play'}], ensure_ascii=False)),
     dict(items_json=json.dumps([{'id': 2, 'text': 'Quit'}], ensure_ascii=False))),
    ('screener.coarse_c',
     dict(items_json=json.dumps([{'id': 1, 'text': 'Play'}], ensure_ascii=False)),
     dict(items_json=json.dumps([{'id': 2, 'text': 'Quit'}], ensure_ascii=False))),
    ('relation.prompt',
     dict(game='GameA', chars_json='[{"name":"Alice"}]'),
     dict(game='GameB', chars_json='[{"name":"Bob"}]')),
    ('scene.summary',
     dict(scenes_json='[{"id":"s1"}]'),
     dict(scenes_json='[{"id":"s2"}]')),
    ('export.fix',
     dict(err_file='a.rpy', err_line=1, err_msg='E1', original='O1', current='C1', context='X1'),
     dict(err_file='b.rpy', err_line=9, err_msg='E2', original='O2', current='C2', context='X2')),
])
def test_static_instructions_precede_dynamic_input(pid, first_kwargs, second_kwargs):
    out_a = prompt_store.render(pid, **first_kwargs)
    out_b = prompt_store.render(pid, **second_kwargs)
    prefix = _common_prefix(out_a, out_b)
    if '【自检】' in out_a:
        assert '【自检】' in prefix, f'{pid} 动态变量混入【自检】之前'
    elif '【输入数据】' in out_a:
        assert '【输入数据】' in prefix, f'{pid} 动态变量混入【输入数据】之前'
    for marker in ('【输出格式】', '【输出要求】'):
        if marker in out_a:
            assert out_a.index(marker) < out_a.index('【输入数据】'), f'{pid} 输出说明未前移'


def test_name_optional_blocks_follow_output_format():
    analyze = prompt_store.render(
        'name.analyze_only', en_name='Alice', lines_text='Hi',
        batch_idx1=1, total_batches=2, style_signals='线索内容')
    assert analyze.index('【输出格式】') < analyze.index('【自检】') < analyze.index('线索内容') < analyze.index('角色名："Alice"')

    trans_analyze = prompt_store.render(
        'name.translate_analyze', en_name='Alice', lines_text='Hi',
        batch_idx1=1, total_batches=2, dict_block='Bob → 鲍勃', style_signals='线索内容')
    assert (trans_analyze.index('【输出格式】')
            < trans_analyze.index('【自检】')
            < trans_analyze.index('Bob → 鲍勃')
            < trans_analyze.index('线索内容')
            < trans_analyze.index('角色名："Alice"'))


def test_relation_head_shares_prefix_and_keeps_batch_tail():
    roster = json.dumps([{'name': 'Alice', 'cn': '', 'lines': 3, 'profile': ''}], ensure_ascii=False)
    head_1 = prompt_store.render('relation.head', game='GameA', roster_json=roster, batch_names_json='["Alice"]')
    head_2 = prompt_store.render('relation.head', game='GameA', roster_json=roster, batch_names_json='["Bob"]')
    prefix = _common_prefix(head_1, head_2)
    assert roster in prefix
    assert head_1.endswith('["Alice"]')
    assert head_2.endswith('["Bob"]')

    single = prompt_store.render('relation.prompt', game='GameA', chars_json=roster)
    assert _common_prefix(single, head_1).endswith('【输入数据】\n游戏：《GameA》\n')


def test_screener_variants_distinct_and_followups_prefix_first():
    variants = [DEFAULT_TEXTS[k] for k in ('screener.coarse_a', 'screener.coarse_b', 'screener.coarse_c')]
    assert len(set(variants)) == 3
    first_lines = [v.splitlines()[0] for v in variants]
    assert len(set(first_lines)) == 3

    partial = prompt_store.render(
        'screener.verdict_partial_followup',
        accepted_count=1, total_count=4, err_note='', missing_ids=[2, 3])
    assert partial.index('submit_verdicts') < partial.index('1/4') < partial.index('[2, 3]')
    assert '注意' not in partial

    text_fu = prompt_store.render('screener.verdict_text_followup', missing_ids=[5])
    assert text_fu.index('submit_verdicts') < text_fu.index('[5]')

    forced = prompt_store.render('screener.round_limit_force', missing_ids=[7])
    assert forced.index('轮数已达上限') < forced.index('[7]')


def test_name_review_items_json_stays_on_last_line():
    payload = [{'key': 'k1', 'text': 'Alice'}]
    raw = json.dumps(payload, ensure_ascii=False)
    for pid in ('name_review.initial', 'name_review.refine', 'name_review.verify'):
        rendered = prompt_store.render(pid, items_json=raw)
        assert json.loads(rendered.splitlines()[-1]) == payload


def test_dialogue_and_ui_protocols_and_omit_terms_preserved():
    assert '\n\n# @context\n请翻译：\n' in DEFAULT_TEXTS['ui.user']
    assert '\n\n请翻译：\n' in build_ui_user_prompt('Start')
    with bind_request_context(extra={'term_extract': False, 'stage': 'dialogue'}):
        d_sys = build_system_prompt()
        d_usr = build_user_prompt('Hello')
        d_batch = build_batch_user_prompt([{'original_text': 'Hello'}], None, 'dialogue')
        assert '术语提取规则' not in d_sys and '\n\n\n' not in d_sys
        assert '【术语】' not in d_usr and '\n\n\n' not in d_usr
        assert '放入 terms 数组' not in d_batch
        assert '【请翻译以下 JSON 数组中每一项的 text 字段，共 1 条】' in d_batch
        msgs = batch_messages(d_sys, d_batch, 'dialogue')
        assert 'submit_translations' in msgs[0]['content']
        assert 'Hello' in msgs[1]['content']

    with bind_request_context(extra={'term_extract': False, 'stage': 'ui'}):
        u_sys = build_ui_system_prompt()
        u_usr = build_ui_user_prompt('Start', context_hint='menu')
        assert '术语提取规则' not in u_sys and '\n\n\n' not in u_sys
        assert '【术语】' not in u_usr
        assert u_usr.index('【输出格式】') < u_usr.index('【出处提示】') < u_usr.index('请翻译：\nStart')
