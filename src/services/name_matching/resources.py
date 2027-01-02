"""40 种源语言首轮验收范围的离线可审计语言资源包与 BCP 47 规范化。

所有语言先享受通用 Unicode 安全能力（防词内截断、防切字素、保护区隔离）；
各语种按需加载本语种的歧义词、说话人标签建议词、功能词、冠词/限定词、
敬称/助词、省音规则与特征词频，绝不把英文停用词跨语种污染其他语言。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
import re

RESOURCE_VERSION = '2027.01.01-v3.7'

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
    subject_pronouns: frozenset[str] = frozenset()
    channel_labels: frozenset[str] = frozenset()
    body_labels: frozenset[str] = field(init=False)
    occupation_labels: frozenset[str] = frozenset()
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

    def __post_init__(self):
        # 职业也需要通称歧义保护。合并一次，让所有旧调用方继续看到完整的提示词集合。
        object.__setattr__(self, 'speaker_label_hints', self.speaker_label_hints | self.occupation_labels)

        # 保留旧版英语词表，避免改变显式回退项目。
        object.__setattr__(self, 'body_labels', self.speaker_label_hints | self.subject_pronouns | self.channel_labels)


def _fs(s: str) -> frozenset[str]:
    return frozenset(s.split())


def _phrases(s: str) -> frozenset[str]:
    """按竖线 `|` 分隔保留含空格的多词短语（如越南语 đàn ông / 印尼语 orang asing / 阿语 لا أحد）。"""
    return frozenset(p.strip() for p in s.split('|') if p.strip())


LANGUAGE_PACKS: dict[str, LanguagePack] = {
    # ==================== 1. 西欧语言 (5) ====================
    'en': LanguagePack(
        subject_pronouns=_fs('i you he she it we they'), channel_labels=_fs('phone telephone cellphone smartphone'),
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
            'all anybody anyone aunt auntie baby both boy boys bro brother buddy class cousin '
            'creature crowd dad daddy daughter dude everybody everyone father figure folks '
            'gentlemen girl girls grandad grandma grandpa granny group guy guys he her him husband '
            "i it kid kids ladies ma'am madam mama man ma’am me men miss mister mom momma mommy "
            'monster mother mum mummy narrator nephew niece nobody others papa parents people '
            'person player pops shadow she sir sis sister somebody someone son stranger strangers '
            'student students system them they thing things uncle unknown us voice voices we wife '
            'woman women you'
        ),
        occupation_labels=_phrases(
            'bartender|boss|butler|captain|cashier|chef|clerk|coach|doctor|doctors|driver|guard|'
            'guards|maid|manager|nurse|nurses|officer|officers|police|police officer|policeman|'
            'policemen|policewoman|professor|receptionist|security guard|shop assistant|shopkeeper|'
            'soldier|soldiers|teacher|teachers|waiter|waitress'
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
            'I Me My Mine Myself You Your Yours Yourself '
            'Yourselves He Him His Himself She Her Hers Herself '
            'It Its Itself We Us Our Ours Ourselves They Them Their Theirs Themselves '
            'The A An This That These Those Some Any All Both Each Every '
            'Another Other Such Much Many More Most One Two Three '
            'Everyone Everybody Someone Somebody Anyone Anybody '
            'Nobody Nothing Something Anything Everything None '
            'Who Whom Whose What Which Where When Why How '
            'Am Is Are Was Were Be Been Being Have Has Had Do Does Did '
            'Can Could Would Should Shall Must Might Let '
            'And But Or So If Because Though Although While Until '
            'Unless Then Than As For To From In Into On At By '
            'With Without Of About After Before Over Out Up Down Not '
            'Only Just Also Too Very Even Still Again Already '
            'Here There Now Today Tomorrow Yesterday Always Never Sometimes Maybe Perhaps '
            'Really Please Anyway Actually Finally Later Ago Yet Almost Probably Ready '
            'Yes No Yeah Yep Nope Nah Okay OK Sure Right Fine Good Great Nice '
            'Excellent Enough Wrong Absolutely Exactly Certainly Course Sorry '
            'Thank Thanks Welcome Hello Hi Hey Goodbye Bye '
            'Oh Ah Uh Um Hmm Huh Hm Eh Aha Wow Oops Well Wait Listen Look Come Stop See Go Get '
            'Say Tell Ask Know Think Want Take Give Make Like Use Work Watch '
            'Start Play Continue Resume Save Load Settings Preferences '
            'Options Quit Exit Return Back Next Previous '
            'Skip Auto History Help Menu Main Game Gallery Replay '
            'Confirm Cancel Delete Close Version Language '
            'Monday Tuesday Wednesday Thursday Friday Saturday Sunday '
            'Queen King Prince Princess Prof Gosh Damn Hell Fuck Shit Ooh Ugh Whoa Yay Alright '
            'Chapter Episode Day Night Morning Afternoon Evening End Music Audio Video Screen '
            'Quicksave Quickload Rollback Savegame Fullscreen Windowed Volume Speed Text Dialogue '
            'Enabled Disabled Page Slot Empty File Files Loading Saving Default Reset Restart '
            'Left Middle Click Button Mouse Keyboard Space Enter Escape Shift Ctrl Tab Hide Show '
            'Open Select Choose Change Fast Forward Display Window Mode'
        ),
    ),
    'es': LanguagePack(
        subject_pronouns=_fs('tú usted ustedes vos vosotras vosotros'), channel_labels=_fs('teléfono móvil celular'),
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
            'alguien amiga amigo ansiedad chica chicas chico chicos clase delincuente desconocida '
            'desconocido encapuchado extraña extraño figura gente grupo hermana hermano hombre '
            'hombres madre mamá mujer mujeres multitud nadie narrador niña niñas niño niños oso '
            'padre papá señor señora señorita sistema sombra todos tú usted ustedes voces vos '
            'vosotras vosotros voz'
        ),
        occupation_labels=_fs(
            'ayudante camarera camarero camareros capitana capitán conductor doctor doctora '
            'enfermera enfermero guardia guardias jefa jefe maestra maestro médica médicas médico '
            'médicos operario policía policías profesor profesora recepcionista repartidor segurata '
            'soldado soldados tatuador taxista'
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
            'Yo Tú Usted Ustedes Él Ella Nosotros Nosotras Vosotros '
            'Vosotras Ellos Ellas Vos Me Te Se Nos Os Le Les '
            'Mi Mis Tu Tus Su Sus Nuestro Nuestra El La Los Las Un Una '
            'Unos Unas Este Esta Esto Estos Estas Ese Esa Eso '
            'Esos Esas Aquel Aquella Todo Todos Todas Algo Nada Alguien Nadie '
            'Qué Que Quién Quiénes Cuál Cuáles Cómo Como '
            'Cuándo Cuando Dónde Donde Adónde Cuánto '
            'Soy Eres Es Somos Son Estoy Estás Está Estamos Están Era He '
            'Has Hay Tengo Tiene Tienes Tenemos Puede Puedo '
            'Y O Ni Si Sí No Pero Porque Por Para Aunque Mientras '
            'Pues Entonces También Tampoco Así Muy Más Menos '
            'A Al Del De En Con Sin Sobre Entre Hasta Desde Hacia Antes '
            'Después Aquí Ahí Allí Ahora Ya Siempre Nunca Sólo Solo '
            'Hola Adiós Buen Buenos Días Buenas Noches Tardes Gracias Favor Perdón Perdona Lo '
            'Siento Bueno Bien Claro Vale Mira Oye Ven Espera Vamos Vaya '
            'Verdad Quizás Quizá Perdone Disculpa Disculpe Oiga Escucha Hey '
            'Ah Ay Oh Eh Venga Hombre Chicos Chicas Señor Señora '
            'Inicio Iniciar Empezar Comenzar Jugar Continuar Guardar '
            'Cargar Partida Menú Principal Opciones Preferencias '
            'Ajustes Configuración Volver Atrás Salir Regresar Siguiente '
            'Anterior Saltar Historial Ayuda Aceptar Cancelar'
        ),
    ),
    'fr': LanguagePack(
        subject_pronouns=_fs('tu vous'), channel_labels=_fs('téléphone portable'),
        code='fr', name_zh='法语', scripts=('Latn',), support_tier='experimental',
        allow_elision_left=True,
        ambiguous_words=_fs(
            'homme femme garçon fille enfant enfants garde docteur médecin '
            'voix foule inconnu inconnue étranger étrangère mère père ami amie '
            'monsieur madame mademoiselle tout tous personne ombre ange rose fleur'
        ),
        speaker_label_hints=_fs(
            'ami amie enfant enfants femme fille foule garçon homme inconnu inconnue madame '
            'monsieur mère narrateur père système tu voix vous étranger étrangère'
        ),
        occupation_labels=_fs(
            'capitaine docteur docteure garde infirmier infirmière médecin médecins policier '
            'policière professeur professeure serveur serveuse soldats'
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
        unknown_stopwords=_fs(
            'Je Tu Il Elle On Nous Vous Ils Elles Me Te Se Moi Toi Soi '
            'Lui Leur Mon Ma Mes Ton Ta Tes Son Sa Ses Nos Vos '
            'Le La Les Un Une Des Ce Cet Cette Ces Ça Cela Ceci Tout Tous Rien Quelque Personne '
            'Qui Que Quoi Quel Quelle Quand Où Comment Pourquoi Combien '
            'Suis Es Est Sommes Êtes Sont Était Ai As Avons Avez Ont Fait Peut Peux Veux Faut '
            'Et Ou Mais Donc Car Parce Si Alors Aussi Avec Sans Pour Dans De '
            'Du Au Aux À Sur Par Chez En Sous Dont Ne Pas Plus '
            'Très Bien Mal Encore Déjà Maintenant Ici Là Toujours Jamais Vraiment Juste '
            'Bonjour Bonsoir Salut Merci Pardon Oui Non Désolé '
            'Désolée Bon Bienvenue Voilà Allez Attends Regarde '
            "C'est C’est C'était C’était J'ai J’ai J'étais J’étais "
            "J'en J’en J'y J’y N'est N’est D'accord D’accord "
            "Qu'est Qu’est Qu'il Qu’il Qu'elle Qu’elle S'il S’il Peut-être "
            'Ah Oh Eh Euh Hein Bah Oups '
            'Commencer Démarrer Jouer Continuer Sauvegarder Charger '
            'Sauvegarde Chargement Menu Principal Options '
            'Préférences Paramètres Retour Revenir Quitter Suivant '
            'Précédent Passer Historique Aide Annuler Confirmer'
        ),
    ),
    'pt': LanguagePack(
        subject_pronouns=_fs('tu você vocês'), channel_labels=_fs('telefone celular telemóvel'),
        code='pt', name_zh='葡萄牙语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'homem mulher menino menina garoto garota criança guarda doutor médico '
            'voz multidão desconhecido desconhecida estranho mãe pai amigo amiga '
            'senhor senhora todos ninguém alguém sombra flor rosa lua sol'
        ),
        speaker_label_hints=_fs(
            'amiga amigo criança desconhecida desconhecido estranho garota garoto homem menina '
            'menino mulher multidão mãe narrador pai senhor senhora sistema tu você vocês voz'
        ),
        occupation_labels=_fs(
            'capitão doutor doutora enfermeira enfermeiro guarda médica médico professor professora'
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
        unknown_stopwords=_fs(
            'Eu Tu Você Vocês Ele Ela Nós Vós Eles Elas Me Te Se '
            'Mim Nos Lhe Meu Minha Seu Sua Nosso Nossa '
            'O A Os As Um Uma Uns Umas Este Esta Estes Esse Essa Isto Isso '
            'Aquilo Aquele Aquela Tudo Todos Nada Alguém Ninguém '
            'Que Quem Qual Quais Como Quando Onde Quanto Porquê Porque Por '
            'Para Com Sem De Do Da Dos Das Em No Na Nas Ao À '
            'Sou És É Somos São Era Foi Estou Está Estamos '
            'Estão Tenho Tem Temos Têm Pode Posso Vai '
            'E Ou Mas Então Também Não Nem Ainda Já Mais Muito Só '
            'Assim Antes Depois Sempre Nunca Agora Aqui Ali Lá '
            'Sim Claro Certo Bom Boa Bem Olá Oi Adeus Tchau Alô Obrigado '
            'Obrigada Favor Desculpa Desculpe '
            'Espera Ah Oh Ei Uau Espere Olha Vamos '
            'Iniciar Começar Jogar Continuar Salvar Guardar Carregar Jogo '
            'Menu Principal Preferências Opções Configurações '
            'Definições Voltar Sair Próximo Anterior Pular '
            'Saltar Histórico Ajuda Cancelar Confirmar'
        ),
    ),
    'it': LanguagePack(
        subject_pronouns=_fs('tu voi'), channel_labels=_fs('telefono cellulare'),
        code='it', name_zh='意大利语', scripts=('Latn',), support_tier='experimental',
        allow_elision_left=True,
        ambiguous_words=_fs(
            'uomo donna ragazzo ragazza bambino bambina guardia dottore medico '
            'voce folla sconosciuto sconosciuta straniero madre padre amico amica '
            'signore signora tutti nessuno qualcuno ombra fiore rosa luna sole'
        ),
        speaker_label_hints=_fs(
            'amica amico bambina bambino donna folla madre narratore padre qualcuno ragazza ragazzo '
            'sconosciuta sconosciuto signora signore sistema straniero tu uomo voce voi'
        ),
        occupation_labels=_fs(
            'capitano dottore dottoressa guardia infermiera infermiere medico professore '
            'professoressa'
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
        unknown_stopwords=_fs(
            'Io Tu Lui Lei Noi Voi Loro Mi Ti Ci Vi Si Me Te '
            'Gli Mio Tuo Tua Suo Sua Nostro Nostra '
            'Il Lo La I Le Un Uno Una Questo Questa Quello Quella '
            'Questi Queste Tutto Tutti Qualcosa Niente Nessuno '
            'Che Chi Cosa Come Dove Quando Perché Quale Quanto '
            'Sono Sei È Siamo Siete Era Ho Hai Ha Abbiamo Avete Hanno Posso Puoi Voglio '
            'E Ed O Ma Se Non Ne Anche Però Quindi Allora Per Con Di '
            'Del Della A Al Alla Da In Su Senza Tra Fra '
            'Qui Qua Lì Là Ora Adesso Poi Ancora Già Sempre Solo Più Molto Davvero '
            "C'è C’è Com'è Com’è Cos'è Cos’è Dov'è Dov’è Anch'io Anch’io "
            'Sì No Certo Bene Va Buono Ciao Salve Grazie Prego Scusa '
            'Scusi Ehi Ah Oh Beh Aspetta Guarda Vieni Andiamo '
            'Inizia Avvia Gioca Continua Salva Carica Salvataggio '
            'Caricamento Menù Menu Principale Opzioni Preferenze '
            'Impostazioni Indietro Torna Esci Avanti Salta Cronologia Aiuto Annulla Conferma'
        ),
    ),

    # ==================== 2. 日耳曼语言 (5) ====================
    'de': LanguagePack(
        subject_pronouns=_fs('du ihr sie'), channel_labels=_fs('telefon handy'),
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
            'alle du erzähler frau fremde fremder freund freundin ihr jemand junge kind mann menge '
            'mutter mädchen niemand sie stimme system unbekannte unbekannter vater'
        ),
        occupation_labels=_fs(
            'arzt doktor kapitän kellner kellnerin krankenschwester lehrer lehrerin polizist '
            'polizistin professor professorin soldat wache ärzte ärztin'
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
        subject_pronouns=_fs('je jij jullie u'), channel_labels=_fs('telefoon mobiel'),
        code='nl', name_zh='荷兰语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'man vrouw jongen meisje kind bewaker dokter arts stem menigte '
            'onbekende vreemdeling moeder vader vriend vriendin iedereen niemand'
        ),
        speaker_label_hints=_fs(
            'je jij jongen jullie kind man meisje menigte moeder niemand onbekende stem systeem u '
            'vader verteller vreemdeling vriend vriendin vrouw'
        ),
        occupation_labels=_fs('arts bewaker dokter kapitein leraar verpleegkundige'),
        common_nouns=_fs('man vrouw jongen meisje kind bewaker dokter stem onbekende moeder vader'),
        determiners=_fs('de het een deze dit die dat mijn jouw zijn haar ons onze elke alle andere'),
        titles=_fs('meneer mevrouw dokter kapitein'),
        detect_function_words=_fs(
            'de het een en van ik te dat die in is was voor met niet op zijn '
            'maar om hem dan zou of wat mijn men dit zo door over ze zich bij '
            'ook tot je mij uit der daar haar naar heb hoe heeft hebben wij jullie'
        ),
        detect_distinctive_chars='ëïéèöü',
        unknown_stopwords=_fs(
            'Ik Jij Je U Hij Zij Ze Wij We Jullie Mij Me Jou Hem '
            'Haar Ons Hen Hun Mijn Jouw Uw Onze Zijn Zich '
            'De Het Een Deze Dit Die Dat Wat Wie Waar Wanneer '
            'Waarom Hoe Welke Iets Niets Alles Iedereen '
            'Ben Bent Is Was Waren Heb Hebben Heeft Hebt Kan Kun Wil Zou Zal Moet '
            'En Of Maar Als Want Omdat Dus Dan Ook Niet Geen Wel '
            'Nog Al Alleen Nu Hier Daar Zo Echt Heel Weer '
            'Van Voor Met Zonder In Op Aan Te Om Bij Naar Uit Over Door Tot Na '
            'Ja Nee Hallo Hoi Dag Dank Bedankt Alsjeblieft Alstublieft '
            'Goed Oké Zeker Sorry Oh Ah Hé Nou Wacht Kijk Kom '
            'Start Starten Spelen Doorgaan Hervatten Opslaan Laden '
            'Menu Hoofdmenu Opties Voorkeuren Instellingen '
            'Terug Afsluiten Stoppen Volgende Vorige Overslaan '
            'Geschiedenis Hulp Annuleren Bevestigen'
        ),
    ),
    'sv': LanguagePack(
        subject_pronouns=_fs('du ni'), channel_labels=_fs('telefon mobil'),
        code='sv', name_zh='瑞典语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'man kvinna pojke flicka barn vakt läkare doktor röst okänd främling '
            'mamma pappa mor far vän alla ingen någon'
        ),
        speaker_label_hints=_fs(
            'barn berättare du far flicka främling kvinna mamma man mor ni någon okänd pappa pojke '
            'röst vän'
        ),
        occupation_labels=_fs('doktor läkare lärare sjuksköterska vakt'),
        common_nouns=_fs('man kvinna pojke flicka barn vakt läkare röst okänd främling'),
        determiners=_fs('en ett den det de denna detta dessa min mitt mina din ditt hans hennes vår'),
        detect_function_words=_fs(
            'och att det som en på är av för med till den har de inte om ett '
            'men var jag hon han vi ni kan ska från vid eller så här där nu '
            'också bara mycket alla vad vem hur när varför hej tack ja nej'
        ),
        detect_distinctive_chars='åäöÅÄÖ',
        unknown_stopwords=_fs(
            'Jag Du Han Hon Vi Ni De Mig Dig Honom Henne Oss Er '
            'Dem Sig Min Mitt Din Ditt Hennes Vår '
            'En Ett Den Det Denna Detta Dessa Alla Allt Något '
            'Ingen Vad Vem När Var Hur Varför Vilken '
            'Är Har Hade Kan Ska Skulle Vill Måste Får '
            'Och Eller Men Om För Att Som Så Inte Bara Också Mycket '
            'Nu Här Där Då Aldrig Alltid Redan Verkligen '
            'I På Till Med Utan Från Av Vid Efter '
            'Ja Nej Hej Hejsan Tack Snälla Förlåt Ursäkta Okej '
            'Bra Visst Åh Oj Hallå Vänta Titta Kom '
            'Starta Spela Fortsätt Spara Ladda Meny Huvudmeny '
            'Inställningar Alternativ Tillbaka Avsluta Nästa '
            'Föregående Hoppa Historik Hjälp Avbryt Bekräfta'
        ),
    ),
    'da': LanguagePack(
        subject_pronouns=_fs('du'), channel_labels=_fs('telefon mobil'),
        code='da', name_zh='丹麦语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'mand kvinde dreng pige barn vagt læge doktor stemme ukendt fremmed '
            'mor far ven alle ingen nogen'
        ),
        speaker_label_hints=_fs(
            'barn dig dreng du far fortæller fremmed ingen kvinde mand mor nogen pige stemme ukendt '
            'ven'
        ),
        occupation_labels=_fs('doktor læge lærer sygeplejerske vagt'),
        common_nouns=_fs('mand kvinde dreng pige barn vagt læge stemme ukendt fremmed'),
        determiners=_fs('en et den det de denne dette disse min mit mine din dit hans hendes vores'),
        detect_function_words=_fs(
            'og at det i en til er som på for med han af den ikke der var mig '
            'sig men et har om vi min havde ham hun nu over da fra du ud sin '
            'dem os op man hans hvor eller hvad skal selv her alle vil blive '
            'hej ved meget været hvorfor hvordan godt før dette disse også kunne skulle tak'
        ),
        detect_distinctive_chars='æøåÆØÅ',
        unknown_stopwords=_fs(
            'Jeg Du Han Hun Vi I De Mig Dig Ham Hende Os Jer Dem '
            'Sig Min Mit Mine Din Dit Hendes Sin Vores '
            'En Et Den Det Denne Dette Disse Alle Alt Noget Hvad '
            'Hvem Hvordan Hvor Hvorfor Hvornår Hvilken '
            'Er Var Være Været Blive Har Havde Kan Kunne Vil Ville Skal Skulle Må '
            'Og Eller Men Hvis Fordi At Som Så Ikke Kun Også Meget '
            'Nu Her Der Da Altid Aldrig Bare Selv Lige '
            'På Til For Fra Med Uden Af Om Over Ved Før Efter Ud Op '
            'Ja Nej Hej Hallo Tak Undskyld Vær Venlig Godt Okay Nå Åh Vent Se Kom '
            'Start Spil Fortsæt Gem Indlæs Hent Menu Hovedmenu '
            'Indstillinger Valg Tilbage Afslut Næste Forrige '
            'Spring Historik Hjælp Annuller Bekræft'
        ),
    ),
    'no': LanguagePack(
        subject_pronouns=_fs('du dere'), channel_labels=_fs('telefon mobil'),
        code='no', name_zh='挪威语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'mann kvinne gutt jente barn vakt lege doktor stemme ukjent fremmed '
            'mor far venn alle ingen noen'
        ),
        speaker_label_hints=_fs(
            'barn dere du far forteller fremmed gutt ingen jente kvinne mann mor noen stemme ukjent '
            'venn'
        ),
        occupation_labels=_fs('doktor lege lærer sykepleier vakt'),
        common_nouns=_fs('mann kvinne gutt jente barn vakt lege stemme ukjent fremmed'),
        determiners=_fs('en ei et den det de denne dette disse min mi mitt dine hans hennes vår'),
        detect_function_words=_fs(
            'og i det er på som med til en av for ikke har den om et men var '
            'jeg han hun vi de kan skal fra ved eller så her der nå også bare '
            'mye alle hva hvem hvordan når hvorfor hei takk ja nei jeg deg meg'
        ),
        detect_distinctive_chars='æøåÆØÅ',
        unknown_stopwords=_fs(
            'Jeg Eg Du Han Hun Ho Vi Me Dere De Dei Meg Deg Ham '
            'Henne Oss Dem Seg Min Mitt Din Ditt Hennes Vår '
            'En Ei Et Eit Den Det Denne Dette Disse Alle Alt Noe Hva Kva '
            'Hvem Kven Hvor Kor Hvordan Korleis Hvorfor Kvifor Når '
            'Er Var Være Har Hadde Kan Kunne Vil Ville Skal Skulle Må '
            'Og Eller Men Hvis Om Fordi At Som Så Ikke Ikkje Bare '
            'Berre Også Mye Nå No Her Der Da Alltid Aldri '
            'I På Til For Fra Frå Med Uten Av Ved Etter '
            'Ja Nei Hei Hallo Takk Unnskyld Vær Snill Bra Greit Ok Oi Å Vent Se Kom '
            'Start Spill Fortsett Lagre Last Inn Meny Hovedmeny '
            'Innstillinger Valg Tilbake Avslutt Neste Forrige '
            'Hopp Historikk Hjelp Avbryt Bekreft'
        ),
    ),

    # ==================== 3. 欧洲其他语言 (5) ====================
    'fi': LanguagePack(
        subject_pronouns=_fs('sinä te'), channel_labels=_fs('puhelin kännykkä'),
        code='fi', name_zh='芬兰语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'mies nainen poika tyttö lapsi vartija lääkäri ääni tuntematon vieras '
            'äiti isä ystävä kaikki kukaan joku'
        ),
        speaker_label_hints=_fs(
            'isä kertoja kukaan lapsi mies nainen poika sinä te tuntematon tyttö vieras ystävä äiti '
            'ääni'
        ),
        occupation_labels=_fs('lääkäri opettaja sairaanhoitaja vartija'),
        common_nouns=_fs('mies nainen poika tyttö lapsi vartija lääkäri ääni tuntematon'),
        detect_function_words=_fs(
            'ja on ei se että oli hän ovat mutta kun niin kuin minä sinä me te he '
            'tai jos nyt tässä siellä vielä myös vain kaikki mitä kuka missä '
            'milloin miksi hei kiitos kyllä tämän sen hänen minun sinun'
        ),
        detect_distinctive_chars='äöÄÖ',
        unknown_stopwords=_fs(
            'Minä Sinä Hän Me Te He Mä Sä Minun Sinun Hänen Meidän '
            'Teidän Heidän Minua Sinua Minulle Sinulle '
            'Se Ne Tämä Tuo Nämä Nuo Sen Tämän Kaikki Joku Jotain Mitään Kuka '
            'Mikä Mitä Miksi Miten Kuinka Missä Mistä Minne Milloin '
            'Olen Olet On Olemme Olette Ovat Oli Olisi En Et Ei Emme Ette Eivät Voi Voit '
            'Ja Tai Vai Mutta Jos Niin Että Kun Kuin Koska Myös Vain Nyt '
            'Tässä Täällä Tuolla Siellä Sitten Jo Vielä Aina Koskaan '
            'Kyllä Joo Hei Moi Kiitos Anteeksi Hyvä Selvä Okei No Ai Oho Odota Katso Tule '
            'Aloita Pelaa Jatka Tallenna Lataa Valikko Päävalikko Asetukset Takaisin '
            'Lopeta Poistu Seuraava Edellinen Ohita Historia Ohje Peruuta'
        ),
    ),
    'pl': LanguagePack(
        subject_pronouns=_fs('ty wy'), channel_labels=_fs('telefon komórka'),
        code='pl', name_zh='波兰语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'mężczyzna kobieta chłopak dziewczyna dziecko strażnik lekarz głos '
            'nieznajomy nieznajoma obcy matka ojciec przyjaciel wszyscy nikt ktoś'
        ),
        speaker_label_hints=_fs(
            'chłopak dziecko dziewczyna głos kobieta ktoś matka mężczyzna narrator nieznajoma '
            'nieznajomy nikt obcy ojciec przyjaciel ty wszyscy wy'
        ),
        occupation_labels=_fs('lekarz nauczyciel nauczycielka pielęgniarka strażnik'),
        common_nouns=_fs('mężczyzna kobieta chłopak dziewczyna dziecko strażnik lekarz głos nieznajomy'),
        detect_function_words=_fs(
            'nie się jest na to że do w z i a o jak ale co dla czy lub już '
            'tylko bardzo jeszcze teraz tutaj tam zawsze nigdy wszystko nic '
            'ja ty on ona my wy oni one ten ta to mój twój cześć dziękuję tak'
        ),
        detect_distinctive_chars='ąćęłńóśźżĄĆĘŁŃÓŚŹŻ',
        unknown_stopwords=_fs(
            'Ja Ty On Ona Ono My Wy Oni One Mnie Mi Ci Cię Ciebie Go '
            'Jej Ją Mu Nas Was Ich Się Mój Twój Nasz Wasz '
            'Ten Ta To Te Wszystko Nic Kto Co Gdzie Kiedy Jak Dlaczego Czemu Który Czy '
            'Jestem Jesteś Jest Jesteśmy Są Był Była Było Będzie Mam Masz Ma Mogę Możesz Chcę '
            'I A Ale Lub Albo Bo Jeśli Gdy Że Więc Nie Tylko Też Już Jeszcze '
            'Teraz Tutaj Tu Tam Także Naprawdę Bardzo Zawsze Nigdy '
            'W We Z Ze Na Do Od O Dla Po Przez Za Przed Bez '
            'Tak Cześć Witaj Hej Dzień Dobry Dobrze Dziękuję Dzięki Proszę '
            'Przepraszam Jasne Oczywiście Och Ach No Czekaj Patrz '
            'Start Zacznij Rozpocznij Graj Kontynuuj Zapisz Wczytaj Zapis '
            'Odczyt Menu Główne Opcje Ustawienia Preferencje '
            'Wróć Wstecz Wyjdź Zakończ Dalej Pomiń Historia Pomoc Anuluj'
        ),
    ),
    'cs': LanguagePack(
        subject_pronouns=_fs('ty vy'), channel_labels=_fs('telefon mobil'),
        code='cs', name_zh='捷克语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'muž žena chlapec dívka dítě stráž lékař doktor hlas neznámý neznámá '
            'cizinec matka otec přítel všichni nikdo někdo'
        ),
        speaker_label_hints=_fs(
            'chlapec cizinec dítě dívka hlas matka muž neznámá neznámý nikdo někdo otec přítel ty '
            'vy vypravěč všichni žena'
        ),
        occupation_labels=_fs('doktor lékař lékařka stráž učitel učitelka'),
        common_nouns=_fs('muž žena chlapec dívka dítě stráž lékař hlas neznámý'),
        detect_function_words=_fs(
            'je se na v a to že s z do pro o ale jako co jak když nebo už '
            'jen velmi ještě teď tady tam vždy nikdy všechno nic já ty on ona '
            'my vy oni ten ta tento můj tvůj ahoj děkuji ano ne jsou byl byla'
        ),
        detect_distinctive_chars='áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ',
        unknown_stopwords=_fs(
            'Já Ty On Ona Ono My Vy Oni Ony Mě Mně Mi Tě Ti Ho Mu '
            'Ji Nás Vás Jejich Se Si Můj Tvůj Náš Váš '
            'Ten Ta To Tento Tato Tohle Všechno Nic Něco Kdo Co Kde Kam Kdy Jak Proč Který '
            'Jsem Jsi Je Jsme Jste Jsou Byl Byla Bylo Bude Mám Máš Má Můžu Můžeš Chci '
            'A I Ale Nebo Protože Tak Když Pokud Že Jako Ne Jen Také Taky '
            'Už Ještě Teď Tady Tam Pak Vždy Nikdy Opravdu Velmi '
            'V Ve Na Z Ze O S Do Od Pro Po Bez Za '
            'Ano Jo Ahoj Dobrý Dobře Zdravím Děkuji Děkuju Díky Prosím '
            'Promiň Promiňte Jasně Aha Ach Hej Počkej Podívej '
            'Začít Spustit Hrát Pokračovat Uložit Načíst Ukládání '
            'Načítání Menu Hlavní Nabídka Volby Nastavení Předvolby '
            'Zpět Konec Ukončit Další Přeskočit Historie Nápověda Zrušit'
        ),
    ),
    'ro': LanguagePack(
        subject_pronouns=_fs('tu voi'), channel_labels=_fs('telefon mobil'),
        code='ro', name_zh='罗马尼亚语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'bărbat femeie băiat fată copil paznic doctor medic voce necunoscut '
            'străin mamă tată prieten toți nimeni cineva'
        ),
        speaker_label_hints=_fs(
            'băiat bărbat cineva copil fată femeie mamă narator necunoscut nimeni prieten străin '
            'tată toți tu voce voi'
        ),
        occupation_labels=_fs('doctor medic paznic profesoară profesor'),
        common_nouns=_fs('bărbat femeie băiat fată copil paznic doctor voce necunoscut'),
        detect_function_words=_fs(
            'și de în la cu pe nu este sunt un una o să că dar sau pentru '
            'mai foarte bine acum aici acolo mereu niciodată tot nimic eu tu el ea '
            'noi voi ei ele acest această cine ce cum când unde salut mulțumesc da'
        ),
        detect_distinctive_chars='ăâîșțĂÂÎȘȚşţŞŢ',
        unknown_stopwords=_fs(
            'Eu Tu El Ea Noi Voi Ei Ele Mă Te Se Îl Îi Ne Vă '
            'Le Mine Tine Meu Mea Tău Ta Lui Lor '
            'Un O Una Acest Această Asta Aici Acolo Tot Toate '
            'Nimic Ce Cine Când Cum Unde De Care Cât '
            'Sunt Ești Este E Suntem Sunteți Era Am Ai Are Avem Pot Poți Vreau '
            'Și Sau Dar Dacă Că Să Pentru Cu Fără Din La În Pe Ca Nu Nici Așa Doar '
            'Încă Apoi Acum Atunci Deja Foarte Chiar Mereu Niciodată '
            'Da Salut Bună Bun Bine Mulțumesc Mersi Rog Scuze '
            'Sigur Bineînțeles Hei Ah Of Hai Stai Uite '
            'Începe Joacă Continuă Salvează Încarcă Salvare '
            'Încărcare Meniu Principal Opțiuni Setări Preferințe '
            'Înapoi Ieșire Ieși Următorul Istoric Ajutor Anulează'
        ),
    ),
    'hu': LanguagePack(
        subject_pronouns=_fs('te ti ön'), channel_labels=_fs('telefon mobil'),
        code='hu', name_zh='匈牙利语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'férfi nő fiú lány gyerek őr orvos doktor hang ismeretlen idegen '
            'anya apa barát mindenki senki valaki'
        ),
        speaker_label_hints=_fs(
            'anya apa barát fiú férfi gyerek hang idegen ismeretlen lány mindenki narrátor nő senki '
            'te ti valaki ön'
        ),
        occupation_labels=_fs('doktor orvos tanár ápoló őr'),
        common_nouns=_fs('férfi nő fiú lány gyerek őr orvos hang ismeretlen idegen'),
        determiners=_fs('a az egy ez az ilyen olyan minden sok néhány'),
        detect_function_words=_fs(
            'a az és nem egy is hogy volt van vagy de mert ha csak még már '
            'nagyon itt ott most mindig soha minden semmi én te ő mi ti ők '
            'ez ezt azt ki mi hol mikor miért hogyan szia köszönöm igen'
        ),
        detect_distinctive_chars='áéíóöőúüűÁÉÍÓÖŐÚÜŰ',
        unknown_stopwords=_fs(
            'Én Te Ő Mi Ti Ők Engem Téged Őt Nekem Neked Neki Minket Veled '
            'A Az Egy Ez Ezt Azt Ilyen Olyan Minden Semmi Valami Ki '
            'Mit Miért Mikor Hol Hová Hogy Hogyan Milyen '
            'Vagyok Vagy Van Vagyunk Vagytok Vannak Volt Lesz Nincs Kell Tudom Tudod '
            'És De Mert Ha Akkor Is Nem Ne Sem Csak Még Már Most '
            'Itt Ott Aztán Mindig Soha Nagyon Tényleg '
            'Igen Szia Sziasztok Helló Köszönöm Köszi Kérlek Bocs '
            'Bocsánat Jó Jól Rendben Persze Hát Ó Hé Várj Nézd Gyere '
            'Kezdés Indítás Játék Folytatás Mentés Betöltés Menü '
            'Főmenü Beállítások Vissza Kilépés Tovább Következő '
            'Átugrás Előzmények Súgó Mégse'
        ),
    ),

    # ==================== 4. 其他拉丁文字语言 (5) ====================
    'tr': LanguagePack(
        subject_pronouns=_fs('sen siz'), channel_labels=_fs('telefon'),
        code='tr', name_zh='土耳其语', scripts=('Latn',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'adam kadın çocuk kız erkek muhafız doktor ses bilinmeyen yabancı '
            'anne baba arkadaş herkes kimse biri'
        ),
        speaker_label_hints=_fs(
            'adam anlatıcı anne arkadaş baba bilinmeyen biri erkek herkes kadın kimse kız sen ses '
            'siz yabancı çocuk'
        ),
        occupation_labels=_fs('doktor hemşire muhafız öğretmen'),
        common_nouns=_fs('adam kadın çocuk kız erkek muhafız doktor ses bilinmeyen yabancı'),
        determiners=_fs('bir bu şu o her bazı bütün tüm diğer başka'),
        detect_function_words=_fs(
            've bir bu da de için ile değil ama veya çok daha en gibi kadar '
            'ben sen o biz siz onlar ne kim nerede nasıl neden ne zaman '
            'evet hayır merhaba teşekkürler şimdi burada orada hep hiç var yok'
        ),
        detect_distinctive_chars='çğıİöşüÇĞÖŞÜ',
        unknown_stopwords=_fs(
            'Ben Sen O Biz Siz Onlar Beni Seni Onu Bizi Sizi '
            'Bana Sana Ona Benim Senin Onun Bizim Sizin '
            'Bir Bu Şu Bunlar Şey Her Hiç Kim Ne Neyi Neden Niye '
            'Nasıl Nerede Nereye Nereden Hangi Zaman Kaç '
            'Var Yok Değil Olur Oldu Biliyorum Bilmiyorum '
            'Ve Veya Ama Fakat Çünkü Eğer Yani İçin İle Gibi Kadar Da De Ki Mı '
            'Mi Mu Mü Çok Daha En Sadece Bile Şimdi Burada Orada '
            'Sonra Önce Bugün Zaten Hep Asla Gerçekten '
            'Evet Hayır Merhaba Selam Teşekkür Teşekkürler Sağ Peki Tamam Lütfen '
            'Özür Affedersin İyi Tabii Nasılsın Ah Hey Hadi Bekle Bak Gel '
            'Başla Başlat Oyna Devam Et Kaydet Yükle Kayıt Menü Ana Ayarlar Seçenekler '
            'Tercihler Geri Dön Çık Çıkış Sonraki Atla Geçmiş Yardım İptal'
        ),
    ),
    'vi': LanguagePack(
        subject_pronouns=_fs('bạn'), channel_labels=_phrases('điện thoại'),
        code='vi', name_zh='越南语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_phrases(
            'anh|em|chị|cô|chú|bác|ông|bà|người|đàn ông|phụ nữ|cậu bé|cô bé|'
            'bác sĩ|bảo vệ|giọng nói|người lạ|mẹ|bố|cha|bạn|mọi người|ai'
        ),
        speaker_label_hints=_phrases(
            'anh|bà|bạn|bố|cha|chú|chị|cô|cô bé|cậu bé|em|giọng nói|mẹ|mọi người|người|người lạ|'
            'phụ nữ|ông|đàn ông'
        ),
        occupation_labels=_phrases('bác sĩ|bảo vệ|cô giáo|giáo viên|y tá'),
        common_nouns=_phrases('người|đàn ông|phụ nữ|bác sĩ|bảo vệ|mẹ|bố|cha|bạn|giọng nói'),
        titles=_phrases('anh|chị|em|ông|bà|cô|chú|bác|thầy|cô giáo'),
        detect_function_words=_fs(
            'là và của có không trong một được cho với này đó những các tôi bạn '
            'anh em chị cô chú ông bà chúng họ sẽ đã đang rất nhiều cũng nhưng '
            'vì nếu khi đâu ai gì sao chào cảm ơn vâng không phải'
        ),
        detect_distinctive_chars='ăâđêôơưĂÂĐÊÔƠƯáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ',
        unknown_stopwords=_fs(
            'Tôi Bạn Anh Chị Em Mình Ta Tao Mày Nó Họ Chúng Tớ Cậu Các Ông Bà Cô Chú '
            'Cái Này Đó Đây Kia Ai Gì Sao Tại Vì Đâu Nào Thế Bao Giờ '
            'Là Có Không Được Phải Đã Đang Sẽ Muốn Biết Thể '
            'Và Nhưng Nếu Khi Thì Mà Với Của Cho Về Trong Một Những '
            'Rất Nhiều Quá Cũng Rồi Chỉ Vẫn Lại Thật Bây '
            'Xin Chào Cảm Ơn Vâng Dạ Đúng Vậy Ừ À Ồ Nhé Nha Đi '
            'Đợi Khoan Đừng Đến Làm Nói Lỗi '
            'Bắt Đầu Chơi Tiếp Tục Lưu Tải Trò Trình Đơn Tùy Tuỳ Chọn Cài '
            'Đặt Quay Trở Thoát Bỏ Qua Lịch Sử Trợ Giúp Hủy'
        ),
    ),
    'id': LanguagePack(
        subject_pronouns=_fs('anda kamu kalian'), channel_labels=_fs('telepon ponsel'),
        code='id', name_zh='印尼语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_phrases(
            'pria|wanita|laki-laki|perempuan|anak|penjaga|dokter|suara|asing|orang asing|'
            'ibu|bapak|pak|bu|ayah|teman|semua|tidak|siapa|seseorang'
        ),
        speaker_label_hints=_phrases(
            'anak|anda|asing|ayah|bapak|bu|ibu|kalian|kamu|laki-laki|orang asing|pak|perempuan|pria|'
            'seseorang|suara|teman|wanita'
        ),
        occupation_labels=_fs('dokter guru kapten penjaga perawat'),
        common_nouns=_phrases('pria|wanita|anak|penjaga|dokter|suara|orang asing|ibu|bapak|ayah|teman'),
        titles=_fs('pak bapak bu ibu mas mbak kak kakak bang dokter kapten'),
        detect_function_words=_fs(
            'yang dan di ke dari untuk dengan pada ini itu adalah tidak aku kamu '
            'dia kita kami mereka akan sudah sedang bisa harus sangat juga tapi '
            'tetapi karena jika kalau ketika apa siapa mana bagaimana mengapa halo terima kasih ya'
        ),
        unknown_stopwords=_fs(
            'Saya Aku Kamu Anda Dia Ia Kami Kita Kalian Mereka Kau Gua Gue Lo Diriku '
            'Ini Itu Yang Semua Apa Siapa Kapan Mana Kenapa Mengapa Bagaimana Berapa '
            'Adalah Ada Bisa Akan Harus Sudah Belum Sedang Mau Ingin Tahu Jangan Bukan '
            'Dan Atau Tetapi Tapi Kalau Jika Karena Ketika Untuk Dengan Dari '
            'Di Ke Pada Dalam Tanpa Tidak Tak Nggak Gak Juga Saja '
            'Sini Sana Sekarang Lalu Lagi Sangat Benar Memang Hanya Masih Selalu '
            'Ya Iya Halo Hai Selamat Terima Kasih Tolong Silakan Maaf '
            'Baik Oke Tentu Ah Wah Hei Ayo Tunggu Lihat '
            'Mulai Main Lanjut Lanjutkan Simpan Muat Menu Utama Preferensi Pengaturan '
            'Opsi Kembali Keluar Berikutnya Lewati Riwayat Bantuan Batal'
        ),
    ),
    'ms': LanguagePack(
        subject_pronouns=_fs('anda awak kamu'), channel_labels=_fs('telefon'),
        code='ms', name_zh='马来语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_phrases(
            'lelaki|perempuan|wanita|budak|pengawal|doktor|suara|asing|orang asing|'
            'ibu|bapa|ayah|emak|kawan|semua|tiada|sesiapa'
        ),
        speaker_label_hints=_phrases(
            'anda|asing|awak|ayah|bapa|budak|emak|ibu|kamu|kawan|lelaki|orang asing|perempuan|'
            'sesiapa|suara|tiada|wanita'
        ),
        occupation_labels=_fs('doktor guru jururawat kapten pengawal'),
        common_nouns=_phrases('lelaki|perempuan|wanita|budak|pengawal|doktor|suara|orang asing|ibu|bapa|ayah|kawan'),
        titles=_fs('encik puan cik tuan datuk pak mak abang kakak doktor kapten'),
        detect_function_words=_fs(
            'yang dan di ke dari daripada untuk dengan pada ini itu ialah adalah '
            'tidak tak saya awak kamu dia kita kami mereka akan telah sedang boleh '
            'mesti sangat juga tetapi tapi kerana jika apabila apa siapa mana bagaimana mengapa'
        ),
        unknown_stopwords=_fs(
            'Saya Aku Awak Kamu Dia Ia Anda Kami Kita Kalian Mereka Kau '
            'Ini Itu Yang Semua Apa Siapa Bila Mana Mengapa Kenapa Bagaimana Berapa '
            'Adalah Ialah Ada Boleh Akan Mesti Sudah Belum '
            'Sedang Mahu Nak Tahu Telah Jangan Bukan '
            'Dan Atau Tetapi Tapi Kalau Jika Kerana Apabila Untuk Dengan '
            'Dari Daripada Di Ke Pada Dalam Tanpa Tidak Tak Juga '
            'Sini Sana Sekarang Kemudian Lagi Sangat Betul Hanya Masih Selalu '
            'Ya Helo Hai Selamat Terima Kasih Tolong Sila Maaf '
            'Baik Okey Tentu Ah Wah Hei Mari Tunggu Lihat '
            'Mula Mulakan Main Teruskan Sambung Simpan Muat Menu Utama Tetapan Pilihan '
            'Keutamaan Kembali Keluar Seterusnya Langkau Sejarah Bantuan Batal'
        ),
    ),
    'fil': LanguagePack(
        subject_pronouns=_fs('ikaw kayo'), channel_labels=_fs('telepono cellphone'),
        code='fil', name_zh='菲律宾语', scripts=('Latn',), support_tier='experimental',
        ambiguous_words=_fs(
            'lalaki babae bata guwardiya doktor boses estranghero nanay tatay '
            'kaibigan lahat walang sino kuya ate'
        ),
        speaker_label_hints=_fs(
            'ate babae bata boses estranghero ikaw ka kaibigan kayo kuya lalaki nanay tatay walang'
        ),
        occupation_labels=_fs('doktor guro guwardiya kapitan nars'),
        common_nouns=_fs('lalaki babae bata guwardiya doktor boses estranghero nanay tatay kaibigan'),
        titles=_fs('kuya ate tatay nanay tito tita lolo lola mang aling doktor kapitan'),
        detect_function_words=_fs(
            'ang ng sa mga na at ay hindi oo ako ikaw ka siya kami tayo kayo sila '
            'ito iyan iyon para dahil kung pero ngunit kaya ano sino saan kailan '
            'paano bakit po ho salamat kumusta talaga lang din rin naman'
        ),
        unknown_stopwords=_fs(
            'Ako Ikaw Ka Siya Kami Tayo Kayo Sila Ko Mo Niya Namin Natin '
            'Ninyo Nila Akin Iyo Kanya Atin Amin Inyo Kanila '
            'Ang Mga Ng Nang Si Ni Sa Ito Iyan Yan Iyon Yun Lahat '
            'Wala Ano Sino Kailan Saan Bakit Paano Alin '
            'Ay At O Pero Ngunit Kung Dahil Para Kaya Kapag Na Pa Ba Po Ho Din Rin '
            'Lang Lamang Naman Pala Nga Dito Diyan Doon Ngayon Talaga '
            'Oo Opo Hindi Huwag Kumusta Kamusta Salamat Pasensya Paki '
            'Sige Ayos Tama Uy Hoy Naku Teka Sandali Tara '
            'Simula Simulan Maglaro Ipagpatuloy Tuloy Ituloy Magpatuloy Ibalik '
            'Bumalik Balik Lumabas Susunod Laktawan Tulong Kasaysayan '
            'Pangunahing Menu Opsyon Pagpipilian Kagustuhan Mag-save Mag-load I-save I-load'
        ),
    ),

    # ==================== 5. 西里尔与希腊文字 (5) ====================
    'ru': LanguagePack(
        subject_pronouns=_fs('ты вы'), channel_labels=_fs('телефон мобильник'),
        code='ru', name_zh='俄语', scripts=('Cyrl',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'мужчина женщина парень девушка мальчик девочка охранник врач доктор '
            'голос толпа незнакомец незнакомка мать отец друг подруга все никто кто'
        ),
        speaker_label_hints=_fs(
            'вы голос девочка девушка друг женщина мальчик мать мужчина незнакомец незнакомка отец '
            'парень подруга рассказчик толпа ты'
        ),
        occupation_labels=_fs(
            'врач врачи доктор капитан медсестра охранник охранники полицейский солдат учитель '
            'учительница'
        ),
        common_nouns=_fs('мужчина женщина парень девушка мальчик девочка охранник врач голос незнакомец'),
        detect_function_words=_fs(
            'и в во не что он на я с со как а то все она так его но да ты к у же '
            'вы за бы по только ее мне было вот от меня еще нет о из ему теперь '
            'когда даже ну вдруг ли если уже или ни быть был него до вас нибудь '
            'привет спасибо хорошо очень здесь там сейчас всегда никогда'
        ),
        detect_distinctive_chars='ыэъёЫЭЪЁ',
        unknown_stopwords=_fs(
            'Я Ты Он Она Оно Мы Вы Они Меня Мне Тебя Тебе Его Её Ее Ему Ей Него Неё '
            'Нее Нему Ней Них Нас Нам Вас Вам Их Им Себя Мой Твой Наш Ваш '
            'Это Этот Эта Эти То Тот Все Всё Ничего Никто Что Кто Как '
            'Где Куда Откуда Когда Почему Зачем Какой Сколько '
            'Есть Быть Был Была Было Были Будет Могу Можешь Знаю Хочу Надо Можно '
            'И А Но Или Если Чтобы Потому В Во На С Со К У О Об '
            'По От До За Из Для Про Без Не Ни Же Бы Ли '
            'Так Только Очень Даже Ещё Еще Уже Сейчас Теперь Здесь Тут Там '
            'Вот Тогда Потом Вдруг Тоже Всегда Никогда Правда '
            'Да Нет Ну Ладно Хорошо Конечно Привет Здравствуй Здравствуйте Пока '
            'Спасибо Будь Пожалуйста Извини Извините Прости Простите '
            'Понял Понятно Может Лучше Ой Ах Ох Эй Ага Угу Давай Подожди Стой Смотри '
            'Начать Старт Играть Продолжить Сохранить Загрузить '
            'Сохранение Загрузка Игра Главное Меню Настройки Параметры '
            'Назад Вернуться Выход Выйти Далее Пропустить История Помощь Справка Отмена'
        ),
    ),
    'uk': LanguagePack(
        subject_pronouns=_fs('ти ви'), channel_labels=_fs('телефон'),
        code='uk', name_zh='乌克兰语', scripts=('Cyrl',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'чоловік жінка хлопець дівчина дитина охоронець лікар голос незнайомець '
            'мати батько друг подруга всі ніхто хтось'
        ),
        speaker_label_hints=_fs(
            'батько ви голос дитина друг дівчина жінка мати незнайомець оповідач подруга ти хлопець '
            'хтось чоловік'
        ),
        occupation_labels=_fs('вчитель вчителька лікар лікарка медсестра охоронець'),
        common_nouns=_fs('чоловік жінка хлопець дівчина дитина охоронець лікар голос незнайомець'),
        detect_function_words=_fs(
            'і в у не що він на я з як а то все вона так його але та ти до '
            'ви за по тільки її мені було від мене ще ні про із йому тепер '
            'коли навіть якщо вже або привіт дякую добре дуже тут там зараз'
        ),
        detect_distinctive_chars='їєґіЇЄҐІ',
        unknown_stopwords=_fs(
            'Я Ти Він Вона Воно Ми Ви Вони Мене Мені Тебе Тобі Його Її Йому Їй '
            'Нього Неї Ньому Ній Них Нас Нам Вас Вам Їх Їм Мій Твій Наш Ваш '
            'Це Цей Ця Ці То Все Всі Усі Нічого Ніхто Що Хто Як Де '
            'Куди Звідки Коли Чому Навіщо Який Скільки '
            'Є Бути Був Була Було Були Буде Можу Можеш Знаю Хочу Треба Можна '
            'І Й А Але Та Або Чи Якщо Щоб Бо Тому В У На З Із '
            'Зі До Від По За Для Про Без Не Ж Би '
            'Тільки Лише Дуже Навіть Ще Вже Уже Зараз Тепер Тут Там '
            'Ось Тоді Потім Також Завжди Ніколи Справді '
            'Так Ні Ну Гаразд Добре Звісно Привіт Вітаю Дякую '
            'Спасибі Будь Ласка Вибач Вибачте Перепрошую '
            'Ой Ах Ох Гей Ага Давай Зачекай Чекай Стій Дивись '
            'Почати Початок Грати Продовжити Зберегти Завантажити Збереження '
            'Завантаження Гра Головне Меню Налаштування Параметри '
            'Назад Повернутися Вихід Вийти Далі Пропустити Історія Допомога Довідка Скасувати'
        ),
    ),
    'bg': LanguagePack(
        subject_pronouns=_fs('ти вие'), channel_labels=_fs('телефон'),
        code='bg', name_zh='保加利亚语', scripts=('Cyrl',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'мъж жена момче момиче дете пазач лекар доктор глас непознат '
            'майка баща приятел всички никой някой'
        ),
        speaker_label_hints=_fs(
            'баща вие всички глас дете жена майка момиче момче мъж непознат никой приятел разказвач '
            'ти'
        ),
        occupation_labels=_fs('доктор лекар пазач учител учителка'),
        common_nouns=_fs('мъж жена момче момиче дете пазач лекар глас непознат'),
        detect_function_words=_fs(
            'и в на да не се за с от по че но като това този тази тези той тя '
            'те ние вие аз ти му ги го ме теб или ако само много добре здравей '
            'благодаря тук там сега винаги никога какво кой къде кога защо'
        ),
        detect_distinctive_chars='ъщюяЪЩЮЯ',
        unknown_stopwords=_fs(
            'Аз Ти Той Тя То Ние Вие Те Мен Мене Ме Теб Тебе Му Го '
            'Нас Ни Вас Ви Ги Им Се Си Мой Твой Наш Ваш '
            'Това Този Тази Тези Всичко Нищо Някой Какво Кой Коя Как Къде Кога Защо Колко Какъв '
            'Съм Е Сме Сте Са Беше Ще Има Няма Мога Можеш Искам Знам Трябва '
            'И В Във На За С Със От До По Че Но Като Или Ако Защото Не Ли Да '
            'Така Само Много Още Вече Тук Там Сега После Тогава Винаги Никога Наистина '
            'Здравей Здравейте Здрасти Благодаря Моля Извинявай Извинете '
            'Добре Разбира Чао Ей Ох Ах Ами Хайде Чакай Виж '
            'Начало Започни Играй Продължи Запази Зареди Запис '
            'Запазване Зареждане Игра Главно Меню Настройки Опции '
            'Назад Върни Изход Излез Напред Пропусни История Помощ Отказ'
        ),
    ),
    'sr': LanguagePack(
        subject_pronouns=_fs('ти ви ti vi'), channel_labels=_fs('телефон telefon'),
        code='sr', name_zh='塞尔维亚语', scripts=('Cyrl', 'Latn'), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'човек жена дечак девојка чувар лекар глас странац непознати '
            'čovek žena dečak devojka čuvar lekar glas stranac nepoznati'
        ),
        speaker_label_hints=_fs(
            'devojka dečak glas nepoznati stranac ti vi čovek žena ви глас девојка дечак жена '
            'непознати странац ти човек'
        ),
        occupation_labels=_fs('lekar učitelj učiteljica čuvar лекар учитељ учитељица чувар'),
        common_nouns=_fs('човек жена дечак девојка чувар лекар глас странац čovek žena dečak devojka'),
        detect_function_words=_fs(
            'и у је да не се за са од на али као што овај ова ово он она они '
            'ми ви ја ти или ако само веома добро здраво хвала овде тамо сада '
            'i u je da ne se za sa od na ali kao što ovaj ova ovo on ona oni '
            'mi vi ja ti ili ako samo veoma dobro zdravo hvala ovde tamo sada'
        ),
        detect_distinctive_chars='ђјљњћџЂЈЉЊЋЏđčćšžĐČĆŠŽ',
        unknown_stopwords=_fs(
            'Ја Ти Он Она Оно Ми Ви Они Оне Мене Ме Тебе Те Нас Вас '
            'Му Га Њега Јој Је Њих Се Мој Твој Наш Ваш '
            'Овај Ова Ово То Тај Све Ништа Неко Нешто Ко Шта '
            'Што Када Кад Где Како Зашто Колико Који '
            'Сам Си Смо Сте Су Био Била Било Ћу Ћеш Ће Није Нисам Нема Могу Знам '
            'И У Да Не За Са Од На О Из Али Као Или Ако Јер Ли '
            'Па Само Веома Још Већ Баш Увек Никад '
            'Овде Ту Тамо Сада Сад Онда Тако Стварно '
            'Здраво Ћао Хеј Хвала Молим Извини Извините Добро '
            'Наравно Важи Аха Ох Хајде Чекај Види '
            'Почни Почетак Започни Играј Настави Сачувај Учитај Снимање '
            'Чување Учитавање Мени Главни Опције Подешавања '
            'Назад Излаз Изађи Даље Прескочи Историја Помоћ Откажи '
            'Ja Ti On Ona Ono Mi Vi Oni One Mene Me Tebe Te Nas Vas '
            'Mu Ga Njega Joj Je Njih Se Moj Tvoj Naš Vaš '
            'Ovaj Ova Ovo To Taj Sve Ništa Neko Nešto Ko Šta '
            'Što Kada Kad Gde Kako Zašto Koliko Koji '
            'Sam Si Smo Ste Su Bio Bila Bilo Ću Ćeš Će Nije Nisam Nema Mogu Znam '
            'I U Da Ne Za Sa Od Na O Iz Ali Kao Ili Ako Jer Li '
            'Pa Samo Veoma Još Već Baš Uvek Nikad '
            'Ovde Tu Tamo Sada Sad Onda Tako Stvarno '
            'Zdravo Ćao Hej Hvala Molim Izvini Izvinite Dobro '
            'Naravno Važi Aha Oh Hajde Čekaj Vidi '
            'Počni Početak Započni Igraj Nastavi Sačuvaj Učitaj Snimanje '
            'Čuvanje Učitavanje Meni Glavni Opcije Podešavanja '
            'Nazad Izlaz Izađi Dalje Preskoči Istorija Pomoć Otkaži'
        ),
    ),
    'el': LanguagePack(
        subject_pronouns=_fs('εσύ εσείς'), channel_labels=_fs('τηλέφωνο κινητό'),
        code='el', name_zh='希腊语', scripts=('Grek',), support_tier='experimental',
        conservative_morphology=True,
        ambiguous_words=_fs(
            'άνδρας γυναίκα αγόρι κορίτσι παιδί φρουρός γιατρός φωνή άγνωστος '
            'ξένος μητέρα πατέρας φίλος όλοι κανείς κάποιος'
        ),
        speaker_label_hints=_fs(
            'άγνωστος άνδρας αγόρι αφηγητής γυναίκα εσείς εσύ κάποιος κανείς κορίτσι μητέρα ξένος '
            'παιδί πατέρας φίλος φωνή όλοι'
        ),
        occupation_labels=_fs('γιατρός δάσκαλος δασκάλα νοσοκόμα φρουρός'),
        common_nouns=_fs('άνδρας γυναίκα αγόρι κορίτσι παιδί φρουρός γιατρός φωνή άγνωστος'),
        determiners=_fs('ο η το οι τα τον την του της έναν μια ένα αυτός αυτή αυτό'),
        detect_function_words=_fs(
            'και το τη τον της του τα οι να σε με για από δεν θα είναι ήταν '
            'αλλά ότι πως μου σου του μας σας τους εγώ εσύ αυτός αυτή εμείς '
            'εδώ εκεί τώρα πάντα ποτέ πολύ καλά γεια ευχαριστώ ναι όχι'
        ),
        detect_distinctive_chars='αβγδεζηθικλμνξοπρστυφχψωςάέήίόύώ',
        unknown_stopwords=_fs(
            'Εγώ Εσύ Εμείς Εσείς Αυτός Αυτή Αυτό Αυτοί Αυτές '
            'Αυτά Μου Σου Μας Σας Τους Εμένα Εσένα '
            'Ο Η Το Οι Τα Τον Τη Την Του Της Τις Ένα Μια Ένας Μία Όλα Κάτι Τίποτα '
            'Τι Ποιος Ποια Ποιο Πού Που Πότε Πώς Πως Γιατί Πόσο '
            'Είμαι Είσαι Είναι Είμαστε Είστε Ήταν Έχω Έχεις Έχει Μπορώ Θέλω Ξέρω '
            'Και Ή Αλλά Ότι Αν Όταν Να Θα Για Με Σε Από Χωρίς Στο Στην Στον Δεν Μη Μην Μα '
            'Έτσι Μόνο Πολύ Ακόμα Ήδη Τώρα Εδώ Εκεί Τότε Μετά Πάντα Ποτέ Πάλι Πραγματικά '
            'Ναι Όχι Καλά Εντάξει Φυσικά Γεια Χαίρετε Καλημέρα Καλησπέρα Ευχαριστώ '
            'Παρακαλώ Συγγνώμη Συγνώμη Αχ Ω Έλα Περίμενε Λοιπόν Ωραία '
            'Έναρξη Αρχή Ξεκίνα Παιχνίδι Συνέχεια Αποθήκευση Φόρτωση '
            'Μενού Κύριο Ρυθμίσεις Επιλογές Προτιμήσεις '
            'Πίσω Επιστροφή Έξοδος Επόμενο Παράλειψη Ιστορικό Βοήθεια Ακύρωση'
        ),
    ),

    # ==================== 6. 中东及相关 RTL 语言 (4) ====================
    'ar': LanguagePack(
        subject_pronouns=_fs('أنت أنتم أنتما أنتن'), channel_labels=_fs('هاتف الهاتف جوال'),
        code='ar', name_zh='阿拉伯语', scripts=('Arab',), has_case=False, is_rtl=True,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_phrases(
            'رجل|امرأة|فتى|فتاة|طفل|حارس|طبيب|صوت|مجهول|غريب|أم|أب|صديق|الجميع|لا أحد'
        ),
        speaker_label_hints=_phrases(
            'أب|أم|أنت|أنتم|أنتما|أنتن|الجميع|الراوي|امرأة|رجل|صديق|صوت|طفل|غريب|فتاة|فتى|لا أحد|'
            'مجهول'
        ),
        occupation_labels=_fs(
            'الحارس الطبيب الطبيبة المعلم المعلمة الممرض الممرضة حارس طبيب طبيبة معلم معلمة ممرض '
            'ممرضة'
        ),
        common_nouns=_fs('رجل امرأة فتى فتاة طفل حارس طبيب صوت مجهول غريب'),
        detect_function_words=_fs(
            'في من على إلى عن مع هذا هذه ذلك تلك التي الذي الذين أن إن لا لم لن '
            'ما هو هي هم نحن أنت أنا كان كانت يكون ليس أو ثم لكن جدا هنا هناك '
            'الآن دائما أبدا كل بعض شيء مرحبا شكرا نعم'
        ),
        detect_distinctive_chars='ةىءأإؤئآ',
    ),
    'fa': LanguagePack(
        subject_pronouns=_fs('تو شما'), channel_labels=_fs('تلفن موبایل'),
        code='fa', name_zh='波斯语', scripts=('Arab',), has_case=False, is_rtl=True,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'مرد زن پسر دختر کودک نگهبان پزشک دکتر صدا ناشناس غریبه مادر پدر دوست همه هیچکس'
        ),
        speaker_label_hints=_fs('تو دختر دوست راوی زن شما صدا غریبه مادر مرد ناشناس همه هیچکس پدر پسر کودک'),
        occupation_labels=_fs('دکتر معلم نگهبان پرستار پزشک'),
        common_nouns=_fs('مرد زن پسر دختر کودک نگهبان پزشک صدا ناشناس غریبه'),
        detect_function_words=_fs(
            'و در به از که را این آن با برای است هست بود شد می نه یک هم اما یا '
            'اگر چون خیلی خوب اینجا آنجا الان همیشه هرگز همه هیچ من تو او ما شما آنها '
            'سلام ممنون بله خیر چه کی کجا چرا چطور'
        ),
        detect_distinctive_chars='پچژگکی\u200c',
    ),
    'he': LanguagePack(
        subject_pronouns=_fs('אתה את אתם אתן'), channel_labels=_fs('טלפון נייד'),
        code='he', name_zh='希伯来语', scripts=('Hebr',), has_case=False, is_rtl=True,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_phrases(
            'איש|אישה|ילד|ילדה|נער|נערה|שומר|רופא|קול|אלמוני|זר|אמא|אבא|חבר|כולם|אף אחד'
        ),
        speaker_label_hints=_phrases(
            'אבא|איש|אישה|אלמוני|אמא|אף אחד|את|אתה|אתם|אתן|זר|חבר|ילד|ילדה|כולם|מספר|נער|נערה|קול'
        ),
        occupation_labels=_fs('מורה רופא רופאה שומר'),
        common_nouns=_fs('איש אישה ילד ילדה שומר רופא קול אלמוני זר'),
        detect_function_words=_fs(
            'את של על לא אני אתה את הוא היא אנחנו אתם הם זה זאת אלה עם גם '
            'אבל או אם כי מה מי איפה מתי למה איך כאן שם עכשיו תמיד אף פעם '
            'כל שלום תודה כן בסדר מאוד טוב היה הייתה'
        ),
        detect_distinctive_chars='אבגדהוזחטיכלמנסעפצקרשת',
    ),
    'ur': LanguagePack(
        subject_pronouns=_fs('آپ تم تو'), channel_labels=_fs('فون موبائل'),
        code='ur', name_zh='乌尔都语', scripts=('Arab',), has_case=False, is_rtl=True,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'آدمی عورت لڑکا لڑکی بچہ محافظ ڈاکٹر آواز اجنبی نامعلوم ماں باپ دوست سب کوئی'
        ),
        speaker_label_hints=_fs('آدمی آواز آپ اجنبی باپ بچہ تم تو دوست راوی سب عورت لڑکا لڑکی ماں نامعلوم کوئی'),
        occupation_labels=_fs('استاد محافظ نرس ڈاکٹر'),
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
        subject_pronouns=_fs('आप तुम तू'), channel_labels=_fs('फ़ोन फोन मोबाइल'),
        code='hi', name_zh='印地语', scripts=('Deva',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'आदमी औरत लड़का लड़की बच्चा रक्षक डॉक्टर आवाज़ अजनबी अनजान माँ पिता दोस्त सब कोई'
        ),
        speaker_label_hints=_fs(
            'अजनबी अनजान आदमी आप आवाज़ औरत कथावाचक कोई तुम तू दोस्त पिता बच्चा माँ लड़का लड़की सब'
        ),
        occupation_labels=_fs('डॉक्टर नर्स रक्षक शिक्षक शिक्षिका'),
        common_nouns=_fs('आदमी औरत लड़का लड़की रक्षक डॉक्टर आवाज़ अजनबी अनजान'),
        detect_function_words=_fs(
            'है हैं था थी थे का के की को में से पर और यह वह मैं तुम आप हम वे '
            'नहीं हाँ क्या कौन कहाँ कब क्यों कैसे बहुत अच्छा ठीक अब यहाँ वहाँ '
            'हमेशा कभी लेकिन अगर तो भी लिए साथ नमस्ते धन्यवाद'
        ),
        detect_distinctive_chars='अआइईउऊएऐओऔकखगघचछजझटठडढतथदधनपफबभमयरलवशषसह',
    ),
    'bn': LanguagePack(
        subject_pronouns=_fs('তুমি আপনি আপনারা তোমরা তুই'), channel_labels=_fs('ফোন মোবাইল'),
        code='bn', name_zh='孟加拉语', scripts=('Beng',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'মানুষ মহিলা ছেলে মেয়ে শিশু প্রহরী ডাক্তার কণ্ঠ অচেনা মা বাবা বন্ধু সবাই কেউ'
        ),
        speaker_label_hints=_fs(
            'অচেনা আপনারা আপনি কণ্ঠ কথক কেউ ছেলে তুই তুমি তোমরা বন্ধু বাবা মহিলা মা মানুষ মেয়ে '
            'শিশু সবাই'
        ),
        occupation_labels=_fs('ডাক্তার নার্স প্রহরী শিক্ষক শিক্ষিকা'),
        common_nouns=_fs('মানুষ মহিলা ছেলে মেয়ে প্রহরী ডাক্তার কণ্ঠ অচেনা'),
        detect_function_words=_fs(
            'আমি তুমি সে আমরা তোমরা তারা এই সেই এবং বা কিন্তু না হ্যাঁ কি কে '
            'কোথায় কখন কেন কিভাবে খুব ভালো এখন এখানে সেখানে সব কিছু জন্য থেকে '
            'সঙ্গে আছে ছিল হবে করে করেন ধন্যবাদ নমস্কার'
        ),
        detect_distinctive_chars='অআইঈউঊএঐওঔকখগঘচছজঝটঠডঢতথদধনপফবভমযরলশষসহ',
    ),
    'mr': LanguagePack(
        subject_pronouns=_fs('तू तुम्ही'), channel_labels=_fs('फोन मोबाइल'),
        code='mr', name_zh='马拉地语', scripts=('Deva',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'माणूस स्त्री मुलगा मुलगी मूल रक्षक डॉक्टर आवाज अनोळखी आई वडील मित्र सर्व कोणी'
        ),
        speaker_label_hints=_fs(
            'अनोळखी आई आवाज कोणी तुम्ही तू निवेदक माणूस मित्र मुलगा मुलगी मूल वडील सर्व स्त्री'
        ),
        occupation_labels=_fs('डॉक्टर परिचारिका रक्षक शिक्षक शिक्षिका'),
        common_nouns=_fs('माणूस स्त्री मुलगा मुलगी रक्षक डॉक्टर आवाज अनोळखी'),
        detect_function_words=_fs(
            'आहे आहेत होता होती होते आणि किंवा पण नाही हो मी तू तुम्ही आम्ही ते '
            'हा ही हे तो ती काय कोण कुठे केव्हा का कसे खूप छान आता इथे तिथे '
            'नेहमी कधी सर्व काही साठी पासून बरोबर नमस्कार धन्यवाद माझ्या तुझ्या'
        ),
        detect_distinctive_chars='ळॲऑ',
    ),
    'ta': LanguagePack(
        subject_pronouns=_fs('நீ நீங்கள்'), channel_labels=_fs('தொலைபேசி கைபேசி'),
        code='ta', name_zh='泰米尔语', scripts=('Taml',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'மனிதன் பெண் பையன் சிறுமி காவலர் மருத்துவர் குரல் அந்நியன் அம்மா அப்பா நண்பர்'
        ),
        speaker_label_hints=_fs('அந்நியன் அப்பா அம்மா குரல் சிறுமி நண்பர் நீ நீங்கள் பெண் பையன் மனிதன்'),
        occupation_labels=_fs('ஆசிரியர் காவலர் செவிலியர் மருத்துவர்'),
        common_nouns=_fs('மனிதன் பெண் பையன் சிறுமி காவலர் மருத்துவர் குரல் அந்நியன்'),
        detect_function_words=_fs(
            'நான் நீ அவர் அவள் நாம் நீங்கள் அவர்கள் இது அது மற்றும் ஆனால் '
            'இல்லை ஆம் என்ன யார் எங்கே எப்போது ஏன் எப்படி மிகவும் நல்ல இப்போது '
            'இங்கே அங்கே எல்லாம் வணக்கம் நன்றி என்று ஒரு'
        ),
        detect_distinctive_chars='அஆஇஈஉஊஎஏஐஒஓஔகஙசஞடணதநபமயரலவழளறன',
    ),
    'te': LanguagePack(
        subject_pronouns=_fs('నువ్వు మీరు'), channel_labels=_fs('ఫోన్ మొబైల్'),
        code='te', name_zh='泰卢固语', scripts=('Telu',), has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            'మనిషి మహిళ అబ్బాయి అమ్మాయి కాపలాదారు డాక్టర్ గొంతు అపరిచితుడు అమ్మ నాన్న స్నేహితుడు'
        ),
        speaker_label_hints=_fs('అపరిచితుడు అబ్బాయి అమ్మ అమ్మాయి గొంతు నాన్న నువ్వు మనిషి మహిళ మీరు స్నేహితుడు'),
        occupation_labels=_fs('ఉపాధ్యాయుడు కాపలాదారు డాక్టర్ నర్సు'),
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
        subject_pronouns=_fs('你 你们 你們 妳 妳們 您'), channel_labels=_fs('电话 電話 手机 手機'),
        code='zh', name_zh='中文', scripts=('Hani',), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs(
            '男子 女子 男孩 女孩 女生 男生 男人 女人 少年 少女 老人 守卫 警卫 医生 护士 '
            '老师 学生 声音 众人 陌生人 神秘人 未知 旁白 系统 玩家 母亲 父亲 妈妈 爸爸 '
            '老板 店员 侍者 司机 身影 黑影 怪物 明 '
            '守衛 警衛 醫生 護士 老師 學生 聲音 眾人 系統 母親 父親 媽媽 老闆 店員 司機'
        ),
        speaker_label_hints=_fs(
            '路人 '
            '众人 你 你们 你們 声音 女人 女子 女孩 女生 妈妈 妳 妳們 媽媽 学生 學生 少女 少年 怪物 您 旁白 未知 母亲 母親 父亲 父親 爸爸 玩家 男人 男子 男孩 '
            '男生 眾人 神秘人 系統 系统 老人 聲音 身影 陌生人 黑影'
        ),
        occupation_labels=_fs(
            '侍者 保安 医师 医生 司机 司機 士兵 守卫 守衛 店员 店員 护士 教师 教師 教授 服务员 服務員 老师 老師 老板 老闆 警卫 警官 警察 警衛 護士 醫師 醫生'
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
        subject_pronouns=_fs('あなた あなたたち お前 貴方'), channel_labels=_fs('電話 携帯 スマホ'),
        code='ja', name_zh='日语', scripts=('Hira', 'Kana', 'Hani'), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs(
            '男 女 少年 少女 青年 老人 警備 医者 先生 声 群衆 見知らぬ人 不明 '
            'ナレーター システム プレイヤー 母 父 友達 みんな 誰'
        ),
        speaker_label_hints=_fs(
            'あなた あなたたち お前 みんな システム ナレーター プレイヤー 不明 先生 友達 君 声 女 少女 少年 母 父 男 群衆 老人 見知らぬ人 誰 貴方 青年'
        ),
        occupation_labels=_fs(
            '医師 医者 店員 教師 教授 看護師 警備 警備員 警官 警察官'
        ),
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
        subject_pronouns=_fs('너 너희 당신'), channel_labels=_fs('전화 휴대폰 핸드폰'),
        code='ko', name_zh='韩语', scripts=('Hang',), space_delimited=True, has_case=False,
        support_tier='experimental', conservative_morphology=True,
        ambiguous_words=_fs(
            '남자 여자 소년 소녀 아이 경비 의사 선생님 목소리 군중 낯선사람 '
            '알수없음 내레이터 시스템 엄마 아빠 친구 모두 아무도 누군가'
        ),
        speaker_label_hints=_fs('군중 남자 낯선사람 내레이터 너 너희 누군가 당신 모두 목소리 선생님 소녀 소년 시스템 아무도 아빠 아이 알수없음 엄마 여러분 여자 친구'),
        occupation_labels=_fs(
            '간호사 경비 경비원 경찰 경찰관 교사 의사 점원'
        ),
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
        subject_pronouns=_fs('คุณ พวกคุณ เธอ'), channel_labels=_fs('โทรศัพท์ มือถือ'),
        code='th', name_zh='泰语', scripts=('Thai',), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs('ชาย หญิง เด็ก ยาม หมอ เสียง คนแปลกหน้า แม่ พ่อ เพื่อน ทุกคน'),
        speaker_label_hints=_fs('คนแปลกหน้า คุณ ชาย ทุกคน ผู้บรรยาย พวกคุณ พ่อ หญิง เด็ก เธอ เพื่อน เสียง แม่'),
        occupation_labels=_fs('ครู พยาบาล ยาม หมอ'),
        common_nouns=_fs('ชาย หญิง เด็ก ยาม หมอ เสียง คนแปลกหน้า'),
        titles=_fs('คุณ พี่ น้อง ลุง ป้า น้า อา นาย นาง นางสาว หมอ'),
        detect_function_words=_fs('ฉัน ผม คุณ เขา เธอ เรา พวกเขา นี้ นั้น และ แต่ หรือ ไม่ ใช่ ครับ ค่ะ สวัสดี ขอบคุณ'),
        detect_distinctive_chars='กขคฆงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรลวศษสหฬอฮะาิีึืุูเแโใไ่้๊๋',
    ),
    'km': LanguagePack(
        subject_pronouns=_fs('អ្នក អ្នកឯង'), channel_labels=_fs('ទូរស័ព្ទ'),
        code='km', name_zh='高棉语', scripts=('Khmr',), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs('បុរស ស្ត្រី ក្មេង ឆ្មាំ វេជ្ជបណ្ឌិត សំឡេង ជនចម្លែក ម្តាយ ឪពុក មិត្ត'),
        speaker_label_hints=_fs('ក្មេង ជនចម្លែក បុរស មិត្ត ម្តាយ សំឡេង ស្ត្រី អ្នក អ្នកឯង ឪពុក'),
        occupation_labels=_fs('គ្រូបង្រៀន ឆ្មាំ វេជ្ជបណ្ឌិត'),
        common_nouns=_fs('បុរស ស្ត្រី ក្មេង ឆ្មាំ វេជ្ជបណ្ឌិត សំឡេង ជនចម្លែក'),
        detect_function_words=_fs('ខ្ញុំ អ្នក គាត់ នាង យើង ពួកគេ នេះ នោះ និង ប៉ុន្តែ ឬ មិន បាទ ចាស សួស្តី អរគុណ'),
        detect_distinctive_chars='កខគឃងចឆជឈញដឋឌឍណតថទធនបផពភមយរលវសហឡអាិីឹឺុូួើឿៀេែៃោៅំះៈ',
    ),
    'my': LanguagePack(
        subject_pronouns=_fs('ခင်ဗျား မင်း ရှင်'), channel_labels=_fs('ဖုန်း'),
        code='my', name_zh='缅甸语', scripts=('Mymr',), space_delimited=False, has_case=False,
        support_tier='experimental', conservative_spaceless=True,
        ambiguous_words=_fs('ယောက်ျား မိန်းမ ကလေး အစောင့် ဆရာဝန် အသံ သူစိမ်း အမေ အဖေ သူငယ်ချင်း'),
        speaker_label_hints=_fs('ကလေး ခင်ဗျား မင်း မိန်းမ ယောက်ျား ရှင် သူငယ်ချင်း သူစိမ်း အဖေ အမေ အသံ'),
        occupation_labels=_fs('ဆရာဝန် သူနာပြု အစောင့်'),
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
