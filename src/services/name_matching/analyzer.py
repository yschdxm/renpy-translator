"""统一的 Unicode 位置分析器（v3 核心引擎，供 v2/v3 适配器、审查、提示词与校验共用）。

核心特性：
1. 统一保护区词法扫描 + NFC 双向码点偏移映射 + UAX #29 扩展字素簇边界。
2. 前缀树多模式最长优先匹配，长候选被拒后仍评估合法短候选，区间冲突不盲选。
3. 零词内截断：彻底杜绝 Anaïs / cariñoso / libélula / Иванов / علياء / आराम / 张三丰 / สมชาย 误匹配。
4. 完整支持日语敬称（太郎さん）、韩语助词（민수에게）、法/意省音（d'Artagnan / D'Angelo）、
   NFC 等价（José / Jose+U+0301）、土耳其语安全折叠、德语名词大写保护、越南语多音节保护。
5. 语言作用域隔离：英语歧义表与语法规则仅在有效语种为 en（或 und 保守门控）时生效，
   西班牙语等语种启用各自语言资源与局部规则。
"""
from __future__ import annotations

from collections import defaultdict
import re
import unicodedata
from typing import Any

from .language import LanguageConfig, detect_local_sentence_language
from .plugins import PLUGIN_VERSION, is_plugin_enabled
from .resources import (
    LANGUAGE_PACKS,
    RESOURCE_VERSION,
    base_language,
    get_language_pack,
    normalize_bcp47,
)
from .rules import (
    check_ordinary_word_context,
    is_vietnamese_compound_place_collision,
)
from .unicode_text import (
    RESERVED_RE,
    build_nfc_view,
    char_script,
    check_word_boundaries,
    dominant_script,
    grapheme_count,
    iter_unprotected_segments,
    safe_casefold,
    scan_protected_spans,
    text_scripts,
)

ANALYZER_VERSION = f'unicode-pos-{RESOURCE_VERSION}-{PLUGIN_VERSION}'

# 未知专名提取正则（仅对有大小写区分且非德语普通名词大写的拉丁/西里尔/希腊文启用）
_UNKNOWN_LATN_RE = re.compile(
    r"(?<![^\W\d_])(?:[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ'’-]{2,}|[A-ZÀ-ÖØ-Þ]{3,})"
    r"(?:\s+(?:[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ'’-]{2,}|[A-ZÀ-ÖØ-Þ]{3,}))*(?![^\W\d_])"
)


def occurrence_number(text: str, value: str, start: int) -> int:
    """返回 value 在全文（含保护区）中位于偏移 start 处的 1-based 非重叠出现序号。"""
    if not value:
        return 1
    if text.find(value) == start and text.find(value, start + 1) == -1:
        return 1
    for idx, m in enumerate(re.finditer(re.escape(value), text), 1):
        if m.start() == start:
            return idx
    return text[:start].count(value) + 1


def _strip_diacritics_check(a: str, b: str) -> bool:
    """仅用于判断两串是否仅差组合变音符（如 Jose vs José），绝不自动等价。"""
    def _strip(s: str) -> str:
        return ''.join(ch for ch in unicodedata.normalize('NFD', s) if unicodedata.category(ch) != 'Mn')
    return _strip(a).casefold() == _strip(b).casefold() and unicodedata.normalize('NFC', a).casefold() != unicodedata.normalize('NFC', b).casefold()


class _TrieNode:
    __slots__ = ('children', 'spellings')

    def __init__(self):
        self.children: dict[str, _TrieNode] = {}
        self.spellings: list[str] | None = None


class SpellingTrie:
    """基于规范化折叠键的前缀树，支持单遍 O(N) 最长优先多模式扫描。"""

    def __init__(self, spellings: set[str] | list[str], *, lang: str = 'und'):
        self.root = _TrieNode()
        self.lang = lang
        self.empty = True
        folded_keys: set[str] = set()
        for sp in spellings:
            nfc = unicodedata.normalize('NFC', sp)
            key = safe_casefold(nfc, lang)
            if not key:
                continue
            self.empty = False
            folded_keys.add(key)
            node = self.root
            for ch in key:
                nxt = node.children.get(ch)
                if nxt is None:
                    nxt = _TrieNode()
                    node.children[ch] = nxt
                node = nxt
            if node.spellings is None:
                node.spellings = [nfc]
            elif nfc not in node.spellings:
                node.spellings.append(nfc)
        # C 引擎预筛正则：100% 完备（仅跳过绝对不含任何候选子串的行与位置，零漏检）
        if folded_keys:
            ordered = sorted(folded_keys, key=lambda s: (-len(s), s))
            self.prefilter_re: re.Pattern | None = re.compile(
                '|'.join(re.escape(k) for k in ordered)
            )
        else:
            self.prefilter_re = None

    def matches_at(self, folded_text: str, pos: int) -> list[tuple[int, list[str]]]:
        """返回从 folded_text[pos:] 出发的所有命中 [(end_pos, spellings), ...]，按长度降序。"""
        node = self.root
        hits: list[tuple[int, list[str]]] = []
        i = pos
        n = len(folded_text)
        while i < n:
            nxt = node.children.get(folded_text[i])
            if nxt is None:
                break
            node = nxt
            i += 1
            if node.spellings:
                hits.append((i, node.spellings))
        hits.reverse()  # 最长优先
        return hits


def _build_folded_with_map(nfc_text: str, lang: str) -> tuple[str, Any, Any]:
    """构造与 nfc_text 保持精确双向索引映射的大小写折叠串。

    某些字符（如 ß -> ss, İ -> i̇）折叠后长度可能与原字符不同；
    仅允许在原 NFC 字符完整边界上回映，防止用折叠索引错误切分原串！
    """
    from .unicode_text import _AllBounds
    # 快速路径：非土/阿语且 C 级 casefold 不改变字符串长度（覆盖 99.9%+ 行）
    if base_language(lang) not in ('tr', 'az'):
        fast_folded = nfc_text.casefold()
        if len(fast_folded) == len(nfc_text):
            n = len(fast_folded)
            return fast_folded, range(n + 1), _AllBounds(n)
    out_chars: list[str] = []
    fold_to_nfc: list[int] = [0]
    valid_fold_bounds: set[int] = {0}
    f_pos = 0
    for idx, ch in enumerate(nfc_text):
        folded = safe_casefold(ch, lang)
        out_chars.append(folded)
        for _ in range(len(folded) - 1):
            fold_to_nfc.append(idx)
        if folded:
            fold_to_nfc.append(idx + 1)
            f_pos += len(folded)
            valid_fold_bounds.add(f_pos)
        else:
            fold_to_nfc[-1] = idx + 1
    return ''.join(out_chars), fold_to_nfc, valid_fold_bounds


_HAS_UPPER_LATN_RE = re.compile(r'[A-ZÀ-ÖØ-Þ]')
_BEFORE_UNKNOWN_RE = re.compile(r'[\w,]\s+$', re.UNICODE)


def extract_unknown_proper_nouns(
    text: str,
    protected_spans: list[tuple[int, int]],
    known_spans: list[tuple[int, int]],
    *,
    lang: str = 'und',
) -> list[dict]:
    """在保护区与已知跨度之外提取疑似未收录专名。

    - 德语（名词普遍大写）、无大小写文字系统（中日韩泰阿印地等）不套用英语大写启发式。
    - 全大写喊话（如 "WHAT ARE YOU DOING" 中的连续全大写）在非英语/弱线索下保守处理。
    """
    if not text or not _HAS_UPPER_LATN_RE.search(text):
        return []
    pack = get_language_pack(lang)
    if pack.capitalizes_common_nouns or not pack.has_case:
        return []
    dom = dominant_script(text)
    if dom not in ('Latn', 'Common'):
        return []

    stopwords = pack.unknown_stopwords or LANGUAGE_PACKS['en'].unknown_stopwords

    if protected_spans or known_spans:
        blocked = sorted(protected_spans + known_spans)
        merged: list[tuple[int, int]] = []
        for a, b in blocked:
            if merged and a <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        segs = iter_unprotected_segments(text, merged)
    else:
        segs = ((0, len(text)),)

    spans: list[dict] = []
    for seg_start, seg_end in segs:
        seg = text[seg_start:seg_end]
        for m in _UNKNOWN_LATN_RE.finditer(seg):
            abs_start = seg_start + m.start()
            abs_end = seg_start + m.end()
            # 句首大写不作为未知专名证据；要求前文是词或逗号后跟空白
            if abs_start == 0 or not _BEFORE_UNKNOWN_RE.search(text, 0, abs_start):
                continue
            phrase = m.group(0)
            # 跳过整句全大写喊话（例如全句大写字母占比 >= 80% 且非标题）
            words = list(re.finditer(r'\S+', phrase))
            lo = 0
            hi = len(words)
            while lo < hi and words[lo].group(0) in stopwords:
                lo += 1
            while hi > lo and words[hi - 1].group(0) in stopwords:
                hi -= 1
            if lo >= hi:
                continue
            sub_start = abs_start + words[lo].start()
            sub_end = abs_start + words[hi - 1].end()
            sub_text = text[sub_start:sub_end]
            # 跳过全大写多词喊话
            if len(sub_text) >= 4 and sub_text.isupper() and ' ' in sub_text:
                continue
            if not re.search(r'[\w,]\s+$', text[:sub_start], re.UNICODE):
                continue
            spans.append({
                'start': sub_start,
                'end': sub_end,
                'text': sub_text,
            })
    return spans


def resolve_effective_language_for_analysis(
    text: str,
    *,
    kind: str,
    language_config: LanguageConfig | None,
    explicit_lang: str | None,
    file_path: str,
    label: str,
    row_key: str,
    known_names: set[str] | tuple[str, ...],
) -> tuple[str, str]:
    """解析本次分析的有效源语言与来源原因。"""
    if explicit_lang:
        norm = normalize_bcp47(explicit_lang)
        if norm != 'und':
            # 若明确指定了语言，仍检测跨脚本切换（如西语项目中的日文/俄文台词）
            local, reason = detect_local_sentence_language(text, norm, known_names=known_names)
            if reason == 'local_script_switch':
                return local, reason
            return norm, 'explicit'
    if language_config is not None:
        return language_config.resolve(
            text,
            kind=kind,
            file_path=file_path,
            label=label,
            row_key=row_key,
            known_names=known_names,
        )
    # 无配置时对单句做轻量离线脚本/强信号检测（未知回退 und）
    local, reason = detect_local_sentence_language(text, 'und', known_names=known_names)
    return local, reason


def get_allowed_suffixes_for_occurrence(matched_text: str, lang: str) -> tuple[str, ...]:
    """根据匹配片段脚本与有效语种返回合法右侧敬称/助词集合。"""
    scripts = text_scripts(matched_text)
    base = base_language(lang)
    # 日语假名/汉字（当语种为 ja，或文本含假名/日文语境）
    if base == 'ja' or 'Hira' in scripts or 'Kana' in scripts:
        return LANGUAGE_PACKS['ja'].allowed_right_suffixes
    # 韩语 Hangul（受 ko 插件独立回退开关控制）
    if ('Hang' in scripts or base == 'ko') and is_plugin_enabled('ko'):
        return LANGUAGE_PACKS['ko'].allowed_right_suffixes
    # 若项目语种未指定但文本本身明显含日语假名（如 太郎さん 中的 さん）
    return ()


def check_target_span_boundary(
    target_text: str,
    start: int,
    end: int,
    *,
    protected_spans: list[tuple[int, int]] | None = None,
    grapheme_bounds: frozenset[int] | set[int] | None = None,
    allow_single_han: bool = False,
) -> bool:
    """反向译名绑定边界校验（第 6.2 节第 5 点）：

    - 保护区与扩展字素簇边界必须完整。
    - 非汉字（拉丁/西里尔/希腊/阿拉伯/印度系/韩文/泰文等保留原名）禁止在长词内部截断。
    - 中文译名：自动反向绑定（allow_single_han=False）时单字中文名（如“安”）禁止在连续汉字词
      内部（如“安全”）自动绑定；二字及以上中文译名（如“杰克”“何塞”）不强求空格；
      人工或 AI 显式指定目标片段（allow_single_han=True）时允许单字中文译名。
    """
    pspans = protected_spans if protected_spans is not None else scan_protected_spans(target_text)
    if any(start < b and a < end for a, b in pspans):
        return False
    gbounds = grapheme_bounds if grapheme_bounds is not None else build_nfc_view(target_text).orig_grapheme_bounds
    if start not in gbounds or end not in gbounds:
        return False

    matched = target_text[start:end]
    dom = dominant_script(matched)
    if dom == 'Hani':
        gcnt = grapheme_count(matched)
        left_ch = target_text[start - 1] if start > 0 else ''
        right_ch = target_text[end] if end < len(target_text) else ''
        if not allow_single_han and gcnt < 2:
            if (left_ch and char_script(left_ch) == 'Hani') or (right_ch and char_script(right_ch) == 'Hani'):
                return False
        # 第 6.2 节第 5 点：中文译名（>=2 字，如“杰克”“何塞”）不强求空格，允许正常出现在中文语境中
        return True

    # 非汉字保留原名（英文/俄文/阿文/印地/泰文等）：严格遵守 Unicode 词界，禁止长词内截断
    ok, _reason, _suf = check_word_boundaries(
        target_text, start, end,
        protected_spans=pspans,
        grapheme_bounds=gbounds,
        lang='und',
        allow_elision_left=True,
    )
    return ok


def validate_target_name_fragment(source_val: str, target_val: str, raw_text: str) -> tuple[bool, str]:
    """校验 AI 提交的目标译名片段（支持全 Unicode 字母、组合记号 Mn/Mc 及常见姓名标点）。

    修复原版 `re.fullmatch(r"[\\w ·.'’-]+", target)` 漏掉印度系/阿拉伯语/越南语/分解变音组合符的问题，
    同时严格保留整句误绑、代词误绑与长度越界防护。
    """
    t = (target_val or '').strip()
    s = (source_val or '').strip()
    if not t:
        return False, '译名片段不能为空'
    if t == (raw_text or '').strip() and s != (raw_text or '').strip():
        return False, '不能将整句译文作为人名片段'
    if grapheme_count(t) > max(12, grapheme_count(s) * 2 + 2):
        return False, '建议片段过长，请人工指定人名范围'
    if t in ('他', '她', '它', '你', '我', '他们', '她们', '它们', '你们', '我们'):
        return False, '不能将代词绑定为人名'
    # 允许 Unicode 字母(L)、附加记号(M)、数字(N)、空白及常见人名标点（· . ' ’ - ‑ 及 ZWNJ）
    allowed_punct = frozenset(" ·.'’-\u2010\u2011\u200c\u30fb")
    for ch in t:
        cat = unicodedata.category(ch)
        if cat[0] in ('L', 'M', 'N') or ch in allowed_punct:
            continue
        return False, '建议片段含非法标点符号，请人工指定人名范围'
    return True, ''


def is_valid_standalone_translation_hint(text: str) -> bool:
    """判断独立人名条目的译文是否可作为历史译名补全候选。

    支持简体中文及合法姓名中点/空格，同时允许保留外文译名中的 Unicode 字母+组合记号（不含句子标点），
    长度按字素簇限制在 <=32。
    """
    t = (text or '').strip()
    if not t or grapheme_count(t) > 32:
        return False
    if RESERVED_RE.search(t):
        return False
    # 不能含句子标点或保护语法
    if any(c in t for c in '[]{}@"\'\\,;:!?，。！？；：()（）\n\r'):
        return False
    allowed_extra = frozenset('·・ -')
    has_letter = False
    for ch in t:
        cat = unicodedata.category(ch)
        if cat[0] == 'L':
            has_letter = True
        elif cat[0] == 'M' or ch in allowed_extra:
            continue
        else:
            return False
    return has_letter
