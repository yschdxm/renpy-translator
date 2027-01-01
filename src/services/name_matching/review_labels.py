"""只用于建议先看角色策略。不能据此忽略、关联、改写正文或建议批量排除。"""
from functools import lru_cache

from .resources import get_language_pack
from .unicode_text import dominant_script, safe_casefold

# 媒体、场景、关系及描述性标签 / 职业。完整短语匹配，避免按姓氏或局部词猜测。
_LABELS = {
    'en': ('film|movie|tv|television|video|radio|trailer|announcement|voicemail|news|neighbor|neighbour',
           'bouncer|cameraman|camera operator|announcer|assistant|store clerk|security officer'),
    'es': ('película|cine|televisión|tv|radio|anuncio|vecino|vecina', 'portero|locutor|asistente'),
    'fr': ('film|cinéma|télévision|radio|annonce|voisin|voisine', 'videur|présentateur|assistant'),
    'pt': ('filme|cinema|televisão|rádio|vizinho|vizinha', 'porteiro|locutor|assistente'),
    'it': ('film|cinema|televisione|radio|vicino|vicina', 'buttafuori|annunciatore|assistente'),
    'de': ('film|fernsehen|radio|durchsage|nachbar|nachbarin', 'türsteher|kameramann|assistent'),
    'nl': ('film|televisie|radio|buurman|buurvrouw', 'portier|omroeper|assistent'),
    'sv': ('film|tv|radio|granne|ung man|ung kvinna', 'dörrvakt|assistent'),
    'da': ('film|tv|radio|nabo|ung mand|ung kvinde', 'dørmand|assistent'),
    'no': ('film|tv|radio|nabo|ung mann|ung kvinne', 'dørvakt|assistent'),
    'fi': ('elokuva|televisio|radio|naapuri|nuori mies|nuori nainen', 'ovimies|avustaja'),
    'pl': ('film|telewizja|radio|sąsiad|sąsiadka|młody mężczyzna|młoda kobieta', 'bramkarz|asystent'),
    'cs': ('film|televize|rádio|soused|sousedka|mladý muž|mladá žena', 'vyhazovač|asistent'),
    'ro': ('film|televiziune|radio|vecin|vecină|bărbat tânăr|femeie tânără', 'portar|asistent'),
    'hu': ('film|tévé|rádió|szomszéd|fiatal férfi|fiatal nő', 'kidobó|asszisztens'),
    'tr': ('film|televizyon|radyo|komşu|genç adam|genç kadın', 'sunucu|asistan'),
    'vi': ('phim|truyền hình|đài phát thanh|hàng xóm|người đàn ông trẻ|người phụ nữ trẻ', 'trợ lý|phát thanh viên'),
    'id': ('film|televisi|radio|tetangga|pria muda|wanita muda', 'penyiar|asisten'),
    'ms': ('filem|televisyen|radio|jiran|lelaki muda|wanita muda', 'penyiar|pembantu'),
    'fil': ('pelikula|telebisyon|radyo|kapitbahay|binata|dalaga', 'tagapagbalita|katulong'),
    'ru': ('фильм|телевидение|радио|сосед|соседка|молодая женщина|молодой человек|пожилой мужчина', 'вышибала|диктор|ассистент'),
    'uk': ('фільм|телебачення|радіо|сусід|сусідка|молода жінка|молодий чоловік', 'диктор|асистент'),
    'bg': ('филм|телевизия|радио|съсед|съседка|млад мъж|млада жена', 'диктор|асистент'),
    'sr': ('филм|film|телевизија|televizija|радио|radio|комшија|komšija|млада жена|mlada žena', 'асистент|asistent'),
    'el': ('ταινία|τηλεόραση|ραδιόφωνο|γείτονας|γειτόνισσα|νεαρός άνδρας|νεαρή γυναίκα', 'εκφωνητής|βοηθός'),
    'ar': ('فيلم|تلفاز|تلفزيون|إذاعة|جار|جارة|رجل مسن|امرأة مسنة|رجل شاب', 'مذيع|مساعد'),
    'fa': ('فیلم|تلویزیون|رادیو|همسایه|مرد جوان|زن جوان', 'گوینده|دستیار'),
    'he': ('סרט|טלוויזיה|רדיו|שכן|שכנה|גבר צעיר|אישה צעירה', 'קריין|עוזר'),
    'ur': ('فلم|ٹی وی|ریڈیو|پڑوسی|نوجوان عورت', 'اعلان کنندہ|معاون'),
    'hi': ('फ़िल्म|फिल्म|टेलीविजन|टीवी|रेडियो|पड़ोसी|युवक|युवती', 'उद्घोषक|सहायक'),
    'bn': ('চলচ্চিত্র|সিনেমা|টেলিভিশন|রেডিও|প্রতিবেশী|যুবক|যুবতী', 'ঘোষক|সহকারী'),
    'mr': ('चित्रपट|दूरदर्शन|रेडिओ|शेजारी|तरुण मुलगा|तरुण मुलगी', 'निवेदक|सहाय्यक'),
    'ta': ('திரைப்படம்|தொலைக்காட்சி|வானொலி|அண்டை வீட்டார்|இளைஞன்', 'அறிவிப்பாளர்|உதவியாளர்'),
    'te': ('సినిమా|టెలివిజన్|రేడియో|పొరుగువాడు|యువకుడు', 'వ్యాఖ్యాత|సహాయకుడు'),
    'zh': ('电影|電影|电视|電視|收音机|收音機|广播|廣播|邻居|鄰居|预告片|預告片', '播音员|播音員|助理|摄影师|攝影師'),
    'ja': ('映画|テレビ|ラジオ|放送|隣人|予告編', 'アナウンサー|助手|カメラマン'),
    'ko': ('영화|텔레비전|라디오|방송|이웃|예고편', '아나운서|조수'),
    'th': ('ภาพยนตร์|โทรทัศน์|วิทยุ|เพื่อนบ้าน|ชายหนุ่ม|หญิงสาว', 'ผู้ประกาศ|ผู้ช่วย'),
    'km': ('ភាពយន្ត|ទូរទស្សន៍|វិទ្យុ|អ្នកជិតខាង|យុវជន', 'អ្នកប្រកាស|ជំនួយការ'),
    'my': ('ရုပ်ရှင်|ရုပ်မြင်သံကြား|ရေဒီယို|အိမ်နီးချင်း|လူငယ်', 'ကြေညာသူ|လက်ထောက်'),
}

# 有限组合语法，按语序、性数和空格分开，其他语种保留明确短语。
_PATTERNS = {
    'en': [('young old elderly tall short thin fat handsome beautiful strange mysterious masked unknown',
            'man woman boy girl stranger gentleman lady')],
    'es': [('hombre chico', 'joven alto mayor desconocido'), ('mujer chica', 'joven alta mayor desconocida')],
    'fr': [('jeune vieil bel', 'homme'), ('jeune vieille belle', 'femme')],
    'pt': [('homem', 'jovem velho alto'), ('mulher', 'jovem velha alta')],
    'it': [('uomo donna', 'giovane'), ('vecchio', 'uomo'), ('vecchia', 'donna')],
    'de': [('junger alter großer', 'mann'), ('junge alte große', 'frau')],
    'nl': [('jonge oude lange', 'man vrouw')],
    'zh': [('年轻 年輕 年迈 年邁 陌生 神秘 高个 高個', '男子 女子 男人 女人 男孩 女孩')],
    'ja': [('若い 見知らぬ 謎の', '男 女 男性 女性')],
    'ko': [('젊은 나이든 낯선', '남자 여자')],
}

_ARTICLES = {
    'en': 'the', 'de': 'der die das', 'es': 'el la los las', 'fr': 'le la les',
    'pt': 'o a os as', 'it': 'il lo la i gli le', 'nl': 'de het', 'el': 'ο η το οι τα',
    'hu': 'a az', 'sv': 'den det de', 'da': 'den det de', 'no': 'den det de',
}


@lru_cache(maxsize=64)
def _labels(code):
    generic, jobs = _LABELS[code]
    labels = {safe_casefold(w, code): 'generic' for w in generic.split('|')}
    labels.update({safe_casefold(w, code): 'occupation' for w in jobs.split('|')})
    sep = '' if code in ('zh', 'ja') else ' '
    for first, second in _PATTERNS.get(code, ()):
        for a in first.split():
            for b in second.split():
                labels[a + sep + b] = 'generic'
    return labels


def review_label_kind(name, lang):
    code = get_language_pack(lang, text_script=dominant_script(name)).code
    if code not in _LABELS:
        return ''
    return _labels(code).get(safe_casefold(' '.join(name.split()), code), '')


def article_variant(name, surface, lang):
    code = get_language_pack(lang, text_script=dominant_script(name)).code
    first, _, rest = name.partition(' ')
    return bool(rest and first.istitle() and first.lower() in _ARTICLES.get(code, '').split()
                and surface == first.lower() + ' ' + rest and rest[:1].isupper())
