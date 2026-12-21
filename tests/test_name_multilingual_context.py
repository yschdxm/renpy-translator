"""Batch F（第 5.4 / 8.2 节）多语言语境消歧、受控词形、离线分词接口与按语种回退回归测试。"""
import unicodedata

from prompt_match import match_entries
from services.name_matching.language import LanguageConfig
from services.name_matching.plugins import (
    PLUGIN_VERSION,
    analyze_form,
    is_plugin_enabled,
    language_plugin_override,
    tokenize,
)
from services.name_review import build_templates, classify
from services.name_template import NameTemplates


def _nt(chars, lang: str = 'und', *, policies=None, mode: str = 'locked'):
    c_objs = [
        dict(id=i + 1, variable=f'c{i + 1}', display_name=n, cn_name=cn)
        for i, (n, cn) in enumerate(chars)
    ]
    cfg = LanguageConfig(mode=mode, project_language=lang) if mode == 'locked' else LanguageConfig(mode='auto', project_language='und')
    return NameTemplates(c_objs, policies=policies, ruleset='v3', language_config=cfg)


# ---------------------------------------------------------------------------
# 第 8.2 节：11 组首批语境最小用例（显式语种 + 自动识别双对照）
# ---------------------------------------------------------------------------

def test_s82_es_hombre_jack_and_intraword_exclusion():
    """8.2 #1-#2：西语感叹语排除 Hombre + 唯一 Jack 自动关联；cariñoso/libélula/Anaïs 零截断。"""
    t = _nt([('Jack', '杰克'), ('Hombre', '汉布雷')], 'es')
    an = t.analyze('Hombre, pero si es Jack.')
    by_txt = {o['text']: o for o in an['occurrences']}
    assert by_txt['Hombre']['decision'] == 'excluded'
    assert by_txt['Hombre']['reason_code'] == 'ordinary_word_context'
    assert by_txt['Jack']['decision'] == 'auto'
    assert an['source_template'] == 'Hombre, pero si es @@RTN1@@.'

    # 未译行与 UI 行保持一致
    row_untr = dict(
        kind='dialogue', id=1, file='s.rpy', line=1, label='l', speaker='p',
        original='Hombre, pero si es Jack.', raw='', is_translated=0, src='', dst='', reviewed=0,
    )
    cls = classify(t, [row_untr], {}, False)[0]
    assert cls['status'] == 'rule'
    assert [(l['id'], l['source']) for l in cls['links']] == [(1, 'Jack')]

    t_intra = _nt([('Oso', '奥索'), ('Lula', '露拉'), ('Ana', '安娜')], 'es')
    for word in ('cariñoso', 'libélula', 'Anaïs'):
        an_w = t_intra.analyze(f'Es muy {word}.')
        assert an_w['occurrences'] == []
        assert an_w['source_template'] == ''
        assert match_entries([f'Es muy {word}.'], [{'key': 1, 'en': 'Oso'}, {'key': 2, 'en': 'Lula'}, {'key': 3, 'en': 'Ana'}], lang='es') == []


def test_s82_es_luna_celestial_vs_vocative_and_proper_counterexample():
    """8.2 #3：西语 Luna 天体语境与呼语分开；拟人角色设 proper 时保留反例不自动排除。"""
    t = _nt([('Luna', '露娜')], 'es')
    an_sky = t.analyze('La Luna gira alrededor de la Tierra.')
    assert len(an_sky['occurrences']) == 1
    assert an_sky['occurrences'][0]['decision'] == 'excluded'
    assert an_sky['occurrences'][0]['reason_code'] == 'ordinary_word_context'
    assert an_sky['source_template'] == ''

    an_voc = t.analyze('¡Luna, ven aquí!')
    assert len(an_voc['occurrences']) == 1
    assert an_voc['occurrences'][0]['decision'] == 'auto'
    assert an_voc['source_template'] == '¡@@RTN1@@, ven aquí!'

    # 拟人角色显式设为 proper：天体句保留反例，不按普通词静默排除
    t_proper = _nt([('Luna', '露娜')], 'es', policies={1: 'proper'})
    an_prop = t_proper.analyze('La Luna gira alrededor de la Tierra.')
    assert an_prop['occurrences'][0]['decision'] != 'excluded'

    # 自动识别单句区分语种识别结果与规则结果
    t_auto = _nt([('Luna', '露娜')], mode='auto')
    an_auto = t_auto.analyze('La Luna gira alrededor de la Tierra.')
    assert an_auto['lang'] in ('es', 'und')


def test_s82_de_wolf_capitalization_vs_title_evidence():
    """8.2 #4：德语 Der Wolf 不能仅凭首字母自动绑定；Herr Wolf 利用称谓证据自动关联。"""
    t = _nt([('Wolf', '沃尔夫')], 'de')

    # 1) 带冠词普通动物名词 -> 排除，绝不自动绑定
    an_animal = t.analyze('Der Wolf lebt im Wald.')
    assert an_animal['source_template'] == ''
    assert an_animal['occurrences'][0]['decision'] == 'excluded'
    assert an_animal['occurrences'][0]['reason_code'] == 'ordinary_word_context'

    # 2) 无冠词也无称谓的句首大写 -> 保持歧义，绝不凭首字母自动绑定
    an_bare = t.analyze('Wolf lebt im Wald.')
    assert an_bare['source_template'] == ''
    assert an_bare['occurrences'][0]['decision'] == 'ambiguous'

    # 3) 德语称谓证据 -> 明确人名，自动关联
    an_title = t.analyze('Herr Wolf kommt heute.')
    assert an_title['occurrences'][0]['decision'] == 'auto'
    assert an_title['source_template'] == 'Herr @@RTN1@@ kommt heute.'

    # 4) 独立 UI 行
    assert t.analyze('Wolf', kind='ui')['occurrences'][0]['decision'] == 'ambiguous'


def test_s82_ru_controlled_declension_and_homograph_ambiguity():
    """8.2 #5：俄语受控变格生成候选（Ивана -> Иван），同形多解保留歧义，不误截 Иванов。"""
    t = _nt([('Иван', '伊万')], 'ru')
    an = t.analyze('Я видел Ивана вчера.')
    assert an['source_template'] == ''  # 变格不盲目自动替换原串
    assert len(an['occurrences']) == 1
    occ = an['occurrences'][0]
    assert occ['text'] == 'Ивана'
    assert occ['decision'] == 'ambiguous'
    assert occ['reason_code'] == 'inflected_form_candidate'
    assert occ['effective_candidates'] == ['1']

    # 提示词匹配同样识别受控变格
    pm = match_entries(['Я видел Ивана вчера.'], [{'key': 1, 'en': 'Иван'}], lang='ru')
    assert [h['en'] for h in pm] == ['Иван']

    # 非变格长姓氏 Иванов 绝不通用删尾误命中 Иван
    assert t.analyze('Господин Иванов здесь.')['occurrences'] == []
    assert match_entries(['Господин Иванов здесь.'], [{'key': 1, 'en': 'Иван'}], lang='ru') == []

    # 同形多解：同时存在角色 Иван (id=1) 与 Ивана (id=2)，必须保留两个候选并保持歧义
    t_homo = _nt([('Иван', '伊万'), ('Ивана', '伊万娜')], 'ru')
    an_h = t_homo.analyze('Я видел Ивана вчера.')
    assert len(an_h['occurrences']) == 1
    assert an_h['occurrences'][0]['decision'] == 'ambiguous'
    assert an_h['occurrences'][0]['reason_code'] == 'inflected_form_candidate'
    assert an_h['occurrences'][0]['effective_candidates'] == ['1', '2']


def test_s82_ar_proclitic_verified_and_long_name_not_truncated():
    """8.2 #6：阿语合法黏连前缀 وعلي 识别姓名 علي 且不截断 علياء；波斯语不复用阿语剥前缀。"""
    t = _nt([('علي', '阿里')], 'ar')
    an_ok = t.analyze('وعلي في البيت.')
    assert len(an_ok['occurrences']) == 1
    assert an_ok['occurrences'][0]['text'] == 'علي'
    assert an_ok['occurrences'][0]['decision'] == 'auto'
    assert an_ok['source_template'] == 'و@@RTN1@@ في البيت.'

    # 确认 build_templates 与 prompt_match 与之完全一致
    src, dst = build_templates(
        {'original': 'وعلي في البيت.', 'raw': '阿里在家里。', 'source_lang': 'ar'},
        [{'id': 1, 'source': 'علي', 'source_n': 1, 'target': '阿里', 'target_n': 1}],
        t,
    )
    assert src == 'و@@RTN1@@ في البيت.'
    assert dst == '@@RTN1@@在家里。'
    assert match_entries(['وعلي في البيت.'], [{'key': 1, 'en': 'علي'}], lang='ar') != []

    # 长名 علياء 绝不截断
    assert t.analyze('علياء في البيت.')['occurrences'] == []
    assert match_entries(['علياء في البيت.'], [{'key': 1, 'en': 'علي'}], lang='ar') == []

    # 自动识别阿文脚本同样生效
    t_auto = _nt([('علي', '阿里')], mode='auto')
    assert t_auto.analyze('وعلي في البيت.')['lang'] == 'ar'
    assert t_auto.analyze('وعلي في البيت.')['source_template'] == 'و@@RTN1@@ في البيت.'

    # 波斯语不复用阿语剥前缀规则（Section 5.4）
    t_fa = _nt([('علي', '阿里')], 'fa')
    assert t_fa.analyze('وعلي در خانه است.')['occurrences'] == []


def test_s82_tr_apostrophe_possessive_preserves_suffix_and_no_arbitrary_prefix():
    """8.2 #7：土耳其语 Ahmet’in 识别核心并保留所有格信息，不破坏元音和谐，不任意前缀匹配。"""
    t = _nt([('Ahmet', '艾哈迈德')], 'tr')
    an = t.analyze('Ahmet’in kitabı.')
    assert an['source_template'] == ''  # 保留待确认，防止盲目替换破坏元音和谐
    assert len(an['occurrences']) == 1
    occ = an['occurrences'][0]
    assert occ['text'] == 'Ahmet'
    assert occ['core_span'] == [0, 5]
    assert occ['suffix'] == '’in'
    assert occ['suffix_span'] == [5, 8]
    assert occ['reason_code'] == 'inflected_form_candidate'
    assert occ['effective_candidates'] == ['1']

    # 显式确认后 build_templates 与 prompt_match 均合法通过
    src, dst = build_templates(
        {'original': 'Ahmet’in kitabı.', 'raw': '艾哈迈德的书。', 'source_lang': 'tr'},
        [{'id': 1, 'source': 'Ahmet', 'source_n': 1, 'target': '艾哈迈德', 'target_n': 1}],
        t,
    )
    assert src == '@@RTN1@@’in kitabı.'
    assert dst == '@@RTN1@@的书。'
    assert match_entries(['Ahmet’in kitabı.'], [{'key': 1, 'en': 'Ahmet'}], lang='tr') != []

    # 无撇号或非后缀绝不任意前缀匹配
    assert t.analyze('Ahmetoğlu geldi.')['occurrences'] == []
    assert t.analyze('Ahmetin kitabı.')['occurrences'] == []


def test_s82_zh_reliable_boundary_vs_longer_name_protection():
    """8.2 #8：中文 昨天张三回家了。可靠切分自动关联；张三丰来了。不截短；弱语境保守待判。"""
    t = _nt([('张三', '张三')], 'zh')
    an_ok = t.analyze('昨天张三回家了。')
    assert an_ok['source_template'] == '昨天@@RTN1@@回家了。'
    assert an_ok['occurrences'][0]['decision'] == 'auto'
    assert match_entries(['昨天张三回家了。'], [{'key': 1, 'en': '张三'}], lang='zh') != []

    # 更长姓名 张三丰 绝不截短为 张三
    an_long = t.analyze('张三丰来了。')
    assert an_long['source_template'] == ''
    assert an_long['occurrences'] == []
    assert match_entries(['张三丰来了。'], [{'key': 1, 'en': '张三'}], lang='zh') == []

    # 自动识别中文同样生效
    t_auto = _nt([('张三', '张三')], mode='auto')
    assert t_auto.analyze('昨天张三回家了。')['source_template'] == '昨天@@RTN1@@回家了。'
    assert t_auto.analyze('张三丰来了。')['occurrences'] == []

    # 游戏自造名在无边界线索语境下保留保守待判，不被通用词典静默否定
    t_fantasy = _nt([('青岚', '青岚')], 'zh')
    an_weak = t_fantasy.analyze('玄冥青岚诀')
    assert an_weak['source_template'] == ''
    assert len(an_weak['occurrences']) == 1
    assert an_weak['occurrences'][0]['reason_code'] == 'spaceless_boundary_uncertain'


def test_s82_ja_ko_particles_and_longer_name_guard():
    """8.2 #9：日语 昨日太郎が来た。与韩语 민수가 왔다. 识别合法核心并保留助词；太郎丸不截断。"""
    t_ja = _nt([('太郎', '太郎')], 'ja')
    an_ja = t_ja.analyze('昨日太郎が来た。')
    assert an_ja['source_template'] == '昨日@@RTN1@@が来た。'
    assert an_ja['occurrences'][0]['decision'] == 'auto'
    assert an_ja['occurrences'][0]['suffix'] == 'が'
    assert match_entries(['昨日太郎が来た。'], [{'key': 1, 'en': '太郎'}], lang='ja') != []
    # 长姓名 太郎丸 不截断
    assert t_ja.analyze('太郎丸が来た。')['occurrences'] == []
    # build_templates 一致
    src, _ = build_templates(
        {'original': '昨日太郎が来た。', 'raw': '', 'source_lang': 'ja'},
        [{'id': 1, 'source': '太郎', 'source_n': 1, 'target': '', 'target_n': 1}],
        t_ja,
    )
    assert src == '昨日@@RTN1@@が来た。'

    t_ko = _nt([('민수', '敏洙')], 'ko')
    an_ko = t_ko.analyze('민수가 왔다.')
    assert an_ko['source_template'] == '@@RTN1@@가 왔다.'
    assert an_ko['occurrences'][0]['decision'] == 'auto'
    assert an_ko['occurrences'][0]['suffix'] == '가'


def test_s82_th_reliable_boundary_and_conservative_fallback():
    """8.2 #10：泰语 วันนี้สมชายมาแล้ว 可靠词界确认；缺证据时不静默漏掉。"""
    t_th = _nt([('สมชาย', '颂猜')], 'th')
    an_ok = t_th.analyze('วันนี้สมชายมาแล้ว')
    assert an_ok['source_template'] == 'วันนี้@@RTN1@@มาแล้ว'
    assert an_ok['occurrences'][0]['decision'] == 'auto'
    assert match_entries(['วันนี้สมชายมาแล้ว'], [{'key': 1, 'en': 'สมชาย'}], lang='th') != []

    # 未知邻接泰文词：缺外部词典证据，保守保留待判，不静默漏掉也不盲目自动绑定
    an_unc = t_th.analyze('กขคสมชายงจฉ')
    assert an_unc['source_template'] == ''
    assert len(an_unc['occurrences']) == 1
    assert an_unc['occurrences'][0]['decision'] == 'ambiguous'
    assert an_unc['occurrences'][0]['reason_code'] == 'spaceless_boundary_uncertain'


def test_s82_jose_nfc_nfd_unaccented_protected_and_repeat():
    """8.2 #11：José NFC/NFD 原串往返，无重音 Jose 不擅自等价，保护区与重复序号准确。"""
    t = _nt([('José', '何塞')], 'es')
    nfd_jose = unicodedata.normalize('NFD', 'José')
    text = f'José y {nfd_jose} y Jose y [José] y José.'
    an = t.analyze(text)
    assert len(an['occurrences']) == 3
    assert [o['text'] for o in an['occurrences']] == ['José', nfd_jose, 'José']
    assert [o['source_n'] for o in an['occurrences']] == [1, 1, 3]
    assert an['source_template'] == '@@RTN1@@ y @@RTN1@@ y Jose y [José] y @@RTN1@@.'

    # 保留原串（NFC/NFD 未被破坏）且 build_templates 往返一致
    raw = '何塞和何塞和 Jose 和 [José] 和何塞。'
    dst = t.bind(an['source_template'], raw)
    assert dst == '@@RTN1@@和@@RTN1@@和 Jose 和 [José] 和@@RTN1@@。'
    assert t.render(dst) == raw


# ---------------------------------------------------------------------------
# 第 5.4 节离线接口契约 & 第 7 节按语种独立回退
# ---------------------------------------------------------------------------

def test_offline_plugin_interfaces_and_per_language_rollback():
    """验证 tokenize / analyze_form 返回结构、显式降级标记，以及按语种独立回退互不影响。"""
    tok_zh = tokenize('昨天张三回家了。', 'zh', lexicon=['张三'])
    assert tok_zh.impl_version == PLUGIN_VERSION
    assert tok_zh.degraded is True
    assert tok_zh.degrade_reason == 'builtin_lexicon_rules_only'
    lex_toks = [tk for tk in tok_zh.tokens if tk.kind == 'lexicon']
    assert len(lex_toks) == 1 and lex_toks[0].text == '张三' and lex_toks[0].uncertain is False

    form_ru = analyze_form('Ивана', 'ru', ['Иван'])
    assert len(form_ru.candidates) == 1
    assert form_ru.candidates[0].lemma == 'Иван'
    assert form_ru.candidates[0].uncertain is True

    form_ar = analyze_form('وعلي', 'ar', ['علي'])
    assert len(form_ar.candidates) == 1
    assert form_ar.candidates[0].lemma == 'علي'
    assert form_ar.candidates[0].prefix == 'و'

    form_tr = analyze_form('Ahmet’in', 'tr', ['Ahmet'])
    assert len(form_tr.candidates) == 1
    assert form_tr.candidates[0].lemma == 'Ahmet'
    assert form_tr.candidates[0].suffix == '’in'

    # 仅回退俄语插件：俄语退回无变格召回，但阿语/日语/中文/土耳其语完全不受影响
    t_ru = _nt([('Иван', '伊万')], 'ru')
    t_ar = _nt([('علي', '阿里')], 'ar')
    t_ja = _nt([('太郎', '太郎')], 'ja')
    with language_plugin_override(disabled=['ru']):
        assert is_plugin_enabled('ru') is False
        assert is_plugin_enabled('ar') is True
        assert t_ru.analyze('Я видел Ивана вчера.')['occurrences'] == []
        assert analyze_form('Ивана', 'ru', ['Иван']).degraded is True
        assert t_ar.analyze('وعلي في البيت.')['source_template'] == 'و@@RTN1@@ في البيت.'
        assert t_ja.analyze('昨日太郎が来た。')['source_template'] == '昨日@@RTN1@@が来た。'
    # 退出上下文后俄语自动恢复
    assert is_plugin_enabled('ru') is True
    assert len(t_ru.analyze('Я видел Ивана вчера.')['occurrences']) == 1

    # 韩语 ko 插件独立回退生效
    t_ko = _nt([('민수', '敏洙')], 'ko')
    assert t_ko.analyze('민수가 왔다.')['source_template'] == '@@RTN1@@가 왔다.'
    with language_plugin_override(disabled=['ko']):
        assert t_ko.analyze('민수가 왔다.')['source_template'] == ''
    assert t_ko.analyze('민수가 왔다.')['source_template'] == '@@RTN1@@가 왔다.'


# ---------------------------------------------------------------------------
# Round-4 独立代码审查回归用例（H1–H4, M1–M5, L1–L2）
# ---------------------------------------------------------------------------

def test_round4_review_h1_ja_kana_no_intraword_truncation():
    """H1：日语片假名/平假名在长词内部绝不误截断（マリアリス / さくら）。"""
    t_kata = _nt([('アリス', '爱丽丝')], 'ja')
    assert t_kata.analyze('マリアリスが来た。')['occurrences'] == []
    assert t_kata.source('マリアリスが来た。') == ''
    assert match_entries(['マリアリスが来た。'], [{'key': 1, 'en': 'アリス'}], lang='ja') == []

    t_hira = _nt([('くら', '库拉')], 'ja')
    assert t_hira.analyze('さくらが咲いた。')['occurrences'] == []
    assert t_hira.source('さくらが咲いた。') == ''
    assert match_entries(['さくらが咲いた。'], [{'key': 1, 'en': 'くら'}], lang='ja') == []


def test_round4_review_h2_confirm_spaceless_boundary_uncertain():
    """H2：analyze() 标出的 spaceless_boundary_uncertain 候选，在人工/AI 确认时可成功 build_templates。"""
    t_zh = _nt([('青岚', '青岚')], 'zh')
    row_zh = dict(
        kind='dialogue', id=1, file='s.rpy', line=1, label='l', speaker='p',
        original='玄冥青岚诀', raw='玄冥青岚诀', is_translated=1, src='', dst='', reviewed=0,
    )
    cls_zh = classify(t_zh, [row_zh], {}, False)[0]
    assert cls_zh['unresolved_spans'][0]['reason_code'] == 'spaceless_boundary_uncertain'
    src_zh, dst_zh = build_templates(
        cls_zh,
        [{'id': 1, 'source': '青岚', 'source_n': 1, 'target': '青岚', 'target_n': 1}],
        t_zh,
    )
    assert src_zh == '玄冥@@RTN1@@诀'
    assert dst_zh == '玄冥@@RTN1@@诀'

    t_th = _nt([('สมชาย', '颂猜')], 'th')
    row_th = dict(
        kind='dialogue', id=2, file='s.rpy', line=2, label='l', speaker='p',
        original='กขคสมชายงจฉ', raw='颂猜来了', is_translated=1, src='', dst='', reviewed=0,
    )
    cls_th = classify(t_th, [row_th], {}, False)[0]
    assert cls_th['unresolved_spans'][0]['reason_code'] == 'spaceless_boundary_uncertain'
    src_th, dst_th = build_templates(
        cls_th,
        [{'id': 1, 'source': 'สมชาย', 'source_n': 1, 'target': '颂猜', 'target_n': 1}],
        t_th,
    )
    assert src_th == 'กขค@@RTN1@@งจฉ'
    assert dst_th == '@@RTN1@@来了'


def test_round4_review_h3_es_bare_exclamations_not_auto_bound():
    """H3：西语裸感叹/问句（¡Miedo! / ¿Luz? / ¡Lobo! / ¿Sol?）绝不误自动绑定。"""
    for word, sent in (
        ('Miedo', '¡Miedo!'),
        ('Luz', '¿Luz?'),
        ('Lobo', '¡Lobo!'),
        ('Sol', '¿Sol?'),
    ):
        t = _nt([(word, '译名')], 'es')
        an = t.analyze(sent)
        assert an['source_template'] == '', f'{sent} should not auto-bind'
        assert an['occurrences'][0]['decision'] == 'ambiguous'


def test_round4_review_h4_m1_ru_tr_word_and_grapheme_boundaries():
    """H4 & M1：俄语变格拦截数字/下划线/组合重音；土耳其语拦截尾随数字/下划线且支持 NFD 后缀与含撇号姓名。"""
    t_ru = _nt([('Иван', '伊万')], 'ru')
    for bad in ('Ивана2', 'Ивана_1', 'Ивана\u0301'):
        assert t_ru.analyze(bad)['occurrences'] == [], f'ru bad token {bad!r} should not match'
        assert match_entries([bad], [{'key': 1, 'en': 'Иван'}], lang='ru') == []

    t_tr = _nt([('Ahmet', '艾哈迈德')], 'tr')
    assert t_tr.analyze('Ahmet’in2 kitabı.')['occurrences'] == []
    assert t_tr.analyze('Ahmet’in_1 kitabı.')['occurrences'] == []
    # NFD 分解后缀 Ahmet’u\u0308n (Ahmet’ün)
    an_nfd = t_tr.analyze('Ahmet’u\u0308n kitabı.')
    assert len(an_nfd['occurrences']) == 1
    assert an_nfd['occurrences'][0]['text'] == 'Ahmet'
    assert an_nfd['occurrences'][0]['suffix'] == '’u\u0308n'

    # 含撇号姓名 O'Brien'in (L2)
    f_ob = analyze_form("O'Brien'in", 'tr', ["O'Brien"])
    assert len(f_ob.candidates) == 1
    assert f_ob.candidates[0].lemma == "O'Brien"
    assert f_ob.candidates[0].suffix == "'in"

    # L1：build_templates 省略 source_lang 时回退到 names.language_config
    src_tr, dst_tr = build_templates(
        {'original': 'Ahmet’in kitabı.', 'raw': '艾哈迈德的书。'},
        [{'id': 1, 'source': 'Ahmet', 'source_n': 1, 'target': '艾哈迈德', 'target_n': 1}],
        t_tr,
    )
    assert src_tr == '@@RTN1@@’in kitabı.'
    assert dst_tr == '@@RTN1@@的书。'


def test_round4_review_m2_m3_l2_prompt_match_zh_th_de_and_grapheme_tokenize():
    """M2, M3, L2：prompt_match 变长折叠（ß/İ）、中泰词界防误绑、lexicon 跨层一致、德语 Herrn、泰语字素分词。"""
    # M2：ß / İ 变长折叠下 prompt_match 统一走 _build_folded_with_map
    assert [h['en'] for h in match_entries(['Straße 昨天张三回家了。'], [{'key': 1, 'en': '张三'}], lang='zh')] == ['张三']
    assert [h['en'] for h in match_entries(['İstanbul 太郎さん'], [{'key': 1, 'en': '太郎'}], lang='und')] == ['太郎']
    assert [h['en'] for h in match_entries(['Die Straße von WEISS!'], [{'key': 1, 'en': 'Weiß'}], lang='de')] == ['Weiß']
    assert [h['en'] for h in match_entries(['Hallo Weiß!'], [{'key': 1, 'en': 'WEISS'}], lang='de')] == ['WEISS']

    # M3：中文 3 字姓名末字（张志刚 / 王建正）不误绑，但 张三家 / 张三赢了 不静默丢弃
    assert _nt([('张志', '张志')], 'zh').source('张志刚来了。') == ''
    assert _nt([('王建', '王建')], 'zh').source('王建正走了。') == ''
    assert _nt([('张三', '张三')], 'zh').analyze('今天我们去张三家。')['occurrences'] != []
    assert _nt([('张三', '张三')], 'zh').analyze('张三赢了。')['occurrences'] != []

    # M3：泰语高频人名构词（สมคิด / สมรัก）不误自动绑定短名 สม
    assert _nt([('สม', '颂')], 'th').source('สมคิดมาแล้ว') == ''
    assert _nt([('สม', '颂')], 'th').source('วันนี้สมรักมาแล้ว') == ''

    # M3：lexicon 跨 analyze / prompt_match / _replace 一致
    t_lex = _nt([('张三', '张三'), ('张三来', '张三来')], 'zh')
    an_lex = t_lex.analyze('昨天张三来家里了')
    assert [o['text'] for o in an_lex['occurrences']] == ['张三来']
    pm_lex = match_entries(['昨天张三来家里了'], [{'key': 1, 'en': '张三'}, {'key': 2, 'en': '张三来'}], lang='zh')
    assert [h['en'] for h in pm_lex] == ['张三来']

    # L2：德语屈折称谓 Herrn Wolf
    assert _nt([('Wolf', '沃尔夫')], 'de').source('Ich sah Herrn Wolf.') == 'Ich sah Herrn @@RTN1@@.'

    # L2：泰语 tokenize 遵守扩展字素簇边界，不切开组合声调/元音
    tok_th = tokenize('น้ำสมชาย', 'th', lexicon=['สมชาย'])
    assert [tk.text for tk in tok_th.tokens] == ['น้ำ', 'สมชาย']

    # L2：单句自动识别明确区分检测结果与规则结果
    assert _nt([('Иван', '伊万')], mode='auto').analyze('Я видел Ивана вчера.')['lang'] in ('ru', 'und')
    assert _nt([('Ahmet', '艾哈迈德')], mode='auto').analyze('Ahmet’in kitabı.')['lang'] in ('tr', 'und')
    assert _nt([('Wolf', '沃尔夫')], mode='auto').analyze('Der Wolf lebt im Wald.')['lang'] in ('de', 'und')
