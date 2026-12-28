"""40 种源语言首轮验收范围的离线可审计语言资源包与 BCP 47 规范化。

所有语言先享受通用 Unicode 安全能力（防词内截断、防切字素、保护区隔离）；
各语种按需加载本语种的歧义词、说话人标签建议词、功能词、冠词/限定词、
敬称/助词、省音规则与特征词频，绝不把英文停用词跨语种污染其他语言。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
import re

RESOURCE_VERSION = '2026.12.28-v3.3'

# 40 种首轮验收语言（按基础语言计数，地域/繁简/双文字变体不重复计）
SUPPORTED_40_LANGUAGES: tuple[str, ...] = (
    # 西欧 (5)
    'en', 'es', 'fr', 'pt', 'it',
    # 日耳曼 (5)
    'de', 'nl', 'sv', 'da', 'no',
    # 欧洲其他 (5)
    'fi', 'pl', 'cs', 'ro', 'hu',
    # 其他拉丁文字 (5)
    'tr', 'vi', 'id', 'ms', 'fil',
    # 西里尔与希腊 (5)
    'ru', 'uk', 'bg', 'sr', 'el',
    # 中东及相关 RTL (4)
    'ar', 'fa', 'he', 'ur',
    # 南亚 (5)
    'hi', 'bn', 'mr', 'ta', 'te',
    # 东亚 (3)
    'zh', 'ja', 'ko',
    # 东南亚无空格 (3)
    'th', 'km', 'my',
)

# 已知地域/脚本别名到标准 BCP 47 标签的规范化映射
_BCP47_ALIASES: dict[str, str] = {
    'tl': 'fil',
    'tagalog': 'fil',
    'nb': 'nb',
    'nn': 'nn',
    'iw': 'he',
    'in': 'id',
    'zh-cn': 'zh-Hans',
    'zh-sg': 'zh-Hans',
    'zh-tw': 'zh-Hant',
    'zh-hk': 'zh-Hant',
    'zh-mo': 'zh-Hant',
    'zh-hans': 'zh-Hans',
    'zh-hant': 'zh-Hant',
    'pt-br': 'pt-BR',
    'pt-pt': 'pt-PT',
    'es-es': 'es-ES',
    'es-419': 'es-419',
    'es-mx': 'es-419',
    'sr-cyrl': 'sr-Cyrl',
    'sr-latn': 'sr-Latn',
}

_BCP47_RE = re.compile(
    r'^(?P<lang>[A-Za-z]{2,3})(?:-(?P<script>[A-Za-z]{4}))?(?:-(?P<region>[A-Za-z]{2}|\d{3}))?$'
)


@lru_cache(maxsize=256)
def normalize_bcp47(tag: str | None) -> str:
    """规范化为标准 BCP 47 标签（RFC 5646）；无效或空返回 'und'。

    注意：Ren'Py 翻译块标识（如 Chinese / chinese）绝不可经过此函数转换！
    """
    raw = (tag or '').strip().replace('_', '-')
    if not raw or raw.lower() in ('auto', 'unknown', 'none', 'und'):
        return 'und'
    low = raw.lower()
    if low in _BCP47_ALIASES:
        return _BCP47_ALIASES[low]
    m = _BCP47_RE.match(raw)
    if not m:
        return 'und'
    lang = m.group('lang').lower()
    script = m.group('script')
    region = m.group('region')
    parts = [lang]
    if script:
        parts.append(script.capitalize())
    if region:
        parts.append(region.upper() if region.isalpha() else region)
    return '-'.join(parts)


@lru_cache(maxsize=256)
def base_language(tag: str | None) -> str:
    """提取基础语言代码（含 nb/nn -> no 的同文字回退，不含跨文字回退）。"""
    norm = normalize_bcp47(tag)
    if norm == 'und':
        return 'und'
    base = norm.split('-')[0]
    if base in ('nb', 'nn'):
        return 'no'
    return base


@lru_cache(maxsize=256)
def tag_script_subtag(tag: str | None) -> str:
    norm = normalize_bcp47(tag)
    parts = norm.split('-')
    if len(parts) >= 2 and len(parts[1]) == 4:
        return parts[1]
    return ''


@dataclass(frozen=True)
class LanguagePack:
    code: str
    name_zh: str
    scripts: tuple[str, ...]
    space_delimited: bool = True
    has_case: bool = True
    is_rtl: bool = False
    support_tier: str = 'experimental'  # 'full' | 'experimental' | 'safe_baseline'
    allow_elision_left: bool = False
    capitalizes_common_nouns: bool = False
    conservative_spaceless: bool = False
    conservative_morphology: bool = False
    # 语言专属词表（严禁把英文停用词写入其他语种）
    ambiguous_words: frozenset[str] = frozenset()
    speaker_label_hints: frozenset[str] = frozenset()
    common_nouns: frozenset[str] = frozenset()
    determiners: frozenset[str] = frozenset()
    exclamations: frozenset[str] = frozenset()
    titles: frozenset[str] = frozenset()
    allowed_right_suffixes: tuple[str, ...] = ()
    # 离线语种识别信号（功能词与特征字符/标点）
    detect_function_words: frozenset[str] = frozenset()
    detect_distinctive_chars: str = ''
    # 未知专名发现停用词（仅在支持大小写发现的语种使用）
    unknown_stopwords: frozenset[str] = frozenset()
    version: str = RESOURCE_VERSION


def _fs(s: str) -> frozenset[str]:
    return frozenset(s.split())


def _phrases(s: str) -> frozenset[str]:
    """按竖线 `|` 分隔保留含空格的多词短语（如越南语 đàn ông / 印尼语 orang asing / 阿语 لا أحد）。"""
    return frozenset(p.strip() for p in s.split('|') if p.strip())


LANGUAGE_PACKS: dict[str, LanguagePack] = {
    # ==================== 1. 西欧语言 (5) ====================
    'en': LanguagePack(
        code='en', name_zh='英语', scripts=('Latn',), support_tier='full',
        ambiguous_words=_fs(
            'may will rose mark bill hope grace summer dawn april june joy '
            'jack faith lily grant pat guy miss sir mom dad unknown narrator '
            'player you me i she he her him man woman girl boy '
            'all both everyone everybody someone somebody anyone anybody nobody '
            'nothing none other others they them we us it its who '
            'mother father baby girls boys men women thing things '
            'voice voices crowd stranger strangers system lake'
        ),
        speaker_label_hints=_fs(
            'you me i we us they them he she him her it '
            'all both everyone everybody someone somebody anyone anybody nobody others '
            'unknown narrator player system voice voices crowd stranger strangers '
            'man woman men women boy boys girl girls baby thing things '
            'mother father mom dad sir miss guy guys kid kids '
            'guard guards doctor nurse teacher student students class group '
            'waiter waitress clerk boss soldier officer bartender driver maid butler '
            'person people figure shadow monster creature'
        ),
        common_nouns=_fs(
            'lake rose lily hope grace faith joy dawn summer mark bill grant '
            'guy miss sir mom dad mother father man woman girl boy men women '
            'girls boys baby thing things voice voices crowd stranger strangers '
            'player narrator unknown will may jack pat'
        ),
        determiners=_fs(
            'the a an this that these those my your his her its our their '
            'some any every each another no one two three many few several such '
            'good bad old young little big small sweet poor dear dead real true '
            'same other next last first only own whole entire new tall short '
            'pretty cute nice strange weird creepy random single'
        ),
        titles=_fs('mr mrs ms miss dr doctor sir lord lady captain professor'),
        detect_function_words=_fs(
            'the and that have for not with you this but his from they say '
            'she will one two three would there their what about which when make like '
            'just know take into your some could should can them than then look only come '
            'its over think also back after use how our work well even want '
            'because any these give most are was were been being does did has had '
            'us him her here where why who'
        ),
        unknown_stopwords=_fs(
            'The She You That This What Where Hello Why When How But Yes Are '
            'Can Did And Not Who Don Please Let Thank Thanks Well Now Here There '
            'Just Really Wait Look Come Stop Sure Okay Fine Sorry'
        ),
    ),
    'es': LanguagePack(
        code='es', name_zh='西班牙语', scripts=('Latn',), support_tier='full',
        # 西语仅列入西语真实高频普通词/泛称/代词；绝不包含英文的 Jack / May / Will / Bill！
        ambiguous_words=_fs(
            'chico chicos chica chicas hombre hombres mujer mujeres niño niña '
            'niños niñas oso luna sol luz paz fe flor rosa ángel '
            'ansiedad miedo sombra voz voces gente grupo clase nadie alguien todos '
            'desconocido desconocida extraño extraña guardia ayudante encapuchado '
            'taxista segurata repartidor operario delincuente recepcionista tatuador '
            'doctor doctora médico enfermera profesor profesora jefe policía '
            'madre padre mamá papá hermano hermana amigo amiga señor señora '
            'capitán rey reina perro gato lobo señorita joven viejo'
        ),
        speaker_label_hints=_fs(
            'tú usted ustedes vosotros vosotras vos chico chicos chica chicas hombre hombres mujer mujeres niño niña '
            'niños niñas desconocido desconocida extraño extraña guardia ayudante '
            'encapuchado taxista segurata repartidor operario delincuente '
            'recepcionista tatuador doctor doctora médico enfermera profesor '
            'profesora jefe policía camarero camarera conductor voz voces gente '
            'multitud grupo todos nadie alguien narrador sistema sombra figura '
            'madre padre mamá papá señor señora señorita oso ansiedad'
        ),
        common_nouns=_fs(
            'chico chicos chica chicas hombre hombres mujer mujeres niño niña '
            'niños niñas oso ansiedad miedo sombra voz voces gente grupo '
            'desconocido desconocida extraño extraña guardia ayudante encapuchado '
            'taxista segurata repartidor operario delincuente recepcionista tatuador '
            'doctor doctora médico profesor profesora jefe policía camarero '
            'madre padre mamá papá hermano hermana amigo amiga señor señora señorita '
            'luna sol luz flor rosa capitán rey reina perro gato lobo '
            'joven viejo monstruo criatura figura'
        ),
        determiners=_fs(
            'el la los las un una unos unas este esta estos estas ese esa esos esas '
            'aquel aquella aquellos aquellas mi mis tu tus su sus nuestro nuestra '
            'nuestros nuestras algún alguna algunos algunas ningún ninguna '
            'otro otra otros otras todo toda todos todas mucho mucha muchos muchas '
            'poco poca pocos pocas cada mismo misma tal pobre buen buena gran '
            'pequeño pequeña viejo vieja nuevo nueva mal mala cierto cierta'
        ),
        exclamations=_fs('hombre dios cielo'),
        titles=_fs('señor señora señorita sr sra srta don doña doctor doctora dr dra capitán profesor profesora'),
        detect_function_words=_fs(
            'que de el la los las en un una por con para como pero más muy '
            'todo esta este esto eso ese esa son está están estoy eres somos '
            'tengo tiene tienes tenemos tiene porque cuando donde quién qué cuál '
            'también solo sólo siempre nunca aquí ahí allí ahora antes después '
            'hola gracias bueno bien claro entonces aunque mientras sobre entre '
            'sin hasta desde hacia algo nada nadie alguien nosotros vosotros ellos ellas'
        ),
        detect_distinctive_chars='ñÑ¡¿áéíóúÁÉÍÓÚüÜ',
        unknown_stopwords=_fs(
            'El La Los Las Un Una Qué Quién Cómo Cuándo Dónde Por Para Pero '
            'Porque Hola Gracias Bueno Bien Claro Mira Oye Ven Espera Vamos '
            'Entonces Aunque Mientras Aquí Allí Ahora Siempre Nunca Todo Nada '
            'Hombre Chicos Chicas Señor Señora'
        ),
    ),
    'fr': LanguagePack(
        code='fr', name_zh='法语', scripts=('Latn',), support_tier='experimental',
        allow_elision_left=True,
        ambiguous_words=_fs(
            'homme femme garçon fille enfant enfants garde docteur médecin '
            'voix foule inconnu inconnue étranger étrangère mère père ami amie '
            'monsieur madame mademoiselle tout tous personne ombre ange rose fleur'
        ),
        speaker_label_hints=_fs(
            'tu vous homme femme garçon fille enfant garde docteur voix foule inconnu '
            'inconnue étranger mère père monsieur madame narrateur système'
        ),
        common_nouns=_fs(
            'homme femme garçon fille enfant garde docteur médecin voix foule '
            'inconnu étranger mère père ami rose fleur ombre lune soleil'
        ),
        determiners=_fs(
            'le la les un une des ce cet cette ces mon ma mes ton ta tes son sa ses '
            'notre nos votre vos leur leurs quelque quelques chaque autre autres tout toute tous toutes'
        ),
        titles=_fs('monsieur madame mademoiselle docteur professeur capitaine'),
        detect_function_words=_fs(
            'le la les un une des de du au aux et ou mais donc car pour avec sans '
            'dans sur sous par chez est sont suis êtes sommes avons avez ont fait '
            'pas plus très bien tout tous cette cet ces qui que quoi dont où '
            'je tu il elle nous vous ils elles lui leur moi toi soi merci bonjour'
        ),
        detect_distinctive_chars='çÇœŒæÆàâéèêëîïôùûüÿ',
        unknown_stopwords=_fs('Le La Les Un Une Des Ce Cette Ces Mais Pour Avec Dans Bonjour Merci Oui Non'),
    ),
    'pt': LanguagePack(
        code='pt', name_zh='葡萄牙语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'homem mulher menino menina garoto garota criança guarda doutor médico '
            'voz multidão desconhecido desconhecida estranho mãe pai amigo amiga '
            'senhor senhora todos ninguém alguém sombra flor rosa lua sol'
        ),
        speaker_label_hints=_fs(
            'tu você vocês homem mulher menino menina garoto garota guarda doutor voz multidão '
            'desconhecido estranho mãe pai senhor senhora narrador sistema'
        ),
        common_nouns=_fs(
            'homem mulher menino menina garoto garota criança guarda doutor médico '
            'voz multidão desconhecido estranho mãe pai amigo senhor senhora sombra flor rosa'
        ),
        determiners=_fs(
            'o a os as um uma uns umas este esta estes estas esse essa esses essas '
            'aquele aquela meu minha meus minhas teu tua seu sua nosso nossa '
            'algum alguma nenhum outro outra todo toda todos todas cada'
        ),
        titles=_fs('senhor senhora sr sra doutor doutora capitão professor professora dom dona'),
        detect_function_words=_fs(
            'que de o a os as em um uma para com por não mais muito mas como '
            'está estão estou são foi era tem têm tenho você vocês nós eles elas '
            'isso isto aquilo aqui ali lá agora também ainda sempre nunca tudo nada '
            'olá obrigado obrigada sim bem bom boa porque quando onde quem qual'
        ),
        detect_distinctive_chars='ãõÃÕçÇáàâéêíóôú',
        unknown_stopwords=_fs('O A Os As Um Uma Não Sim Olá Obrigado Mas Para Com Como Quando Onde'),
    ),
    'it': LanguagePack(
        code='it', name_zh='意大利语', scripts=('Latn',), support_tier='experimental',
        allow_elision_left=True,
        ambiguous_words=_fs(
            'uomo donna ragazzo ragazza bambino bambina guardia dottore medico '
            'voce folla sconosciuto sconosciuta straniero madre padre amico amica '
            'signore signora tutti nessuno qualcuno ombra fiore rosa luna sole'
        ),
        speaker_label_hints=_fs(
            'tu voi uomo donna ragazzo ragazza guardia dottore voce folla sconosciuto '
            'straniero madre padre signore signora narratore sistema'
        ),
        common_nouns=_fs(
            'uomo donna ragazzo ragazza bambino guardia dottore medico voce folla '
            'sconosciuto straniero madre padre amico signore signora ombra fiore rosa'
        ),
        determiners=_fs(
            'il lo la i gli le un uno una questo questa questi queste quel quello quella '
            'mio mia miei mie tuo tua suo sua nostro nostra ogni altro altra tutto tutta tutti tutte'
        ),
        titles=_fs('signore signora signorina dottore dottoressa professore capitano don'),
        detect_function_words=_fs(
            'che di il lo la i gli le un una per con non più molto ma come '
            'sono sei siamo siete hanno questo questa quello quella qui lì ora '
            'anche ancora sempre mai tutto niente nessuno ciao grazie bene buono '
            'perché quando dove chi quale cosa noi voi loro lui lei mio mia'
        ),
        detect_distinctive_chars='àèéìòóùÀÈÉÌÒÓÙ',
        unknown_stopwords=_fs('Il Lo La Gli Le Un Una Non Ma Per Con Come Ciao Grazie Bene'),
    ),

    # ==================== 2. 日耳曼语言 (5) ====================
    'de': LanguagePack(
        code='de', name_zh='德语', scripts=('Latn',), support_tier='experimental',
        capitalizes_common_nouns=True,
        ambiguous_words=_fs(
            'mann frau junge mädchen kind wache arzt doktor stimme menge '
            'unbekannter unbekannte fremder fremde mutter vater freund freundin '
            'herr alle niemand jemand schatten morgen tag nacht welt '
            'wolf bär fuchs löwe adler falke rabe hirsch schwan hund katze vogel '
            'könig prinz ritter jäger meister held feind geist engel teufel tod gott '
            'berg wald fluss see stein sturm licht mond sonne stern rose lilie '
            'mai juni april märz august ernst frank klein groß weiß schwarz braun'
        ),
        speaker_label_hints=_fs(
            'du ihr sie mann frau junge mädchen wache arzt doktor stimme unbekannter '
            'fremder mutter vater erzähler system'
        ),
        common_nouns=_fs(
            'mann frau junge mädchen kind wache arzt doktor stimme menge '
            'unbekannter fremder mutter vater freund schatten morgen tag nacht '
            'wolf bär fuchs löwe adler falke rabe hirsch schwan hund katze vogel '
            'könig prinz ritter jäger meister held feind geist engel teufel tod '
            'berg wald fluss see stein sturm licht mond sonne stern rose lilie'
        ),
        determiners=_fs(
            'der die das den dem des ein eine einen einem einer eines '
            'kein keine keinen keinem keiner meines mein meine dein deine '
            'sein seine ihr ihre unser unsere dieser diese dieses jener jene jedes jeder'
        ),
        titles=_fs(
            'herr frau fräulein doktor dr professor prof graf gräfin baron baronin '
            'prinz prinzessin meister kommissar inspektor kapitän general major oberst'
        ),
        detect_function_words=_fs(
            'der die das und in zu den von mit ist sind war waren ein eine einen '
            'nicht ich du er sie es wir ihr haben hat hatte werden wird kann '
            'aber oder auch nur noch schon sehr hier dort jetzt immer nie '
            'was wer wie wo wann warum hallo danke bitte gut ja nein'
        ),
        detect_distinctive_chars='äöüßÄÖÜ',
    ),
    'nl': LanguagePack(
        code='nl', name_zh='荷兰语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'man vrouw jongen meisje kind bewaker dokter arts stem menigte '
            'onbekende vreemdeling moeder vader vriend vriendin iedereen niemand'
        ),
        speaker_label_hints=_fs(
            'jij je jullie u man vrouw jongen meisje bewaker dokter stem onbekende vreemdeling '
            'moeder vader verteller systeem'
        ),
        common_nouns=_fs('man vrouw jongen meisje kind bewaker dokter stem onbekende moeder vader'),
        determiners=_fs('de het een deze dit die dat mijn jouw zijn haar ons onze elke alle andere'),
        titles=_fs('meneer mevrouw dokter kapitein'),
        detect_function_words=_fs(
            'de het een en van ik te dat die in is was voor met niet op zijn '
            'maar om hem dan zou of wat mijn men dit zo door over ze zich bij '
            'ook tot je mij uit der daar haar naar heb hoe heeft hebben wij jullie'
        ),
        detect_distinctive_chars='ëïéèöü',
        unknown_stopwords=_fs('De Het Een En Van Ik Dat Die Maar Voor Met Niet Hallo Dank'),
    ),
    'sv': LanguagePack(
        code='sv', name_zh='瑞典语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'man kvinna pojke flicka barn vakt läkare doktor röst okänd främling '
            'mamma pappa mor far vän alla ingen någon'
        ),
        speaker_label_hints=_fs('du ni man kvinna pojke flicka vakt läkare röst okänd främling berättare'),
        common_nouns=_fs('man kvinna pojke flicka barn vakt läkare röst okänd främling'),
        determiners=_fs('en ett den det de denna detta dessa min mitt mina din ditt hans hennes vår'),
        detect_function_words=_fs(
            'och att det som en på är av för med till den har de inte om ett '
            'men var jag hon han vi ni kan ska från vid eller så här där nu '
            'också bara mycket alla vad vem hur när varför hej tack ja nej'
        ),
        detect_distinctive_chars='åäöÅÄÖ',
        unknown_stopwords=_fs('Och Att Det Som En Ett Men Jag Hon Han Vi Hej Tack'),
    ),
    'da': LanguagePack(
        code='da', name_zh='丹麦语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'mand kvinde dreng pige barn vagt læge doktor stemme ukendt fremmed '
            'mor far ven alle ingen nogen'
        ),
        speaker_label_hints=_fs('du dig mand kvinde dreng pige vagt læge stemme ukendt fremmed fortæller'),
        common_nouns=_fs('mand kvinde dreng pige barn vagt læge stemme ukendt fremmed'),
        determiners=_fs('en et den det de denne dette disse min mit mine din dit hans hendes vores'),
        detect_function_words=_fs(
            'og at det i en til er som på for med han af den ikke der var mig '
            'sig men et har om vi min havde ham hun nu over da fra du ud sin '
            'dem os op man hans hvor eller hvad skal selv her alle vil blive '
            'hej ved meget været hvorfor hvordan godt før dette disse også kunne skulle tak'
        ),
        detect_distinctive_chars='æøåÆØÅ',
        unknown_stopwords=_fs('Og At Det En Et Men Jeg Han Hun Vi Hej Tak'),
    ),
    'no': LanguagePack(
        code='no', name_zh='挪威语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'mann kvinne gutt jente barn vakt lege doktor stemme ukjent fremmed '
            'mor far venn alle ingen noen'
        ),
        speaker_label_hints=_fs('du dere mann kvinne gutt jente vakt lege stemme ukjent fremmed forteller'),
        common_nouns=_fs('mann kvinne gutt jente barn vakt lege stemme ukjent fremmed'),
        determiners=_fs('en ei et den det de denne dette disse min mi mitt dine hans hennes vår'),
        detect_function_words=_fs(
            'og i det er på som med til en av for ikke har den om et men var '
            'jeg han hun vi de kan skal fra ved eller så her der nå også bare '
            'mye alle hva hvem hvordan når hvorfor hei takk ja nei jeg deg meg'
        ),
        detect_distinctive_chars='æøåÆØÅ',
        unknown_stopwords=_fs('Og Det En Et Men Jeg Han Hun Vi Hei Takk'),
    ),

    # ==================== 3. 欧洲其他语言 (5) ====================
    'fi': LanguagePack(
        code='fi', name_zh='芬兰语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'mies nainen poika tyttö lapsi vartija lääkäri ääni tuntematon vieras '
            'äiti isä ystävä kaikki kukaan joku'
        ),
        speaker_label_hints=_fs('sinä te mies nainen poika tyttö vartija lääkäri ääni tuntematon kertoja'),
        common_nouns=_fs('mies nainen poika tyttö lapsi vartija lääkäri ääni tuntematon'),
        detect_function_words=_fs(
            'ja on ei se että oli hän ovat mutta kun niin kuin minä sinä me te he '
            'tai jos nyt tässä siellä vielä myös vain kaikki mitä kuka missä '
            'milloin miksi hei kiitos kyllä tämän sen hänen minun sinun'
        ),
        detect_distinctive_chars='äöÄÖ',
        unknown_stopwords=_fs('Ja On Ei Se Että Mutta Kun Minä Sinä Hän Hei Kiitos'),
    ),
    'pl': LanguagePack(
        code='pl', name_zh='波兰语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'mężczyzna kobieta chłopak dziewczyna dziecko strażnik lekarz głos '
            'nieznajomy nieznajoma obcy matka ojciec przyjaciel wszyscy nikt ktoś'
        ),
        speaker_label_hints=_fs('ty wy mężczyzna kobieta chłopak dziewczyna strażnik lekarz głos nieznajomy narrator'),
        common_nouns=_fs('mężczyzna kobieta chłopak dziewczyna dziecko strażnik lekarz głos nieznajomy'),
        detect_function_words=_fs(
            'nie się jest na to że do w z i a o jak ale co dla czy lub już '
            'tylko bardzo jeszcze teraz tutaj tam zawsze nigdy wszystko nic '
            'ja ty on ona my wy oni one ten ta to mój twój cześć dziękuję tak'
        ),
        detect_distinctive_chars='ąćęłńóśźżĄĆĘŁŃÓŚŹŻ',
        unknown_stopwords=_fs('Nie To Ale Jak Czy Tak Cześć Dziękuję Teraz Tutaj'),
    ),
    'cs': LanguagePack(
        code='cs', name_zh='捷克语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'muž žena chlapec dívka dítě stráž lékař doktor hlas neznámý neznámá '
            'cizinec matka otec přítel všichni nikdo někdo'
        ),
        speaker_label_hints=_fs('ty vy muž žena chlapec dívka stráž lékař hlas neznámý vypravěč'),
        common_nouns=_fs('muž žena chlapec dívka dítě stráž lékař hlas neznámý'),
        detect_function_words=_fs(
            'je se na v a to že s z do pro o ale jako co jak když nebo už '
            'jen velmi ještě teď tady tam vždy nikdy všechno nic já ty on ona '
            'my vy oni ten ta tento můj tvůj ahoj děkuji ano ne jsou byl byla'
        ),
        detect_distinctive_chars='áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ',
        unknown_stopwords=_fs('Je To Ale Jako Když Nebo Ahoj Děkuji Ano Ne'),
    ),
    'ro': LanguagePack(
        code='ro', name_zh='罗马尼亚语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'bărbat femeie băiat fată copil paznic doctor medic voce necunoscut '
            'străin mamă tată prieten toți nimeni cineva'
        ),
        speaker_label_hints=_fs('tu voi bărbat femeie băiat fată paznic doctor voce necunoscut narator'),
        common_nouns=_fs('bărbat femeie băiat fată copil paznic doctor voce necunoscut'),
        detect_function_words=_fs(
            'și de în la cu pe nu este sunt un una o să că dar sau pentru '
            'mai foarte bine acum aici acolo mereu niciodată tot nimic eu tu el ea '
            'noi voi ei ele acest această cine ce cum când unde salut mulțumesc da'
        ),
        detect_distinctive_chars='ăâîșțĂÂÎȘȚşţŞŢ',
        unknown_stopwords=_fs('Și De În La Nu Dar Pentru Salut Mulțumesc Da'),
    ),
    'hu': LanguagePack(
        code='hu', name_zh='匈牙利语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'férfi nő fiú lány gyerek őr orvos doktor hang ismeretlen idegen '
            'anya apa barát mindenki senki valaki'
        ),
        speaker_label_hints=_fs('te ti ön férfi nő fiú lány őr orvos hang ismeretlen idegen narrátor'),
        common_nouns=_fs('férfi nő fiú lány gyerek őr orvos hang ismeretlen idegen'),
        determiners=_fs('a az egy ez az ilyen olyan minden sok néhány'),
        detect_function_words=_fs(
            'a az és nem egy is hogy volt van vagy de mert ha csak még már '
            'nagyon itt ott most mindig soha minden semmi én te ő mi ti ők '
            'ez ezt azt ki mi hol mikor miért hogyan szia köszönöm igen'
        ),
        detect_distinctive_chars='áéíóöőúüűÁÉÍÓÖŐÚÜŰ',
        unknown_stopwords=_fs('Az És Nem Egy Hogy De Mert Szia Köszönöm Igen'),
    ),

    # ==================== 4. 其他拉丁文字语言 (5) ====================
    'tr': LanguagePack(
        code='tr', name_zh='土耳其语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'adam kadın çocuk kız erkek muhafız doktor ses bilinmeyen yabancı '
            'anne baba arkadaş herkes kimse biri'
        ),
        speaker_label_hints=_fs('sen siz adam kadın çocuk kız muhafız doktor ses bilinmeyen yabancı anlatıcı'),
        common_nouns=_fs('adam kadın çocuk kız erkek muhafız doktor ses bilinmeyen yabancı'),
        determiners=_fs('bir bu şu o her bazı bütün tüm diğer başka'),
        detect_function_words=_fs(
            've bir bu da de için ile değil ama veya çok daha en gibi kadar '
            'ben sen o biz siz onlar ne kim nerede nasıl neden ne zaman '
            'evet hayır merhaba teşekkürler şimdi burada orada hep hiç var yok'
        ),
        detect_distinctive_chars='çğıİöşüÇĞÖŞÜ',
        unknown_stopwords=_fs('Ve Bir Bu İçin Ama Evet Hayır Merhaba Şimdi Burada'),
    ),
    'vi': LanguagePack(
        code='vi', name_zh='越南语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_phrases(
            'anh|em|chị|cô|chú|bác|ông|bà|người|đàn ông|phụ nữ|cậu bé|cô bé|'
            'bác sĩ|bảo vệ|giọng nói|người lạ|mẹ|bố|cha|bạn|mọi người|ai'
        ),
        speaker_label_hints=_phrases('bạn|em|người lạ|bác sĩ|bảo vệ|giọng nói|mẹ|bố|ông|bà|cô|chú|anh|chị'),
        common_nouns=_phrases('người|đàn ông|phụ nữ|bác sĩ|bảo vệ|mẹ|bố|cha|bạn|giọng nói'),
        titles=_phrases('anh|chị|em|ông|bà|cô|chú|bác|thầy|cô giáo'),
        detect_function_words=_fs(
            'là và của có không trong một được cho với này đó những các tôi bạn '
            'anh em chị cô chú ông bà chúng họ sẽ đã đang rất nhiều cũng nhưng '
            'vì nếu khi đâu ai gì sao chào cảm ơn vâng không phải'
        ),
        detect_distinctive_chars='ăâđêôơưĂÂĐÊÔƠƯáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ',
        unknown_stopwords=_fs('Tôi Bạn Anh Chị Em Không Nhưng Nếu Khi Chào Cảm'),
    ),
    'id': LanguagePack(
        code='id', name_zh='印尼语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_phrases(
            'pria|wanita|laki-laki|perempuan|anak|penjaga|dokter|suara|asing|orang asing|'
            'ibu|bapak|pak|bu|ayah|teman|semua|tidak|siapa|seseorang'
        ),
        speaker_label_hints=_phrases('kamu|anda|kalian|pria|wanita|anak|penjaga|dokter|suara|orang asing|ibu|bapak|pak|bu'),
        common_nouns=_phrases('pria|wanita|anak|penjaga|dokter|suara|orang asing|ibu|bapak|ayah|teman'),
        titles=_fs('pak bapak bu ibu mas mbak kak kakak bang dokter kapten'),
        detect_function_words=_fs(
            'yang dan di ke dari untuk dengan pada ini itu adalah tidak aku kamu '
            'dia kita kami mereka akan sudah sedang bisa harus sangat juga tapi '
            'tetapi karena jika kalau ketika apa siapa mana bagaimana mengapa halo terima kasih ya'
        ),
        unknown_stopwords=_fs('Yang Dan Untuk Dengan Ini Itu Tidak Aku Kamu Dia Halo Terima'),
    ),
    'ms': LanguagePack(
        code='ms', name_zh='马来语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_phrases(
            'lelaki|perempuan|wanita|budak|pengawal|doktor|suara|asing|orang asing|'
            'ibu|bapa|ayah|emak|kawan|semua|tiada|sesiapa'
        ),
        speaker_label_hints=_phrases('awak|kamu|anda|lelaki|perempuan|wanita|pengawal|doktor|suara|orang asing|ibu|bapa'),
        common_nouns=_phrases('lelaki|perempuan|wanita|budak|pengawal|doktor|suara|orang asing|ibu|bapa|ayah|kawan'),
        titles=_fs('encik puan cik tuan datuk pak mak abang kakak doktor kapten'),
        detect_function_words=_fs(
            'yang dan di ke dari daripada untuk dengan pada ini itu ialah adalah '
            'tidak tak saya awak kamu dia kita kami mereka akan telah sedang boleh '
            'mesti sangat juga tetapi tapi kerana jika apabila apa siapa mana bagaimana mengapa'
        ),
        unknown_stopwords=_fs('Yang Dan Untuk Dengan Ini Itu Tidak Saya Awak Dia Terima'),
    ),
    'fil': LanguagePack(
        code='fil', name_zh='菲律宾语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'lalaki babae bata guwardiya doktor boses estranghero nanay tatay '
            'kaibigan lahat walang sino kuya ate'
        ),
        speaker_label_hints=_fs('ikaw ka kayo lalaki babae bata guwardiya doktor boses estranghero nanay tatay kuya ate'),
        common_nouns=_fs('lalaki babae bata guwardiya doktor boses estranghero nanay tatay kaibigan'),
        titles=_fs('kuya ate tatay nanay tito tita lolo lola mang aling doktor kapitan'),
        detect_function_words=_fs(
            'ang ng sa mga na at ay hindi oo ako ikaw ka siya kami tayo kayo sila '
            'ito iyan iyon para dahil kung pero ngunit kaya ano sino saan kailan '
            'paano bakit po ho salamat kumusta talaga lang din rin naman'
        ),
        unknown_stopwords=_fs('Ang Mga Hindi Ako Ikaw Siya Kami Tayo Pero Kung Salamat Kumusta'),
    ),

    # ==================== 5. 西里尔与希腊文字 (5) ====================
    'ru': LanguagePack(
        code='ru', name_zh='俄语', scripts=('Cyrl',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'мужчина женщина парень девушка мальчик девочка охранник врач доктор '
            'голос толпа незнакомец незнакомка мать отец друг подруга все никто кто'
        ),
        speaker_label_hints=_fs('ты вы мужчина женщина парень девушка охранник врач голос незнакомец рассказчик'),
        common_nouns=_fs('мужчина женщина парень девушка мальчик девочка охранник врач голос незнакомец'),
        detect_function_words=_fs(
            'и в во не что он на я с со как а то все она так его но да ты к у же '
            'вы за бы по только ее мне было вот от меня еще нет о из ему теперь '
            'когда даже ну вдруг ли если уже или ни быть был него до вас нибудь '
            'привет спасибо хорошо очень здесь там сейчас всегда никогда'
        ),
        detect_distinctive_chars='ыэъёЫЭЪЁ',
    ),
    'uk': LanguagePack(
        code='uk', name_zh='乌克兰语', scripts=('Cyrl',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'чоловік жінка хлопець дівчина дитина охоронець лікар голос незнайомець '
            'мати батько друг подруга всі ніхто хтось'
        ),
        speaker_label_hints=_fs('ти ви чоловік жінка хлопець дівчина охоронець лікар голос незнайомець оповідач'),
        common_nouns=_fs('чоловік жінка хлопець дівчина дитина охоронець лікар голос незнайомець'),
        detect_function_words=_fs(
            'і в у не що він на я з як а то все вона так його але та ти до '
            'ви за по тільки її мені було від мене ще ні про із йому тепер '
            'коли навіть якщо вже або привіт дякую добре дуже тут там зараз'
        ),
        detect_distinctive_chars='їєґіЇЄҐІ',
    ),
    'bg': LanguagePack(
        code='bg', name_zh='保加利亚语', scripts=('Cyrl',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'мъж жена момче момиче дете пазач лекар доктор глас непознат '
            'майка баща приятел всички никой някой'
        ),
        speaker_label_hints=_fs('ти вие мъж жена момче момиче пазач лекар глас непознат разказвач'),
        common_nouns=_fs('мъж жена момче момиче дете пазач лекар глас непознат'),
        detect_function_words=_fs(
            'и в на да не се за с от по че но като това този тази тези той тя '
            'те ние вие аз ти му ги го ме теб или ако само много добре здравей '
            'благодаря тук там сега винаги никога какво кой къде кога защо'
        ),
        detect_distinctive_chars='ъщюяЪЩЮЯ',
    ),
    'sr': LanguagePack(
        code='sr', name_zh='塞尔维亚语', scripts=('Cyrl', 'Latn'), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'човек жена дечак девојка чувар лекар глас странац непознати '
            'čovek žena dečak devojka čuvar lekar glas stranac nepoznati'
        ),
        speaker_label_hints=_fs('ти ви ti vi човек жена чувар лекар глас странац čovek žena čuvar lekar glas stranac'),
        common_nouns=_fs('човек жена дечак девојка чувар лекар глас странац čovek žena dečak devojka'),
        detect_function_words=_fs(
            'и у је да не се за са од на али као што овај ова ово он она они '
            'ми ви ја ти или ако само веома добро здраво хвала овде тамо сада '
            'i u je da ne se za sa od na ali kao što ovaj ova ovo on ona oni '
            'mi vi ja ti ili ako samo veoma dobro zdravo hvala ovde tamo sada'
        ),
        detect_distinctive_chars='ђјљњћџЂЈЉЊЋЏđčćšžĐČĆŠŽ',
    ),
    'el': LanguagePack(
        code='el', name_zh='希腊语', scripts=('Grek',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'άνδρας γυναίκα αγόρι κορίτσι παιδί φρουρός γιατρός φωνή άγνωστος '
            'ξένος μητέρα πατέρας φίλος όλοι κανείς κάποιος'
        ),
        speaker_label_hints=_fs('εσύ εσείς άνδρας γυναίκα αγόρι κορίτσι φρουρός γιατρός φωνή άγνωστος αφηγητής'),
        common_nouns=_fs('άνδρας γυναίκα αγόρι κορίτσι παιδί φρουρός γιατρός φωνή άγνωστος'),
        determiners=_fs('ο η το οι τα τον την του της έναν μια ένα αυτός αυτή αυτό'),
        detect_function_words=_fs(
            'και το τη τον της του τα οι να σε με για από δεν θα είναι ήταν '
            'αλλά ότι πως μου σου του μας σας τους εγώ εσύ αυτός αυτή εμείς '
            'εδώ εκεί τώρα πάντα ποτέ πολύ καλά γεια ευχαριστώ ναι όχι'
        ),
        detect_distinctive_chars='αβγδεζηθικλμνξοπρστυφχψωςάέήίόύώ',
    ),

    # ==================== 6. 中东及相关 RTL 语言 (4) ====================
    'ar': LanguagePack(
        code='ar', name_zh='阿拉伯语', scripts=('Arab',), has_case=False, is_rtl=True,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_phrases(
            'رجل|امرأة|فتى|فتاة|طفل|حارس|طبيب|صوت|مجهول|غريب|أم|أب|صديق|الجميع|لا أحد'
        ),
        speaker_label_hints=_fs('رجل امرأة حارس طبيب صوت مجهول غريب الراوي أنت أنتما أنتم أنتن'),
        common_nouns=_fs('رجل امرأة فتى فتاة طفل حارس طبيب صوت مجهول غريب'),
        detect_function_words=_fs(
            'في من على إلى عن مع هذا هذه ذلك تلك التي الذي الذين أن إن لا لم لن '
            'ما هو هي هم نحن أنت أنا كان كانت يكون ليس أو ثم لكن جدا هنا هناك '
            'الآن دائما أبدا كل بعض شيء مرحبا شكرا نعم'
        ),
        detect_distinctive_chars='ةىءأإؤئآ',
    ),
    'fa': LanguagePack(
        code='fa', name_zh='波斯语', scripts=('Arab',), has_case=False, is_rtl=True,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'مرد زن پسر دختر کودک نگهبان پزشک دکتر صدا ناشناس غریبه مادر پدر دوست همه هیچکس'
        ),
        speaker_label_hints=_fs('مرد زن پسر دختر نگهبان پزشک صدا ناشناس غریبه راوی تو شما'),
        common_nouns=_fs('مرد زن پسر دختر کودک نگهبان پزشک صدا ناشناس غریبه'),
        detect_function_words=_fs(
            'و در به از که را این آن با برای است هست بود شد می نه یک هم اما یا '
            'اگر چون خیلی خوب اینجا آنجا الان همیشه هرگز همه هیچ من تو او ما شما آنها '
            'سلام ممنون بله خیر چه کی کجا چرا چطور'
        ),
        detect_distinctive_chars='پچژگکی\u200c',
    ),
    'he': LanguagePack(
        code='he', name_zh='希伯来语', scripts=('Hebr',), has_case=False, is_rtl=True,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_phrases(
            'איש|אישה|ילד|ילדה|נער|נערה|שומר|רופא|קול|אלמוני|זר|אמא|אבא|חבר|כולם|אף אחד'
        ),
        speaker_label_hints=_fs('איש אישה שומר רופא קול אלמוני זר מספר אתה את אתם אתן'),
        common_nouns=_fs('איש אישה ילד ילדה שומר רופא קול אלמוני זר'),
        detect_function_words=_fs(
            'את של על לא אני אתה את הוא היא אנחנו אתם הם זה זאת אלה עם גם '
            'אבל או אם כי מה מי איפה מתי למה איך כאן שם עכשיו תמיד אף פעם '
            'כל שלום תודה כן בסדר מאוד טוב היה הייתה'
        ),
        detect_distinctive_chars='אבגדהוזחטיכלמנסעפצקרשת',
    ),
    'ur': LanguagePack(
        code='ur', name_zh='乌尔都语', scripts=('Arab',), has_case=False, is_rtl=True,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'آدمی عورت لڑکا لڑکی بچہ محافظ ڈاکٹر آواز اجنبی نامعلوم ماں باپ دوست سب کوئی'
        ),
        speaker_label_hints=_fs('آدمی عورت محافظ ڈاکٹر آواز اجنبی نامعلوم راوی آپ تم تو'),
        common_nouns=_fs('آدمی عورت لڑکا لڑکی محافظ ڈاکٹر آواز اجنبی نامعلوم'),
        detect_function_words=_fs(
            'اور کے کی کا کو میں سے پر ہے ہیں تھا تھی تھے نہیں یہ وہ اس ان '
            'میں تم آپ ہم وہ سب کچھ کیا کون کہاں کب کیوں کیسے ہاں جی شکریہ '
            'سلام بہت اچھا یہاں وہاں اب ہمیشہ کبھی لیکن اگر تو بھی'
        ),
        detect_distinctive_chars='ٹڈڑںےہھپچژگ',
    ),

    # ==================== 7. 南亚语言 (5) ====================
    'hi': LanguagePack(
        code='hi', name_zh='印地语', scripts=('Deva',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'आदमी औरत लड़का लड़की बच्चा रक्षक डॉक्टर आवाज़ अजनबी अनजान माँ पिता दोस्त सब कोई'
        ),
        speaker_label_hints=_fs('आदमी औरत रक्षक डॉक्टर आवाज़ अजनबी अनजान कथावाचक आप तुम तू'),
        common_nouns=_fs('आदमी औरत लड़का लड़की रक्षक डॉक्टर आवाज़ अजनबी अनजान'),
        detect_function_words=_fs(
            'है हैं था थी थे का के की को में से पर और यह वह मैं तुम आप हम वे '
            'नहीं हाँ क्या कौन कहाँ कब क्यों कैसे बहुत अच्छा ठीक अब यहाँ वहाँ '
            'हमेशा कभी लेकिन अगर तो भी लिए साथ नमस्ते धन्यवाद'
        ),
        detect_distinctive_chars='अआइईउऊएऐओऔकखगघचछजझटठडढतथदधनपफबभमयरलवशषसह',
    ),
    'bn': LanguagePack(
        code='bn', name_zh='孟加拉语', scripts=('Beng',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'মানুষ মহিলা ছেলে মেয়ে শিশু প্রহরী ডাক্তার কণ্ঠ অচেনা মা বাবা বন্ধু সবাই কেউ'
        ),
        speaker_label_hints=_fs('মানুষ মহিলা প্রহরী ডাক্তার কণ্ঠ অচেনা কথক আপনি তুমি তুই তোমরা আপনারা'),
        common_nouns=_fs('মানুষ মহিলা ছেলে মেয়ে প্রহরী ডাক্তার কণ্ঠ অচেনা'),
        detect_function_words=_fs(
            'আমি তুমি সে আমরা তোমরা তারা এই সেই এবং বা কিন্তু না হ্যাঁ কি কে '
            'কোথায় কখন কেন কিভাবে খুব ভালো এখন এখানে সেখানে সব কিছু জন্য থেকে '
            'সঙ্গে আছে ছিল হবে করে করেন ধন্যবাদ নমস্কার'
        ),
        detect_distinctive_chars='অআইঈউঊএঐওঔকখগঘচছজঝটঠডঢতথদধনপফবভমযরলশষসহ',
    ),
    'mr': LanguagePack(
        code='mr', name_zh='马拉地语', scripts=('Deva',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'माणूस स्त्री मुलगा मुलगी मूल रक्षक डॉक्टर आवाज अनोळखी आई वडील मित्र सर्व कोणी'
        ),
        speaker_label_hints=_fs('माणूस स्त्री रक्षक डॉक्टर आवाज अनोळखी निवेदक तू तुम्ही'),
        common_nouns=_fs('माणूस स्त्री मुलगा मुलगी रक्षक डॉक्टर आवाज अनोळखी'),
        detect_function_words=_fs(
            'आहे आहेत होता होती होते आणि किंवा पण नाही हो मी तू तुम्ही आम्ही ते '
            'हा ही हे तो ती काय कोण कुठे केव्हा का कसे खूप छान आता इथे तिथे '
            'नेहमी कधी सर्व काही साठी पासून बरोबर नमस्कार धन्यवाद माझ्या तुझ्या'
        ),
        detect_distinctive_chars='ळॲऑ',
    ),
    'ta': LanguagePack(
        code='ta', name_zh='泰米尔语', scripts=('Taml',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'மனிதன் பெண் பையன் சிறுமி காவலர் மருத்துவர் குரல் அந்நியன் அம்மா அப்பா நண்பர்'
        ),
        speaker_label_hints=_fs('மனிதன் பெண் காவலர் மருத்துவர் குரல் அந்நியன் நீ நீங்கள்'),
        common_nouns=_fs('மனிதன் பெண் பையன் சிறுமி காவலர் மருத்துவர் குரல் அந்நியன்'),
        detect_function_words=_fs(
            'நான் நீ அவர் அவள் நாம் நீங்கள் அவர்கள் இது அது மற்றும் ஆனால் '
            'இல்லை ஆம் என்ன யார் எங்கே எப்போது ஏன் எப்படி மிகவும் நல்ல இப்போது '
            'இங்கே அங்கே எல்லாம் வணக்கம் நன்றி என்று ஒரு'
        ),
        detect_distinctive_chars='அஆஇஈஉஊஎஏஐஒஓஔகஙசஞடணதநபமயரலவழளறன',
    ),
    'te': LanguagePack(
        code='te', name_zh='泰卢固语', scripts=('Telu',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'మనిషి మహిళ అబ్బాయి అమ్మాయి కాపలాదారు డాక్టర్ గొంతు అపరిచితుడు అమ్మ నాన్న స్నేహితుడు'
        ),
        speaker_label_hints=_fs('మనిషి మహిళ కాపలాదారు డాక్టర్ గొంతు అపరిచితుడు నువ్వు మీరు'),
        common_nouns=_fs('మనిషి మహిళ అబ్బాయి అమ్మాయి కాపలాదారు డాక్టర్ గొంతు అపరిచితుడు'),
        detect_function_words=_fs(
            'నేను నీవు మీరు అతను ఆమె మనం వారు ఇది అది మరియు కానీ కాదు అవును '
            'ఏమిటి ఎవరు ఎక్కడ ఎప్పుడు ఎందుకు ఎలా చాలా మంచి ఇప్పుడు ఇక్కడ అక్కడ '
            'అన్నీ నమస్కారం ధన్యవాదాలు అని ఒక ఉంది ఉన్నారు'
        ),
        detect_distinctive_chars='అఆఇఈఉఊఎఏఐఒఓఔకఖగఘచఛజఝటఠడఢతథదధనపఫబభమయరలవశషసహ',
    ),

    # ==================== 8. 东亚语言 (3) ====================
    'zh': LanguagePack(
        code='zh', name_zh='中文', scripts=('Hani',), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs(
            '男子 女子 男孩 女孩 女生 男生 男人 女人 少年 少女 老人 守卫 警卫 医生 护士 '
            '老师 学生 声音 众人 陌生人 神秘人 未知 旁白 系统 玩家 母亲 父亲 妈妈 爸爸 '
            '老板 店员 侍者 司机 身影 黑影 怪物 明 '
            '守衛 警衛 醫生 護士 老師 學生 聲音 眾人 系統 母親 父親 媽媽 老闆 店員 司機'
        ),
        speaker_label_hints=_fs(
            '男子 女子 男孩 女孩 男人 女人 守卫 医生 老师 声音 众人 陌生人 神秘人 '
            '未知 旁白 系统 玩家 妈妈 爸爸 老板 身影 '
            '守衛 醫生 老師 聲音 眾人 系統 媽媽 老闆 你 妳 您 你们 你們 妳們'
        ),
        common_nouns=_fs('男子 女子 男孩 女孩 男人 女人 守卫 医生 声音 陌生人 神秘人 守衛 醫生 聲音'),
        detect_function_words=_fs(
            '的 了 是 在 我 你 他 她 它 们 这 那 有 不 就 都 也 很 和 与 对 说 要 会 '
            '可以 没有 什么 怎么 为什么 哪里 因为 所以 但是 如果 还是 已经 正在 一下 '
            '我們 你們 他們 這個 那個 沒有 什麼 怎麼 為什麼 因為 還是 已經'
        ),
        detect_distinctive_chars='的了是在我你他她这那们说要会们麼這為沒還',
    ),
    'ja': LanguagePack(
        code='ja', name_zh='日语', scripts=('Hira', 'Kana', 'Hani'), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs(
            '男 女 少年 少女 青年 老人 警備 医者 先生 声 群衆 見知らぬ人 不明 '
            'ナレーター システム プレイヤー 母 父 友達 みんな 誰'
        ),
        speaker_label_hints=_fs('男 女 少年 少女 医者 声 群衆 見知らぬ人 不明 ナレーター システム あなた あなたたち 君 お前 貴方'),
        common_nouns=_fs('男 女 少年 少女 医者 声 群衆 見知らぬ人'),
        # 日语认可的敬称与常见人名后附助词（最长优先匹配，核心名与敬称/助词分别记录）
        allowed_right_suffixes=(
            'さん', 'くん', 'ちゃん', 'さま', '様', '先生', '先輩', 'せんぱい',
            '殿', 'どの', '氏', '君', 'たん',
            'って', 'から', 'まで', 'より', 'には', 'への', 'とは', 'にも',
            'は', 'が', 'を', 'に', 'へ', 'と', 'の', 'も', 'で', 'や',
        ),
        detect_function_words=_fs(
            'です ます した して ない あり いる こと もの これ それ あれ '
            'わたし あなた かのじょ かれ みんな ありがとう おはよう こんにちは'
        ),
        detect_distinctive_chars='あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんアイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン',
    ),
    'ko': LanguagePack(
        code='ko', name_zh='韩语', scripts=('Hang',), space_delimited=True, has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            '남자 여자 소년 소녀 아이 경비 의사 선생님 목소리 군중 낯선사람 '
            '알수없음 내레이터 시스템 엄마 아빠 친구 모두 아무도 누군가'
        ),
        speaker_label_hints=_fs('남자 여자 소년 소녀 경비 의사 목소리 알수없음 내레이터 시스템 너 당신 너희 여러분'),
        common_nouns=_fs('남자 여자 소년 소녀 아이 경비 의사 목소리'),
        # 韩语人名后常见助词/敬称（最长优先，与姓名核心分别记录，译文端仅关联中文姓名）
        allowed_right_suffixes=(
            '에게서', '한테서', '님에게', '님께서', '님과', '님은', '님이', '님을', '님의',
            '에게', '한테', '께서', '처럼', '부터', '까지', '보다', '하고', '이랑',
            '씨에게', '씨는', '씨가', '씨를', '씨의', '씨와', '씨도', '씨',
            '님', '군', '양', '야', '아',
            '은', '는', '이', '가', '을', '를', '의', '와', '과', '도', '로', '에', '만',
        ),
        detect_function_words=_fs(
            '나는 너는 그는 그녀는 우리는 그들은 이것 저것 그것 그리고 하지만 '
            '그래서 그러나 때문에 만약 정말 너무 아주 지금 여기 거기 항상 절대 '
            '모두 아무 안녕하세요 감사합니다 네 아니요 있어요 없어요 해요 했어요'
        ),
        detect_distinctive_chars='가나다라마바사아자차카타파하은는이가을를의에게',
    ),

    # ==================== 9. 东南亚无空格语言 (3) ====================
    'th': LanguagePack(
        code='th', name_zh='泰语', scripts=('Thai',), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs('ชาย หญิง เด็ก ยาม หมอ เสียง คนแปลกหน้า แม่ พ่อ เพื่อน ทุกคน'),
        speaker_label_hints=_fs('ชาย หญิง ยาม หมอ เสียง คนแปลกหน้า ผู้บรรยาย คุณ เธอ พวกคุณ'),
        common_nouns=_fs('ชาย หญิง เด็ก ยาม หมอ เสียง คนแปลกหน้า'),
        titles=_fs('คุณ พี่ น้อง ลุง ป้า น้า อา นาย นาง นางสาว หมอ'),
        detect_function_words=_fs('ฉัน ผม คุณ เขา เธอ เรา พวกเขา นี้ นั้น และ แต่ หรือ ไม่ ใช่ ครับ ค่ะ สวัสดี ขอบคุณ'),
        detect_distinctive_chars='กขคฆงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรลวศษสหฬอฮะาิีึืุูเแโใไ่้๊๋',
    ),
    'km': LanguagePack(
        code='km', name_zh='高棉语', scripts=('Khmr',), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs('បុរស ស្ត្រី ក្មេង ឆ្មាំ វេជ្ជបណ្ឌិត សំឡេង ជនចម្លែក ម្តាយ ឪពុក មិត្ត'),
        speaker_label_hints=_fs('បុរស ស្ត្រី ឆ្មាំ វេជ្ជបណ្ឌិត សំឡេង ជនចម្លែក អ្នក អ្នកឯង'),
        common_nouns=_fs('បុរស ស្ត្រី ក្មេង ឆ្មាំ វេជ្ជបណ្ឌិត សំឡេង ជនចម្លែក'),
        detect_function_words=_fs('ខ្ញុំ អ្នក គាត់ នាង យើង ពួកគេ នេះ នោះ និង ប៉ុន្តែ ឬ មិន បាទ ចាស សួស្តី អរគុណ'),
        detect_distinctive_chars='កខគឃងចឆជឈញដឋឌឍណតថទធនបផពភមយរលវសហឡអាិីឹឺុូួើឿៀេែៃោៅំះៈ',
    ),
    'my': LanguagePack(
        code='my', name_zh='缅甸语', scripts=('Mymr',), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs('ယောက်ျား မိန်းမ ကလေး အစောင့် ဆရာဝန် အသံ သူစိမ်း အမေ အဖေ သူငယ်ချင်း'),
        speaker_label_hints=_fs('ယောက်ျား မိန်းမ အစောင့် ဆရာဝန် အသံ သူစိမ်း မင်း ခင်ဗျား ရှင်'),
        common_nouns=_fs('ယောက်ျား မိန်းမ ကလေး အစောင့် ဆရာဝန် အသံ သူစိမ်း'),
        titles=_fs('ဦး ဒေါ် ကို မ မောင် ဆရာ ဆရာမ'),
        detect_function_words=_fs('ကျွန်တော် ကျွန်မ မင်း သူ သူမ ငါတို့ ဒီ ဟို နှင့် ဒါပေမဲ့ မ ဟုတ် ကျေးဇူး မင်္ဂလာပါ'),
        detect_distinctive_chars='ကခဂဃငစဆဇဈညဋဌဍဎဏတထဒဓနပဖဗဘမယရလဝသဟဠအာိီုူေဲံ့း်ျြွှ',
    ),
}

# 通用安全基线（用于 und 或 40 种语言之外的其他语言）
UND_PACK = LanguagePack(
    code='und',
    name_zh='未知语言（通用安全基线）',
    scripts=(),
    space_delimited=True,
    has_case=True,
    support_tier='safe_baseline',
)


def get_language_pack(tag: str | None, *, text_script: str = '') -> LanguagePack:
    """获取语言包；支持地域回退（如 es-419 -> es, nb/nn -> no），严禁跨文字系统继承。"""
    norm = normalize_bcp47(tag)
    if norm == 'und':
        return UND_PACK
    base = base_language(norm)
    pack = LANGUAGE_PACKS.get(base)
    if pack is None:
        return UND_PACK

    # 校验显式脚本子标签（如 sr-Latn / sr-Cyrl）或当前文本脚本与目标语种脚本一致，严禁跨脚本继承
    sub_script = tag_script_subtag(norm)
    # Hans/Hant 区分简繁写法，Unicode 脚本检测对两者都返回 Hani。
    if base == 'zh' and sub_script in ('Hans', 'Hant'):
        sub_script = 'Hani'
    if sub_script:
        if pack.scripts and sub_script not in pack.scripts:
            return UND_PACK
        if text_script and text_script not in ('Common', 'Inherited') and text_script != sub_script:
            return UND_PACK
    if text_script and text_script not in ('Common', 'Inherited') and pack.scripts:
        if text_script not in pack.scripts:
            return UND_PACK
    return pack


def list_supported_languages() -> list[dict]:
    """返回 40 种语言清单与资源版本元数据（供 UI 下拉、诊断与发布清单）。"""
    out = []
    for code in SUPPORTED_40_LANGUAGES:
        p = LANGUAGE_PACKS[code]
        out.append({
            'code': p.code,
            'name_zh': p.name_zh,
            'scripts': list(p.scripts),
            'space_delimited': p.space_delimited,
            'is_rtl': p.is_rtl,
            'support_tier': p.support_tier,
            'version': p.version,
        })
    return out
