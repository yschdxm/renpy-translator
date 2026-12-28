"""Unicode 保护区扫描、NFC 双向偏移映射、扩展字素簇边界、脚本分类与词界校验。

纯 Python 标准库实现，四平台离线零依赖，不联网下载数据。
遵守 UAX #15（NFC 规范化映射）、UAX #24（脚本与 Script_Extensions）、
UAX #29（扩展字素簇与脚本感知词界）。
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# 内部人名标记与保留串
TOKEN_RE = re.compile(r'@@RTN([0-9]+)@@')
RESERVED_RE = re.compile(r'@@\s*RTN|@\s*RTN\s*[0-9]+@', re.I)

# 格式占位符（Python % 格式化）
_FORMAT_PLACEHOLDER_RE = re.compile(
    r'%%|%\([A-Za-z_]\w*\)[#0\- +]*(?:\d+)?(?:\.\d+)?[diouxXeEfFgGcrs]'
)

# 日语汉字姓名左侧允许直接相邻的平假名助词（非助词平假名如 `お太郎` 不视为自动词界）
_JA_LEFT_HIRA_PARTICLES = frozenset('はがをにへとでのもやかねよわて')
_JA_KANA_HONORIFICS = ('さん', 'ちゃん', 'くん', 'さま', 'せんぱい')
_JA_LONGER_KANA_NAME = re.compile(r'[ぁ-ゖ]*(?:' + '|'.join(_JA_KANA_HONORIFICS) + ')')

# Ren'Py 文本标签（不含未闭合花括号，区分转义 {{）
# 合法控制转义序列（字面 \n / \t / \" / \' / \\ / \% 等）
_ESCAPE_CHARS = frozenset('ntrvabf\\"\'%[]{}01234567')

# BiDi 隔离控制符（仅显示层使用，不入库）
LRI = '\u2066'
RLI = '\u2067'
FSI = '\u2068'
PDI = '\u2069'

# 常见格式控制符：ZWNJ/ZWJ 等在波斯语/阿拉伯语/印度系/表情中必须保留完整性
ZWNJ = '\u200c'
ZWJ = '\u200d'

# 单词内部允许连接符（仅在两侧均为词字符且语言允许时作为词内连字符/撇号）
APOSTROPHES = frozenset("'\u2019\u02bc")
HYPHENS = frozenset("-\u2010\u2011")

# 区域指示符（国旗 Emoji，成对组合）
def _is_regional_indicator(cp: int) -> bool:
    return 0x1F1E6 <= cp <= 0x1F1FF


def _is_hangul_l(cp: int) -> bool:
    return (0x1100 <= cp <= 0x115F) or (0xA960 <= cp <= 0xA97C)


def _is_hangul_v(cp: int) -> bool:
    return (0x1160 <= cp <= 0x11A7) or (0xD7B0 <= cp <= 0xD7C6)


def _is_hangul_t(cp: int) -> bool:
    return (0x11A8 <= cp <= 0x11FF) or (0xD7CB <= cp <= 0xD7FB)


def _is_hangul_lv(cp: int) -> bool:
    return 0xAC00 <= cp <= 0xD7A3 and (cp - 0xAC00) % 28 == 0


def _is_hangul_lvt(cp: int) -> bool:
    return 0xAC00 <= cp <= 0xD7A3 and (cp - 0xAC00) % 28 != 0


def _is_virama_or_linker(ch: str) -> bool:
    """印度系/缅甸/高棉等文字的连写符（Canonical Combining Class == 9 或高棉 Coeng U+17D2）。"""
    cp = ord(ch)
    if cp == 0x17D2:  # Khmer Coeng
        return True
    return unicodedata.combining(ch) == 9


def _is_extend_or_spacing_mark(ch: str) -> bool:
    cat = unicodedata.category(ch)
    if cat in ('Mn', 'Mc', 'Me'):
        return True
    cp = ord(ch)
    # UAX #29 GB9a SpacingMark 特例（泰语 SARA AM U+0E33、老挝语 AM U+0EB3 通用类别为 Lo 但属 SpacingMark）
    if cp in (0x0E33, 0x0EB3):
        return True
    # Variation selectors, emoji modifiers, tag characters
    if (0xFE00 <= cp <= 0xFE0F) or (0xE0100 <= cp <= 0xE01EF):
        return True
    if 0x1F3FB <= cp <= 0x1F3FF:
        return True
    return False


def _is_prepend(cp: int) -> bool:
    # 少量常见 Prepend 码点（阿拉伯数字/年份符号、缅甸/泰米尔等前置连接）
    return cp in (
        0x0600, 0x0601, 0x0602, 0x0603, 0x0604, 0x0605, 0x06DD, 0x070F,
        0x0890, 0x0891, 0x08E2, 0x110BD, 0x110CD,
    )


def grapheme_boundaries(text: str) -> set[int]:
    """计算 UAX #29 扩展字素簇边界索引集合（含 0 与 len(text)）。

    保证不切开：
    - CRLF
    - 基字符 + Mn/Mc/Me（含变音符、印度系元音附标、泰语/高棉/缅甸声调与组合符）
    - 印度系/高棉/缅甸 Virama/Coeng 辅音连写簇（InCB=Linker + Consonants）
    - ZWJ 序列（Emoji 与印度系连字）
    - Hangul Jamo 分解序列（L+V+T）
    - Regional Indicator 成对国旗
    """
    n = len(text)
    bounds: set[int] = {0, n}
    if n <= 1:
        return bounds

    ri_run = 0
    in_virama_chain = False
    for i in range(1, n):
        prev = text[i - 1]
        curr = text[i]
        pcp = ord(prev)
        ccp = ord(curr)

        # GB3: CR × LF
        if prev == '\r' and curr == '\n':
            ri_run = 0
            in_virama_chain = False
            continue
        # GB4 / GB5: Control / CR / LF
        if prev in ('\r', '\n') or curr in ('\r', '\n'):
            bounds.add(i)
            ri_run = 0
            in_virama_chain = False
            continue

        # GB6-GB8: Hangul syllable sequences
        if ((_is_hangul_l(pcp) and (_is_hangul_l(ccp) or _is_hangul_v(ccp) or _is_hangul_lv(ccp) or _is_hangul_lvt(ccp)))
                or ((_is_hangul_lv(pcp) or _is_hangul_v(pcp)) and (_is_hangul_v(ccp) or _is_hangul_t(ccp)))
                or ((_is_hangul_lvt(pcp) or _is_hangul_t(pcp)) and _is_hangul_t(ccp))):
            ri_run = 0
            continue

        # GB9 / GB9a: × (Extend | ZWJ | SpacingMark)
        if curr == ZWJ or _is_extend_or_spacing_mark(curr):
            if _is_virama_or_linker(curr):
                in_virama_chain = True
            ri_run = 0
            continue

        # GB9b: Prepend ×
        if _is_prepend(pcp):
            ri_run = 0
            continue

        # GB9c: Indic Conjunct Break (Virama / Coeng × Consonant)
        if in_virama_chain or _is_virama_or_linker(prev):
            cat_c = unicodedata.category(curr)
            if cat_c.startswith('L'):
                in_virama_chain = False
                ri_run = 0
                continue
            in_virama_chain = False

        # GB11: ZWJ × Extended_Pictographic / Indic consonant
        if prev == ZWJ:
            cat_c = unicodedata.category(curr)
            if cat_c.startswith('L') or cat_c.startswith('S') or ccp >= 0x2000:
                ri_run = 0
                continue

        # GB12/13: Regional Indicator pairs
        if _is_regional_indicator(pcp) and _is_regional_indicator(ccp):
            ri_run += 1
            if ri_run % 2 == 1:
                continue
        else:
            ri_run = 0

        bounds.add(i)

    return bounds


def grapheme_count(text: str) -> int:
    """返回文本中的扩展字素簇数量。"""
    if not text:
        return 0
    return max(0, len(grapheme_boundaries(text)) - 1)


_PROT_TRIGGER_RE = re.compile(r'[\[\{\\%@]')
# 纯 ASCII + 拉丁-1/拉丁扩展 A/B + 常见标点（无任何组合记号 U+0300+ / ZWJ / Jamo / 区域指示符）
_SIMPLE_NFC_RE = re.compile(r'^[\x00-\u02ff\u2010-\u2027\u2030-\u205f]*$')


class _AllBounds:
    """O(1) 轻量字素边界视图，用于 1 码点 = 1 字素的简单 NFC 文本，等价于 frozenset(range(n + 1))。"""
    __slots__ = ('_n',)

    def __init__(self, n: int):
        self._n = n

    def __contains__(self, item: object) -> bool:
        return isinstance(item, int) and 0 <= item <= self._n

    def __len__(self) -> int:
        return self._n + 1

    def __iter__(self):
        return iter(range(self._n + 1))


def scan_protected_spans(text: str) -> list[tuple[int, int]]:
    """统一词法扫描器，识别 Ren'Py 保护区区间 [start, end)：

    1. 内部标记 @@RTN123@@
    2. 转义括号 [[ / ]] / {{ / }}（区分字面转义与插值/标签）
    3. 嵌套插值 [a[b[0]]]（跟踪嵌套深度，未闭合保守跳过避免吞整句）
    4. 文本标签 {i} / {color=#fff} / {/color} / {=style}
    5. 转义序列（如 \\n, \\t, \\", \\\\ 等；与可见正文之间构成合法边界，修复 UI #473）
    6. printf 格式占位符 %(name)s / %%
    """
    if not text or not _PROT_TRIGGER_RE.search(text):
        return []
    spans: list[tuple[int, int]] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]

        # 内部标记 @@RTN123@@
        if ch == '@' and text.startswith('@@RTN', i):
            m = TOKEN_RE.match(text, i)
            if m:
                spans.append((i, m.end()))
                i = m.end()
                continue

        # 转义序列 \x（如 \n, \t, \", \\）
        if ch == '\\' and i + 1 < n:
            spans.append((i, i + 2))
            i += 2
            continue

        # Ren'Py 插值 [ ... ] 与字面转义 [[
        if ch == '[':
            if i + 1 < n and text[i + 1] == '[':
                # [[ 是转义左方括号，单独保护 2 字符，不吞后续文本
                spans.append((i, i + 2))
                i += 2
                continue
            depth = 1
            j = i + 1
            quote = ''
            while j < n and depth > 0:
                c = text[j]
                if quote:
                    if c == '\\' and j + 1 < n:
                        j += 2
                        continue
                    if c == quote:
                        quote = ''
                else:
                    if c in ('"', "'"):
                        quote = c
                    elif c == '[':
                        depth += 1
                    elif c == ']':
                        depth -= 1
                j += 1
            if depth == 0:
                spans.append((i, j))
                i = j
                continue
            # 未闭合的 [，仅保护该符号避免跨保护区误拼
            spans.append((i, i + 1))
            i += 1
            continue

        # Ren'Py 文本标签 { ... } 与字面转义 {{
        if ch == '{':
            if i + 1 < n and text[i + 1] == '{':
                spans.append((i, i + 2))
                i += 2
                continue
            j = text.find('}', i + 1)
            if j != -1:
                spans.append((i, j + 1))
                i = j + 1
                continue
            spans.append((i, i + 1))
            i += 1
            continue

        # printf 格式占位 %(name)s / %%
        if ch == '%':
            m = _FORMAT_PLACEHOLDER_RE.match(text, i)
            if m:
                spans.append((i, m.end()))
                i = m.end()
                continue

        i += 1

    return spans


def iter_unprotected_segments(text: str, protected_spans: list[tuple[int, int]]):
    pos = 0
    for a, b in protected_spans:
        if pos < a:
            yield pos, a
        pos = max(pos, b)
    if pos < len(text):
        yield pos, len(text)


def overlaps_any(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    for a, b in spans:
        if start < b and a < end:
            return True
    return False


@dataclass(frozen=True)
class NFCView:
    """保持与原文精确双向码点区间映射的 NFC 视图（UAX #15）。

    - nfc_text: 规范化后的字符串
    - nfc_to_orig: 长度为 len(nfc_text) + 1 的边界映射（精确映射到原串码点索引；
      若某个原串字素簇折叠/重组，仅允许在字素簇完整边界上回映）
    - valid_nfc_bounds: 允许作为匹配起止点的 NFC 边界集合
    """
    original: str
    nfc_text: str
    nfc_to_orig: tuple[int, ...]
    valid_nfc_bounds: frozenset[int]
    orig_grapheme_bounds: frozenset[int]

    def map_span(self, nfc_start: int, nfc_end: int) -> tuple[int, int] | None:
        """将 NFC 区间 [nfc_start, nfc_end) 精确回映到原串码点区间 [orig_start, orig_end)。

        若起止点未落在合法字素边界上（会切开组合字符/字素簇），返回 None。
        """
        if nfc_start not in self.valid_nfc_bounds or nfc_end not in self.valid_nfc_bounds:
            return None
        if nfc_start < 0 or nfc_end > len(self.nfc_text) or nfc_start >= nfc_end:
            return None
        os = self.nfc_to_orig[nfc_start]
        oe = self.nfc_to_orig[nfc_end]
        if os >= oe:
            return None
        return os, oe


def build_nfc_view(text: str) -> NFCView:
    """按扩展字素簇分块构造 NFC 视图并保留精确双向映射。

    因为 NFC 规范化在标准扩展字素簇边界上是可组合的（相邻字素簇不会跨界重组），
    逐字素簇做 NFC 规范化即可 O(N) 构造严格的双向边界映射，保证绝不切开字素。
    """
    # 快速路径：纯 ASCII / 预组合拉丁 + 常见标点（不含 CRLF 和任何组合记号）
    # 天然已是 NFC 且 1 码点 = 1 字素，O(1) 构造避免逐字符 Python 循环
    if '\r\n' not in text and _SIMPLE_NFC_RE.match(text):
        n = len(text)
        bounds = _AllBounds(n)
        return NFCView(
            original=text,
            nfc_text=text,
            nfc_to_orig=range(n + 1),  # type: ignore[arg-type]
            valid_nfc_bounds=bounds,   # type: ignore[arg-type]
            orig_grapheme_bounds=bounds,  # type: ignore[arg-type]
        )

    gbounds = sorted(grapheme_boundaries(text))
    orig_bounds_set = frozenset(gbounds)

    # 快速路径：纯 ASCII 或已是 NFC 时依然保留字素边界集合
    nfc_parts: list[str] = []
    nfc_to_orig: list[int] = [0]
    valid_bounds: set[int] = {0}
    nfc_pos = 0

    for idx in range(len(gbounds) - 1):
        a = gbounds[idx]
        b = gbounds[idx + 1]
        cluster = text[a:b]
        norm = unicodedata.normalize('NFC', cluster)
        nfc_parts.append(norm)
        # 簇内部位置映射到簇起点（不可作为起止边界），簇末端映射到 b（合法边界）
        for _ in range(len(norm) - 1):
            nfc_to_orig.append(a)
        if norm:
            nfc_to_orig.append(b)
            nfc_pos += len(norm)
            valid_bounds.add(nfc_pos)
        else:
            # 极罕见空规范化（理论上不存在）
            nfc_to_orig[-1] = b

    nfc_text = ''.join(nfc_parts)
    return NFCView(
        original=text,
        nfc_text=nfc_text,
        nfc_to_orig=tuple(nfc_to_orig),
        valid_nfc_bounds=frozenset(valid_bounds),
        orig_grapheme_bounds=orig_bounds_set,
    )


# ---- Unicode Script 分类（UAX #24 覆盖 40 种目标语言及通用文字体系） ----

def char_script(ch: str) -> str:
    """返回单个字符的 Unicode 简写脚本名（覆盖全部 40 种验收语种与常见文字）。"""
    cp = ord(ch)
    if cp <= 0x007F:
        if (0x41 <= cp <= 0x5A) or (0x61 <= cp <= 0x7A):
            return 'Latn'
        return 'Common'

    # Latin Extended / Additional / IPA
    if (0x00C0 <= cp <= 0x02AF) or (0x1E00 <= cp <= 0x1EFF) or (0x2C60 <= cp <= 0x2C7F) or (0xA720 <= cp <= 0xA7FF):
        return 'Latn'
    # Combining diacritical marks → Inherited
    if (0x0300 <= cp <= 0x036F) or (0x1AB0 <= cp <= 0x1AFF) or (0x1DC0 <= cp <= 0x1DFF) or (0xFE20 <= cp <= 0xFE2F):
        return 'Inherited'
    # Greek and Coptic + Greek Extended
    if (0x0370 <= cp <= 0x03FF) or (0x1F00 <= cp <= 0x1FFF):
        return 'Grek'
    # Cyrillic + Supplement + Extended
    if (0x0400 <= cp <= 0x052F) or (0x2DE0 <= cp <= 0x2DFF) or (0xA640 <= cp <= 0xA69F):
        return 'Cyrl'
    # Armenian / Georgian
    if 0x0530 <= cp <= 0x058F:
        return 'Armn'
    if (0x10A0 <= cp <= 0x10FF) or (0x2D00 <= cp <= 0x2D2F):
        return 'Geor'
    # Hebrew
    if (0x0590 <= cp <= 0x05FF) or (0xFB1D <= cp <= 0xFB4F):
        return 'Hebr'
    # Arabic + Supplement + Extended + Presentation Forms
    if ((0x0600 <= cp <= 0x06FF) or (0x0750 <= cp <= 0x077F) or (0x08A0 <= cp <= 0x08FF)
            or (0xFB50 <= cp <= 0xFDFF) or (0xFE70 <= cp <= 0xFEFF)):
        return 'Arab'
    # Devanagari (hi, mr, ne)
    if (0x0900 <= cp <= 0x097F) or (0xA8E0 <= cp <= 0xA8FF):
        return 'Deva'
    # Bengali (bn)
    if 0x0980 <= cp <= 0x09FF:
        return 'Beng'
    # Gurmukhi (pa)
    if 0x0A00 <= cp <= 0x0A7F:
        return 'Guru'
    # Gujarati (gu)
    if 0x0A80 <= cp <= 0x0AFF:
        return 'Gujr'
    # Tamil (ta)
    if 0x0B80 <= cp <= 0x0BFF:
        return 'Taml'
    # Telugu (te)
    if 0x0C00 <= cp <= 0x0C7F:
        return 'Telu'
    # Kannada / Malayalam / Sinhala
    if 0x0C80 <= cp <= 0x0CFF:
        return 'Knda'
    if 0x0D00 <= cp <= 0x0D7F:
        return 'Mlym'
    if 0x0D80 <= cp <= 0x0DFF:
        return 'Sinh'
    # Thai (th)
    if 0x0E00 <= cp <= 0x0E7F:
        return 'Thai'
    # Lao (lo)
    if 0x0E80 <= cp <= 0x0EFF:
        return 'Laoo'
    # Tibetan
    if 0x0F00 <= cp <= 0x0FFF:
        return 'Tibt'
    # Myanmar (my)
    if (0x1000 <= cp <= 0x109F) or (0xAA60 <= cp <= 0xAA7F):
        return 'Mymr'
    # Khmer (km)
    if (0x1780 <= cp <= 0x17FF) or (0x19E0 <= cp <= 0x19FF):
        return 'Khmr'
    # Hiragana / Katakana (ja)
    if (0x3040 <= cp <= 0x309F) or (0x1B001 <= cp <= 0x1B11F):
        return 'Hira'
    if (0x30A0 <= cp <= 0x30FF) or (0x31F0 <= cp <= 0x31FF) or (0xFF65 <= cp <= 0xFF9F):
        return 'Kana'
    # Hangul (ko)
    if ((0xAC00 <= cp <= 0xD7AF) or (0x1100 <= cp <= 0x11FF)
            or (0x3130 <= cp <= 0x318F) or (0xA960 <= cp <= 0xA97F) or (0xD7B0 <= cp <= 0xD7FF)):
        return 'Hang'
    # Han (zh, ja, ko)
    if ((0x4E00 <= cp <= 0x9FFF) or (0x3400 <= cp <= 0x4DBF)
            or (0xF900 <= cp <= 0xFAFF) or (0x20000 <= cp <= 0x2EBEF)):
        return 'Hani'
    # Ethiopic
    if 0x1200 <= cp <= 0x137F:
        return 'Ethi'

    cat = unicodedata.category(ch)
    if cat in ('Mn', 'Me'):
        return 'Inherited'
    if cat.startswith('L'):
        return 'OtherLetter'
    return 'Common'


# 无显式空格分隔词界的文字体系
SPACELESS_SCRIPTS = frozenset(('Hani', 'Hira', 'Kana', 'Thai', 'Laoo', 'Khmr', 'Mymr'))


def text_scripts(text: str) -> dict[str, int]:
    """统计字符串中各字母/音节脚本的字符数（忽略 Common / Inherited）。"""
    counts: dict[str, int] = {}
    for ch in text:
        sc = char_script(ch)
        if sc not in ('Common', 'Inherited'):
            counts[sc] = counts.get(sc, 0) + 1
    return counts


_PURE_LATN_ONLY_RE = re.compile(r'^[\x00-\u02ff\u1e00-\u1eff\u2000-\u206f\u20a0-\u20cf]*$')
_HAS_LATN_LETTER_RE = re.compile(r'[A-Za-zÀ-ÖØ-öø-ÿ\u0100-\u024f\u1e00-\u1eff]')


def dominant_script(text: str) -> str:
    """返回片段的主文字脚本；无字母返回 'Common'。"""
    if not text:
        return 'Common'
    # 快速路径：纯拉丁字符范围，避免逐字符 Python char_script 循环
    if _PURE_LATN_ONLY_RE.match(text):
        return 'Latn' if _HAS_LATN_LETTER_RE.search(text) else 'Common'
    counts = text_scripts(text)
    if not counts:
        return 'Common'
    # 日文同时含 Hani 与 Hira/Kana 时，以 Hira/Kana 标记日文假名脚本特征
    return max(counts.items(), key=lambda kv: kv[1])[0]


def is_unicode_word_char(ch: str) -> bool:
    """Unicode 词字符：所有字母(L)、附加记号(M)、数字(N)、连接标点(Pc 如 _)。"""
    if not ch:
        return False
    cat = unicodedata.category(ch)
    return cat[0] in ('L', 'M', 'N') or cat == 'Pc'


def is_unicode_letter_or_mark(ch: str) -> bool:
    if not ch:
        return False
    cat = unicodedata.category(ch)
    return cat[0] in ('L', 'M')


def has_any_unicode_letter(text: str) -> bool:
    """判断文本是否含任意 Unicode 字母（修复 renpy_parser 仅认 ASCII+基本汉字的问题）。"""
    return any(unicodedata.category(ch).startswith('L') for ch in text)


def _is_boundary_protected_edge(idx: int, protected_spans: list[tuple[int, int]], side: str) -> bool:
    """判断原串位置 idx 是否紧贴保护区边界（如 \\nPedro、{i}Pedro{/i}）。"""
    if side == 'left':
        return any(b == idx for _, b in protected_spans)
    return any(a == idx for a, _ in protected_spans)


def check_word_boundaries(
    text: str,
    start: int,
    end: int,
    *,
    protected_spans: list[tuple[int, int]] | None = None,
    grapheme_bounds: frozenset[int] | set[int] | None = None,
    lang: str = 'und',
    allow_elision_left: bool = False,
    allow_arabic_proclitic_left: bool = False,
    allowed_right_suffixes: tuple[str, ...] = (),
) -> tuple[bool, str, tuple[int, int] | None]:
    """统一校验区间 [start, end) 的保护区、字素簇与脚本词界。

    返回 (ok, reason, suffix_span):
    - ok=False 时 reason 说明拒因；只有 'intraword' 允许进一步尝试无空格分词。
    - suffix_span: 若右侧存在被语种规则显式认可的敬称/助词（如日语 さん、韩语 에게），返回其区间 (end, suf_end)
    """
    if start < 0 or end > len(text) or start >= end:
        return False, 'invalid_span', None

    pspans = protected_spans if protected_spans is not None else scan_protected_spans(text)
    if overlaps_any(start, end, pspans):
        return False, 'protected_overlap', None

    gbounds = grapheme_bounds if grapheme_bounds is not None else grapheme_boundaries(text)
    if start not in gbounds or end not in gbounds:
        return False, 'grapheme_split', None

    matched = text[start:end]
    m_scripts = text_scripts(matched)
    m_dom = dominant_script(matched)

    # 左侧邻接字符（若紧贴保护区右边界，则保护区构成合法左边界，如 \nPedro）
    left_is_prot = _is_boundary_protected_edge(start, pspans, 'left')
    left_ch = '' if (start == 0 or left_is_prot) else text[start - 1]
    right_is_prot = _is_boundary_protected_edge(end, pspans, 'right')
    right_ch = '' if (end == len(text) or right_is_prot) else text[end]

    # 数字和连接标点是标识符边界硬约束，不能被跨脚本或无空格分词重新放行。
    for adjacent in (left_ch, right_ch):
        if adjacent and unicodedata.category(adjacent) in ('Nd', 'Nl', 'No', 'Pc'):
            return False, 'identifier', None

    # 检查左侧边界
    if left_ch:
        if left_ch == ZWNJ:
            # 波斯语/阿拉伯语/印度系中 ZWNJ 明确分隔词干与附着词，构成合法边界
            pass
        elif is_unicode_word_char(left_ch):
            # 跨脚本切换（如中文/日文后的英文 Jack，或英文后的韩文）允许作为边界
            l_sc = char_script(left_ch)
            # 日语汉字左侧为平假名时，仅允许常见助词（如 私は太郎さん），拦截敬语前缀/训读粘连（如 お太郎）
            if m_dom == 'Hani' and l_sc == 'Hira' and left_ch not in _JA_LEFT_HIRA_PARTICLES:
                return False, 'intraword', None
            # 若左侧是拉丁/西里尔/希腊/阿拉伯/印度/韩文/泰/高棉/缅/汉字等与匹配同属连续词脚本
            if _scripts_stick_together(l_sc, m_scripts, m_dom):
                # 私はさくらさん：左侧助词前为汉字，右侧有明确敬称，不能只看假名相邻。
                if (m_dom == 'Hira' and left_ch in _JA_LEFT_HIRA_PARTICLES
                        and start >= 2 and char_script(text[start - 2]) == 'Hani'
                        and text.startswith(_JA_KANA_HONORIFICS, end)
                        and lang.split('-')[0] == 'ja'):
                    pass
                # 阿拉伯语受控黏连前缀（如 وعلي 中的 و，仅限 lang=='ar' 且插件启用）
                elif m_dom == 'Arab' and l_sc == 'Arab' and (allow_arabic_proclitic_left or lang.split('-')[0].lower() == 'ar'):
                    from .plugins import is_valid_arabic_proclitic_left
                    ar_ok, _ar_pref = is_valid_arabic_proclitic_left(text, start, protected_spans=pspans)
                    if ar_ok:
                        pass
                    else:
                        return False, 'intraword', None
                else:
                    return False, 'intraword', None
        elif left_ch in APOSTROPHES and start >= 2 and is_unicode_word_char(text[start - 2]):
            # 撇号连接：法语/意大利语省音 (d'Artagnan, l'Ana, D'Angelo) 允许作为左边界
            if allow_elision_left and _is_elision_prefix(text, start, lang):
                pass
            else:
                # 否则撇号视为词内连接（如 O'Connor 不能单独命中 Connor）
                if _scripts_stick_together(char_script(text[start - 2]), m_scripts, m_dom):
                    return False, 'intraword', None

    # 检查右侧边界
    suffix_span: tuple[int, int] | None = None
    if right_ch:
        if right_ch == ZWNJ:
            pass
        elif is_unicode_word_char(right_ch):
            r_sc = char_script(right_ch)
            # 先检查语言明确认可的敬称/助词（如日语 太郎さん、韩语 민수에게）
            matched_suf = _match_allowed_right_suffix(text, end, pspans, gbounds, allowed_right_suffixes, m_dom)
            if matched_suf is not None:
                suffix_span = matched_suf
            elif m_dom == 'Hani' and r_sc == 'Hira':
                # 日语汉字右侧紧跟平假名时（如 明るい / 太郎だ / 太郎あいう），未命中明确敬称/助词即拒绝自动绑定
                return False, 'intraword', None
            elif _scripts_stick_together(r_sc, m_scripts, m_dom):
                return False, 'intraword', None
        elif right_ch in APOSTROPHES and end + 1 < len(text) and is_unicode_word_char(text[end + 1]):
            # 英语所有格 's / s' 或土耳其语撇号格后缀 Ali'nin：
            # 英语 's 允许（Alice's），但土耳其语 'nin 等由语言规则处理（默认不裸切非英语所有格）
            after_ap = text[end + 1:]
            if lang.split('-')[0] == 'en' and re.match(r"^(?:s|S)(?![A-Za-z0-9_])", after_ap):
                pass
            elif lang.split('-')[0].lower() == 'tr':
                # 土耳其语受控撇号格/所有格后缀（Ahmet’in / Ali'nin）：经受控后缀表验证后保留后缀信息
                from .plugins import match_turkish_apostrophe_suffix
                tr_suf = match_turkish_apostrophe_suffix(
                    text, end, protected_spans=pspans, grapheme_bounds=gbounds,
                )
                if tr_suf is not None:
                    suffix_span = tr_suf
                else:
                    return False, 'inflection_suffix', None
            else:
                # 通用情况：检查是否是纯英文 's（当匹配词本身是拉丁文时）
                if m_dom == 'Latn' and re.match(r"^(?:s|S)(?![A-Za-z0-9_])", after_ap) and lang in ('und', 'en'):
                    pass
                else:
                    return False, 'intraword', None

    return True, 'ok', suffix_span


def _scripts_stick_together(adj_script: str, matched_scripts: dict[str, int], matched_dom: str) -> bool:
    """判断相邻词字符与匹配词是否属于连续词体系（会构成词内截断）。"""
    if adj_script in ('Common', 'Inherited'):
        # 数字或组合记号附着在词旁：数字紧贴字母（如 Bob2 / 2Bob）视为词内
        return True
    if adj_script in matched_scripts:
        return True
    # 日文假名与汉字在同一无空格词流中：
    # Hani 旁边是 Hani（如 张三 vs 张三丰、明天 vs 明）会粘连；
    # Hani 旁边是 Hira/Kana（如 太郎は、太郎さん）不直接粘成同脚本，但需要日语规则审慎判断！
    # Kana 旁边是 Kana（如 アリスさん 不粘连 Hira，但 アリスちゃん 的 ス+ち 分属 Kana/Hira）
    if matched_dom == 'Hani' and adj_script == 'Hani':
        return True
    return False


def _is_elision_prefix(text: str, start: int, lang: str) -> bool:
    """判断 start 之前的撇号是否为法语/意大利语等合法省音前缀（如 d' / l' / dell'）。"""
    base = lang.split('-')[0].lower()
    if base not in ('fr', 'it', 'ca', 'oc', 'pt', 'und'):
        return False
    # 回看撇号前的字母段
    k = start - 2
    while k >= 0 and unicodedata.category(text[k]).startswith('L'):
        k -= 1
    prefix = text[k + 1:start - 1].lower()
    # 撇号前缀之前本身必须处于词边界
    if k >= 0 and is_unicode_word_char(text[k]):
        return False
    if base == 'fr':
        return prefix in ('d', 'l', 'j', 'm', 't', 's', 'c', 'n', 'qu', 'jusqu', 'puisqu')
    if base == 'it':
        return prefix in ('d', 'l', 'un', 'all', 'dall', 'dell', 'nell', 'sull', 'c')
    return prefix in ('d', 'l')


def _match_allowed_right_suffix(
    text: str,
    end: int,
    protected_spans: list[tuple[int, int]],
    grapheme_bounds: frozenset[int] | set[int],
    allowed_right_suffixes: tuple[str, ...],
    matched_dom: str,
) -> tuple[int, int] | None:
    """检查 end 处是否紧跟语言认可的敬称/助词（最长优先，且助词自身之后处于合法边界）。"""
    if not allowed_right_suffixes:
        return None
    for suf in allowed_right_suffixes:
        if not suf:
            continue
        if not text.startswith(suf, end):
            continue
        suf_end = end + len(suf)
        if suf_end not in grapheme_bounds:
            continue
        if overlaps_any(end, suf_end, protected_spans):
            continue
        # ゆきのりさん 中的 の 可能属于更长的平假名姓名，不能当作 ゆき 后的助词。
        if matched_dom == 'Hira' and len(suf) == 1 and _JA_LONGER_KANA_NAME.match(text, suf_end):
            continue
        # 助词/敬称之后必须到达词尾、标点、空白、保护区或不同脚本（如日语助词后再接动词或标点）
        if suf_end == len(text) or _is_boundary_protected_edge(suf_end, protected_spans, 'right'):
            return (end, suf_end)
        after = text[suf_end]
        if not is_unicode_word_char(after):
            return (end, suf_end)
        # 韩语助词后必须是非韩文（空白/标点），防止把 에게 切在更长韩文词中间
        if matched_dom == 'Hang':
            if char_script(after) != 'Hang':
                return (end, suf_end)
            continue
        # 日语敬称（さん、くん、ちゃん、様、先生、先輩 等）后允许接日语助词/假名/标点/空白
        if matched_dom in ('Hani', 'Hira', 'Kana'):
            return (end, suf_end)
    return None


def safe_casefold(text: str, lang: str = 'und') -> str:
    """语言安全的规范化折叠键（避免土耳其语 I/İ/ı/i 与全局变音剥离误合并）。

    注意：折叠结果仅用于字典候选召回，绝不用于切分原串！
    """
    nfc = unicodedata.normalize('NFC', text)
    base = (lang or 'und').split('-')[0].lower()
    if base == 'tr' or base == 'az':
        # 土耳其语严格区分 I↔ı 与 İ↔i，不让 I 与 i 折叠成同一个键
        out = []
        for ch in nfc:
            if ch == 'I':
                out.append('ı')
            elif ch == '\u0130':  # İ
                out.append('i')
            else:
                out.append(ch.lower())
        return ''.join(out)
    return nfc.casefold()


def strip_diacritics_for_hint(text: str) -> str:
    """仅用于离线弱提示或统计，绝不直接认定同一角色身份。"""
    nfd = unicodedata.normalize('NFD', text)
    return ''.join(ch for ch in nfd if unicodedata.category(ch) != 'Mn')


def isolate_bidi_display(text: str) -> str:
    """仅用于显示层（UI 片段）的 BiDi 双向文本隔离，严禁写入数据库。"""
    if not text:
        return text
    has_rtl = any(unicodedata.bidirectional(ch) in ('R', 'AL', 'AN') for ch in text)
    if not has_rtl:
        return text
    return f'{FSI}{text}{PDI}'
