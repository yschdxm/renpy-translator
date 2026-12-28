"""人物分析成本上限：抽样封顶、调用次数、不发 max_tokens、取消不落库。"""
import asyncio
import random

import pytest

from services.name_translation import (
    NameTranslationService, format_style_signals, parse_profile,
    split_self_check,
)


class _StubLogger:
    def info(self, *a, **k):
        pass

    def error(self, *a, **k):
        pass


class _StubDB:
    def __init__(self, rows):
        self._rows = rows
        self.cn_saved = []
        self.profiles_saved = []

    def get_characters(self):
        return [{'variable': 'r', 'display_name': 'Ricardo', 'cn_name': '',
                 'profile_json': '', 'is_placeholder': False}]

    def get_glossary_for_prompt(self, *, include_ui=True):
        return ''

    def get_characters_for_prompt(self):
        return ''

    def get_variable_map(self):
        return {'r': 'Ricardo'}

    def get_dialogues_by_character(self, var):
        return self._rows

    def get_dialogue_original_texts(self):
        return [row['original_text'] for row in self._rows]

    def update_character_cn_name(self, display_name, cn_name, variable=None):
        self.cn_saved.append((display_name, cn_name, variable))

    def save_profile(self, display_name, profile, variable=None):
        self.profiles_saved.append((display_name, profile))


class _StubTranslator:
    """记录调用次数与 kwargs；输出带【自检】段的合法档案"""

    RESULT = ('【人名翻译】\n中文名：里卡多\n\n【人物分析】\n'
              '性格特点：急躁\n说话风格：短促\n口癖与口头禅：mate\n'
              '称谓习惯：my lord\n代表台词：Well bloody hell.\n'
              '语气词建议：多用「嘛」\n翻译建议：语气硬朗\n\n'
              '【自检】\n证据不足：无')

    def __init__(self, on_call=None):
        self.calls = []
        self.on_call = on_call

    def translate_name(self, name, glossary_text='', debug=False):
        return '里卡多'

    def analyze_text(self, prompt=None, **kwargs):
        self.calls.append({'prompt': prompt, 'kwargs': kwargs})
        if self.on_call:
            self.on_call(len(self.calls))
        return self.RESULT


def _rows(n):
    rng = random.Random(11)
    words = ('think should market today bread weather strange agree nothing '
             'situation maybe tomorrow better world night morning water fire').split()
    return [
        {'id': i, 'label': f'scene{i % 30}',
         'original_text': (' '.join(rng.choice(words) for _ in range(9))).capitalize()
         + (' mate.' if i % 40 == 0 else '.')}
        for i in range(n)
    ]


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def _service(db, translator):
    return NameTranslationService(
        db=db, translator=translator, translation_service=None,
        logger=_StubLogger(), max_context_k=8)


def test_large_character_calls_capped_at_three():
    """5000 句角色：Pass1 + Pass2 + merge 共 ≤3 次调用（旧流程 30+ 次）"""
    db, tr = _StubDB(_rows(5000)), _StubTranslator()
    svc = _service(db, tr)
    _run(svc.translate_and_analyze('Ricardo', variable='r', mode='both'))
    assert 1 <= len(tr.calls) <= 3
    assert len(db.profiles_saved) == 1
    assert db.cn_saved == [('Ricardo', '里卡多', 'r')]


def test_never_sends_max_tokens():
    db, tr = _StubDB(_rows(500)), _StubTranslator()
    svc = _service(db, tr)
    _run(svc.translate_and_analyze('Ricardo', variable='r', mode='analyze'))
    assert tr.calls
    for call in tr.calls:
        assert 'max_tokens' not in call['kwargs']


def test_small_character_single_call():
    db, tr = _StubDB(_rows(50)), _StubTranslator()
    svc = _service(db, tr)
    _run(svc.translate_and_analyze('Ricardo', variable='r', mode='analyze'))
    assert len(tr.calls) == 1
    assert len(db.profiles_saved) == 1


def test_cancel_discards_profile():
    """用户取消：已跑的 Pass1 结果不落库，避免半截档案整覆盖"""
    db = _StubDB(_rows(5000))

    def on_call(n):
        if n == 1:
            svc.stop()

    tr = _StubTranslator(on_call=on_call)
    svc = _service(db, tr)
    _run(svc.translate_and_analyze('Ricardo', variable='r', mode='analyze'))
    assert db.profiles_saved == []


def test_parse_profile_keeps_new_keys_and_strips_self_check():
    head, tail = split_self_check(_StubTranslator.RESULT)
    assert '【自检】' in tail and '【自检】' not in head
    profile = parse_profile(head)
    assert profile['口癖与口头禅'] == 'mate'
    assert profile['称谓习惯'] == 'my lord'
    assert profile['代表台词'] == 'Well bloody hell.'
    assert profile['语气词建议'] == '多用「嘛」'
    assert '证据不足' not in profile.get('翻译建议', '')


def test_format_style_signals_sections():
    text = format_style_signals(
        {'tics': [{'word': 'mate', 'count': 16, 'scenes': 8}],
         'addresses': [{'form': 'my lord', 'count': 16}],
         'punctuation': [{'form': '感叹号结尾', 'count': 12}]},
        {'words': 900, 'low_evidence': True, 'single_scene_tics': ['solo']})
    assert '口癖候选：mate（16句/8幕）' in text
    assert '称谓线索：my lord（16次）' in text
    assert '低于 3000 词' in text
    assert 'solo' in text
    assert format_style_signals({}, {'words': 0}) == ''


def test_large_dictionary_preserves_evidence_and_output_space():
    from prompts import get_analysis_system_prompt
    from token_budget import estimate_messages_tokens, compute_effective_max_tokens
    db, tr = _StubDB(_rows(160)), _StubTranslator()
    db.get_characters_for_prompt = lambda: '\n'.join(f'Person{i} → 角色{i}' for i in range(1600))
    svc = _service(db, tr)
    _run(svc.translate_and_analyze('Ricardo', variable='r', mode='both'))
    assert tr.calls and '【人名翻译】' in tr.calls[0]['prompt']
    assert tr.calls[0]['prompt'].count('"') >= 200
    for call in tr.calls:
        messages = [dict(role='system', content=get_analysis_system_prompt()),
                    dict(role='user', content=call['prompt'])]
        assert estimate_messages_tokens(messages) < 6192
        assert compute_effective_max_tokens(messages, None, window_tokens=8192,
                                            requested_max_tokens=2000) == 2000


def test_empty_name_does_not_capture_next_section():
    from services.name_translation import extract_name
    assert not extract_name('【人名翻译】\n中文名：  \n【人物分析】\n性格特点：温和')
    assert not parse_profile('性格特点：\n说话风格：')


def test_long_lines_preserve_whole_evidence_or_skip_call():
    db, tr = _StubDB(_rows(10)), _StubTranslator()
    svc = _service(db, tr)
    rows = [dict(original_text='example ' * 900 + str(i)) for i in range(12)]
    prompt = svc._fit_lines(rows, lambda text, _: text)
    assert prompt.endswith('"') and 0 < len(prompt.splitlines()) < 12
    assert svc._fits(prompt)
    svc.max_context_tokens = 128
    assert not _run(svc.translate_and_analyze('Ricardo', 'r'))
    assert not tr.calls and not db.cn_saved and not db.profiles_saved


def test_large_name_only_dictionary_and_analysis_exception():
    from prompts import build_name_system_prompt, build_name_user_prompt
    from token_budget import estimate_messages_tokens
    db, tr = _StubDB(_rows(1)), _StubTranslator()
    db.get_characters_for_prompt = lambda: '\n'.join(f'P{i} → 名{i}' for i in range(2000))
    seen = []
    def name_only(name, glossary_text):
        seen.append(estimate_messages_tokens([
            dict(role='system', content=build_name_system_prompt(glossary_text)),
            dict(role='user', content=build_name_user_prompt(name))]))
        return '里卡多'
    tr.translate_name = name_only
    svc = _service(db, tr)
    assert _run(svc.translate_name_only('Ricardo', 'r'))
    assert len(seen) == 1 and seen[0] < 8000
    def fail(_):
        raise RuntimeError('mock unavailable')
    tr.on_call = fail
    assert _run(svc.translate_all(mode='both'))['completed'] == 0
    assert not db.profiles_saved


def test_partial_second_pass_keeps_name_only():
    def fail(n):
        if n == 2:
            raise RuntimeError('fixture')

    db, tr = _StubDB(_rows(500)), _StubTranslator(on_call=fail)
    svc = _service(db, tr)
    assert not _run(svc.translate_and_analyze('Ricardo', 'r'))
    assert len(tr.calls) == 2
    assert db.cn_saved == [('Ricardo', '里卡多', 'r')] and not db.profiles_saved


@pytest.mark.parametrize('stop_at', ['first', 'queued', 'supplement'])
def test_stop_saves_name_without_partial_profile_or_new_calls(stop_at):
    from threading import Event
    from llm_client import bind_request_context, RequestCancelledError

    stop = Event()

    def on_call(n):
        if (n == 1 and stop_at == 'first') or n == 2:
            stop.set()
            if stop_at == 'queued':
                raise RequestCancelledError('补样排队期间已停止')

    db, tr = _StubDB(_rows(500)), _StubTranslator(on_call=on_call)
    svc = _service(db, tr)
    with bind_request_context(cancel_event=stop, extra={'abort_event': Event()}):
        assert not _run(svc.translate_and_analyze('Ricardo', 'r'))
    assert len(tr.calls) == (1 if stop_at == 'first' else 2)
    assert db.cn_saved == [('Ricardo', '里卡多', 'r')] and not db.profiles_saved


@pytest.mark.parametrize('mode', ['analyze', 'both'])
def test_analysis_uses_game_terms_without_menu_reference(tmp_path, mode):
    from db import ProjectDatabase
    db = ProjectDatabase(tmp_path / 'names.db')
    db.connect()
    tr = _StubTranslator()
    service = _service(db, tr)
    try:
        db.insert_characters([dict(variable='r', display_name='Ricardo')])
        db.insert_dialogues([dict(file_path='test.rpy', line_number=1, character='r',
                                  original_text='Welcome to Avalon.')])
        db.add_glossary_term('Royal City', '王都', 'ui', 'ai')
        db.add_glossary_term('Avalon', '阿瓦隆')
        _run(service.translate_and_analyze('Ricardo', variable='r', mode=mode))
        for prompt in (service._name_dictionary('Ricardo'), tr.calls[0]['prompt']):
            terms = prompt.split('【术语表】')[1]
            assert 'Royal City → 王都' in terms and 'Avalon → 阿瓦隆' in terms
            assert '内置 UI 字符串参考' not in prompt and 'Save Slot → 存档位' not in prompt
        assert 'Save Slot → 存档位' in db.get_glossary_for_prompt()
    finally:
        service.close()
        db.close()


@pytest.mark.parametrize('mode', ['name', 'both'])
async def test_name_note_rejected_without_retry(mode):
    source = '[hero] (Text)'
    bad = '[hero]（变量占位符，保留原样，不翻译）'
    db = _StubDB(_rows(3))
    model = _StubTranslator()
    model.RESULT = model.RESULT.replace('里卡多', bad)

    def translate(name, **kwargs):
        model.calls.append(name)
        return bad

    model.translate_name = translate
    service = NameTranslationService(db, model, None, _StubLogger())
    try:
        assert not await service.translate_and_analyze(source, 'r', mode)
        assert not db.cn_saved
        assert len(model.calls) == 1
        assert bool(db.profiles_saved) == (mode == 'both')
    finally:
        service.close()


@pytest.mark.parametrize('translated, flagged', [
    ('[hero]（短信）', False), ('[hero] (Text)', False),
    ('[hero]（變數佔位符，保留原樣）', True),
    ('[hero] (variable placeholder, do not translate)', True),
    ('[hero]（不翻译）', True), ('[hero]（译者注：玩家名）', True),
    ('[hero]（不翻译的人）', False),
])
def test_name_note_check(monkeypatch, translated, flagged):
    from translator import AITranslator, TranslationConfig
    from services.translation_quality import has_name_note

    model = AITranslator(TranslationConfig(api_key='offline', api_base='http://127.0.0.1:1/v1'))
    monkeypatch.setattr(model, '_call_api', lambda **kw: translated)
    assert model.translate_name('[hero] (Text)') == ('' if flagged else translated)
    assert not has_name_note(translated, translated)
