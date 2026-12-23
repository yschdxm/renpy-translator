"""用真实模板构造器核对界面语言、目标语言与旧库的隔离。"""
import json
from pathlib import Path
import re
import pytest
import prompt_store as ps
from prompts import build_ui_user_prompt
from prompt_preview import preview_request
from llm_client import bind_request_context
from translator import AITranslator
from services.name_translation import extract_name, parse_profile, split_self_check


@pytest.fixture(autouse=True)
def isolated():
    ps.reset_state()
    yield
    ps.reset_state()


def test_all_languages_and_layers():
    locales = Path(__file__).resolve().parents[1] / 'web/src/i18n/locales'
    assert {p.stem for p in locales.glob('*.json')} | {'zh-Hans'} == set(ps.TARGETS)
    ids = [key for key in ps.REGISTRY if not key.startswith('target.')]
    assert len(ids) == 33
    for lang in ps.TARGETS:
        with ps.using_language(lang):
            for pid in ids:
                d = ps.localized(pid, lang)
                assert d.default_text and d.name and d.description
                assert not ps.warnings_for(pid, d.default_text), (lang, pid, ps.warnings_for(pid, d.default_text))
                assert set(d.placeholders) == set(ps.REGISTRY[pid].placeholders)
                preview = preview_request(pid, d.default_text, target_locale='ja')
                assert preview['messages'] or preview['tools'], (lang, pid)
                assert '[[' not in json.dumps(preview['messages']), (lang, pid)
                assert set(ps.required_tokens(pid)) == set(re.findall(
                    r'\[\[[a-z0-9_]+\]\]', '\n'.join(line for line in ps.REGISTRY[pid].default_text.splitlines()
                                                    if not ps._is_comment(line))))
            for code, target in ps.TARGETS.items():
                with bind_request_context(extra={'target_lang': code}):
                    result = ps.render('dialogue.system')
                    assert result.count(ps.render('target.' + code)) == 1
                    assert (target.name if lang == 'zh-Hans' else target.native) in result
                    assert '[[' not in result


def test_running_job_keeps_language_and_overrides():
    ps.set_global_overrides({'dialogue.user': '旧', 'en:dialogue.user': 'English'})
    ps.set_project_overrides({'en:dialogue.user': 'Project'}, locale='ja')
    ps.set_ui_locale('en')
    snapshot = ps.request_snapshot()
    ps.set_ui_locale('zh-Hans')
    ps.clear_project_overrides()
    assert ps.effective('dialogue.user') == ('旧', 'global')
    with bind_request_context(extra=snapshot):
        assert ps.ui_locale() == 'en'
        assert ps.effective('dialogue.user') == ('Project', 'project')
        assert ps.request_snapshot()['target_lang'] == 'ja'
        assert ps.storage_key('target.ja', 'en') == 'target.ja'
    with pytest.raises(ValueError):
        ps.set_ui_locale('../invalid')
    assert ps.ui_locale() == 'zh-Hans'


def test_localized_context_terms_and_mixed_profile():
    for lang in ps.TARGETS:
        with ps.using_language(lang):
            text = build_ui_user_prompt('[[context_hint]]', context_hint='CONTEXT')
            assert text.count('CONTEXT') == 1 and text.endswith('[[context_hint]]')
            for pid in ['dialogue.user', 'ui.user', 'dialogue.system', 'ui.system', 'dialogue.batch_user']:
                assert len(ps.render(pid, omit_terms=True)) < len(ps.render(pid)), (lang, pid)
            assert '# @' not in text
    assert AITranslator._parse_translation_response('星\n[TERMS]\nStar → 星') == (
        '星', [{'en_term': 'Star', 'cn_term': '星'}])
    result = '[NAME]\nTranslation: アン\n[PROFILE]\nPersonality: Kind\nSpeech: Short\n[SELF-CHECK]\nOK'
    assert extract_name(result) == 'アン'
    main, check = split_self_check(result)
    assert 'OK' in check
    assert parse_profile(main) == {'性格特点': 'Kind', '说话风格': 'Short'}
