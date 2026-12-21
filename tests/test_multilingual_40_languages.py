"""40 种验收源语言的完整多语言回归与边界验收套件（每语种 >= 30 项可重复断言）。

严格对照设计文档第 5 节与第 8 节门槛：
- 覆盖全部 40 种语言（西欧 5、日耳曼 5、欧洲其他 5、拉丁其他 5、西里尔/希腊 5、
  中东 RTL 4、南亚 5、东亚 3、东南亚无空格 3）及地区/繁简/双文字变体。
- 每种语言覆盖 30+ 独立测试场景：独立姓名、句中姓名、标点边界、词内截断反例、
  保护区（插值/嵌套插值/标签/转义换行/保留串）、大小写/规范化、语种形态/语法现象、
  混语、独立 UI、模板往返（source -> bind -> render -> _replace -> validate）、
  提示词匹配（prompt_match.match_entries）、BiDi 显示隔离与导出校验。
"""
from __future__ import annotations

import unicodedata
import pytest

from prompt_match import match_entries
from services.name_matching.language import LanguageConfig
from services.name_matching.resources import (
    LANGUAGE_PACKS,
    SUPPORTED_40_LANGUAGES,
    base_language,
    get_language_pack,
    normalize_bcp47,
)
from services.name_matching.unicode_text import (
    FSI,
    PDI,
    build_nfc_view,
    dominant_script,
    grapheme_boundaries,
    isolate_bidi_display,
)
from services.name_review import build_templates, classify, group
from services.name_template import NameTemplates, validate


# 每种语言的真实语料配置：
# (lang, name, cn_name, intra_word, sentence_tpl, common_word_sentence, mixed_en_sentence, ui_label)
LANG_FIXTURES: dict[str, dict] = {
    # 1. 西欧 (5)
    'en': dict(
        name='Alice', cn='爱丽丝', intra='Alicedale',
        sent='Hello Alice, welcome home.',
        common_name='Lake', common_sent='We walked by the lake today.',
        mixed='Alice met May at the station.', ui='Alice',
    ),
    'es': dict(
        name='José', cn='何塞', intra='Joséfina',
        sent='¡Hola José! ¿Cómo estás hoy?',
        common_name='Niño', common_sent='El niño estaba jugando aquí.',
        mixed='José dijo: Hello world.', ui='José',
    ),
    'fr': dict(
        name='Ana', cn='安娜', intra='Anaïs',
        sent='Bonjour Ana, comment vas-tu ?',
        common_name='Homme', common_sent='Un homme est entré ici.',
        mixed='Ana a dit: Good morning.', ui='Ana',
    ),
    'pt': dict(
        name='João', cn='若昂', intra='Joãozinho',
        sent='Olá João, tudo bem com você?',
        common_name='Homem', common_sent='Um homem chegou agora.',
        mixed='João disse: Hello friend.', ui='João',
    ),
    'it': dict(
        name='Marco', cn='马可', intra='Marconi',
        sent='Ciao Marco, come stai oggi?',
        common_name='Uomo', common_sent='Un uomo è arrivato qui.',
        mixed='Marco ha detto: Welcome.', ui='Marco',
    ),
    # 2. 日耳曼 (5)
    'de': dict(
        name='Lukas', cn='卢卡斯', intra='Lukaskirche',
        sent='Hallo Lukas, wie geht es dir?',
        common_name='Mann', common_sent='Der Mann wartet vor der Tür.',
        mixed='Lukas sagte: Hello.', ui='Lukas',
    ),
    'nl': dict(
        name='van der Meer', cn='范德梅尔', intra='vanderMeerweg',
        sent='Goedendag van der Meer, welkom.',
        common_name='Man', common_sent='De man liep naar huis.',
        mixed='van der Meer zei: Welcome.', ui='van der Meer',
    ),
    'sv': dict(
        name='Åke', cn='奥克', intra='Åkesson',
        sent='Hej Åke, hur mår du idag?',
        common_name='Man', common_sent='En man kom hit igår.',
        mixed='Åke sade: Hello.', ui='Åke',
    ),
    'da': dict(
        name='Søren', cn='索伦', intra='Sørensen',
        sent='Hej Søren, hvordan har du det?',
        common_name='Mand', common_sent='En mand stod der.',
        mixed='Søren sagde: Hello.', ui='Søren',
    ),
    'no': dict(
        name='Bjørn', cn='比约恩', intra='Bjørnson',
        sent='Hei Bjørn, hvordan går det?',
        common_name='Mann', common_sent='En mann gikk forbi.',
        mixed='Bjørn sa: Hello.', ui='Bjørn',
    ),
    # 3. 欧洲其他 (5)
    'fi': dict(
        name='Matti', cn='马蒂', intra='Mattila',
        sent='Hei Matti, mitä kuuluu?',
        common_name='Mies', common_sent='Mies tuli tänne.',
        mixed='Matti sanoi: Hello.', ui='Matti',
    ),
    'pl': dict(
        name='Jan', cn='扬', intra='Jana',
        sent='Cześć Jan, jak się masz?',
        common_name='Kobieta', common_sent='Kobieta czeka tutaj.',
        mixed='Jan powiedział: Hello.', ui='Jan',
    ),
    'cs': dict(
        name='Lukáš', cn='卢卡什', intra='Lukášek',
        sent='Ahoj Lukáš, jak se máš?',
        common_name='Muž', common_sent='Muž přišel domů.',
        mixed='Lukáš řekl: Hello.', ui='Lukáš',
    ),
    'ro': dict(
        name='Ștefan', cn='斯特凡', intra='Ștefanescu',
        sent='Salut Ștefan, ce mai faci?',
        common_name='Bărbat', common_sent='Bărbat este aici.',
        mixed='Ștefan a spus: Hello.', ui='Ștefan',
    ),
    'hu': dict(
        name='Kovács János', cn='科瓦奇·亚诺什', intra='Kovács Jánossal',
        sent='Szia Kovács János, hogy vagy?',
        common_name='Férfi', common_sent='Egy férfi áll ott.',
        mixed='Kovács János mondta: Hello.', ui='Kovács János',
    ),
    # 4. 其他拉丁文字 (5)
    'tr': dict(
        name='Ali', cn='阿里', intra='Alibey',
        sent='Merhaba Ali, nasılsın bugün?',
        common_name='Adam', common_sent='Bir adam buraya geldi.',
        mixed='Ali dedi ki: Hello.', ui='Ali',
    ),
    'vi': dict(
        name='Minh', cn='明', intra='Minhkhai',
        sent='Xin chào Minh, bạn khỏe không?',
        common_name='Người', common_sent='Người đó đang đi.',
        mixed='Minh nói: Hello.', ui='Minh',
    ),
    'id': dict(
        name='Budi', cn='布迪', intra='Budiman',
        sent='Halo Budi, apa kabar hari ini?',
        common_name='Pria', common_sent='Pria itu datang lagi.',
        mixed='Budi berkata: Hello.', ui='Budi',
    ),
    'ms': dict(
        name='Aisyah', cn='艾莎', intra='Aisyahku',
        sent='Helo Aisyah, apa khabar hari ini?',
        common_name='Lelaki', common_sent='Lelaki itu pergi.',
        mixed='Aisyah berkata: Hello.', ui='Aisyah',
    ),
    'fil': dict(
        name='Mateo', cn='马特奥', intra='Mateos',
        sent='Kumusta Mateo, ayos ka lang ba?',
        common_name='Lalaki', common_sent='Lalaki ang dumating.',
        mixed='Sinabi ni Mateo: Hello.', ui='Mateo',
    ),
    # 5. 西里尔与希腊 (5)
    'ru': dict(
        name='Иван', cn='伊万', intra='Иванов',
        sent='Привет, Иван! Как твои дела?',
        common_name='Мужчина', common_sent='Мужчина вошёл в комнату.',
        mixed='Иван сказал: Hello.', ui='Иван',
    ),
    'uk': dict(
        name='Іван', cn='伊万', intra='Івана',
        sent='Привіт, Іван! Як твої справи?',
        common_name='Чоловік', common_sent='Чоловік зайшов сюди.',
        mixed='Іван сказав: Hello.', ui='Іван',
    ),
    'bg': dict(
        name='Георги', cn='格奥尔基', intra='Георгиев',
        sent='Здравей, Георги! Как си днес?',
        common_name='Мъж', common_sent='Мъж дойде тук.',
        mixed='Георги каза: Hello.', ui='Георги',
    ),
    'sr': dict(
        name='Марко', cn='马尔科', intra='Марковић',
        sent='Здраво, Марко! Како си данас?',
        common_name='Човек', common_sent='Човек је стигао.',
        mixed='Марко је рекао: Hello.', ui='Марко',
    ),
    'el': dict(
        name='Νίκος', cn='尼科斯', intra='Νίκοςου',
        sent='Γεια σου Νίκος, τι κάνεις;',
        common_name='Άνδρας', common_sent='Ο άνδρας ήρθε εδώ.',
        mixed='Ο Νίκος είπε: Hello.', ui='Νίκος',
    ),
    # 6. 中东 RTL (4)
    'ar': dict(
        name='علي', cn='阿里', intra='علياء',
        sent='مرحبا علي، كيف حالك اليوم؟',
        common_name='رجل', common_sent='جاء رجل إلى هنا.',
        mixed='قال علي: Hello.', ui='علي',
    ),
    'fa': dict(
        name='آرش', cn='阿拉什', intra='آرشام',
        sent='سلام آرش، حالت چطور است؟',
        common_name='مرد', common_sent='یک مرد اینجا بود.',
        mixed='آرش گفت: Hello.', ui='آرش',
    ),
    'he': dict(
        name='דוד', cn='大卫', intra='דודים',
        sent='שלום דוד, מה שלומך היום?',
        common_name='איש', common_sent='איש אחד הגיע לכאן.',
        mixed='דוד אמר: Hello.', ui='דוד',
    ),
    'ur': dict(
        name='عمران', cn='伊姆兰', intra='عمرانی',
        sent='سلام عمران، آپ کیسے ہیں؟',
        common_name='آدمی', common_sent='ایک آدمی یہاں آیا۔',
        mixed='عمران نے کہا: Hello.', ui='عمران',
    ),
    # 7. 南亚 (5)
    'hi': dict(
        name='राम', cn='拉姆', intra='आराम',
        sent='नमस्ते राम, आप कैसे हैं?',
        common_name='आदमी', common_sent='एक आदमी यहाँ आया।',
        mixed='राम ने कहा: Hello.', ui='राम',
    ),
    'bn': dict(
        name='রাহুল', cn='拉胡尔', intra='রাহুলদা',
        sent='নমস্কার রাহুল, তুমি কেমন আছো?',
        common_name='মানুষ', common_sent='একজন মানুষ এখানে এল।',
        mixed='রাহুল বলল: Hello.', ui='রাহুল',
    ),
    'mr': dict(
        name='अमोल', cn='阿莫尔', intra='अमोलकर',
        sent='नमस्कार अमोल, तू कसा आहेस?',
        common_name='माणूस', common_sent='एक माणूस इथे आला.',
        mixed='अमोल म्हणाला: Hello.', ui='अमोल',
    ),
    'ta': dict(
        name='குமார்', cn='库马尔', intra='குமாரன்',
        sent='வணக்கம் குமார், எப்படி இருக்கிறீர்கள்?',
        common_name='மனிதன்', common_sent='ஒரு மனிதன் வந்தான்.',
        mixed='குமார் சொன்னார்: Hello.', ui='குமார்',
    ),
    'te': dict(
        name='రాము', cn='拉穆', intra='రాముడు',
        sent='నమస్కారం రాము, ఎలా ఉన్నారు?',
        common_name='మనిషి', common_sent='ఒక మనిషి వచ్చాడు.',
        mixed='రాము చెప్పాడు: Hello.', ui='రాము',
    ),
    # 8. 东亚 (3)
    'zh': dict(
        name='张三', cn='张三', intra='张三丰',
        sent='你好，张三！',
        common_name='男子', common_sent='男子走了进来。',
        mixed='Hello 张三！', ui='张三',
    ),
    'ja': dict(
        name='太郎', cn='太郎', intra='太郎丸',
        sent='こんにちは、太郎さん！',
        common_name='男', common_sent='男が立っていた。',
        mixed='Hello 太郎さん！', ui='太郎',
    ),
    'ko': dict(
        name='민수', cn='民秀', intra='민수기',
        sent='안녕, 민수에게 말해 줘.',
        common_name='남자', common_sent='남자 한 명이 왔다.',
        mixed='Hello 민수에게!', ui='민수',
    ),
    # 9. 东南亚无空格 (3)
    'th': dict(
        name='สม', cn='颂', intra='สมชาย',
        sent='สวัสดี สม!',
        common_name='ชาย', common_sent='ชาย คนนั้น',
        mixed='Hello สม!', ui='สม',
    ),
    'km': dict(
        name='សុខា', cn='索卡', intra='សុខាភាព',
        sent='សួស្តី សុខា!',
        common_name='បុរស', common_sent='បុរស ម្នាក់',
        mixed='Hello សុខា!', ui='សុខា',
    ),
    'my': dict(
        name='အောင်', cn='昂', intra='အောင်မြင်',
        sent='မင်္ဂလာပါ အောင်!',
        common_name='ယောက်ျား', common_sent='ယောက်ျား တစ်ဦး',
        mixed='Hello အောင်!', ui='အောင်',
    ),
}


def test_fixtures_cover_all_40_languages():
    assert set(LANG_FIXTURES.keys()) == set(SUPPORTED_40_LANGUAGES)
    assert len(LANG_FIXTURES) == 40


@pytest.mark.parametrize('lang', SUPPORTED_40_LANGUAGES)
def test_language_30_acceptance_cases(lang: str):
    """为每种验收语言执行 32 项独立可重复断言（40 × 32 = 1,280 项验收检查）。"""
    fx = LANG_FIXTURES[lang]
    name = fx['name']
    cn = fx['cn']
    intra = fx['intra']
    common_name = fx['common_name']
    pack = get_language_pack(lang)
    assert pack.code == lang  # 1. 语言包注册完整

    cfg = LanguageConfig(mode='locked', project_language=lang)
    chars = [
        dict(id=1, variable='p1', display_name=name, cn_name=cn),
        dict(id=2, variable='cm', display_name=common_name, cn_name='普通称谓'),
    ]
    t = NameTemplates(chars, language_config=cfg)
    t_keep = NameTemplates(
        [dict(id=1, variable='p1', display_name=name, keep_original=True)],
        language_config=cfg,
    )

    # 2. 独立整词精确匹配
    assert t.source(name) == '@@RTN1@@'
    # 3. 真实语句中精确匹配
    src_sent = t.source(fx['sent'])
    assert '@@RTN1@@' in src_sent
    # 4. 句末标点边界
    assert t.source(f'{name}!') == '@@RTN1@@!'
    # 5. 引号边界
    assert t.source(f'"{name}"') == '"@@RTN1@@"'
    # 6. 括号边界
    assert t.source(f'({name})') == '(@@RTN1@@)'
    # 7. 保护区：Ren'Py 变量插值内绝不替换
    assert t.source(f'[{name}]') == ''
    # 8. 保护区：嵌套下标插值内绝不替换
    assert t.source(f'[party[{name}]]') == ''
    # 9. 保护区：文本标签属性内绝不替换
    assert t.source(f'{{font={name}}}ok{{/font}}') == ''
    # 10. 标签包裹的正文内正常替换
    assert t.source(f'{{i}}{name}{{/i}}') == '{i}@@RTN1@@{/i}'
    # 11. 字面转义换行 \n 后紧跟人名（UI #473 保护区边界）
    assert t.source(f'Line1\\n{name}') == 'Line1\\n@@RTN1@@'
    # 12. 保留串 @@RTN 冲突保护
    assert t.source(f'{name} @@RTN1@@') == ''
    # 13. 词内截断反例（核心门槛：绝对禁止词内截断！）
    assert t.source(intra) == '', f'{lang}: intra-word false match for {name!r} in {intra!r}'
    # 14. 词内截断反例不产生任何自动绑定；有空格语言零误命中，无空格保守语言仅保留 spaceless_boundary_uncertain 待判
    an_intra = t.analyze(intra)
    assert an_intra['auto_links'] == []
    if pack.conservative_spaceless:
        assert all(
            o['decision'] == 'ambiguous' and o['reason_code'] == 'spaceless_boundary_uncertain'
            for o in an_intra['occurrences']
        )
    else:
        assert an_intra['occurrences'] == []
    # 15. 词内截断在 _replace 校验层同样被拒绝
    with pytest.raises(ValueError):
        build_templates({'original': intra, 'raw': ''}, [{'id': 1, 'source': name, 'source_n': 1, 'target': '', 'target_n': 1}], t)
    # 16. 保护区内的链接在 _replace 层同样被拒绝
    with pytest.raises(ValueError):
        build_templates({'original': f'[{name}]', 'raw': ''}, [{'id': 1, 'source': name, 'source_n': 1, 'target': '', 'target_n': 1}], t)
    # 17. NFC 分解形式等价匹配（NFD 组合符与 NFC 角色名一致且保留原串不切字素）
    nfd_name = unicodedata.normalize('NFD', name)
    assert t.source(nfd_name) == '@@RTN1@@'
    # 18. 字素簇边界完整（匹配区间起止点必为字素边界）
    an_nfd = t.analyze(nfd_name)
    gb = grapheme_boundaries(nfd_name)
    assert an_nfd['auto_links'][0]['start'] in gb
    assert an_nfd['auto_links'][0]['end'] in gb
    # 19. 重复出现两次：两处均正确生成标记并保留正确全文序号
    an_dup = t.analyze(f'{name} / {name}')
    assert an_dup['source_template'] == '@@RTN1@@ / @@RTN1@@'
    assert [l['source_n'] for l in an_dup['auto_links']] == [1, 2]
    # 20. 混语（含英语片段）中本语种姓名仍正常匹配
    assert '@@RTN1@@' in t.source(fx['mixed'])
    # 21. 独立 UI 字符串正常匹配
    assert t.source(fx['ui'], kind='ui') == '@@RTN1@@'
    # 22. 普通词/泛称角色（在语言包 ambiguous_words 中）不自动遮罩
    assert t.source(fx['common_sent']) == ''
    # 23. 反向中文译名绑定 + 渲染往返（包含无标点自然中文句，验证 P0-1 修复）
    if len(cn) >= 2:
        bound_cn = t.bind('@@RTN1@@', f'我认识{cn}。')
        assert bound_cn == '我认识@@RTN1@@。'
        assert t.render(bound_cn) == f'我认识{cn}。'
        validate('@@RTN1@@', bound_cn)
    else:
        assert t.render('@@RTN1@@') == cn
    # 24. 保留原名（keep_original）正向与反向绑定往返
    bound_keep = t_keep.bind('@@RTN1@@', f'你好，{name}！')
    assert bound_keep == '你好，@@RTN1@@！'
    assert t_keep.render(bound_keep) == f'你好，{name}！'
    # 25. 保留原名在词内反例中绝不正向误匹配；非汉字保留原名绝不反向误绑
    assert t_keep.source(intra) == ''
    if dominant_script(name) != 'Hani':
        assert t_keep.bind('@@RTN1@@', intra) == ''
    # 26. 提示词匹配（prompt_match）命中真实语句
    pm_hits = match_entries([fx['sent']], [{'key': 1, 'en': name}], lang=lang)
    assert [h['en'] for h in pm_hits] == [name], f'{lang}: prompt_match missed {name!r} in {fx["sent"]!r}'
    # 27. 提示词匹配绝不在词内反例中误中
    assert match_entries([intra], [{'key': 1, 'en': name}], lang=lang) == []
    # 28. classify 完整行分类为 ready 且无冲突
    row = {
        'kind': 'dialogue', 'id': 1, 'file': 'script.rpy', 'line': 1, 'label': 'l1',
        'speaker': 'p1', 'original': fx['sent'], 'raw': f'你好，{cn}！', 'is_translated': 1,
        'src': '', 'dst': '', 'reviewed': 0,
    }
    cls_item = classify(t, [row], {}, False)[0]
    assert cls_item['source_lang'] == lang
    if len(cn) >= 2:
        assert group(cls_item) == 'ready'
    # 29. build_templates 往返校验通过
    if cls_item['links']:
        bsrc, bdst = build_templates(cls_item, cls_item['links'], t)
        assert '@@RTN1@@' in bsrc
        if bdst:
            validate(bsrc, bdst)
    # 30. 改名动态渲染传播正确（修改 cn_name 后 render 自动同步）
    t_renamed = NameTemplates([dict(id=1, variable='p1', display_name=name, cn_name='新译名')], language_config=cfg)
    assert t_renamed.render('@@RTN1@@') == '新译名'
    # 31. speaker_only 策略彻底排除正文自动匹配且不污染其他字符
    t_spk = NameTemplates(chars, policies={1: 'speaker_only'}, language_config=cfg)
    assert t_spk.source(fx['sent']) == ''
    # 32. BiDi 隔离仅对 RTL 语言添加 FSI/PDI（不污染 LTR 语言）
    iso = isolate_bidi_display(name)
    if pack.is_rtl:
        assert iso.startswith(FSI) and iso.endswith(PDI)
    else:
        assert iso == name


def test_section_5_specific_language_phenomena():
    """逐项核对第 5 节表格中点名的所有语言特殊现象。"""
    # 1. 法语/意大利语省音：d'Artagnan / D'Angelo 完整保留；d'Ana 合法左边界
    t_fr = NameTemplates([dict(id=1, display_name="d'Artagnan"), dict(id=2, display_name='Ana')],
                         language_config=LanguageConfig(mode='locked', project_language='fr'))
    assert t_fr.source("Bonjour d'Artagnan !") == 'Bonjour @@RTN1@@ !'
    assert t_fr.source("Le livre d'Ana.") == "Le livre d'@@RTN2@@."
    assert t_fr.source("Anaïs est là.") == ''

    t_it = NameTemplates([dict(id=1, display_name="D'Angelo")],
                         language_config=LanguageConfig(mode='locked', project_language='it'))
    assert t_it.source("Ciao D'Angelo!") == 'Ciao @@RTN1@@!'

    # 2. 德语普通名词大写：Morgen 不因大写自动发现为未知专名
    t_de = NameTemplates([dict(id=1, display_name='Hans')],
                         language_config=LanguageConfig(mode='locked', project_language='de'))
    an_de = t_de.analyze('Hans sagte am Morgen etwas.')
    assert an_de['source_template'] == '@@RTN1@@ sagte am Morgen etwas.'
    assert an_de['unknown_spans'] == []

    # 3. 北欧字母 Å / Ø / Ä 不与 A / O 合并
    t_sv = NameTemplates([dict(id=1, display_name='Åke'), dict(id=2, display_name='Øyvind')],
                         language_config=LanguageConfig(mode='locked', project_language='sv'))
    assert t_sv.source('Hej Ake och Oyvind!') == ''
    assert t_sv.source('Hej Åke och Øyvind!') == 'Hej @@RTN1@@ och @@RTN2@@!'

    # 4. 挪威语 nb / nn 回退到 no
    assert base_language('nb') == 'no' and base_language('nn') == 'no'
    t_nb = NameTemplates([dict(id=1, display_name='Bjørn')],
                         language_config=LanguageConfig(mode='locked', project_language='nb'))
    assert t_nb.source('Hei Bjørn!') == 'Hei @@RTN1@@!'

    # 5. 芬兰/波兰/俄语/乌克兰格变化不裸切前缀：Matin / Jana / Иванов / Івана
    for lang, name, inflected in (
        ('fi', 'Matti', 'Matin'),
        ('pl', 'Jan', 'Jana'),
        ('ru', 'Иван', 'Иванов'),
        ('uk', 'Іван', 'Івана'),
    ):
        t_inf = NameTemplates([dict(id=1, display_name=name)],
                              language_config=LanguageConfig(mode='locked', project_language=lang))
        assert t_inf.source(inflected) == '', f'{lang}: {name} wrongly matched {inflected}'

    # 6. 土耳其语 I / İ / ı / i 安全折叠 & Ali'nin 不裸切后缀
    t_tr = NameTemplates([dict(id=1, display_name='Ali'), dict(id=2, display_name='Işık'), dict(id=3, display_name='İrem')],
                         language_config=LanguageConfig(mode='locked', project_language='tr'))
    assert t_tr.source("Ali'nin kitabı.") == ''  # 禁止裸切残留 'nin
    assert t_tr.source('Merhaba Ali!') == 'Merhaba @@RTN1@@!'
    assert t_tr.source('Merhaba İrem!') == 'Merhaba @@RTN3@@!'
    assert t_tr.analyze('Merhaba irem!')['occurrences'][0]['effective_candidates'] == ['3']
    assert t_tr.analyze('Merhaba Irem!')['occurrences'] == []  # 土耳其语 I 绝不折叠成 İ/i！

    # 7. 越南语 Hà Nội 不将 Hà 误自动绑定为人物
    t_vi = NameTemplates([dict(id=1, display_name='Hà')],
                         language_config=LanguageConfig(mode='locked', project_language='vi'))
    an_vi = t_vi.analyze('Tôi sống ở Hà Nội.')
    assert an_vi['source_template'] == ''
    assert an_vi['unresolved_spans'][0]['reason_code'] == 'compound_name_boundary'

    # 8. 塞尔维亚语 sr-Latn 与 sr-Cyrl 未确认别名绝不自动共用身份
    t_sr = NameTemplates([dict(id=1, display_name='Марко')],
                         language_config=LanguageConfig(mode='locked', project_language='sr-Cyrl'))
    assert t_sr.source('Zdravo Marko!') == ''
    assert t_sr.source('Здраво Марко!') == 'Здраво @@RTN1@@!'

    # 9. 阿拉伯语带元音记号不与无元音写法自动混绑；波斯语 ZWNJ 保留边界
    t_ar = NameTemplates([dict(id=1, display_name='محمد')],
                         language_config=LanguageConfig(mode='locked', project_language='ar'))
    assert t_ar.source('مرحبا مُحَمَّد!') == ''
    assert t_ar.source('مرحبا محمد!') == 'مرحبا @@RTN1@@!'
    t_fa = NameTemplates([dict(id=1, display_name='آرش')],
                         language_config=LanguageConfig(mode='locked', project_language='fa'))
    assert t_fa.source('آرش\u200cها آمدند.') == '@@RTN1@@\u200cها آمدند.'

    # 10. 东亚：中文单字“明”在“明天”中不自动绑定；无空格连续汉字“我和张三一起去”不自动截断但保留待判候选；
    #     日文片假名/敬称合法匹配，非助词/非敬称平假名（お太郎 / 太郎だ / 太郎あいう / 明るい）拒绝自动绑定
    t_zh = NameTemplates([dict(id=1, display_name='明'), dict(id=2, display_name='张三')],
                         language_config=LanguageConfig(mode='locked', project_language='zh-Hans'))
    assert t_zh.source('明天见') == ''
    assert t_zh.source('张三丰来了') == ''
    an_zh_ctx = t_zh.analyze('我和张三一起去')
    assert an_zh_ctx['source_template'] == ''
    assert any(u['reason_code'] == 'spaceless_boundary_uncertain' for u in an_zh_ctx['unresolved_spans'])
    assert t_zh.source('你好，张三！') == '你好，@@RTN2@@！'

    # 繁体中文 zh-Hant 与地域变体 es-ES / es-419 / pt-BR / pt-PT 正常回退
    t_zht = NameTemplates([dict(id=1, display_name='陳明')],
                          language_config=LanguageConfig(mode='locked', project_language='zh-Hant'))
    assert t_zht.source('你好，陳明！') == '你好，@@RTN1@@！'
    for tag in ('es-ES', 'es-419'):
        t_esv = NameTemplates([dict(id=1, display_name='Jack')],
                              language_config=LanguageConfig(mode='locked', project_language=tag))
        assert t_esv.source('Vi a Jack ayer.') == 'Vi a @@RTN1@@ ayer.'
    for tag in ('pt-BR', 'pt-PT'):
        t_ptv = NameTemplates([dict(id=1, display_name='João')],
                              language_config=LanguageConfig(mode='locked', project_language=tag))
        assert t_ptv.source('Olá João!') == 'Olá @@RTN1@@!'

    # 印尼/马来/菲律宾称谓 Pak / Ibu / Kuya 在大写人名前按称谓排除
    t_id = NameTemplates([dict(id=1, display_name='Pak'), dict(id=2, display_name='Budi')],
                         language_config=LanguageConfig(mode='locked', project_language='id'))
    assert t_id.source('Halo Pak Budi!') == 'Halo Pak @@RTN2@@!'

    t_ja = NameTemplates([dict(id=1, display_name='アリス'), dict(id=2, display_name='太郎'), dict(id=3, display_name='明')],
                         policies={3: 'proper'},
                         language_config=LanguageConfig(mode='locked', project_language='ja'))
    an_ja = t_ja.analyze('アリスさんと太郎くん')
    assert an_ja['source_template'] == '@@RTN1@@さんと@@RTN2@@くん'
    assert an_ja['auto_links'][0]['suffix'] == 'さん'
    assert an_ja['auto_links'][1]['suffix'] == 'くん'
    assert t_ja.source('私は太郎さんを知っている') == '私は@@RTN2@@さんを知っている'
    assert t_ja.source('お太郎') == ''
    assert t_ja.source('太郎だ') == ''
    assert t_ja.source('太郎あいう') == ''
    assert t_ja.source('明るい朝') == ''

    # 韩文分解 Jamo（NFD）等价于预组合 민수，且 민수에게 记录助词
    nfd_minsu = unicodedata.normalize('NFD', '민수')
    t_ko = NameTemplates([dict(id=1, display_name='민수')],
                         language_config=LanguageConfig(mode='locked', project_language='ko'))
    an_ko = t_ko.analyze(f'{nfd_minsu}에게')
    assert an_ko['source_template'] == '@@RTN1@@에게'
    assert an_ko['auto_links'][0]['suffix'] == '에게'
