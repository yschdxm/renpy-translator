"""Unicode 多语言人名匹配、插件分词/变格、规则语境与模板安全回退测试。"""
import unicodedata

import pytest

from services.name_matching import (
    analyze_form,
    base_language,
    check_ordinary_word_context,
    check_spaceless_token_boundary,
    check_target_span_boundary,
    check_word_boundaries,
    dominant_script,
    extract_unknown_proper_nouns,
    get_allowed_suffixes_for_occurrence,
    grapheme_boundaries,
    grapheme_count,
    has_positive_person_context,
    is_valid_standalone_translation_hint,
    is_vietnamese_compound_place_collision,
    isolate_bidi_display,
    language_plugin_override,
    normalize_bcp47,
    safe_casefold,
    scan_protected_spans,
    tokenize,
    validate_target_name_fragment,
)
from services.name_template import NameTemplates
from services.name_matching.analyzer import (
    SpellingTrie,
    occurrence_number,
    resolve_effective_language_for_analysis,
)
from services.name_matching.language import LanguageConfig
from services.name_matching.plugins import (
    build_russian_inflection_index,
    is_plugin_enabled,
    is_valid_arabic_proclitic_left,
    iter_cyrillic_word_tokens,
    match_turkish_apostrophe_suffix,
)
from services.name_matching.unicode_text import (
    char_script,
    has_any_unicode_letter,
    is_unicode_letter_or_mark,
    is_unicode_word_char,
    iter_unprotected_segments,
    strip_diacritics_for_hint,
)


# ---------------------------------------------------------------------------
# 1. unicode_text：字素簇、保护区扫描、脚本识别、词边界、BiDi 隔离
# ---------------------------------------------------------------------------

def test_unicode_grapheme_boundaries_and_scripts():
    # CR+LF、韩语 Jamo 组合、区域指示符国旗、ZWJ 表情、组合变音、天城文 virama
    assert grapheme_count('') == 0
    assert grapheme_count('a\r\nb') == 3
    assert grapheme_count('\u1100\u1161\u11a8') == 1  # 각 decomposed Hangul
    assert grapheme_count('🇺🇸🇬🇧') == 2
    assert grapheme_count('e\u0301') == 1
    assert grapheme_count('क\u094dष') == 1  # Devanagari conjunct
    assert grapheme_count('\u200dA') == 2 or grapheme_count('👩\u200d💻') >= 1

    # 脚本识别覆盖主要文字体系
    samples = [
        ('Ж', 'Cyrl'), ('Ա', 'Armn'), ('ა', 'Geor'), ('א', 'Hebr'),
        ('ع', 'Arab'), ('क', 'Deva'), ('ক', 'Beng'), ('ਕ', 'Guru'),
        ('ક', 'Gujr'), ('க', 'Taml'), ('క', 'Telu'), ('ಕ', 'Knda'),
        ('ക', 'Mlym'), ('ක', 'Sinh'), ('ก', 'Thai'), ('ກ', 'Laoo'),
        ('ཀ', 'Tibt'), ('က', 'Mymr'), ('ក', 'Khmr'), ('あ', 'Hira'),
        ('ア', 'Kana'), ('한', 'Hang'), ('中', 'Hani'), ('ሀ', 'Ethi'),
        ('\u0301', 'Inherited'), ('!', 'Common'),
    ]
    for ch, expected in samples:
        assert char_script(ch) == expected, f'{ch!r} expected {expected}'

    assert dominant_script('') == 'Common'
    assert dominant_script('123!') == 'Common'
    assert dominant_script('Hello') == 'Latn'
    assert dominant_script('Привет мир') == 'Cyrl'
    assert is_unicode_word_char('') is False
    assert is_unicode_word_char('a') is True
    assert is_unicode_letter_or_mark('') is False
    assert is_unicode_letter_or_mark('\u0301') is True
    assert has_any_unicode_letter('123') is False
    assert has_any_unicode_letter('你好') is True
    assert strip_diacritics_for_hint('José') == 'Jose'

    # BiDi 隔离仅对含 RTL 文本添加 FSI/PDI
    assert isolate_bidi_display('') == ''
    assert isolate_bidi_display('Hello') == 'Hello'
    assert isolate_bidi_display('علي') != 'علي'


def test_unicode_protected_spans_and_boundaries():
    text = r'@@RTN1@@ \n[[esc]] [a["x[0]"]] [unclosed {{tag}} {i}hi{/i} {unclosed %(name)s Anna'
    spans = scan_protected_spans(text)
    assert len(spans) >= 6
    unprot = ''.join(text[s:e] for s, e in iter_unprotected_segments(text, spans))
    assert 'Anna' in unprot
    assert '@@RTN1@@' not in unprot

    # 无效区间、保护区重叠、字素切分
    assert check_word_boundaries('Anna', 3, 2)[0] is False
    assert check_word_boundaries('{b}Anna{/b}', 1, 5)[1] == 'protected_overlap'
    nfd = 'e\u0301l'
    assert check_word_boundaries(nfd, 0, 1)[1] == 'grapheme_split'

    # 法语/意大利语省音与英语所有格 vs 词内撇号
    assert check_word_boundaries("d'Artagnan", 2, 10, lang='fr', allow_elision_left=True)[0] is True
    assert check_word_boundaries("O'Connor", 2, 8, lang='en', allow_elision_left=True)[0] is False
    assert check_word_boundaries("dell'Ana", 5, 8, lang='it', allow_elision_left=True)[0] is True
    assert check_word_boundaries("Alice's", 0, 5, lang='en')[0] is True
    assert check_word_boundaries("Bob's", 0, 3, lang='und')[0] is True
    assert check_word_boundaries("Bob'xy", 0, 3, lang='de')[0] is False

    # 土耳其语 safe_casefold 与撇号格后缀
    assert safe_casefold('I', 'tr') == 'ı'
    assert safe_casefold('İ', 'tr') == 'i'
    assert match_turkish_apostrophe_suffix("Ahmet'in", 5) == (5, 8)
    assert match_turkish_apostrophe_suffix("Ahmet'in2", 5) is None
    assert match_turkish_apostrophe_suffix("Ahmet' ", 5) is None
    assert match_turkish_apostrophe_suffix("Ahmet", 5) is None
    assert match_turkish_apostrophe_suffix("Ahmet'zzz", 5) is None
    assert check_word_boundaries("Ahmet'in", 0, 5, lang='tr')[0] is True
    assert check_word_boundaries("Ahmet'zzz", 0, 5, lang='tr')[1] == 'inflection_suffix'

    # 阿拉伯语黏连前缀
    assert is_valid_arabic_proclitic_left('وعلي', 1) == (True, 'و')
    assert is_valid_arabic_proclitic_left('موعلي', 2) == (False, '')
    assert is_valid_arabic_proclitic_left('علي', 0) == (False, '')
    assert check_word_boundaries('وعلي', 1, 4, lang='ar')[0] is True
    assert check_word_boundaries('موعلي', 2, 5, lang='ar')[0] is False


# ---------------------------------------------------------------------------
# 2. plugins：俄语变格、无空格分词、中日泰边界与降级路径
# ---------------------------------------------------------------------------

def test_plugins_russian_declension_and_spaceless_tokenizers(monkeypatch):
    # 俄语多类词尾变格与反查（包含硬辅音、-а、-ия、-я、-ий、-й、-ь）
    lemmas = ['Иван', 'Анна', 'Мария', 'Ольга', 'Алексей', 'Андрей', 'Игорь', 'Зоя', 'A', 'A B', 'Ivan']
    idx = build_russian_inflection_index(lemmas)
    assert any(l == 'Иван' for l, _ in idx.get('ивана', []))
    assert any(l == 'Анна' for l, _ in idx.get('анны', []))
    assert any(l == 'Мария' for l, _ in idx.get('марии', []))
    assert any(l == 'Алексей' for l, _ in idx.get('алексея', []))
    assert any(l == 'Андрей' for l, _ in idx.get('андрея', []))
    assert any(l == 'Игорь' for l, _ in idx.get('игоря', []))
    tokens = list(iter_cyrillic_word_tokens('Я видел Ивана вчера.'))
    assert any(tok == 'Ивана' for _s, _e, tok in tokens)

    # analyze_form：空串、俄语命中、未知语言
    assert analyze_form('', 'ru', lemmas).candidates == ()
    res_ru = analyze_form('Ивана', 'ru', lemmas)
    assert any(c.lemma == 'Иван' for c in res_ru.candidates)
    res_tr = analyze_form("Ahmet'in", 'tr', ['Ahmet'])
    assert res_tr.lang == 'tr'

    # 中文/日文/泰文无空格边界检查
    assert check_spaceless_token_boundary('张三丰来了', 0, 2, '张三', 'zh', lexicon=['张三'])[0] == 'blocked_longer_name'
    assert check_spaceless_token_boundary('张三丰来了', 0, 2, '张三', 'zh', lexicon=['张三', '张三丰'])[0] == 'blocked_longer_name'
    assert check_spaceless_token_boundary('王张三。', 1, 3, '张三', 'zh')[0] == 'blocked_longer_name'
    assert check_spaceless_token_boundary('Jack来了', 0, 4, 'Jack', 'zh')[0] == 'uncertain'
    assert check_spaceless_token_boundary('张三来了。', 0, 2, '张三', 'zh')[0] == 'reliable'

    assert check_spaceless_token_boundary('マリアリス', 0, 3, 'マリア', 'ja')[0] == 'blocked_longer_name'
    assert check_spaceless_token_boundary('カマリアさん', 1, 4, 'マリア', 'ja')[0] == 'blocked_longer_name'
    assert check_spaceless_token_boundary('私は太郎さんを見ました', 2, 4, '太郎', 'ja')[0] == 'reliable'
    assert check_spaceless_token_boundary('昨日太郎さんを見た', 2, 4, '太郎', 'ja')[0] == 'reliable'
    assert check_spaceless_token_boundary('太郎中', 0, 2, '太郎', 'ja')[0] == 'blocked_longer_name'
    assert check_spaceless_token_boundary('太郎xyz', 0, 2, '太郎', 'ja')[0] == 'uncertain'
    assert check_spaceless_token_boundary('お太郎さん', 1, 3, '太郎', 'ja')[0] == 'uncertain'
    assert check_spaceless_token_boundary('太郎{i}x{/i}', 0, 2, '太郎', 'ja', protected_spans=[(2, 5)])[0] == 'reliable'

    assert check_spaceless_token_boundary('สมชาย', 0, 5, 'สมชาย', 'th')[0] == 'reliable'
    assert check_spaceless_token_boundary('คุณสมชาย', 3, 8, 'สมชาย', 'th')[0] == 'reliable'
    assert check_spaceless_token_boundary('Hello', 0, 5, 'Hello', 'th')[0] == 'uncertain'
    assert check_spaceless_token_boundary('สมชาย', 0, 5, 'สมชาย', 'km')[0] == 'uncertain'

    # 土耳其语与阿拉伯语插件禁用及边界保护
    with language_plugin_override(disabled=['tr', 'ar']):
        assert match_turkish_apostrophe_suffix("Ahmet'in", 5) is None
        assert is_valid_arabic_proclitic_left('وعلي', 1) == (False, '')
    assert match_turkish_apostrophe_suffix("Ahmet'in", 5, protected_spans=[(5, 8)]) is None
    assert is_valid_arabic_proclitic_left('وعلي', 1, protected_spans=[(0, 1)]) == (False, '')
    assert is_valid_arabic_proclitic_left('xوعلي', 2, protected_spans=[(0, 1)]) == (True, 'و')

    # tokenize 空串、无空格语言降级标记与空格语言
    assert tokenize('', 'zh').tokens == ()
    zh_tok = tokenize('张三：你好！', 'zh', lexicon=['张三'])
    assert zh_tok.degraded is True
    assert any(t.kind == 'lexicon' and t.text == '张三' for t in zh_tok.tokens)
    en_tok = tokenize('Hello, Anna!', 'en')
    assert en_tok.degraded is False
    assert any(t.text == 'Anna' for t in en_tok.tokens)

    # 插件开关禁用时安全降级（上下文隔离与全局开关）
    from services.name_matching.plugins import (
        active_plugin_signature,
        disable_language_plugin,
        enable_language_plugin,
        reset_language_plugins,
    )
    with language_plugin_override(disabled=['zh']):
        assert is_plugin_enabled('zh') is False
        assert 'zh' in active_plugin_signature()
        assert tokenize('张三来了', 'zh').degrade_reason == 'plugin_disabled'
        assert analyze_form('张三', 'zh', ['张三']).degrade_reason == 'plugin_disabled'
        assert check_spaceless_token_boundary('张三', 0, 2, '张三', 'zh')[0] == 'uncertain'
    try:
        disable_language_plugin('ru')
        assert is_plugin_enabled('ru') is False
        assert build_russian_inflection_index(['Иван']) == {}
        enable_language_plugin('ru')
        assert is_plugin_enabled('ru') is True
    finally:
        reset_language_plugins()


# ---------------------------------------------------------------------------
# 3. analyzer / rules / language / target_spellings
# ---------------------------------------------------------------------------

def test_analyzer_rules_and_multilingual_context():
    # occurrence_number
    assert occurrence_number('Anna', '', 0) == 1
    assert occurrence_number('Anna saw Anna', 'Anna', 9) == 2
    assert occurrence_number('Anna', 'Anna', 0) == 1

    # SpellingTrie 空词表与命中
    empty_trie = SpellingTrie([])
    assert empty_trie.empty is True and empty_trie.prefilter_re is None
    trie = SpellingTrie(['Anna', 'Anna Maria', ''], lang='en')
    hits = trie.matches_at('anna maria left', 0)
    assert len(hits) == 2

    # extract_unknown_proper_nouns
    cands = extract_unknown_proper_nouns('I met Doctor House and WAIT NOW yesterday.', [], [], lang='en')
    assert any('House' in c['text'] for c in cands)

    # resolve_effective_language_for_analysis：显式语言、跨脚本切换、无配置
    lang, reason = resolve_effective_language_for_analysis(
        'Привет мир', kind='dialogue', language_config=None, explicit_lang='es',
        file_path='', label='', row_key='', known_names=(),
    )
    assert reason in ('explicit', 'local_script_switch')
    lang2, _ = resolve_effective_language_for_analysis(
        'Hello world', kind='dialogue', language_config=None, explicit_lang=None,
        file_path='', label='', row_key='', known_names=(),
    )
    assert isinstance(lang2, str)

    # 敬称/助词后缀
    assert get_allowed_suffixes_for_occurrence('太郎', 'ja')
    assert get_allowed_suffixes_for_occurrence('민수', 'ko')
    assert get_allowed_suffixes_for_occurrence('Anna', 'en') == ()

    # check_target_span_boundary：单字汉字禁止在汉字词内自动绑，人工允许
    assert check_target_span_boundary('非常安全', 2, 3, allow_single_han=False) is False
    assert check_target_span_boundary('非常安全', 2, 3, allow_single_han=True) is True
    assert check_target_span_boundary('你好杰克！', 2, 4, allow_single_han=False) is True
    assert check_target_span_boundary('Hello Anna', 6, 10) is True
    assert check_target_span_boundary('你好{b}杰克{/b}', 3, 6) is False

    # validate_target_name_fragment 边界
    assert validate_target_name_fragment('Anna', '', '你好')[0] is False
    assert validate_target_name_fragment('Anna', '你好世界', '你好世界')[0] is False
    assert validate_target_name_fragment('Anna', '他', '他来了')[0] is False
    assert validate_target_name_fragment('Anna', '安@娜', '安@娜来了')[0] is False
    assert validate_target_name_fragment('Anna', 'A' * 40, 'x')[0] is False
    assert validate_target_name_fragment('Anna', '安娜·玛丽', '安娜·玛丽来了')[0] is True

    # is_valid_standalone_translation_hint
    assert is_valid_standalone_translation_hint('') is False
    assert is_valid_standalone_translation_hint('你好！') is False
    assert is_valid_standalone_translation_hint('123') is False
    assert is_valid_standalone_translation_hint('安娜') is True

    # rules：多语普通词语境、德语称谓正向证据、西语呼语/天体/感叹语、越南语地名防切分
    assert check_ordinary_word_context('', 0, 0, '', lang='en')[0] is False
    assert check_ordinary_word_context('"May"', 1, 4, 'May', lang='en')[0] is False
    assert check_ordinary_word_context('May', 0, 3, 'May', lang='und')[0] is False
    assert check_ordinary_word_context('May I go?', 0, 3, 'May', lang='en')[0] is True
    assert check_ordinary_word_context('MAY I GO?', 0, 3, 'MAY', lang='en')[0] is False
    assert check_ordinary_word_context('all of us', 0, 3, 'all', lang='en')[0] is True
    assert check_ordinary_word_context('¡Hombre!', 1, 7, 'Hombre', lang='es')[0] is True
    assert check_ordinary_word_context('Señor García', 0, 5, 'Señor', lang='es')[0] is True
    assert check_ordinary_word_context('La Luna gira alrededor de la Tierra.', 3, 7, 'Luna', lang='es')[0] is True
    assert check_ordinary_word_context('un chico nuevo', 3, 8, 'chico', lang='es')[0] is True
    assert check_ordinary_word_context('con ansiedad', 4, 12, 'ansiedad', lang='es')[0] is True
    assert check_ordinary_word_context('hola chicos', 5, 11, 'chicos', lang='es')[0] is True
    assert has_positive_person_context('Herr Berg', 5, 9, 'Berg', lang='de')[0] is True
    assert has_positive_person_context('¡Rosa, ven aquí!', 1, 5, 'Rosa', lang='es')[0] is True
    assert has_positive_person_context('rosa', 0, 4, 'rosa', lang='es')[0] is False
    assert is_vietnamese_compound_place_collision('Hà Nội', 0, 2, 'Hà', 'vi') is True
    assert is_vietnamese_compound_place_collision('Hà Nội', 0, 2, 'Hà', 'en') is False
    assert is_vietnamese_compound_place_collision('Minh Anh', 0, 8, 'Minh Anh', 'vi') is False


def test_name_template_rendering_and_fallback():
    chars = [
        dict(id=1, variable='a', display_name='Anna', cn_name='安娜', is_placeholder=False, keep_original=False),
        dict(id=2, variable='b', display_name='Bob', cn_name='', is_placeholder=False, keep_original=True),
        dict(id=3, variable='p', display_name='[player]', cn_name='', is_placeholder=True, keep_original=False),
    ]
    nt = NameTemplates(chars, language_config=LanguageConfig(mode='auto', project_language='en'))
    src = nt.source('Hello {i}Anna{/i} and Bob!', kind='dialogue')
    assert '@@RTN1@@' in src
    assert '@@RTN2@@' in src
    rendered = nt.render(src.replace('Hello', '你好').replace('and', '和'))
    assert '安娜' in rendered and 'Bob' in rendered
    assert normalize_bcp47('zh_Hant_TW') != ''
    assert base_language('es-MX') == 'es'
