import pytest

import prompt_store
from llm_client import bind_request_context
from prompts import build_system_prompt, build_batch_user_prompt, build_user_prompt
from translator import _submit_translations_tools


def test_disabled_extraction_removes_only_default_instructions():
    text = '原文中有 terms 数组，术语提取规则：'
    with bind_request_context(extra={'term_extract': False, 'stage': 'dialogue'}):
        assert '术语提取规则' not in build_system_prompt()
        assert '【术语】' not in build_user_prompt('hello')
        assert text in build_batch_user_prompt([dict(original_text=text)], None, 'dialogue')
        assert 'terms' not in _submit_translations_tools()[0]['function']['parameters']['properties']
        old = prompt_store.get_project_overrides()
        try:
            prompt_store.set_project_overrides({'dialogue.system': 'custom 术语提取规则：'})
            assert build_system_prompt() == 'custom 术语提取规则：'
            assert 'terms' in _submit_translations_tools()[0]['function']['parameters']['properties']
        finally:
            prompt_store.set_project_overrides(old)
    assert '【术语】' in build_user_prompt('hello')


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
