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
