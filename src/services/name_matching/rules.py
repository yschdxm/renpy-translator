"""语言感知的局部词义与语法规则（英文窄规则、西班牙语首批规则、多语种普通词/称呼/变体规则）。

核心原则：
1. 英语规则仅在有效语种为 en 时启用，严禁跨语言污染西语、法语、俄语或 und。
2. 未知语种 (und) 不启用任何单语种专属语法，也不因关闭英语歧义表就把 Jack/May 无条件当姓名。
3. 任何语种的排除规则都只作用于单个出现位置，不得屏蔽整句中的其他确定性人名。
"""
from __future__ import annotations

from functools import lru_cache
import re

from .plugins import is_plugin_enabled
from .resources import LANGUAGE_PACKS, LanguagePack, base_language, get_language_pack
from .unicode_text import char_script, safe_casefold

# ---- 英语窄范围语法规则（沿用 v2 验证并通过的精确模式，仅限 lang == 'en'） ----

_EN_PRONOUN_WORDS = frozenset(
    'you me i he she her him we us they them it'.split()
)
_EN_MODAL_AFTER_RE = re.compile(
    r'^\s+(?:I|we|you|he|she|they|it)\s+(?:not\s+)?[a-z]{2,}\b'
)
_EN_LOWER_MODAL_AFTER_RE = re.compile(
    r'^\s+(?:not\s+)?(?:be|have|do|get|go|come|take|make|see|know|want|need|'
    r'like|think|feel|seem|look|find|give|tell|ask|work|try|leave|call|keep|'
    r'let|begin|help|show|hear|play|run|move|live|believe|hold|bring|happen|'
    r'never|always|still|just|also|even|only|soon|already|[a-z]{3,})\b'
)
_EN_LOWER_MODAL_BEFORE_RE = re.compile(
    r'(?:^|[\s,;(—–-])(?:i|we|you|he|she|they|it|who|that|this|there|'
    r'one|anyone|everyone|someone|nobody|nothing|everything|something|all)\s+$',
    re.I,
)
_EN_DET_BEFORE_RE = re.compile(
    r'\b(?:the|a|an|this|that|these|those|my|your|his|her|its|our|their|'
    r'some|any|every|each|another|no|one|two|three|many|few|several|such|'
    r'good|bad|old|young|little|big|small|sweet|poor|dear|dead|real|true|'
    r'same|other|next|last|first|only|own|whole|entire|new|tall|short|'
    r'pretty|cute|nice|strange|weird|creepy|random|single)\s+$',
    re.I,
)
_EN_ALL_BEFORE_RE = re.compile(
    r'\b(?:we|they|you|us|them|it|that|this|these|those|at|after|above|'
    r'for|in|of|not|with|without|from|by|to|on|over|almost|nearly|just|'
    r'about|were|are|is|was|be|been|have|had|has|do|did|can|could|will|'
    r'would|should|got|get|know|see|want|need|like|love|hate|take|give|'
    r'make|keep|lost|lose|left|done|gone|here|there|where)\s+$',
    re.I,
)
_EN_ALL_AFTER_RE = re.compile(
    r'^\s+(?:of|the|my|your|his|her|its|our|their|this|that|these|those|'
    r'right|good|well|day|night|time|year|years|life|way|ways|over|around|'
    r'along|about|alone|together|kinds|sorts|things|people|men|women|girls|'
    r'boys|week|month|morning|evening|afternoon|ready|set|done|gone|here|'
    r'there|out|in|up|down|off|back|because|while|when|if|though|for|to|'
    r'at|with|by|from|is|are|was|were|be|been|have|has|had|will|would|'
    r'can|could|should|must|might|may|do|does|did|just|so|very|too|still|'
    r'even|more|most|less|else)\b'
)
_EN_PRONOUN_BEFORE_RE = re.compile(
    r'\b(?:are|were|do|did|does|can|could|will|would|should|shall|must|'
    r'may|might|have|has|had|am|is|was|be|been|to|for|with|of|at|from|by|'
    r'on|in|into|about|like|than|as|if|when|while|where|why|how|what|who|'
    r'that|which|because|since|until|before|after|unless|though|although|'
    r'and|or|but|so|nor|yet|not|never|just|only|even|still|thank|thanks|'
    r'see|saw|tell|told|ask|asked|give|gave|show|showed|help|helped|love|'
    r'loved|miss|missed|need|needed|want|wanted|know|knew|think|thought|'
    r'hear|heard|call|called|meet|met|let|make|made|take|took|get|got|'
    r'keep|kept|leave|left|find|found|trust|believe|watch|watched|wait|'
    r'excuse|forgive|promise|wish|hope|bet|guess|mean|meant|remember|'
    r'forget|forgot|hate|hated|hurt|kill|save|saved|protect|stop|follow|'
    r'join|kiss|hug|touch|hold|held)\s+$',
    re.I,
)
_EN_PRONOUN_AFTER_RE = re.compile(
    r"^(?:'re|'ve|'ll|'d|'m|'s|\s+(?:are|were|am|is|was|have|has|had|"
    r"do|does|did|don't|doesn't|didn't|can|can't|could|couldn't|"
    r"will|won't|would|wouldn't|should|shouldn't|shall|must|may|might|"
    r'know|think|want|need|see|saw|mean|say|said|go|went|come|came|get|'
    r'got|make|made|take|took|give|gave|feel|felt|look|seem|like|love|'
    r'hate|just|really|actually|even|still|never|always|ever|already|'
    r'also|too|only|all|both|guys|two|here|there|okay|ok|sure|alright|'
    r'ready|fine|good|not|no))\b'
)

# ---- 西班牙语首批规则（第 4.5 节） ----

# 西语介词/动词短语后接抽象名词（如 con ansiedad, de ansiedad, tengo ansiedad, sin miedo）
_ES_ABSTRACT_NOUNS = frozenset(('ansiedad', 'miedo', 'paz', 'fe', 'luz', 'sombra'))
_ES_ABSTRACT_BEFORE_RE = re.compile(
    r'(?:^|[\s,;(¡¿—–-])(?:la|el|una|un|mucha|poca|tanta|demasiada|esta|esa|mi|tu|su|'
    r'con|sin|de|por|en|tengo|tienes|tiene|tenemos|siento|sientes|siente|'
    r'da|daba|produce|causa|lleno\s+de|llena\s+de|ataque\s+de)\s+$',
    re.I,
)
# 西语称呼性/复数普通名词前常见词（如 mis chicos, esos chicos, buenos días chicos, hola chicos）
_ES_GROUP_VOCATIVE_WORDS = frozenset(('chicos', 'chicas', 'niños', 'niñas', 'hombres', 'mujeres'))
_ES_GROUP_VOCATIVE_BEFORE_RE = re.compile(
    r'(?:^|[\s¡¿,;.!?—–-])(?:hola|oye|oigan|vamos|venga|buenos\s+días|buenas\s+tardes|'
    r'buenas\s+noches|gracias|perdón|tranquilos|tranquilas|calma|escuchen|miren|'
    r'esperen|adiós|hasta\s+luego|qué\s+tal|cómo\s+están)\s*,?\s*$',
    re.I,
)
# 西语动物/修饰复合短语（如 el oso hormiguero, un oso polar, el oso pardo）
_ES_NOUN_MODIFIER_AFTER_RE = re.compile(
    r'^\s+(?:hormiguero|polar|pardo|negro|blanco|grande|pequeño|pequeña|joven|viejo|vieja|'
    r'nuevo|nueva|bueno|buena|malo|mala|raro|rara|extraño|extraña|mayor|menor|de\s+\w+)\b',
    re.I,
)
# 句首/从句首感叹词（如 "Hombre, pero si es Jack." / "¡Hombre!"）
_ES_EXCLAMATION_BEFORE_RE = re.compile(r'(?:^|[.!?¡¿—–-]\s*)$')
_ES_EXCLAMATION_AFTER_RE = re.compile(r'^\s*(?:,|!|\.\.\.|…)')

# 西语天体名词语境（Section 5.4 & 8.2: La Luna gira alrededor de la Tierra. vs ¡Luna, ven aquí!）
_ES_CELESTIAL_NOUNS = frozenset(('luna', 'sol'))
_ES_CELESTIAL_BEFORE_RE = re.compile(
    r'(?:^|[\s,;(¡¿—–-])(?:la|el|de\s+la|del|a\s+la|al|bajo\s+la|bajo\s+el|'
    r'hacia\s+la|hacia\s+el|luz\s+de\s+la|luz\s+del|rayos\s+del|cara\s+de\s+la)\s+$',
    re.I,
)
_ES_CELESTIAL_CONTEXT_RE = re.compile(
    r'\b(?:tierra|cielo|estrellas?|planeta|órbita|gira|alrededor|brilla|'
    r'sale|pone|oculta|llena|nueva|menguante|creciente|eclipse|amanecer|'
    r'atardecer|calienta|ilumina|horizonte|nubes|astro|satélite|luz\s+de\s+la|rayos\s+del)\b',
    re.I,
)
# 西语呼语正向证据（如 ¡Luna, ven aquí! / Luna, dime...）
_ES_VOCATIVE_BEFORE_RE = re.compile(r'(?:^|[.!?]\s*|—\s*)[¡¿]\s*$')
_ES_VOCATIVE_AFTER_RE = re.compile(
    r'^\s*,\s*(?:ven|dime|mira|escucha|espera|ayuda|ayúdame|por\s+favor|cuidado|'
    r'vamos|venga|oye|despierta|corre|para|detente|qué|cómo|dónde|por\s+qué|estás|eres|tienes|puedes|no\b)',
    re.I,
)
# 德语称谓正向证据（Section 5.4 & 8.2: Herr Wolf kommt heute. / Ich sah Herrn Wolf.）
_DE_TITLE_BEFORE_RE = re.compile(
    r'(?:^|[\s,;(„"«—–-])(?:Herrn?|Frau|Fräulein|Doktor|Dr\.|Professor|Prof\.|'
    r'Graf|Gräfin|Baron|Baronin|Prinz|Prinzessin|Meister|Kommissar|Inspektor|'
    r'Kapitän|General|Major|Oberst|Onkel|Tante)\s+$'
)

# 提取紧邻前一个词（通用 Unicode）
_PREV_WORD_RE = re.compile(r'([^\W\d_]+)\s+$', re.UNICODE)
_NEXT_CAP_WORD_RE = re.compile(r'^\s+([^\W\d_]+)', re.UNICODE)


def _has_cjk_nearby(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - 16):min(len(text), end + 16)]
    return any('\u3040' <= ch <= '\u9fff' or '\uac00' <= ch <= '\ud7af' for ch in window)


def _is_quoted_standalone(text: str, start: int, end: int) -> bool:
    left = text[start - 1] if start > 0 else ''
    right = text[end] if end < len(text) else ''
    return left in ('"', "'", '“', '‘', '«') and right in ('"', "'", '”', '’', '»')


@lru_cache(maxsize=64)
def subject_pronoun_keys(code: str) -> frozenset[str]:
    return frozenset(safe_casefold(word, code) for word in LANGUAGE_PACKS[code].subject_pronouns)


def is_sentence_pronoun(text: str, start: int, end: int, matched: str, lang: str) -> bool:
    """仅排除有后续正文的句首主语，保留独立标签、呼语和无法确定的词界。"""
    pack = get_language_pack(lang, text_script=char_script(matched[0]))
    if not pack.subject_pronouns or safe_casefold(matched, lang) not in subject_pronoun_keys(pack.code):
        return False
    before = text[:start].rstrip(' \t"“‘«「『¿¡')
    if before and before[-1] not in '.!?…。！？।؟។။\n':
        return False
    after = text[end:]
    if pack.space_delimited and not after.startswith((' ', '\t')):
        return False
    next_char = after.lstrip(' \t')[:1]
    return next_char.islower() if pack.has_case else next_char.isalpha()


def check_ordinary_word_context(
    text: str,
    start: int,
    end: int,
    matched: str,
    *,
    lang: str,
    is_proper_policy: bool = False,
    canonical_name: str = '',
) -> tuple[bool, str, str]:
    """按当前有效语种检查某次出现是否属于明确普通词/感叹语语法位置。

    返回 (is_excluded, reason_code, detail)。
    - 仅在有明确语言证据时排除；句首普通大写、全大写喊话（除显式感叹规则外）保持保守。
    - 绝不在非英语文本上执行英语规则。
    """
    if not matched:
        return False, '', ''
    # 独立引号括住的名称保持保守，不按普通词排除
    if _is_quoted_standalone(text, start, end):
        return False, '', ''

    base = base_language(lang)
    if base == 'und':
        return False, '', ''

    pack = get_language_pack(lang, text_script=char_script(matched[0]))
    if pack.code == 'und':
        return False, '', ''

    if base == 'en':
        ok, detail = _check_english_ordinary(
            text, start, end, matched, pack=pack, is_proper_policy=is_proper_policy,
        )
        if ok:
            return True, 'ordinary_word_context', detail
        return False, '', ''

    if base == 'es':
        return _check_spanish_ordinary(
            text, start, end, matched, pack=pack, is_proper_policy=is_proper_policy,
            canonical_name=canonical_name,
        )

    # 通用语言包规则：感叹词、称谓词（如印尼/马来/菲律宾语 Pak/Ibu/Kuya + 大写专名）、限定词 + 普通名词
    low = matched.lower()
    if (not is_proper_policy
            and pack.exclamations
            and low in pack.exclamations
            and _ES_EXCLAMATION_BEFORE_RE.search(text[:start])
            and _ES_EXCLAMATION_AFTER_RE.match(text[end:])):
        return True, 'ordinary_word_context', f'{pack.name_zh}感叹语用法（{matched}）'

    if not is_proper_policy and pack.titles and low in pack.titles:
        nm = _NEXT_CAP_WORD_RE.match(text[end:])
        if nm and nm.group(1) and nm.group(1)[0].isupper():
            return True, 'ordinary_word_context', f'{pack.name_zh}称谓词用法（{matched} {nm.group(1)}）'

    # 其他支持限定词 + 小写普通名词的语言（fr/pt/it/de/nl/sv/da/no/hu/tr/el）
    if pack.has_case and pack.determiners and pack.common_nouns:
        # 德语普通名词本身首字母大写，此处保守处理：仅排除非 proper 且前接明确限定词的已知普通词
        if not (len(matched) >= 2 and matched.isupper()):
            if low in pack.common_nouns:
                de_cap_allowed = pack.capitalizes_common_nouns and not is_proper_policy and (base != 'de' or is_plugin_enabled('de'))
                if (matched == low) or de_cap_allowed:
                    pm = _PREV_WORD_RE.search(text[:start])
                    if pm and pm.group(1).lower() in pack.determiners:
                        return (
                            True,
                            'ordinary_word_context',
                            f'{pack.name_zh}限定词后的普通名词用法（{pm.group(1)} {matched}）',
                        )

    return False, '', ''


def has_positive_person_context(
    text: str,
    start: int,
    end: int,
    matched: str,
    *,
    lang: str,
) -> tuple[bool, str, str]:
    """检测高置信正向人名语境证据（用于区分德语称谓、西语呼语等与普通名词的同形词）。

    返回 (has_evidence, evidence_code, detail)。
    仅在对应语言插件启用且满足明确句法结构时返回 True。
    """
    if not matched or not matched[0].isupper():
        return False, '', ''
    base = base_language(lang)
    before = text[:start]
    after = text[end:]

    if base == 'de' and is_plugin_enabled('de'):
        tm = _DE_TITLE_BEFORE_RE.search(before)
        if tm:
            title = tm.group(0).strip(' ,;(„"«—–-')
            return True, 'title_person_evidence', f'德语称谓词证据（{title} {matched}）'

    if base == 'es' and is_plugin_enabled('es'):
        # H3 修复：仅在明确呼语结构（逗号 + 后续称呼/祈使句）下提供正向证据，绝不把裸感叹/问句（¡Miedo!/¿Luz?）自动当人名！
        if not _ES_CELESTIAL_BEFORE_RE.search(before):
            if _ES_VOCATIVE_BEFORE_RE.search(before) and re.match(r'^\s*,\s+[^\W\d_]', after, re.UNICODE):
                return True, 'vocative_person_evidence', f'西语呼语人名证据（{matched}）'
            if _ES_EXCLAMATION_BEFORE_RE.search(before) and _ES_VOCATIVE_AFTER_RE.match(after):
                return True, 'vocative_person_evidence', f'西语呼语人名证据（{matched}）'

    return False, '', ''


def _check_english_ordinary(
    text: str,
    start: int,
    end: int,
    matched: str,
    *,
    pack: LanguagePack,
    is_proper_policy: bool,
) -> tuple[bool, str]:
    if not matched.isascii() or not matched.isalpha():
        return False, ''
    if len(matched) >= 2 and matched.isupper():
        return False, ''
    if _has_cjk_nearby(text, start, end):
        return False, ''
    lower = matched.lower()
    if lower not in pack.ambiguous_words:
        return False, ''
    if is_proper_policy and matched[0].isupper():
        return False, ''

    before = text[:start]
    after = text[end:]

    if lower in ('may', 'will'):
        if _EN_MODAL_AFTER_RE.match(after):
            return True, f'英文情态动词问句结构（{matched} + 代词 + 动词）'
        if matched == lower and _EN_LOWER_MODAL_AFTER_RE.match(after) and _EN_LOWER_MODAL_BEFORE_RE.search(before):
            return True, f'英文小写情态动词用法（{matched}）'

    if matched == lower and lower in pack.common_nouns:
        if _EN_DET_BEFORE_RE.search(before):
            return True, f'英文限定词后的小写普通名词（{matched}）'

    if matched == lower and lower == 'all':
        if _EN_ALL_BEFORE_RE.search(before) or _EN_ALL_AFTER_RE.search(after):
            return True, '英文常见限定/代词结构（all）'

    if matched == lower and lower in _EN_PRONOUN_WORDS:
        if _EN_PRONOUN_BEFORE_RE.search(before) or _EN_PRONOUN_AFTER_RE.search(after):
            return True, f'英文代词语法位置（{matched}）'

    return False, ''


def _check_spanish_ordinary(
    text: str,
    start: int,
    end: int,
    matched: str,
    *,
    pack: LanguagePack,
    is_proper_policy: bool,
    canonical_name: str = '',
) -> tuple[bool, str, str]:
    """西班牙语首批语义规则（对应设计文档第 2.4 与 4.5 节）。"""
    # 全大写喊话（如 ANSIEDAD）保持保守，交给人工/角色策略，不自动排除
    if len(matched) >= 2 and matched.isupper():
        return False, '', ''

    lower = matched.lower()
    before = text[:start]
    after = text[end:]

    # 1) 感叹语用法：基于 pack.exclamations（如 "Hombre, pero si es Jack." / "¡Hombre!"）
    #    仅针对语言包声明的感叹词在句首/从句首紧跟逗号/叹号/省略号，且角色未显式设为 proper
    if (not is_proper_policy
            and lower in pack.exclamations
            and _ES_EXCLAMATION_BEFORE_RE.search(before)
            and _ES_EXCLAMATION_AFTER_RE.match(after)):
        return True, 'ordinary_word_context', f'西语感叹语用法（{matched}）'

    # 1b) 西语称谓词紧接大写专名（如 Señor García 中的单独称谓角色）
    if not is_proper_policy and lower in pack.titles:
        nm = _NEXT_CAP_WORD_RE.match(after)
        if nm and nm.group(1) and nm.group(1)[0].isupper():
            return True, 'ordinary_word_context', f'西语称谓词用法（{matched} {nm.group(1)}）'

    # 1c) 西语天体名词语境（如 "La Luna gira alrededor de la Tierra."；若设为 proper 保留反例不自动排除）
    if (not is_proper_policy
            and is_plugin_enabled('es')
            and lower in _ES_CELESTIAL_NOUNS
            and _ES_CELESTIAL_BEFORE_RE.search(before)
            and _ES_CELESTIAL_CONTEXT_RE.search(text)):
        return True, 'ordinary_word_context', f'西语天体语境普通名词（{matched}）'

    # 2) 小写普通名词 + 明确限定词（如 un chico, el niño, una mujer, el oso hormiguero）
    #    注意：要求 matched 为小写，避免把 "el señor García" 或 "la pequeña Ana" 中的大写专名排除
    if matched == lower and lower in pack.common_nouns:
        pm = _PREV_WORD_RE.search(before)
        if pm and pm.group(1).lower() in pack.determiners:
            return (
                True,
                'ordinary_word_context',
                f'西语限定词后的小写普通名词（{pm.group(1)} {matched}）',
            )
        # 小写抽象名词（如 con ansiedad / tengo ansiedad / de ansiedad）
        if lower in _ES_ABSTRACT_NOUNS and _ES_ABSTRACT_BEFORE_RE.search(before):
            return (
                True,
                'ordinary_word_context',
                f'西语抽象普通名词用法（{matched}）',
            )
        # 小写动物/普通名词 + 明确后置修饰语（如 oso hormiguero / chico nuevo）
        if _ES_NOUN_MODIFIER_AFTER_RE.match(after):
            return (
                True,
                'ordinary_word_context',
                f'西语普通名词短语用法（{matched}）',
            )
        # 小写群体称呼在招呼语之后（如 "hola chicos" / "vamos chicos"）
        if lower in _ES_GROUP_VOCATIVE_WORDS and _ES_GROUP_VOCATIVE_BEFORE_RE.search(before):
            return (
                True,
                'ordinary_word_context',
                f'西语群体招呼用法（{matched}）',
            )

    return False, '', ''


def is_vietnamese_compound_place_collision(text: str, start: int, end: int, matched: str, lang: str) -> bool:
    """越南语单音节名防地名/多音节词切分（如角色 Hà 不应自动绑定 Hà Nội 中的 Hà）。"""
    if base_language(lang) != 'vi':
        return False
    # 若角色名是单音节（不含空格）且紧随另一个首字母大写的越南语音节（如 Hà Nội / Hồ Chí Minh）
    if ' ' in matched.strip():
        return False
    m = _NEXT_CAP_WORD_RE.match(text[end:])
    if m:
        nxt = m.group(1)
        if nxt and nxt[0].isupper():
            return True
    pm = _PREV_WORD_RE.search(text[:start])
    if pm:
        prev = pm.group(1)
        if prev and prev[0].isupper() and start - len(prev) > 0:
            # 前一个大写音节可能是姓/地名首字，保持保守
            return True
    return False
