"""按批内容匹配注入：术语表/人名表按批匹配（支持多语言 Unicode 词界与日韩敬称/助词）。

匹配规则：
1. 词面命中：条目全部 Unicode 词元出现在本批词元集合（NFC 规范化，大小写不敏感）；
2. 边界包含：
   - 对非英语或非 ASCII 条目，使用统一 Unicode 词界 + NFC 映射 + 日/韩敬称助词校验
     （支持 `太郎さん`、`민수에게`、`Jose+U+0301`，绝不误命中 `Anaïs` / `Иванов` / `张三丰` / `สมชาย`）；
   - 对英语 ASCII 短语（长度 >= 3），保留英语形态后缀容忍（s/es/d/ed/ing：mate 命中 mates，
     但不命中 teammate，也不跨语种误用于非英语文本）。
3. 短条目（拉丁 ASCII 归一化后 <3 字符）只认词面命中，防误配。
"""
from __future__ import annotations

import re
import unicodedata

from line_sampling import tokenize
from services.name_matching.analyzer import (
    _build_folded_with_map,
    get_allowed_suffixes_for_occurrence,
)
from services.name_matching.plugins import (
    build_russian_inflection_index,
    check_spaceless_token_boundary,
    is_plugin_enabled,
    iter_cyrillic_word_tokens,
)
from services.name_matching.resources import LANGUAGE_PACKS, base_language
from services.name_matching.rules import is_vietnamese_compound_place_collision
from services.name_matching.unicode_text import (
    build_nfc_view,
    char_script,
    check_word_boundaries,
    dominant_script,
    safe_casefold,
    scan_protected_spans,
)
from text_fuzzy import normalize_original

SHORT_ENTRY_CHARS = 3

_EN_FUZZY_RE_CACHE: dict[str, re.Pattern] = {}


def _en_fuzzy_re(phrase: str) -> re.Pattern:
    """英语 ASCII 短语边界包含：Unicode 词前/后界 + 英语复数/时态后缀（s/es/d/ed/ing）。"""
    pat = _EN_FUZZY_RE_CACHE.get(phrase)
    if pat is None:
        pat = re.compile(
            r'(?<![^\W_])' + re.escape(phrase) + r'(?:s|es|d|ed|ing)?(?![^\W_])',
            re.UNICODE,
        )
        _EN_FUZZY_RE_CACHE[phrase] = pat
    return pat


def _has_unicode_boundary_hit(
    text_infos: list[tuple[str, str, list[tuple[int, int]], frozenset[int]]],
    needle: str,
    *,
    lang: str,
    lexicon: tuple[str, ...] | None = None,
) -> bool:
    """检查 needle（NFC 形态）是否在任意批文本中以合法 Unicode 词界出现（含日韩敬称/助词、
    变长大小写折叠 ß/İ、无空格离线边界与俄语受控变格）。"""
    needle_nfc = unicodedata.normalize('NFC', needle).strip()
    if not needle_nfc:
        return False
    needle_fold = safe_casefold(needle_nfc, lang)
    if not needle_fold:
        return False
    base = base_language(lang)
    # M5：俄语变格索引提升到批文本循环外只建一次
    ru_idx = (
        build_russian_inflection_index((needle_nfc,))
        if (base == 'ru' and dominant_script(needle_nfc) == 'Cyrl' and is_plugin_enabled('ru'))
        else None
    )
    for orig, nfc_text, pspans, gbounds in text_infos:
        # M2：统一经 _build_folded_with_map 精确回映原 NFC 边界，完整支持 ß/İ 变长折叠
        folded, fold_to_nfc, valid_fold_bounds = _build_folded_with_map(nfc_text, lang)
        if needle_fold in folded:
            start_search = 0
            nf_len = len(needle_fold)
            while True:
                f_idx = folded.find(needle_fold, start_search)
                if f_idx < 0:
                    break
                f_end = f_idx + nf_len
                if f_idx not in valid_fold_bounds or f_end not in valid_fold_bounds:
                    start_search = f_idx + 1
                    continue
                idx = fold_to_nfc[f_idx]
                end_idx = fold_to_nfc[f_end]
                if idx >= end_idx:
                    start_search = f_idx + 1
                    continue
                matched = nfc_text[idx:end_idx]
                allowed_sufs = get_allowed_suffixes_for_occurrence(matched, lang)
                if not allowed_sufs and end_idx < len(nfc_text):
                    nxt_sc = char_script(nfc_text[end_idx])
                    if nxt_sc in ('Hira', 'Kana'):
                        allowed_sufs = LANGUAGE_PACKS['ja'].allowed_right_suffixes
                    elif nxt_sc == 'Hang' and is_plugin_enabled('ko'):
                        allowed_sufs = LANGUAGE_PACKS['ko'].allowed_right_suffixes
                ok, breason, _suf = check_word_boundaries(
                    nfc_text, idx, end_idx,
                    protected_spans=pspans,
                    grapheme_bounds=gbounds,
                    lang=lang,
                    allow_elision_left=True,
                    allow_arabic_proclitic_left=(base == 'ar'),
                    allowed_right_suffixes=allowed_sufs,
                )
                if not ok and breason == 'intraword':
                    m_dom = dominant_script(matched)
                    if base in ('zh', 'ja', 'th') or m_dom in ('Hani', 'Thai'):
                        tok_lang = base if base in ('zh', 'ja', 'th') else (
                            'th' if m_dom == 'Thai' else ('zh' if m_dom == 'Hani' else base)
                        )
                        verdict, _td, _ts = check_spaceless_token_boundary(
                            nfc_text, idx, end_idx, matched, tok_lang,
                            lexicon=lexicon,
                            protected_spans=pspans,
                            grapheme_bounds=gbounds,
                        )
                        if verdict == 'reliable':
                            ok = True
                if ok:
                    if is_vietnamese_compound_place_collision(nfc_text, idx, end_idx, matched, lang):
                        start_search = f_idx + 1
                        continue
                    return True
                start_search = f_idx + 1
        # H4 & M5：俄语受控变格候选经 check_word_boundaries 严格校验数字/下划线/字素簇边界
        if ru_idx:
            for t_s, t_e, tok in iter_cyrillic_word_tokens(nfc_text):
                ok_ru, _ru_r, _ru_s = check_word_boundaries(
                    nfc_text, t_s, t_e,
                    protected_spans=pspans,
                    grapheme_bounds=gbounds,
                    lang=lang,
                    allow_elision_left=False,
                )
                if not ok_ru:
                    continue
                if unicodedata.normalize('NFC', tok).casefold() in ru_idx:
                    return True
    return False


def match_entries(batch_texts, entries, *, lang: str = 'und') -> list:
    """entries: [{'key':…, 'en':…}, …]；返回命中的原 dict 列表（保序）。

    batch_texts: 本批待译原文 + 前文上下文原文（str 列表，允许空串）。
    lang: 有效源语言（BCP 47）；英文复数/时态模糊后缀仅在明确英语 (en) 下启用。
    """
    if not entries:
        return []
    texts = [t for t in batch_texts if t]
    if not texts:
        return []

    base = base_language(lang)
    allow_en_fuzzy = (base == 'en')
    en_fuzzy_lines: list[str] = []
    if base == 'und':
        from services.name_matching.language import detect_language, detect_local_sentence_language

    # 预构建批量文本的语言安全词元集合、归一化串与 NFC 边界视图
    words: set[str] = set()
    norm_lines: list[str] = []
    text_infos: list[tuple[str, str, list[tuple[int, int]], frozenset[int]]] = []
    for t in texts:
        nfc_t = unicodedata.normalize('NFC', t)
        if base in ('tr', 'az'):
            words.update(safe_casefold(w, lang) for w in tokenize(nfc_t, casefold=False))
        else:
            words.update(tokenize(nfc_t))
        norm_line = normalize_original(nfc_t)
        norm_lines.append(norm_line)
        if allow_en_fuzzy:
            en_fuzzy_lines.append(norm_line)
        elif base == 'und':
            loc_lang, _ = detect_local_sentence_language(nfc_t, 'und')
            if loc_lang == 'en':
                en_fuzzy_lines.append(norm_line)
            else:
                dres = detect_language([nfc_t], min_tokens=2)
                if dres.language == 'en' or (
                    dres.language == 'und'
                    and dres.candidates
                    and dres.candidates[0]['lang'] == 'en'
                    and dres.candidates[0]['score'] > 0
                ):
                    en_fuzzy_lines.append(norm_line)
        v = build_nfc_view(nfc_t)
        text_infos.append((t, v.nfc_text, scan_protected_spans(v.nfc_text), v.orig_grapheme_bounds))

    entry_lexicon = tuple(sorted(
        {
            unicodedata.normalize('NFC', (e.get('en') or '').strip())
            for e in entries
            if (e.get('en') or '').strip()
        },
        key=len,
        reverse=True,
    ))
    hits = []
    for entry in entries:
        en = (entry.get('en') or '').strip()
        if not en:
            continue
        en_nfc = unicodedata.normalize('NFC', en)
        en_norm = normalize_original(en_nfc)
        if base in ('tr', 'az'):
            en_words = [safe_casefold(w, lang) for w in tokenize(en_nfc, casefold=False) if w]
        else:
            en_words = [w for w in tokenize(en_nfc) if w]
        dom = dominant_script(en_nfc)

        # 1) 精确词面全命中（多词或单词完整词元命中；越南语单音节需过地名复词校验）
        exact = bool(en_words) and all(w in words for w in en_words)
        if exact:
            if base == 'vi' and len(en_words) == 1:
                if _has_unicode_boundary_hit(text_infos, en_nfc, lang=lang, lexicon=entry_lexicon):
                    hits.append(entry)
                continue
            hits.append(entry)
            continue

        # 2) 英文 ASCII 短语允许英语词尾容忍（s/es/d/ed/ing），仅在明确判定为英语的行内匹配防止跨语种误命中
        if en_fuzzy_lines and en_norm and en_norm.isascii() and len(en_norm) >= SHORT_ENTRY_CHARS:
            pat = _en_fuzzy_re(en_norm)
            if any(pat.search(line) is not None for line in en_fuzzy_lines):
                hits.append(entry)
                continue

        # 3) 多语言 Unicode 边界包含（支持日语 太郎さん、韩语 민수에게、变音 NFC 等价，
        #    并彻底杜绝 Anaïs / Иванов / علياء / आराम / 张三丰 / สมชาย 的词内误命中）
        if dom != 'Latn' or len(en_nfc) >= SHORT_ENTRY_CHARS:
            if _has_unicode_boundary_hit(text_infos, en_nfc, lang=lang, lexicon=entry_lexicon):
                hits.append(entry)
                continue

    return hits
