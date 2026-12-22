import pytest

import prompt_store
from llm_client import bind_request_context
from prompts import (
    build_batch_user_prompt, build_system_prompt, build_ui_system_prompt,
    build_ui_user_prompt, build_user_prompt,
)
from translator import _submit_translations_tools


def test_disabled_extraction_removes_only_default_instructions():
    text = '原文中有 terms 数组，术语提取规则：'
    with bind_request_context(extra={'term_extract': False, 'stage': 'dialogue'}):
        sys_p = build_system_prompt()
        usr_p = build_user_prompt('hello')
        batch_p = build_batch_user_prompt([dict(original_text=text)], None, 'dialogue')
        assert '术语提取规则' not in sys_p
        assert '\n\n\n' not in sys_p
        assert '【术语】' not in usr_p
        assert '\n\n\n' not in usr_p
        assert text in batch_p
        assert '放入 terms 数组' not in batch_p
        assert 'terms' not in _submit_translations_tools()[0]['function']['parameters']['properties']
        old = prompt_store.get_project_overrides()
        try:
            prompt_store.set_project_overrides({'dialogue.system': 'custom 术语提取规则：'})
            assert build_system_prompt() == 'custom 术语提取规则：'
            assert 'terms' in _submit_translations_tools()[0]['function']['parameters']['properties']
        finally:
            prompt_store.set_project_overrides(old)
    assert '【术语】' in build_user_prompt('hello')


def test_disabled_extraction_ui_and_custom_templates():
    text = '原文中有 terms 数组，【术语】'
    with bind_request_context(extra={'term_extract': False, 'stage': 'ui'}):
        sys_p = build_ui_system_prompt()
        usr_p = build_ui_user_prompt('Start Game', context_hint='menu',
                                     context_before=[{'original_text': 'Play'}])
        batch_p = build_batch_user_prompt([dict(original_text=text)], None, 'ui')
        assert '术语提取规则' not in sys_p
        assert '\n\n\n' not in sys_p
        assert '【术语】' not in usr_p
        assert usr_p.index('【输出格式】') < usr_p.index('【出处提示】') < usr_p.index('请翻译：\nStart Game')
        assert text in batch_p
        assert '放入 terms 数组' not in batch_p
        assert 'terms' not in _submit_translations_tools()[0]['function']['parameters']['properties']
        old = prompt_store.get_project_overrides()
        try:
            # 覆盖任一关联模板时，保留完整术语提取协议与工具字段
            prompt_store.set_project_overrides({'dialogue.batch_user': 'custom [[items_json]]'})
            assert '术语提取规则' in build_ui_system_prompt()
            assert '【术语】' in build_ui_user_prompt('Start Game')
            assert 'terms' in _submit_translations_tools()[0]['function']['parameters']['properties']
        finally:
            prompt_store.set_project_overrides(old)


def test_ui_user_prompt_prefix_order_and_custom_template():
    ctx = [{'original_text': 'Play', 'translated_text': '开始'}]
    default_out = build_ui_user_prompt('Start Game', context_before=ctx, context_hint='title')
    assert (default_out.index('【输出格式】')
            < default_out.index('【出处提示】')
            < default_out.index('【前文参考')
            < default_out.index('请翻译：\nStart Game'))
    old = prompt_store.get_global_overrides()
    try:
        prompt_store.set_global_overrides({'ui.user': '自定义：\n[[text]]'})
        custom_out = build_ui_user_prompt('Start Game', context_before=ctx, context_hint='title')
        assert custom_out.index('【出处提示】') < custom_out.index('自定义：\nStart Game')
    finally:
        prompt_store.set_global_overrides(old)


def test_prompt_prefix_ordering_rules_before_style_and_dynamic():
    dlg_sys = build_system_prompt(style_guide='STYLE', characters_text='CHARS',
                                  glossary_text='GLOSS', character_profile='PROF')
    assert (dlg_sys.index('核心规则')
            < dlg_sys.index('代码标记规则')
            < dlg_sys.index('术语提取规则')
            < dlg_sys.index('翻译风格')
            < dlg_sys.index('STYLE')
            < dlg_sys.index('CHARS')
            < dlg_sys.index('GLOSS')
            < dlg_sys.index('PROF'))
    ui_sys = build_ui_system_prompt(style_guide='STYLE', characters_text='CHARS',
                                    glossary_text='GLOSS')
    assert (ui_sys.index('核心规则')
            < ui_sys.index('代码标记规则')
            < ui_sys.index('术语提取规则')
            < ui_sys.index('翻译风格')
            < ui_sys.index('STYLE')
            < ui_sys.index('CHARS')
            < ui_sys.index('GLOSS'))
    batch = build_batch_user_prompt(
        [dict(original_text='Hello', character='a')],
        [dict(original_text='Prev', translated_text='前文', character='a')],
        'dialogue',
    )
    assert (batch.index('【字段说明】')
            < batch.index('【输出要求】')
            < batch.index('【前文参考')
            < batch.index('【请翻译以下 JSON'))


def test_batch_warnings_tracks_count_in_value_title():
    default_tpl = prompt_store.REGISTRY['dialogue.batch_user'].default_text
    assert prompt_store.warnings_for('dialogue.batch_user', default_tpl) == []
    without_items = default_tpl.replace('[[items_json]]', '')
    missing = {w['message'] for w in prompt_store.warnings_for('dialogue.batch_user', without_items)
               if w['kind'] == 'missing_placeholder'}
    assert any('[[items_json]]' in m for m in missing)
    assert any('[[count]]' in m for m in missing)


def test_baseline_prefix_measurement():
    from scripts.translation_baseline import common_prefix, measure_prefix
    assert common_prefix('abcdef', 'abcxyz') == 'abc'
    for kind in ('dialogue', 'ui'):
        for extract in (True, False):
            m = measure_prefix(kind, extract)
            assert m['tools_identical'] is True
            assert m['tools_tokens'] > 0
            assert m['system_common_tokens'] > 0
            assert m['batch_user_common_tokens'] > 0
            assert m['single_user_common_tokens'] > 0
            assert m['batch_total_common_tokens'] == (
                m['tools_tokens'] + m['system_common_tokens']  # 术语已变化，后面的用户消息不能累加
            )


@pytest.mark.parametrize('kind', ['ui', 'dialogue'])
def test_compact_rows_are_lossless(kind):
    sample = [dict(original_text='a, b: [n] 日本語', character='A')]
    before = build_batch_user_prompt(sample, None, kind)
    with bind_request_context(extra={'stage': kind}):
        after = build_batch_user_prompt(sample, None, kind)
    assert len(after) < len(before)
    assert 'a, b: [n] 日本語' in after


def test_offline_reuse_and_unknown_metrics():
    from scripts.translation_baseline import reuse_candidates, per_thousand
    base = dict(project='a', source='en', target='zh', speaker='May', context='June',
                glossary='1', config='2', version='3', text='May [n]')
    for field in base:
        assert reuse_candidates([base, {**base, field: 'other'}]) == 0
    assert reuse_candidates([base, base, dict(base, force=True), dict(base, manual=True)]) == 1
    rates = per_thousand([dict(usage={'prompt_tokens': 1}),
                          dict(usage={'prompt_tokens': 2}, attempt=2)], 2)
    assert rates['input'] == 1500 and rates['retry_fraction'] == 0.5
    assert rates['cost'] is None and rates['miss'] is None
