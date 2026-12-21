"""离线零 Token 源语言识别、BCP 47 规范化与作用域优先级测试（覆盖 40 种验收语种）。"""
import pytest

from services.name_matching.language import (
    LanguageConfig,
    detect_language,
    detect_local_sentence_language,
    detect_project_language_profiles,
)
from services.name_matching.resources import (
    SUPPORTED_40_LANGUAGES,
    base_language,
    get_language_pack,
    list_supported_languages,
    normalize_bcp47,
)


def test_40_languages_catalog_complete():
    assert len(SUPPORTED_40_LANGUAGES) == 40
    catalog = list_supported_languages()
    assert len(catalog) == 40
    codes = {c['code'] for c in catalog}
    assert codes == set(SUPPORTED_40_LANGUAGES)


def test_bcp47_normalization_and_no_cross_script_inheritance():
    assert normalize_bcp47('es_419') == 'es-419'
    assert normalize_bcp47('pt_br') == 'pt-BR'
    assert normalize_bcp47('zh_cn') == 'zh-Hans'
    assert normalize_bcp47('zh_tw') == 'zh-Hant'
    assert normalize_bcp47('sr_cyrl') == 'sr-Cyrl'
    assert normalize_bcp47('sr_latn') == 'sr-Latn'
    assert normalize_bcp47('auto') == 'und'
    assert normalize_bcp47('') == 'und'
    # nb / nn 回退到 no
    assert base_language('nb') == 'no'
    assert base_language('nn') == 'no'
    # 严禁跨文字系统继承规则（例如西里尔文本不继承拉丁语包，sr-Latn 不得用于 Cyrl 文本）
    assert get_language_pack('es', text_script='Cyrl').code == 'und'
    assert get_language_pack('ru', text_script='Latn').code == 'und'
    assert get_language_pack('sr-Latn', text_script='Cyrl').code == 'und'
    assert get_language_pack('sr-Cyrl', text_script='Latn').code == 'und'
    assert get_language_pack('sr-Cyrl', text_script='Cyrl').code == 'sr'
    assert get_language_pack('sr-Latn', text_script='Latn').code == 'sr'


# 40 种验收语言的典型句离线识别验证
LANGUAGE_DETECTION_SAMPLES: list[tuple[str, list[str]]] = [
    ('en', ['The weather is very nice today, and we should go home.', 'Have you seen what they were doing there?']),
    ('es', ['¡Hola! ¿Cómo estás? No sé por qué pero tengo mucha hambre.', 'El niño y la mujer están aquí ahora.']),
    ('fr', ['Bonjour, comment allez-vous ? Je ne sais pas où ils sont.', 'Nous avons très bien mangé avec cette famille.']),
    ('pt', ['Olá, muito obrigado! Não sei onde vocês estão agora.', 'Isso não está muito bom para nós também.']),
    ('it', ['Ciao, grazie mille! Non so perché siamo ancora qui ora.', 'Questo libro è molto bello ma non ho tempo.']),
    ('de', ['Hallo, ich weiß nicht warum wir hier sind, aber das ist sehr gut.', 'Die Straße ist heute sehr groß und ruhig.']),
    ('nl', ['Ik weet niet waarom wij hier zijn maar het is voor mij heel goed.', 'Zij hebben dat boek ook naar haar huis gebracht.']),
    ('sv', ['Hej, jag vet inte varför vi är här men det är mycket bra.', 'Hon och han har alltid varit här också.']),
    ('da', ['Hej, jeg ved ikke hvorfor vi er her men det er meget godt.', 'Hun og han har ikke været der før nu.']),
    ('no', ['Hei, jeg vet ikke hvorfor vi er her men det er mye bra.', 'Hvordan har dere det nå i dag også?']),
    ('fi', ['Hei, kiitos paljon! Minä en tiedä miksi hän oli täällä vielä.', 'Tämä on todella hyvä mutta nyt me menemme.']),
    ('pl', ['Cześć, dziękuję bardzo! Nie wiem dlaczego oni są teraz tutaj.', 'To jest bardzo dobre, ale nie mamy czasu.']),
    ('cs', ['Ahoj, děkuji moc! Nevím proč jsme teď tady, ale je to dobré.', 'Když byl doma, všechno bylo velmi klidné.']),
    ('ro', ['Salut, mulțumesc mult! Nu știu de ce suntem aici acum.', 'Această carte este foarte bună pentru noi.']),
    ('hu', ['Szia, köszönöm szépen! Nem tudom miért vagyunk most itt.', 'Ez nagyon jó, de még nincs időnk erre.']),
    ('tr', ['Merhaba, teşekkürler! Şimdi burada ne yapıyoruz bilmiyorum ama çok güzel.', 'Ben ve sen bugün çok iyi bir gün geçirdik.']),
    ('vi', ['Xin chào, cảm ơn bạn rất nhiều! Tôi không biết tại sao chúng ta ở đây.', 'Anh ấy đang rất vui nhưng không nói gì cả.']),
    ('id', ['Halo, terima kasih banyak! Aku tidak tahu mengapa kita ada di sini.', 'Dia sudah bisa pergi tapi tidak mau sekarang.']),
    ('ms', ['Saya tidak tahu mengapa awak ada di sini kerana dia ialah kawan saya.', 'Mereka telah pergi daripada rumah itu apabila hujan.']),
    ('fil', ['Kumusta po, salamat talaga! Hindi ko alam kung bakit tayo nandito ngayon.', 'Siya ay mabait pero hindi siya sasama sa amin.']),
    ('ru', ['Привет, спасибо большое! Я не знаю, почему мы сейчас здесь.', 'Она была очень рада, но теперь уже поздно.']),
    ('uk', ['Привіт, дякую дуже! Я не знаю, чому ми зараз тут і що це є.', 'Вона була дуже рада, її друзі також прийшли.']),
    ('bg', ['Здравей, благодаря много! Не знам защо сме тук сега, това е добре.', 'Аз съм много доволен, защото тези хора са добри.']),
    ('sr', ['Здраво, хвала пуно! Не знам зашто смо овде сада, али ово је добро.', 'Он и она су дошли са нама данас.']),
    ('el', ['Γεια σου, ευχαριστώ πολύ! Δεν ξέρω γιατί είμαστε εδώ τώρα.', 'Αυτός και αυτή είναι πολύ καλά σήμερα.']),
    ('ar', ['مرحبا، شكرا جزيلا! أنا لا أعرف لماذا نحن هنا الآن.', 'هذا الكتاب جميل جدا ولكن ليس لدينا وقت.']),
    ('fa', ['سلام، ممنون! من نمی‌دانم چرا ما الان اینجا هستیم اما خیلی خوب است.', 'این کتاب برای من و تو خیلی جالب بود.']),
    ('he', ['שלום, תודה רבה! אני לא יודע למה אנחנו כאן עכשיו.', 'זה היה מאוד טוב אבל אין לנו זמן.']),
    ('ur', ['سلام، شکریہ! میں نہیں جانتا کہ ہم اب یہاں کیوں ہیں لیکن یہ بہت اچھا ہے۔', 'وہ اور میں آج گھر جا رہے ہیں۔']),
    ('hi', ['नमस्ते, धन्यवाद! मुझे नहीं पता कि हम अभी यहाँ क्यों हैं लेकिन यह बहुत अच्छा है।', 'वह और मैं आज घर जा रहे हैं।']),
    ('bn', ['নমস্কার, ধন্যবাদ! আমি জানি না আমরা এখন এখানে কেন আছি কিন্তু এটি খুব ভালো।', 'সে এবং আমি আজ বাড়ি যাচ্ছি।']),
    ('mr', ['नमस्कार, धन्यवाद! मला माहित नाही की आपण आता इथे का आहोत पण हे खूप छान आहे।', 'माझ्या आणि तुझ्या घरी सर्वजण आहेत.']),
    ('ta', ['வணக்கம், நன்றி! நாம் இப்போது இங்கே ஏன் இருக்கிறோம் என்று எனக்கு தெரியாது.', 'அவர் மிகவும் நல்ல மனிதர் ஆனால் நேரம் இல்லை.']),
    ('te', ['నమస్కారం, ధన్యవాదాలు! మనం ఇప్పుడు ఇక్కడ ఎందుకు ఉన్నామో నాకు తెలియదు.', 'అతను చాలా మంచివాడు కానీ సమయం లేదు.']),
    ('zh', ['你好，非常感谢！我不知道我们为什么现在在这里，但是这很好。', '他们都已经准备好了。']),
    ('ja', ['こんにちは、ありがとうございます！わたしは今ここにいる理由がわかりません。', 'それはとても良いことですね。']),
    ('ko', ['안녕하세요, 감사합니다! 나는 우리가 지금 여기 왜 있는지 모르겠어요.', '하지만 이것은 정말 좋은 생각이에요.']),
    ('th', ['สวัสดีครับ ขอบคุณมาก ฉันไม่รู้ว่าทำไมเราถึงอยู่ที่นี่ตอนนี้ แต่มันดีมาก', 'เขาและเธอเป็นเพื่อนที่ดีมาก']),
    ('km', ['សួស្តី អរគុណច្រើន ខ្ញុំមិនដឹងថាហេតុអ្វីយើងនៅទីនេះទេ ប៉ុន្តែវាល្អណាស់', 'គាត់និងនាងជាមិត្តល្អ']),
    ('my', ['မင်္ဂလာပါ ကျေးဇူးတင်ပါတယ် ကျွန်တော်တို့ ဒီမှာ ဘာကြောင့် ရှိနေလဲ မသိဘူး', 'သူနဲ့ သူမက မိတ်ဆွေကောင်းတွေပါ']),
]


@pytest.mark.parametrize('expected_base,samples', LANGUAGE_DETECTION_SAMPLES)
def test_offline_detect_all_40_languages(expected_base, samples):
    res = detect_language(samples)
    assert base_language(res.language) == expected_base, f'{expected_base} got {res.to_dict()}'
    assert res.confidence in ('high', 'medium')


def test_name_does_not_override_sentence_language_and_bucketing():
    rows = [
        {'kind': 'dialogue', 'file': 'game/Dia 1.rpy', 'original': '¡Hola Jack! ¿Dónde está el niño hoy?'},
        {'kind': 'dialogue', 'file': 'game/Dia 1.rpy', 'original': 'Jack llegó temprano porque tenía hambre.'},
        {'kind': 'dialogue', 'file': 'game/Dia 2.rpy', 'original': 'No sé qué hacer con toda esta ansiedad.'},
        {'kind': 'ui', 'file': 'renpy/common/00action_file.rpy', 'original': 'Are you sure you want to load this save?'},
        {'kind': 'ui', 'file': 'renpy/common/00action_file.rpy', 'original': 'The game has been saved successfully.'},
    ]
    det = detect_project_language_profiles(rows, known_names=['Jack'])
    assert det['project']['language'] == 'es'
    assert det['dialogue']['language'] == 'es'
    assert det['engine_ui']['language'] == 'en'
    assert '西班牙语' in det['summary']
    assert '英语' in det['summary']


def test_language_resolution_priority_chain():
    cfg = LanguageConfig(
        mode='locked',
        project_language='es',
        engine_ui_language='en',
        file_overrides={'scripts/en_bonus.rpy': 'en'},
        scene_overrides={'french_scene': 'fr'},
        row_overrides={'dialogue-99': 'ja'},
    )
    # 1) 单行覆盖最高
    lang, src = cfg.resolve('Hola amigo', file_path='scripts/en_bonus.rpy', label='french_scene', row_key='dialogue-99')
    assert lang == 'ja' and src == 'row_override'
    # 2) 文件覆盖高于场景与项目
    lang, src = cfg.resolve('Hola amigo', file_path='game/scripts/en_bonus.rpy', label='french_scene', row_key='dialogue-1')
    assert lang == 'en' and src == 'file_override'
    # 3) 场景覆盖高于项目
    lang, src = cfg.resolve('Bonjour', file_path='game/Dia 1.rpy', label='french_scene', row_key='dialogue-2')
    assert lang == 'fr' and src == 'scene_override'
    # 4) 引擎公共 UI
    lang, src = cfg.resolve('Save game', kind='ui', file_path='renpy/common/00gui.rpy')
    assert lang == 'en' and src == 'engine_common_ui'
    # 5) 锁定项目语言
    lang, src = cfg.resolve('en casa de Jack', file_path='game/Dia 1.rpy')
    assert lang == 'es' and src == 'project_locked'
    # 6) 西语文件内局部英文习语（auto 模式下检测局部英语，但绝不把西语/法语/葡语/意语/德语中的 a/an 误判为英语）
    auto_cfg = LanguageConfig(mode='auto', project_language='es', auto_file_profiles={'bonus/fr_bonus.rpy': 'fr'})
    lang, src = auto_cfg.resolve('May I go?', file_path='game/Dia 1.rpy')
    assert lang == 'en' and src.startswith('local_english')
    for es_sent in (
        '¿Has visto a May?',
        'Vi a Jack ayer.',
        'Llamé a Jack.',
        'Voy a ver a Jack.',
        'Vi a May en la calle.',
        'A ver, Jack.',
        'Vamos a hablar con Jack.',
    ):
        l_es, _ = auto_cfg.resolve(es_sent, file_path='game/Dia 1.rpy')
        assert l_es == 'es', f'Spanish sentence misclassified as {l_es}: {es_sent!r}'
    # 法语/葡语/意语/德语中的 a/an 也不误判为英语
    assert LanguageConfig(mode='auto', project_language='fr').resolve('Il a vu Jack.')[0] == 'fr'
    assert LanguageConfig(mode='auto', project_language='pt').resolve('A casa de Jack.')[0] == 'pt'
    assert LanguageConfig(mode='auto', project_language='it').resolve('Vado a casa con Jack.')[0] == 'it'
    assert LanguageConfig(mode='auto', project_language='de').resolve('Ich denke an Jack.')[0] == 'de'
    # Tier 5 自动文件例外生效（但低于人工覆盖）
    l_auto_f, s_auto_f = auto_cfg.resolve('Salut ami', file_path='game/bonus/fr_bonus.rpy')
    assert l_auto_f == 'fr' and s_auto_f == 'auto_file_profile'
    # extract_visible_text 不得在 Jose\u0301 中剥离 Jose 残留孤立组合重音符
    from services.name_matching.language import extract_visible_text
    vis = extract_visible_text('Hola Jose\u0301!', known_names=['Jose'])
    assert '\u0301' not in vis and 'José' in vis
