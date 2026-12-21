"""离线分词与受控词形分析插件接口（第 5.4 节与第 7 节 Batch F）。

设计原则：
1. 严格离线、零隐式网络请求、零外部强制依赖；缺可选外部词典/分词包时明确标记 degraded=True，
   绝不静默联网或自动降低判定阈值。
2. 分词与词形仅用于增强证据，禁止仅凭通用词典否定游戏自造名。
3. 形态还原必须受控且仅回映到项目已知角色词典（lexicon），严禁任意删尾或任意前缀匹配。
4. 支持线程与上下文安全的按语种独立开关与回退（disable_language_plugin / enable_language_plugin /
   language_plugin_override）。
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import re
import threading
import unicodedata
from typing import Iterable

from .resources import LANGUAGE_PACKS, base_language
from .unicode_text import (
    APOSTROPHES,
    _JA_LEFT_HIRA_PARTICLES as _UNICODE_JA_LEFT_HIRA_PARTICLES,
    char_script,
    dominant_script,
    grapheme_boundaries,
    grapheme_count,
    is_unicode_word_char,
    overlaps_any,
    safe_casefold,
)

PLUGIN_VERSION = '2026.12.18-f1'

# 首批支持按语言独立回退的插件语种
SUPPORTED_PLUGIN_LANGUAGES: frozenset[str] = frozenset((
    'es', 'de', 'ru', 'ar', 'tr', 'zh', 'ja', 'ko', 'th',
))

_PLUGIN_LOCK = threading.Lock()
_GLOBAL_DISABLED_PLUGINS: frozenset[str] = frozenset()
_OVERRIDE_DISABLED_PLUGINS: ContextVar[frozenset[str] | None] = ContextVar(
    'name_matching_disabled_plugins', default=None,
)


def _current_disabled_plugins() -> frozenset[str]:
    ov = _OVERRIDE_DISABLED_PLUGINS.get()
    g = _GLOBAL_DISABLED_PLUGINS
    if ov is None:
        return g
    return g | ov if g else ov


def active_plugin_signature() -> str:
    """返回当前生效插件版本与已停用语种签名（用于缓存与分析版本一致性校验）。"""
    disabled = _current_disabled_plugins()
    if not disabled:
        return PLUGIN_VERSION
    return f'{PLUGIN_VERSION}!off={",".join(sorted(disabled))}'


def is_plugin_enabled(lang: str) -> bool:
    base = base_language(lang)
    return base in SUPPORTED_PLUGIN_LANGUAGES and base not in _current_disabled_plugins()


def disable_language_plugin(lang: str) -> None:
    global _GLOBAL_DISABLED_PLUGINS
    base = base_language(lang)
    if base in SUPPORTED_PLUGIN_LANGUAGES:
        with _PLUGIN_LOCK:
            _GLOBAL_DISABLED_PLUGINS = _GLOBAL_DISABLED_PLUGINS | {base}


def enable_language_plugin(lang: str) -> None:
    global _GLOBAL_DISABLED_PLUGINS
    base = base_language(lang)
    with _PLUGIN_LOCK:
        _GLOBAL_DISABLED_PLUGINS = _GLOBAL_DISABLED_PLUGINS - {base}


def reset_language_plugins() -> None:
    global _GLOBAL_DISABLED_PLUGINS
    with _PLUGIN_LOCK:
        _GLOBAL_DISABLED_PLUGINS = frozenset()


@contextmanager
def language_plugin_override(*, disabled: Iterable[str] = ()):
    """上下文隔离地临时按语种关闭插件（线程/协程安全，不污染其他并发任务）。"""
    cur = _OVERRIDE_DISABLED_PLUGINS.get() or frozenset()
    extra = frozenset(
        base_language(lg) for lg in disabled
        if base_language(lg) in SUPPORTED_PLUGIN_LANGUAGES
    )
    tok = _OVERRIDE_DISABLED_PLUGINS.set(cur | extra)
    try:
        yield
    finally:
        _OVERRIDE_DISABLED_PLUGINS.reset(tok)


# ---------------------------------------------------------------------------
# 离线接口数据模型（Section 5.4）
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TokenSpan:
    start: int
    end: int
    text: str
    kind: str  # 'word' | 'lexicon' | 'particle' | 'punctuation' | 'other'
    evidence: str
    impl_version: str = PLUGIN_VERSION
    uncertain: bool = False


@dataclass(frozen=True)
class TokenizeResult:
    lang: str
    tokens: tuple[TokenSpan, ...]
    impl_version: str = PLUGIN_VERSION
    degraded: bool = False
    degrade_reason: str = ''


@dataclass(frozen=True)
class FormCandidate:
    lemma: str
    core_start: int
    core_end: int
    prefix: str
    suffix: str
    evidence: str
    uncertain: bool = True
    impl_version: str = PLUGIN_VERSION


@dataclass(frozen=True)
class FormAnalysisResult:
    surface: str
    lang: str
    candidates: tuple[FormCandidate, ...]
    impl_version: str = PLUGIN_VERSION
    degraded: bool = False
    degrade_reason: str = ''


# ---------------------------------------------------------------------------
# 土耳其语受控撇号格/所有格后缀（Section 5.4 & 8.2: Ahmet’in kitabı.）
# ---------------------------------------------------------------------------

_TR_APOSTROPHE_SUFFIXES: frozenset[str] = frozenset((
    # 复数 + 格尾
    'lerden', 'lardan', 'lerin', 'ların', 'lere', 'lara', 'leri', 'ları',
    'lerde', 'larda', 'lerim', 'larım', 'lerle', 'larla', 'ler', 'lar',
    # 属格 / 所有格 / 格尾
    'nin', 'nın', 'nun', 'nün', 'in', 'ın', 'un', 'ün',
    'den', 'dan', 'ten', 'tan', 'de', 'da', 'te', 'ta',
    'yle', 'yla', 'le', 'la', 'ye', 'ya', 'yi', 'yı', 'yu', 'yü',
    'im', 'ım', 'um', 'üm', 'nim', 'nım', 'num', 'nüm',
    'ce', 'ca', 'çe', 'ça', 'ki', 'e', 'a', 'i', 'ı', 'u', 'ü',
))


def match_turkish_apostrophe_suffix(
    text: str,
    end: int,
    *,
    protected_spans: list[tuple[int, int]] | None = None,
    grapheme_bounds: frozenset[int] | set[int] | None = None,
) -> tuple[int, int] | None:
    """校验土耳其语专名后的撇号格/所有格后缀（如 Ahmet’in / Ali'nin / NFD Ahmet’u\u0308n）。

    必须由撇号明确分隔、后缀整体落在完整词尾与字素边界上且完全匹配受控后缀表，
    绝不匹配尾随数字/下划线（Ahmet’in2 / Ahmet’in_1）或任意前缀。
    """
    if not is_plugin_enabled('tr'):
        return None
    if end >= len(text) or text[end] not in APOSTROPHES:
        return None
    j = end + 1
    while j < len(text) and is_unicode_word_char(text[j]) and char_script(text[j]) in ('Latn', 'Inherited'):
        j += 1
    if j <= end + 1:
        return None
    # 后缀末尾必须处于合法词边界（禁止尾随数字/下划线/同脚本字符，如 Ahmet’in2 / Ahmet’in_1）
    if j < len(text):
        at_prot = bool(protected_spans and any(a == j for a, _b in protected_spans))
        if not at_prot and is_unicode_word_char(text[j]):
            nxt_sc = char_script(text[j])
            if nxt_sc in ('Latn', 'Common', 'Inherited'):
                return None
    if grapheme_bounds is not None and j not in grapheme_bounds:
        return None
    if protected_spans and overlaps_any(end, j, protected_spans):
        return None
    raw_suf = unicodedata.normalize('NFC', text[end + 1:j])
    folded_suf = safe_casefold(raw_suf, 'tr')
    if folded_suf in _TR_APOSTROPHE_SUFFIXES:
        return (end, j)
    return None


# ---------------------------------------------------------------------------
# 阿拉伯语受控黏连前缀（Section 5.4 & 8.2: وعلي في البيت. / علياء）
# 仅限 lang == 'ar'，绝不复用到波斯语/乌尔都语，绝不截断长名。
# ---------------------------------------------------------------------------

_AR_PROCLITICS: tuple[str, ...] = (
    'وب', 'ول', 'وك', 'فب', 'فل', 'فك',
    'و', 'ف', 'ب', 'ل', 'ك',
)


def is_valid_arabic_proclitic_left(
    text: str,
    start: int,
    *,
    protected_spans: list[tuple[int, int]] | None = None,
) -> tuple[bool, str]:
    """检查阿拉伯语词首 start 之前是否恰为一个受控黏连连词/介词前缀（如 وعلي 中的 و）。

    要求前缀自身左侧必须是词边界（行首、空白、标点或保护区边界），
    确保仅在完整词首剥离黏连前缀，绝不在长词中部切分。
    """
    if not is_plugin_enabled('ar') or start <= 0:
        return False, ''
    for pref in _AR_PROCLITICS:
        plen = len(pref)
        pstart = start - plen
        if pstart < 0:
            continue
        if text[pstart:start] != pref:
            continue
        if protected_spans and overlaps_any(pstart, start, protected_spans):
            continue
        if pstart == 0:
            return True, pref
        left_ch = text[pstart - 1]
        if not is_unicode_word_char(left_ch):
            return True, pref
        if protected_spans and any(b == pstart for _a, b in protected_spans):
            return True, pref
    return False, ''


# ---------------------------------------------------------------------------
# 俄语受控变格还原（Section 5.4 & 8.2: Я видел Ивана вчера.）
# 仅从项目角色词典生成受控变格范式，禁止任意通用删尾。
# ---------------------------------------------------------------------------

_RU_HARD_CONSONANTS = frozenset('бвгджзклмнпрстфхцчшщ')
_RU_SIBILANT_OR_VELAR = frozenset('гкхжчшщ')
_RU_SIBILANT_OR_TS = frozenset('жчшщц')
# 匹配连续西里尔字母+组合记号段（由调用方进一步通过 check_word_boundaries 核验数字/下划线/字素簇）
_CYR_TOKEN_RE = re.compile(r'[\u0400-\u04FF][\u0400-\u04FF\u0300-\u036F]+')


def _ru_declension_forms(lemma: str) -> list[tuple[str, str]]:
    """为单个俄语人名词条生成受控格变体列表 [(surface_form, case_label), ...]。"""
    nfc = unicodedata.normalize('NFC', (lemma or '').strip())
    if len(nfc) < 2 or ' ' in nfc:
        return []
    if not all(char_script(ch) == 'Cyrl' for ch in nfc):
        return []
    low = nfc.lower()
    last = low[-1]
    out: list[tuple[str, str]] = []
    all_upper = nfc.isupper()

    def _emit(stem: str, suf: str, label: str):
        form = stem + (suf.upper() if all_upper else suf)
        if form != nfc:
            out.append((form, label))

    if last in _RU_HARD_CONSONANTS:
        _emit(nfc, 'а', 'gen/acc')
        _emit(nfc, 'у', 'dat')
        _emit(nfc, 'ем' if last in _RU_SIBILANT_OR_TS else 'ом', 'ins')
        _emit(nfc, 'е', 'pre')
    elif last == 'а':
        stem = nfc[:-1]
        prev = stem[-1].lower() if stem else ''
        _emit(stem, 'и' if prev in _RU_SIBILANT_OR_VELAR else 'ы', 'gen')
        _emit(stem, 'е', 'dat/pre')
        _emit(stem, 'у', 'acc')
        _emit(stem, 'ей' if prev in _RU_SIBILANT_OR_TS else 'ой', 'ins')
        _emit(stem, 'ею' if prev in _RU_SIBILANT_OR_TS else 'ою', 'ins')
    elif low.endswith('ия') and len(nfc) >= 3:
        stem = nfc[:-1]
        _emit(stem, 'и', 'gen/dat/pre')
        _emit(stem, 'ю', 'acc')
        _emit(stem, 'ей', 'ins')
        _emit(stem, 'ею', 'ins')
    elif last == 'я':
        stem = nfc[:-1]
        _emit(stem, 'и', 'gen')
        _emit(stem, 'е', 'dat/pre')
        _emit(stem, 'ю', 'acc')
        _emit(stem, 'ей', 'ins')
        _emit(stem, 'ею', 'ins')
        _emit(stem, 'ёй', 'ins')
    elif low.endswith('ий') and len(nfc) >= 3:
        stem = nfc[:-1]
        _emit(stem, 'я', 'gen/acc')
        _emit(stem, 'ю', 'dat')
        _emit(stem, 'ем', 'ins')
        _emit(stem, 'и', 'pre')
    elif last == 'й':
        stem = nfc[:-1]
        _emit(stem, 'я', 'gen/acc')
        _emit(stem, 'ю', 'dat')
        _emit(stem, 'ем', 'ins')
        _emit(stem, 'е', 'pre')
    elif last == 'ь':
        stem = nfc[:-1]
        _emit(stem, 'я', 'gen/acc')
        _emit(stem, 'ю', 'dat')
        _emit(stem, 'ем', 'ins')
        _emit(stem, 'е', 'pre')
        _emit(stem, 'и', 'gen/dat/pre')
    return out


def build_russian_inflection_index(lexicon: Iterable[str]) -> dict[str, list[tuple[str, str]]]:
    """构建俄语受控变格反查表：folded_inflected_form -> [(lemma_nfc, case_label), ...]。"""
    index: dict[str, list[tuple[str, str]]] = {}
    if not is_plugin_enabled('ru'):
        return index
    seen_pairs: set[tuple[str, str]] = set()
    for raw_lemma in lexicon:
        nfc = unicodedata.normalize('NFC', (raw_lemma or '').strip())
        if len(nfc) < 2:
            continue
        for form, case_label in _ru_declension_forms(nfc):
            key = form.casefold()
            pair = (key, nfc)
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            index.setdefault(key, []).append((nfc, case_label))
    return index


def iter_cyrillic_word_tokens(text: str) -> Iterable[tuple[int, int, str]]:
    for m in _CYR_TOKEN_RE.finditer(text):
        yield m.start(), m.end(), m.group(0)


# ---------------------------------------------------------------------------
# 连续无空格脚本离线边界证据（中文 zh / 日语 ja / 泰语 th）
# ---------------------------------------------------------------------------

_ZH_LEFT_MULTI: tuple[str, ...] = tuple(sorted(
    frozenset((
        '昨天', '今天', '明天', '前天', '后天', '刚才', '刚刚', '以前', '以后',
        '之前', '之后', '昨晚', '今晚', '明晚', '今早', '明早', '上午', '下午', '晚上',
        '突然', '忽然', '其实', '听说', '据说', '原来', '于是', '然后', '后来',
        '但是', '可是', '不过', '因为', '所以', '如果', '虽然', '而且', '并且',
        '还有', '以及', '至于', '关于', '对着', '向着', '看着', '望着', '跟着',
        '随着', '连同', '除了', '只有', '就是', '正是', '不是', '还是', '也是',
        '都是', '只是', '好像', '仿佛', '似乎', '觉得', '认为', '以为', '发现',
        '看见', '看到', '听到', '听见', '遇见', '遇到', '找到', '告诉', '想起',
        '记得', '忘记', '我们', '你们', '他们', '她们', '大家', '这里', '那里',
    )),
    key=len,
    reverse=True,
))

_ZH_LEFT_SINGLE: frozenset[str] = frozenset(
    '和与跟同把被让叫向对给替帮连从在找问是看听说想带请救爱恨怕等去来到我你他她它谁吗呢吧啊呀哦嗯喂'
)

_ZH_RIGHT_MULTI: tuple[str, ...] = tuple(sorted(
    frozenset((
        '回家', '回来', '回去', '来了', '走了', '去了', '到了', '说了', '问了',
        '笑了', '哭了', '跑了', '出来', '出去', '进来', '进去', '起来', '下来',
        '过来', '过去', '离开', '出发', '到达', '来到', '走到', '跑来', '跑去',
        '看着', '望着', '笑着', '哭着', '说着', '问道', '说道', '回答', '开口',
        '点头', '摇头', '转身', '抬头', '低头', '站起', '坐下', '已经', '正在',
        '总是', '一直', '没有', '不是', '不会', '不能', '不敢', '不想', '不要',
        '应该', '可以', '必须', '可能', '也许', '大概', '似乎', '好像', '突然',
        '忽然', '立刻', '马上', '连忙', '轻轻', '缓缓', '慢慢', '赶紧', '赶忙',
        '真的', '确实', '居然', '竟然', '果然', '还是', '就是', '只是', '也是',
        '都是', '却是', '又是', '早就', '昨天', '今天', '明天', '先生', '小姐',
        '女士', '医生', '老师', '同学', '大人', '队长', '老板', '朋友',
        '自己', '这里', '那里', '什么', '怎么', '为什么', '告诉', '问起',
    )),
    key=len,
    reverse=True,
))

# 仅保留无歧义的中文结构助词/介副词，剔除 刚/正/才/和/会/能/有 等高频人名末字
_ZH_RIGHT_SINGLE: frozenset[str] = frozenset(
    '的地得了着过呢吗吧啊呀哦嘛们在是被把给也都就却但而并只很太更最不没别家'
)

# 常见中文姓氏（仅用于判断 2 字名 + 1 字给定名是否疑似 3 字全名截断，如 张三丰 / 张志刚 / 王建正）
_ZH_COMMON_SURNAMES: frozenset[str] = frozenset(
    '赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜'
    '戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳酆鲍史唐'
    '费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于时傅皮卞齐康伍余元卜顾孟平黄'
    '和穆萧尹姚邵湛汪祁毛禹狄米贝明臧计伏成戴谈宋茅庞熊纪舒屈项祝董梁'
    '杜阮蓝闵席季麻强贾路娄危江童颜郭梅盛林刁钟徐邱骆高夏蔡田樊胡凌霍'
    '虞万支柯昝管卢莫经房裘缪干解应宗丁宣贲邓郁单杭洪包诸左石崔吉钮龚'
    '程嵇邢滑裴陆荣翁荀羊於惠甄曲家封芮羿储靳汲邴糜松井段富巫乌焦巴弓'
    '牧隗山谷车侯宓蓬全郗班仰秋仲伊宫宁仇栾暴甘钭厉戎祖武符刘景詹束龙'
    '叶幸司韶郜黎蓟薄印宿白怀蒲邰从鄂索咸籍赖卓蔺屠蒙池乔阴鬱胥能苍双'
    '闻莘党翟谭贡劳逄姬申扶堵冉宰郦雍卻璩桑桂濮牛寿通边扈燕冀郏浦尚农'
)

# 常见单字动词/状态词（紧跟 2 字人名后不应被误判为 3 字全名截断，应保留为 uncertain 待判而非静默丢弃）
_ZH_VERB_OR_NON_NAME_TAIL: frozenset[str] = frozenset(
    '赢输死病醒睡吃喝玩买卖打骂哭笑跑走跳飞唱写读画开关问答坐站躺住穿戴'
    '拿放送借还帮救杀抓找等见遇爱恨怕想要懂知忘记怒急忙累饿渴冷热痛伤晕'
    '倒落掉破话事书信钱路门车房饭茶水酒菜刀剑枪'
)

_JA_LEFT_KANJI_PREFIXES: tuple[str, ...] = tuple(sorted(
    frozenset((
        '昨日', '今日', '明日', '今朝', '今夜', '昨夜', '先週', '今週', '来週',
        '去年', '今年', '来年', '毎日', '毎朝', '毎晩', '先程', '突然', '実は',
        '結局', '多分', '絶対', '本当', '全員', '私', '僕', '俺', '君', '彼',
        '彼女', '誰', '何', '一体', '確か', '一応', '最初', '最後', '以前',
        '以後', '現在', '当時', '普通', '直接', '急', '別',
    )),
    key=len,
    reverse=True,
))

# 与 unicode_text._JA_LEFT_HIRA_PARTICLES 保持完全一致
_JA_LEFT_HIRA_PARTICLES: frozenset[str] = _UNICODE_JA_LEFT_HIRA_PARTICLES

_TH_LEFT_CUES: tuple[str, ...] = tuple(sorted(
    frozenset((
        'วันนี้', 'เมื่อวาน', 'พรุ่งนี้', 'ตอนนี้', 'เมื่อกี้', 'นางสาว', 'อาจารย์',
        'คุณ', 'พี่', 'น้อง', 'นาย', 'นาง', 'ท่าน', 'หมอ', 'ครู', 'กับ', 'และ',
        'หรือ', 'แต่', 'เพราะ', 'ถ้า', 'เมื่อ', 'ที่', 'ใน', 'จาก', 'ถึง', 'ให้',
        'ของ', 'โดย', 'ว่า', 'คือ', 'เป็น', 'เห็น', 'เจอ', 'พบ', 'บอก',
        'ถาม', 'พูด', 'เรียก', 'ช่วย', 'รอ', 'ดู', 'ฟัง',
    )),
    key=len,
    reverse=True,
))

# 剔除高频泰语姓名构成词（คิด / รัก / มี / มา 单音节），仅保留安全多音节/明确功能词作为右边界证据
_TH_RIGHT_CUES: tuple[str, ...] = tuple(sorted(
    frozenset((
        'มาแล้ว', 'ไปแล้ว', 'อยู่แล้ว', 'ไม่ได้', 'กำลัง', 'เหมือน', 'บอกว่า', 'พูดว่า',
        'ถามว่า', 'ตอบว่า', 'ต้อง', 'ควร', 'อาจ', 'บอก', 'พูด', 'ถาม', 'ตอบ',
        'เดิน', 'วิ่ง', 'นั่ง', 'ยืน', 'นอน', 'กิน', 'ดื่ม', 'กลับ', 'เข้า',
        'ออก', 'ขึ้น', 'ลง', 'ช่วย', 'อยู่', 'เป็น', 'คือ', 'ได้', 'แล้ว',
        'จะ', 'ไม่', 'เคย', 'กับ', 'และ', 'หรือ', 'แต่', 'ที่', 'ใน', 'จาก',
        'ถึง', 'ของ', 'ก็', 'ยัง', 'เลย', 'นะ', 'ครับ', 'ค่ะ', 'คะ', 'จ้ะ',
        'สิ', 'เหรอ', 'ไหม',
    )),
    key=len,
    reverse=True,
))


def _is_boundary_non_script(text: str, idx: int, side: str, target_script: str,
                            protected_spans: list[tuple[int, int]] | None = None) -> bool:
    if side == 'left':
        if idx <= 0:
            return True
        if protected_spans and any(b == idx for _a, b in protected_spans):
            return True
        ch = text[idx - 1]
    else:
        if idx >= len(text):
            return True
        if protected_spans and any(a == idx for a, _b in protected_spans):
            return True
        ch = text[idx]
    if not is_unicode_word_char(ch):
        return True
    return char_script(ch) != target_script


def _has_longer_lexicon_cover(text: str, start: int, end: int, lexicon: Iterable[str] | None) -> bool:
    if not lexicon:
        return False
    m_len = end - start
    for item in lexicon:
        if not item or len(item) <= m_len:
            continue
        lo = max(0, end - len(item))
        hi = min(start, len(text) - len(item))
        for pos in range(lo, hi + 1):
            if text.startswith(item, pos) and pos <= start and pos + len(item) >= end:
                return True
    return False


def _zh_left_ok(text: str, start: int, protected_spans: list[tuple[int, int]] | None = None) -> bool:
    if _is_boundary_non_script(text, start, 'left', 'Hani', protected_spans):
        return True
    before = text[:start]
    if any(before.endswith(w) for w in _ZH_LEFT_MULTI):
        return True
    return before[-1] in _ZH_LEFT_SINGLE


def _zh_right_ok(text: str, end: int, protected_spans: list[tuple[int, int]] | None = None) -> bool:
    if _is_boundary_non_script(text, end, 'right', 'Hani', protected_spans):
        return True
    after = text[end:]
    if any(after.startswith(w) for w in _ZH_RIGHT_MULTI):
        return True
    return after[0] in _ZH_RIGHT_SINGLE


def check_spaceless_token_boundary(
    text: str,
    start: int,
    end: int,
    matched: str,
    lang: str,
    *,
    lexicon: Iterable[str] | None = None,
    protected_spans: list[tuple[int, int]] | None = None,
    grapheme_bounds: frozenset[int] | set[int] | None = None,
) -> tuple[str, str, tuple[int, int] | None]:
    """对连续无空格文字（zh / ja / th）提供离线分词边界证据。

    返回 (verdict, detail, suffix_span)：
    - 'reliable': 左右均具备明确词界证据，可作为可靠切分结果
    - 'blocked_longer_name': 明确命中更长姓名/复合词内部（如 张三丰 中的 张三、太郎丸 中的 太郎、
      マリアリス 中的 アリス），禁止截断
    - 'uncertain': 证据不足，须保持保守待判（绝不静默丢弃 >=2 字素候选，绝不盲目自动绑定）
    """
    base = base_language(lang)
    if not is_plugin_enabled(base):
        return 'uncertain', '语言插件已停用，降级为通用保守分析', None

    if _has_longer_lexicon_cover(text, start, end, lexicon):
        return 'blocked_longer_name', f'存在更长已知姓名覆盖「{matched}」', None

    m_dom = dominant_script(matched)

    if base == 'zh':
        if m_dom != 'Hani':
            return 'uncertain', f'非汉字片段不走中文分词规则（{matched}）', None
        left_ok = _zh_left_ok(text, start, protected_spans)
        right_ok = _zh_right_ok(text, end, protected_spans)
        # 更长中文姓名防截断（如 张三丰来了。/ 张志刚来了。/ 王建正走了。）：
        # 仅当 2 字名以常见姓氏开头、右侧紧邻的单个汉字不是常见动词/名尾（如 赢/家）且其后具备右边界时判定为更长姓名
        if (left_ok and not right_ok and grapheme_count(matched) == 2
                and matched[0] in _ZH_COMMON_SURNAMES
                and end < len(text) and char_script(text[end]) == 'Hani'
                and text[end] not in _ZH_VERB_OR_NON_NAME_TAIL):
            if _zh_right_ok(text, end + 1, protected_spans):
                return 'blocked_longer_name', f'「{matched}」疑似更长中文姓名「{text[start:end + 1]}」的前缀，禁止截断', None
        if (right_ok and not left_ok and grapheme_count(matched) == 2
                and start > 0 and char_script(text[start - 1]) == 'Hani'
                and text[start - 1] in _ZH_COMMON_SURNAMES):
            if _zh_left_ok(text, start - 1, protected_spans):
                return 'blocked_longer_name', f'「{matched}」疑似更长中文姓名「{text[start - 1:end]}」的后缀，禁止截断', None
        if left_ok and right_ok:
            return 'reliable', f'中文离线词界证据确认「{matched}」', None
        return 'uncertain', f'中文无空格语境词界证据不足（{matched}）', None

    if base == 'ja':
        # H1 修复：片假名/平假名匹配若左侧紧邻同脚本字符（如 マリアリス / さくら），绝不借日语汉字规则放行！
        if m_dom in ('Hira', 'Kana'):
            if start > 0 and not (protected_spans and any(b == start for _a, b in protected_spans)):
                lch = text[start - 1]
                if is_unicode_word_char(lch) and char_script(lch) == m_dom:
                    return 'blocked_longer_name', f'日语假名「{matched}」处于更长假名词内部，禁止截断', None
            if end < len(text) and not (protected_spans and any(a == end for a, _b in protected_spans)):
                rch = text[end]
                if is_unicode_word_char(rch) and char_script(rch) == m_dom:
                    return 'blocked_longer_name', f'日语假名「{matched}」处于更长假名词内部，禁止截断', None

        ja_sufs = LANGUAGE_PACKS['ja'].allowed_right_suffixes
        suf_span: tuple[int, int] | None = None
        right_ok = False
        if end >= len(text) or (protected_spans and any(a == end for a, _b in protected_spans)):
            right_ok = True
        elif not is_unicode_word_char(text[end]):
            right_ok = True
        else:
            for suf in ja_sufs:
                if suf and text.startswith(suf, end):
                    se = end + len(suf)
                    if grapheme_bounds is not None and se not in grapheme_bounds:
                        continue
                    if protected_spans and overlaps_any(end, se, protected_spans):
                        continue
                    suf_span = (end, se)
                    right_ok = True
                    break
        if not right_ok:
            if end < len(text) and char_script(text[end]) == 'Hani':
                return 'blocked_longer_name', f'日语「{matched}」右侧紧邻汉字，禁止在长姓名内截断', None
            return 'uncertain', f'日语「{matched}」右侧缺少助词或敬称证据', None

        # 左侧：非词字符/保护区，或仅当匹配主脚本为汉字 (Hani) 时才允许常见平假名助词/片假名/时间代词汉字前缀
        left_ok = False
        if start <= 0 or (protected_spans and any(b == start for _a, b in protected_spans)):
            left_ok = True
        elif not is_unicode_word_char(text[start - 1]):
            left_ok = True
        elif m_dom == 'Hani':
            lch = text[start - 1]
            lsc = char_script(lch)
            if lsc == 'Hira' and lch in _JA_LEFT_HIRA_PARTICLES:
                left_ok = True
            elif lsc == 'Kana':
                left_ok = True
            elif lsc == 'Hani':
                before = text[:start]
                if any(before.endswith(p) for p in _JA_LEFT_KANJI_PREFIXES):
                    left_ok = True
        if left_ok and right_ok:
            return 'reliable', f'日语离线词界与助词证据确认「{matched}」', suf_span
        return 'uncertain', f'日语「{matched}」左侧词界证据不足', None

    if base == 'th':
        if m_dom != 'Thai':
            return 'uncertain', f'非泰文片段不走泰语分词规则（{matched}）', None
        gbounds = grapheme_bounds if grapheme_bounds is not None else grapheme_boundaries(text)
        left_ok = _is_boundary_non_script(text, start, 'left', 'Thai', protected_spans)
        if not left_ok:
            before = text[:start]
            left_ok = any(
                before.endswith(w) and (start - len(w)) in gbounds
                for w in _TH_LEFT_CUES
            )
        right_ok = _is_boundary_non_script(text, end, 'right', 'Thai', protected_spans)
        if not right_ok:
            after = text[end:]
            right_ok = any(
                after.startswith(w) and (end + len(w)) in gbounds
                for w in _TH_RIGHT_CUES
            )
        if left_ok and right_ok:
            return 'reliable', f'泰语离线词界证据确认「{matched}」', None
        return 'uncertain', f'泰语缺外部词典且邻词证据不足（{matched}），保留待判', None

    return 'uncertain', f'无空格脚本 {base} 暂无离线分词插件，降级为通用保守分析', None


# ---------------------------------------------------------------------------
# Section 5.4 公开离线接口：tokenize(text, lang) & analyze_form(surface, lang, lexicon)
# ---------------------------------------------------------------------------

_SPACE_TOKEN_RE = re.compile(r'[^\W\d_]+(?:[\'’\-][^\W\d_]+)*|\d+|[^\s]', re.UNICODE)


def tokenize(
    text: str,
    lang: str,
    lexicon: Iterable[str] | None = None,
) -> TokenizeResult:
    """离线分词接口（Section 5.4）：返回原串区间、词元、语法证据、版本与降级/不确定性标记。

    缺外部词典包时显式标记 degraded=True，不静默联网、不降低阈值、不凭通用词典否定自造名；
    逐字素簇推进（grapheme_boundaries），绝不切开泰语/印地语组合元音与声调符号。
    """
    base = base_language(lang)
    if not text:
        return TokenizeResult(lang=base, tokens=(), impl_version=PLUGIN_VERSION)

    if base in ('zh', 'ja', 'th', 'km', 'my'):
        if not is_plugin_enabled(base):
            return TokenizeResult(
                lang=base,
                tokens=(),
                impl_version=PLUGIN_VERSION,
                degraded=True,
                degrade_reason='plugin_disabled',
            )
        lex_list = sorted({unicodedata.normalize('NFC', w) for w in (lexicon or ()) if w}, key=len, reverse=True)
        gbounds_sorted = sorted(grapheme_boundaries(text))
        gbounds_set = frozenset(gbounds_sorted)
        next_gbound: dict[int, int] = {
            gbounds_sorted[idx]: gbounds_sorted[idx + 1]
            for idx in range(len(gbounds_sorted) - 1)
        }
        tokens: list[TokenSpan] = []
        i = 0
        n = len(text)
        while i < n:
            matched_lex = None
            for w in lex_list:
                if text.startswith(w, i) and (i + len(w)) in gbounds_set:
                    verdict, detail, _suf = check_spaceless_token_boundary(
                        text, i, i + len(w), w, base,
                        lexicon=lex_list, grapheme_bounds=gbounds_set,
                    )
                    if verdict != 'blocked_longer_name':
                        matched_lex = (w, verdict, detail)
                        break
            if matched_lex is not None:
                w, verdict, detail = matched_lex
                tokens.append(TokenSpan(
                    start=i, end=i + len(w), text=w, kind='lexicon',
                    evidence=detail, impl_version=PLUGIN_VERSION,
                    uncertain=(verdict != 'reliable'),
                ))
                i += len(w)
                continue
            ch = text[i]
            nxt_i = next_gbound.get(i, i + 1)
            if not is_unicode_word_char(ch):
                tokens.append(TokenSpan(
                    start=i, end=nxt_i, text=text[i:nxt_i],
                    kind='punctuation' if not ch.isspace() else 'other',
                    evidence='punct_or_space', impl_version=PLUGIN_VERSION, uncertain=False,
                ))
                i = nxt_i
                continue
            cues = _ZH_LEFT_MULTI + _ZH_RIGHT_MULTI if base == 'zh' else (
                _JA_LEFT_KANJI_PREFIXES if base == 'ja' else (_TH_LEFT_CUES + _TH_RIGHT_CUES if base == 'th' else ())
            )
            hit_cue = next(
                (c for c in cues if c and text.startswith(c, i) and (i + len(c)) in gbounds_set),
                None,
            )
            if hit_cue:
                tokens.append(TokenSpan(
                    start=i, end=i + len(hit_cue), text=hit_cue, kind='word',
                    evidence=f'{base}_boundary_cue', impl_version=PLUGIN_VERSION, uncertain=False,
                ))
                i += len(hit_cue)
            else:
                tokens.append(TokenSpan(
                    start=i, end=nxt_i, text=text[i:nxt_i], kind='word',
                    evidence=f'{base}_grapheme_fallback', impl_version=PLUGIN_VERSION, uncertain=True,
                ))
                i = nxt_i
        return TokenizeResult(
            lang=base,
            tokens=tuple(tokens),
            impl_version=PLUGIN_VERSION,
            degraded=True,
            degrade_reason='builtin_lexicon_rules_only',
        )

    tokens = []
    for m in _SPACE_TOKEN_RE.finditer(text):
        tok = m.group(0)
        kind = 'word' if is_unicode_word_char(tok[0]) else 'punctuation'
        tokens.append(TokenSpan(
            start=m.start(), end=m.end(), text=tok, kind=kind,
            evidence='unicode_space_tokenize', impl_version=PLUGIN_VERSION, uncertain=False,
        ))
    return TokenizeResult(
        lang=base,
        tokens=tuple(tokens),
        impl_version=PLUGIN_VERSION,
        degraded=False,
        degrade_reason='',
    )


def analyze_form(
    surface: str,
    lang: str,
    lexicon: Iterable[str],
) -> FormAnalysisResult:
    """受控词形分析接口（Section 5.4）：仅向项目角色词典 lexicon 还原，严禁任意删尾。"""
    base = base_language(lang)
    if not surface:
        return FormAnalysisResult(surface=surface, lang=base, candidates=(), impl_version=PLUGIN_VERSION)
    if not is_plugin_enabled(base):
        return FormAnalysisResult(
            surface=surface, lang=base, candidates=(),
            impl_version=PLUGIN_VERSION, degraded=True, degrade_reason='plugin_disabled',
        )

    nfc_lex = {unicodedata.normalize('NFC', w) for w in lexicon if w}
    candidates: list[FormCandidate] = []

    if base == 'ru':
        idx = build_russian_inflection_index(nfc_lex)
        nfc_surf = unicodedata.normalize('NFC', surface)
        for lemma, case_label in idx.get(nfc_surf.casefold(), ()):
            candidates.append(FormCandidate(
                lemma=lemma,
                core_start=0,
                core_end=len(surface),
                prefix='',
                suffix='',
                evidence=f'ru_declension:{case_label}',
                uncertain=True,
                impl_version=PLUGIN_VERSION,
            ))
        return FormAnalysisResult(
            surface=surface, lang=base, candidates=tuple(candidates),
            impl_version=PLUGIN_VERSION, degraded=False, degrade_reason='',
        )

    if base == 'ar':
        nfc_surf = unicodedata.normalize('NFC', surface)
        for pref in _AR_PROCLITICS:
            if nfc_surf.startswith(pref):
                rest = nfc_surf[len(pref):]
                if len(rest) >= 2 and rest in nfc_lex:
                    candidates.append(FormCandidate(
                        lemma=rest,
                        core_start=len(pref),
                        core_end=len(surface),
                        prefix=pref,
                        suffix='',
                        evidence=f'ar_proclitic:{pref}',
                        uncertain=False,
                        impl_version=PLUGIN_VERSION,
                    ))
                    break
        return FormAnalysisResult(
            surface=surface, lang=base, candidates=tuple(candidates),
            impl_version=PLUGIN_VERSION, degraded=False, degrade_reason='',
        )

    if base == 'tr':
        lex_folded = {safe_casefold(w, 'tr'): w for w in nfc_lex}
        # 使用 rfind 兼容本身含撇号的姓名（如 O'Brien'in）
        best_pos = max((surface.rfind(ap) for ap in APOSTROPHES), default=-1)
        if best_pos > 0:
            stem = surface[:best_pos]
            suf_span = match_turkish_apostrophe_suffix(surface, best_pos)
            if suf_span is not None and suf_span[1] == len(surface):
                lemma = lex_folded.get(safe_casefold(stem, 'tr'))
                if lemma is not None:
                    candidates.append(FormCandidate(
                        lemma=lemma,
                        core_start=0,
                        core_end=best_pos,
                        prefix='',
                        suffix=surface[best_pos:],
                        evidence=f'tr_apostrophe_suffix:{surface[best_pos:]}',
                        uncertain=False,
                        impl_version=PLUGIN_VERSION,
                    ))
        return FormAnalysisResult(
            surface=surface, lang=base, candidates=tuple(candidates),
            impl_version=PLUGIN_VERSION, degraded=False, degrade_reason='',
        )

    return FormAnalysisResult(
        surface=surface, lang=base, candidates=(),
        impl_version=PLUGIN_VERSION, degraded=True, degrade_reason='no_morphology_plugin',
    )
