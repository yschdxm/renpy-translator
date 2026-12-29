"""离线零 Token 源语言识别与作用域解析（BCP 47 / RFC 5646）。

遵守设计文档第 4.2 节约束：
1. 仅读取可见原文，剥离插值/标签/转义/网址/资源路径/版本号/纯数字/已知姓名。
2. 统计折叠相同模板；按游戏正文、UI、引擎公共 UI、文件与场景分桶，每桶最多分层抽样 200 条。
3. 先用 Unicode Script 缩小候选，再结合功能词、特征字符与标点排序；近邻分差不足返回 und。
4. 作用域优先级：人工单行覆盖 → 人工文件/场景覆盖 → 锁定项目语言 → 可信局部检测 →
   文件/同场景继承 → 项目主语言提示 → und。
5. 未校准的原始分数不得展示为百分比概率，仅输出证据摘要与分档置信度。
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re
from typing import Iterable
import unicodedata

from .resources import (
    LANGUAGE_PACKS,
    RESOURCE_VERSION,
    base_language,
    normalize_bcp47,
)
from .unicode_text import (
    char_script,
    dominant_script,
    iter_unprotected_segments,
    scan_protected_spans,
    text_scripts,
)

DETECTOR_VERSION = f'offline-script-lex-{RESOURCE_VERSION}'

_URL_RE = re.compile(r'https?://\S+|www\.\S+', re.I)
_PATH_RE = re.compile(r'(?:^|\s)(?:[A-Za-z]:\\|[\w./-]+\.(?:rpy|rpyc|png|jpg|jpeg|webp|ogg|mp3|wav|ttf|otf|json|txt))\b', re.I)
_VERSION_RE = re.compile(r'\bv?\d+(?:\.\d+){1,3}\b', re.I)
_NUMBER_RE = re.compile(r'\b\d+(?:[.,:]\d+)*\b')
_WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)

# 强标点/单脚本直达映射（只有唯一代表语种的脚本）
_UNIQUE_SCRIPT_LANG: dict[str, str] = {
    'Grek': 'el',
    'Hebr': 'he',
    'Beng': 'bn',
    'Taml': 'ta',
    'Telu': 'te',
    'Hang': 'ko',
    'Thai': 'th',
    'Khmr': 'km',
    'Mymr': 'my',
}

# 脚本到候选语言池
_SCRIPT_CANDIDATES: dict[str, tuple[str, ...]] = {
    'Latn': (
        'en', 'es', 'fr', 'pt', 'it', 'de', 'nl', 'sv', 'da', 'no',
        'fi', 'pl', 'cs', 'ro', 'hu', 'tr', 'vi', 'id', 'ms', 'fil', 'sr',
    ),
    'Cyrl': ('ru', 'uk', 'bg', 'sr'),
    'Arab': ('ar', 'fa', 'ur'),
    'Deva': ('hi', 'mr'),
    'Hani': ('zh', 'ja'),
    'Hira': ('ja',),
    'Kana': ('ja',),
}

# 英语局部片段强信号（用于在西语等拉丁文件中精准识别内嵌英文句如 "May I go?" / "Do you know..."）
_LOCAL_EN_SIGNAL_RE = re.compile(
    r'\b(?:the|this|that|with|from|would|could|should|have|has|had|was|were|'
    r'are|been|you|your|they|their|there|what|where|when|why|how|don\'t|can\'t|'
    r'won\'t|isn\'t|aren\'t|i\'m|you\'re|we\'re|it\'s|please|thank|thanks|'
    r'may\s+i|will\s+you|are\s+you|do\s+you|did\s+you|can\s+you)\b',
    re.I,
)
# 英语专属局部习语（不含在西/法/葡/意/德/波/捷/匈中高频出现的孤立 'a'/'an'/'my'）
_LOCAL_EN_IDIOM_RE = re.compile(
    r"\b(?:May\s+(?:I|we|you|he|she|they)|Will\s+(?:I|we|you|he|she|they)|"
    r"(?:Are|Do|Did|Can|Could|Would|Should)\s+you|We\s+all|"
    r"I\s+(?:am|was|have|had|will|would|can|could|met|saw|know|think|want|need)|"
    r"(?:I'm|You're|We're|They're|It's|Don't|Can't|Won't|Isn't|Aren't)|"
    r"the\s+[a-z]{2,})\b",
    re.I,
)
_LOCAL_ES_SIGNAL_RE = re.compile(
    r'[¡¿ñÑáéíóúÁÉÍÓÚ]|\b(?:el|la|los|las|un|una|unos|unas|del|al|que|por|para|pero|muy|'
    r'está|están|estoy|eres|somos|tengo|tiene|tienes|porque|cuándo|dónde|quién|'
    r'también|siempre|nunca|aquí|allí|ahora|hola|gracias|bueno|chico|chicos|'
    r'hombre|mujer|niño|niña|ayer|voy|vamos|calle|hablar|con|sin|sobre|entre|todo|todos)\b',
    re.I,
)
_EN_SHARED_SHORT_WORDS = frozenset((
    'a', 'an', 'in', 'on', 'no', 'to', 'do', 'so', 'me', 'se', 'is', 'it', 'if',
    'of', 'or', 'as', 'at', 'by', 'up', 'us', 'we', 'he', 'be', 'my', 'am',
))
# 纯拉丁文字范围快速判定（不含西里尔/希腊/阿拉伯/印地/CJK/泰/高棉/缅等非拉丁脚本）
_PURE_LATN_RANGE_RE = re.compile(r'^[\x00-\u02ff\u1e00-\u1eff\u2000-\u206f\u20a0-\u20cf]*$')
_HAS_3_LATN_RE = re.compile(r'[A-Za-zÀ-ÖØ-öø-ÿ].*[A-Za-zÀ-ÖØ-öø-ÿ].*[A-Za-zÀ-ÖØ-öø-ÿ]')

# 繁体中文高频专属字（用于区分 zh-Hant / zh-Hans）
_ZH_HANT_CHARS = frozenset('這那個們為與說會時來後還從沒對樣麼過點當體國學經機開關門問請謝對不起')
_ZH_HANS_CHARS = frozenset('这那个们为与说会时来后还从没对样么过点当体国学经机开关门问请谢')

# 阿拉伯系语言特有字符（波斯/乌尔都/标准阿语区分）
_UR_ONLY_CHARS = frozenset('ٹڈڑںےہھ')
_FA_EXTRA_CHARS = frozenset('پچژگ\u200c')
_AR_EXTRA_CHARS = frozenset('ةأإؤئآى')

# 斯拉夫西里尔语言特有字符
_UK_ONLY_CHARS = frozenset('їєґіЇЄҐІ')
_SR_CYRL_ONLY_CHARS = frozenset('ђјљњћџЂЈЉЊЋЏ')
_RU_DISTINCT_CHARS = frozenset('ыэёЫЭЁ')
_BG_DISTINCT_WORDS = frozenset(('съм', 'бъде', 'това', 'този', 'тази', 'тези', 'здравей', 'благодаря', 'защо', 'къде'))


_VIS_CLEAN_TRIGGER_RE = re.compile(r'[\[\{\\%@:/\\0-9]')


def extract_visible_text(text: str, *, known_names: Iterable[str] = ()) -> str:
    """提取用于语种检测的可见正文：移除保护区、网址、路径、版本号、数字和已知角色名。"""
    if not text:
        return ''
    if not known_names and not _VIS_CLEAN_TRIGGER_RE.search(text):
        return text
    pspans = scan_protected_spans(text)
    visible = ' '.join(text[a:b] for a, b in iter_unprotected_segments(text, pspans)) if pspans else text
    if ':' in visible or '/' in visible or '\\' in visible or any(c.isdigit() for c in visible):
        visible = _URL_RE.sub(' ', visible)
        visible = _PATH_RE.sub(' ', visible)
        visible = _VERSION_RE.sub(' ', visible)
        visible = _NUMBER_RE.sub(' ', visible)
    if known_names:
        # 仅剔除 >=2 字符的已知专名原样拼写，使用 NFC + Unicode 字母/组合记号边界，
        # 避免 `Jose` 误切 `Jose\u0301` 残留孤立组合重音符
        clean_names = sorted(
            {unicodedata.normalize('NFC', n.strip()) for n in known_names if n and len(n.strip()) >= 2},
            key=len, reverse=True,
        )[:256]
        if clean_names:
            nfc_text = unicodedata.normalize('NFC', visible)
            out_parts: list[str] = []
            i, n_len = 0, len(nfc_text)
            while i < n_len:
                matched_len = 0
                left_ok = (i == 0) or (unicodedata.category(nfc_text[i - 1])[0] not in ('L', 'M', 'N'))
                if left_ok:
                    for nm in clean_names:
                        if nfc_text.startswith(nm, i):
                            end_i = i + len(nm)
                            right_ok = (end_i == n_len) or (unicodedata.category(nfc_text[end_i])[0] not in ('L', 'M', 'N'))
                            if right_ok:
                                matched_len = len(nm)
                                break
                if matched_len:
                    out_parts.append(' ')
                    i += matched_len
                else:
                    out_parts.append(nfc_text[i])
                    i += 1
            visible = ''.join(out_parts)
    return ' '.join(visible.split())


@dataclass
class DetectionResult:
    language: str           # BCP 47（未知为 'und'）
    script: str             # 主脚本（如 Latn / Cyrl / Hani / Common）
    confidence: str         # 'high' | 'medium' | 'low' | 'none'（非未校准概率）
    candidates: list[dict] = field(default_factory=list)  # [{'lang': 'es', 'score': 12.3}, ...]
    evidence: list[str] = field(default_factory=list)
    sample_count: int = 0
    detector_version: str = DETECTOR_VERSION

    def to_dict(self) -> dict:
        return {
            'language': self.language,
            'script': self.script,
            'confidence': self.confidence,
            'candidates': self.candidates,
            'evidence': self.evidence,
            'sample_count': self.sample_count,
            'detector_version': self.detector_version,
        }


def _score_latin_candidates(texts: list[str]) -> tuple[list[tuple[str, float]], list[str]]:
    words: list[str] = []
    char_counts: Counter = Counter()
    inverted_punct = 0
    german_cap_nouns = 0

    for t in texts:
        char_counts.update(t)
        inverted_punct += t.count('¡') + t.count('¿')
        for m in _WORD_RE.finditer(t):
            w = m.group(0)
            words.append(w.lower())
            if m.start() > 0 and w[0].isupper() and len(w) >= 3 and w[1:].islower():
                german_cap_nouns += 1

    if not words:
        return [], []

    word_counts = Counter(words)
    scores: dict[str, float] = {lang: 0.0 for lang in _SCRIPT_CANDIDATES['Latn']}
    evidence: list[str] = []

    for lang in _SCRIPT_CANDIDATES['Latn']:
        pack = LANGUAGE_PACKS[lang]
        # 功能词命中（高权重）
        fw_hits = sum(cnt for w, cnt in word_counts.items() if w in pack.detect_function_words)
        scores[lang] += fw_hits * 2.4

        # 独特字符命中
        if pack.detect_distinctive_chars:
            dc_set = set(pack.detect_distinctive_chars)
            dc_hits = sum(cnt for ch, cnt in char_counts.items() if ch in dc_set)
            # 强排他字符加成
            scores[lang] += dc_hits * 1.1

    # 强排他字符与标点细分加权
    if inverted_punct > 0:
        scores['es'] += inverted_punct * 5.0
        evidence.append(f'西语倒标点 ¡/¿ {inverted_punct} 处')
    if char_counts['ñ'] + char_counts['Ñ'] > 0:
        n_tilde = char_counts['ñ'] + char_counts['Ñ']
        scores['es'] += n_tilde * 4.0
        evidence.append(f'字符 ñ {n_tilde} 处')
    if char_counts['ß'] > 0:
        scores['de'] += char_counts['ß'] * 6.0
        evidence.append(f'德语 ß {char_counts["ß"]} 处')
    if char_counts['ã'] + char_counts['õ'] + char_counts['Ã'] + char_counts['Õ'] > 0:
        scores['pt'] += (char_counts['ã'] + char_counts['õ'] + char_counts['Ã'] + char_counts['Õ']) * 4.5
    if char_counts['œ'] + char_counts['Œ'] > 0:
        scores['fr'] += (char_counts['œ'] + char_counts['Œ']) * 5.0
    if char_counts['ç'] + char_counts['Ç'] > 0:
        c_ced = char_counts['ç'] + char_counts['Ç']
        scores['fr'] += c_ced * 1.2
        scores['pt'] += c_ced * 1.2
        scores['tr'] += c_ced * 1.2
    # 越南语声调与特有元音 ă/đ/ơ/ư
    vi_uniq = sum(char_counts[c] for c in 'ăđơưĂĐƠƯảạấầẩẫậắằẳẵặẻẽẹếềểễệỉĩịỏọốồổỗộớờởỡợủũụứừửữựỷỹỵ')
    if vi_uniq > 0:
        scores['vi'] += vi_uniq * 5.5
    # 波兰语 ł/ą/ę/ś/ź/ż/ń/ć
    pl_uniq = sum(char_counts[c] for c in 'łŁąĄęĘśŚźŹżŻńŃ')
    if pl_uniq > 0:
        scores['pl'] += pl_uniq * 4.5
    # 捷克语 ř/ě/ů/ď/ť/ň
    cs_uniq = sum(char_counts[c] for c in 'řŘěĚůŮďĎťŤňŇ')
    if cs_uniq > 0:
        scores['cs'] += cs_uniq * 5.0
    # 罗马尼亚语 ă/ș/ț/ş/ţ
    ro_uniq = sum(char_counts[c] for c in 'șȘțȚşŞţŢîÎ')
    if ro_uniq > 0:
        scores['ro'] += ro_uniq * 4.5
    # 匈牙利语 ő/ű
    hu_uniq = sum(char_counts[c] for c in 'őŐűŰ')
    if hu_uniq > 0:
        scores['hu'] += hu_uniq * 6.0
    # 土耳其语 ğ/ı/İ/ş
    tr_uniq = sum(char_counts[c] for c in 'ğĞıİ')
    if tr_uniq > 0:
        scores['tr'] += tr_uniq * 5.5
    # 塞尔维亚拉丁文 đ/č/ć/ž/š
    sr_latn = sum(char_counts[c] for c in 'đĐćĆ')
    if sr_latn > 0:
        scores['sr'] += sr_latn * 4.5
    # 斯堪的纳维亚字符区分 sv (åäö) vs da/no (æøå)
    if char_counts['ä'] + char_counts['ö'] + char_counts['Ä'] + char_counts['Ö'] > 0:
        ao = char_counts['ä'] + char_counts['ö'] + char_counts['Ä'] + char_counts['Ö']
        scores['sv'] += ao * 1.4
        scores['fi'] += ao * 1.4
        scores['de'] += ao * 1.1
    if char_counts['æ'] + char_counts['ø'] + char_counts['Æ'] + char_counts['Ø'] > 0:
        aeo = char_counts['æ'] + char_counts['ø'] + char_counts['Æ'] + char_counts['Ø']
        scores['da'] += aeo * 2.5
        scores['no'] += aeo * 2.5
    # 意大利语特有重音 è/ì/ò/ù + 双辅音/功能词
    if char_counts['ì'] + char_counts['ò'] + char_counts['ù'] > 0:
        scores['it'] += (char_counts['ì'] + char_counts['ò'] + char_counts['ù']) * 2.5
    # 荷兰语 ij/ee/aa 组合微弱提示
    nl_digraphs = sum(w.count('ij') for w in words)
    if nl_digraphs > 0:
        scores['nl'] += nl_digraphs * 2.2
    # 德语名词大写密度加成（仅在已有一定德语功能词基础时）
    if scores['de'] >= 4.0 and german_cap_nouns >= max(2, len(words) // 8):
        scores['de'] += min(8.0, german_cap_nouns * 0.8)

    ranked = sorted(
        ((lang, round(sc, 2)) for lang, sc in scores.items() if sc > 0),
        key=lambda kv: (-kv[1], kv[0]),
    )
    if ranked:
        top_lang = ranked[0][0]
        if top_lang == 'sr':
            # 拉丁文字塞尔维亚语显式标注 sr-Latn，避免与 sr-Cyrl 混用
            ranked = [('sr-Latn' if l == 'sr' else l, sc) for l, sc in ranked]
    return ranked, evidence


def _score_cyrillic_candidates(texts: list[str]) -> tuple[list[tuple[str, float]], list[str]]:
    words: list[str] = []
    chars = Counter()
    for t in texts:
        chars.update(t)
        for m in _WORD_RE.finditer(t):
            words.append(m.group(0).lower())
    wc = Counter(words)
    scores = {l: 0.0 for l in _SCRIPT_CANDIDATES['Cyrl']}
    for lang in _SCRIPT_CANDIDATES['Cyrl']:
        pack = LANGUAGE_PACKS[lang]
        scores[lang] += sum(cnt for w, cnt in wc.items() if w in pack.detect_function_words) * 2.4

    uk_c = sum(chars[c] for c in _UK_ONLY_CHARS)
    sr_c = sum(chars[c] for c in _SR_CYRL_ONLY_CHARS)
    ru_c = sum(chars[c] for c in _RU_DISTINCT_CHARS)
    bg_w = sum(cnt for w, cnt in wc.items() if w in _BG_DISTINCT_WORDS)
    scores['uk'] += uk_c * 6.0
    scores['sr'] += sr_c * 6.5
    scores['ru'] += ru_c * 3.5
    scores['bg'] += bg_w * 4.5
    # 保加利亚语硬音符号 ъ 在词中高频（如 мъж / съм / българин）
    bg_yer = chars['ъ'] + chars['Ъ']
    if bg_yer > 0 and ru_c == 0:
        scores['bg'] += bg_yer * 3.0

    ranked = sorted(
        (('sr-Cyrl' if l == 'sr' else l, round(sc, 2)) for l, sc in scores.items() if sc > 0),
        key=lambda kv: (-kv[1], kv[0]),
    )
    ev = []
    if uk_c:
        ev.append(f'乌克兰语特有字母 {uk_c} 处')
    if sr_c:
        ev.append(f'塞尔维亚西里尔字母 {sr_c} 处')
    return ranked, ev


def _score_arabic_candidates(texts: list[str]) -> tuple[list[tuple[str, float]], list[str]]:
    words: list[str] = []
    chars = Counter()
    for t in texts:
        chars.update(t)
        for m in _WORD_RE.finditer(t):
            words.append(m.group(0))
    wc = Counter(words)
    scores = {'ar': 0.0, 'fa': 0.0, 'ur': 0.0}
    for lang in ('ar', 'fa', 'ur'):
        pack = LANGUAGE_PACKS[lang]
        scores[lang] += sum(cnt for w, cnt in wc.items() if w in pack.detect_function_words) * 2.5

    ur_c = sum(chars[c] for c in _UR_ONLY_CHARS)
    fa_c = sum(chars[c] for c in _FA_EXTRA_CHARS)
    ar_c = sum(chars[c] for c in _AR_EXTRA_CHARS)
    scores['ur'] += ur_c * 5.0
    scores['fa'] += fa_c * 3.2
    scores['ar'] += ar_c * 2.5
    # 乌尔都语也含 پچژگ，若同时出现 ٹڈڑںے 则明确归 ur
    if ur_c > 0:
        scores['ur'] += fa_c * 1.5
    # 波斯语 ک/ی vs 阿语 ك/ي
    scores['fa'] += (chars['ک'] + chars['ی']) * 1.5
    scores['ar'] += (chars['ك'] + chars['ي']) * 1.5

    ranked = sorted(((l, round(sc, 2)) for l, sc in scores.items() if sc > 0), key=lambda kv: (-kv[1], kv[0]))
    return ranked, []


def _score_devanagari_candidates(texts: list[str]) -> tuple[list[tuple[str, float]], list[str]]:
    words: list[str] = []
    chars = Counter()
    for t in texts:
        chars.update(t)
        for m in _WORD_RE.finditer(t):
            words.append(m.group(0))
    wc = Counter(words)
    scores = {'hi': 0.0, 'mr': 0.0}
    for lang in ('hi', 'mr'):
        pack = LANGUAGE_PACKS[lang]
        scores[lang] += sum(cnt for w, cnt in wc.items() if w in pack.detect_function_words) * 2.6
    # 马拉地语特有字母 ळ
    mr_c = chars['ळ'] + chars['ॲ'] + chars['ऑ']
    scores['mr'] += mr_c * 6.0
    ranked = sorted(((l, round(sc, 2)) for l, sc in scores.items() if sc > 0), key=lambda kv: (-kv[1], kv[0]))
    return ranked, []


def detect_language(
    texts: Iterable[str],
    *,
    known_names: Iterable[str] = (),
    min_tokens: int = 2,
) -> DetectionResult:
    """对一组可见文本进行离线源语言识别（不调用模型、不联网）。"""
    # 折叠相同可见模板，避免同一句重复左右判定
    unique_clean: list[str] = []
    seen: set[str] = set()
    for raw in texts:
        cleaned = extract_visible_text(raw, known_names=known_names)
        if not cleaned:
            continue
        if cleaned in seen:
            continue
        seen.add(cleaned)
        unique_clean.append(cleaned)
        if len(unique_clean) >= 200:
            break

    if not unique_clean:
        return DetectionResult(language='und', script='Common', confidence='none', sample_count=0)

    joined = ' '.join(unique_clean)
    script_counts = text_scripts(joined)
    if not script_counts:
        return DetectionResult(language='und', script='Common', confidence='none', sample_count=len(unique_clean))

    total_script_chars = sum(script_counts.values())
    # 日语判断优先：含平假名/片假名即强指向 ja（即使汉字多于假名）
    kana_chars = script_counts.get('Hira', 0) + script_counts.get('Kana', 0)
    if kana_chars > 0 and (kana_chars >= 2 or kana_chars / max(1, total_script_chars) >= 0.12):
        return DetectionResult(
            language='ja',
            script='Hira' if script_counts.get('Hira', 0) >= script_counts.get('Kana', 0) else 'Kana',
            confidence='high' if kana_chars >= 4 else 'medium',
            candidates=[{'lang': 'ja', 'score': float(kana_chars)}],
            evidence=[f'日文假名 {kana_chars} 字'],
            sample_count=len(unique_clean),
        )

    dom_script, dom_cnt = max(script_counts.items(), key=lambda kv: kv[1])
    dom_ratio = dom_cnt / max(1, total_script_chars)

    # 1) 单语种对应脚本直接命中
    if dom_script in _UNIQUE_SCRIPT_LANG and dom_ratio >= 0.55:
        lang = _UNIQUE_SCRIPT_LANG[dom_script]
        conf = 'high' if dom_cnt >= 6 else ('medium' if dom_cnt >= 2 else 'low')
        return DetectionResult(
            language=lang,
            script=dom_script,
            confidence=conf,
            candidates=[{'lang': lang, 'score': float(dom_cnt)}],
            evidence=[f'脚本 {dom_script} 占 {dom_cnt}/{total_script_chars}'],
            sample_count=len(unique_clean),
        )

    # 2) 纯汉字（无假名）：区分 zh-Hans / zh-Hant；纯短汉字（如仅 1~2 字姓名）保持谨慎
    if dom_script == 'Hani' and dom_ratio >= 0.55:
        zh_pack = LANGUAGE_PACKS['zh']
        zh_hits = sum(joined.count(ch) for ch in zh_pack.detect_distinctive_chars)
        hant_hits = sum(joined.count(ch) for ch in _ZH_HANT_CHARS)
        hans_hits = sum(joined.count(ch) for ch in _ZH_HANS_CHARS)
        if dom_cnt < 3 and zh_hits == 0:
            # 极短纯汉字可能是中文或日文，信息不足返回 und
            return DetectionResult(
                language='und',
                script='Hani',
                confidence='low',
                candidates=[{'lang': 'zh', 'score': float(dom_cnt)}, {'lang': 'ja', 'score': float(dom_cnt) * 0.5}],
                evidence=['纯汉字过短，无法可靠区分中文与日文'],
                sample_count=len(unique_clean),
            )
        lang_tag = 'zh-Hant' if hant_hits > hans_hits and hant_hits >= 2 else ('zh-Hans' if hans_hits > 0 else 'zh')
        conf = 'high' if (dom_cnt >= 8 or zh_hits >= 3) else 'medium'
        return DetectionResult(
            language=lang_tag,
            script='Hani',
            confidence=conf,
            candidates=[{'lang': lang_tag, 'score': float(dom_cnt + zh_hits)}],
            evidence=[f'汉字 {dom_cnt} 字（无假名）'],
            sample_count=len(unique_clean),
        )

    # 3) 多语种共用脚本（Latn / Cyrl / Arab / Deva）
    if dom_script == 'Latn':
        ranked, ev = _score_latin_candidates(unique_clean)
    elif dom_script == 'Cyrl':
        ranked, ev = _score_cyrillic_candidates(unique_clean)
    elif dom_script == 'Arab':
        ranked, ev = _score_arabic_candidates(unique_clean)
    elif dom_script == 'Deva':
        ranked, ev = _score_devanagari_candidates(unique_clean)
    else:
        return DetectionResult(language='und', script=dom_script, confidence='low', sample_count=len(unique_clean))

    if not ranked:
        return DetectionResult(
            language='und',
            script=dom_script,
            confidence='low',
            candidates=[],
            evidence=[f'脚本 {dom_script}，缺少足够的语种功能词证据'],
            sample_count=len(unique_clean),
        )

    top_lang, top_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0.0
    margin = top_score - second_score
    ratio = top_score / max(0.5, second_score)

    # 统计总词数，极短句（例如仅 1 个词）要求强特有字符或标点才给结论
    total_words = len(_WORD_RE.findall(joined))
    if total_words < min_tokens and top_score < 4.5:
        return DetectionResult(
            language='und',
            script=dom_script,
            confidence='low',
            candidates=[{'lang': l, 'score': s} for l, s in ranked[:5]],
            evidence=ev + ['文本过短，保留 und 继承上文'],
            sample_count=len(unique_clean),
        )

    # 近邻语言分差不足时保持保守（返回 und，保留多候选）
    if top_score < 2.2 or (second_score > 0 and margin < 1.5 and ratio < 1.25):
        return DetectionResult(
            language='und',
            script=dom_script,
            confidence='low',
            candidates=[{'lang': l, 'score': s} for l, s in ranked[:5]],
            evidence=ev + ['近邻候选分差不足，仅启用通用安全规则'],
            sample_count=len(unique_clean),
        )

    conf = 'high' if (top_score >= 10.0 and ratio >= 1.5) else 'medium'
    ev.append(f'主脚本 {dom_script}，功能词与特征字符领先')
    return DetectionResult(
        language=top_lang,
        script=dom_script,
        confidence=conf,
        candidates=[{'lang': l, 'score': s} for l, s in ranked[:5]],
        evidence=ev,
        sample_count=len(unique_clean),
    )


_DISTINCTIVE_RE_CACHE: dict[str, re.Pattern | None] = {}


def _get_distinctive_re(base_lang: str) -> re.Pattern | None:
    if base_lang in _DISTINCTIVE_RE_CACHE:
        return _DISTINCTIVE_RE_CACHE[base_lang]
    pack = LANGUAGE_PACKS.get(base_lang)
    pat = None
    if pack and 'Latn' in pack.scripts and pack.detect_distinctive_chars:
        pat = re.compile('[' + re.escape(''.join(sorted(pack.detect_distinctive_chars))) + ']')
    _DISTINCTIVE_RE_CACHE[base_lang] = pat
    return pat


def detect_local_sentence_language(
    text: str,
    inherited_lang: str,
    *,
    known_names: Iterable[str] = (),
) -> tuple[str, str]:
    """检测单句是否存在跨文字切换或明确局部语种（如西语文件中的 "May I go?" 或日文对白中的英文）。

    返回 (effective_lang, source_reason)。
    """
    inherited = normalize_bcp47(inherited_lang)
    if not text:
        return inherited, 'inherited'

    # 原始可见文本（不剥离可能与功能词/情态词同形的姓名，用于英语语法习语识别如 "May I..."）
    visible_raw = extract_visible_text(text)
    if not visible_raw:
        return inherited, 'inherited'

    inh_base = base_language(inherited)
    # 快速路径：纯拉丁字符范围（覆盖 99% 西/英/法/葡/意/德/荷/北欧/东欧/土/越/印尼/马来/菲文本）
    # 不可能包含非拉丁脚本，跳过昂贵的 known_names 逐词剥离和逐字符 text_scripts 扫描
    if _PURE_LATN_RANGE_RE.match(visible_raw):
        if inh_base == 'en' or not _HAS_3_LATN_RE.search(visible_raw):
            return inherited, 'inherited'
        # 先检查继承语言的专属特征字符（如西语 áéíóúñ¿¡），命中即直接返回，免去多轮英文信号正则
        dist_re = _get_distinctive_re(inh_base) if inh_base != 'und' else None
        if dist_re is not None and dist_re.search(visible_raw):
            return inherited, 'inherited'
        m_en1 = _LOCAL_EN_SIGNAL_RE.search(visible_raw)
        if m_en1 is None:
            if not _LOCAL_EN_IDIOM_RE.search(visible_raw):
                return inherited, 'inherited'
            en_hits = 0
            has_en_idiom = True
        else:
            m_en2 = _LOCAL_EN_SIGNAL_RE.search(visible_raw, m_en1.end())
            en_hits = 2 if m_en2 is not None else 1
            has_en_idiom = bool(_LOCAL_EN_IDIOM_RE.search(visible_raw)) if en_hits < 2 else False
        if _LOCAL_ES_SIGNAL_RE.search(visible_raw) is not None:
            return inherited, 'inherited'
        inh_hits = 0
        if inh_base != 'und':
            inh_pack = LANGUAGE_PACKS.get(inh_base)
            if inh_pack and 'Latn' in inh_pack.scripts:
                raw_tokens = [w.lower() for w in _WORD_RE.findall(visible_raw)]
                excl_fw = (inh_pack.detect_function_words - _EN_SHARED_SHORT_WORDS)
                inh_hits = sum(1 for tk in raw_tokens if tk in excl_fw)
        if inh_hits > 0:
            return inherited, 'inherited'
        if en_hits >= 2:
            res = detect_language([visible_raw], min_tokens=2)
            if res.language == 'en' and res.confidence in ('high', 'medium'):
                return 'en', 'local_english_segment'
        if has_en_idiom:
            return 'en', 'local_english_idiom'
        if inh_base == 'und' and en_hits >= 1:
            res = detect_language([visible_raw], min_tokens=2)
            if res.language == 'en' and res.confidence in ('high', 'medium'):
                return 'en', 'local_english_segment'
        return inherited, 'inherited'

    # 含非拉丁字符时才剥离已知角色名并执行跨脚本切换检测
    cleaned = extract_visible_text(text, known_names=known_names)
    probe_text = cleaned or visible_raw
    sc_counts = text_scripts(probe_text)
    if not sc_counts:
        return inherited, 'inherited'

    # 若句中存在不属于继承语种文字系统的非拉丁主脚本（例如西语文件中的日文/中文/俄文），才触发跨文字切换；
    # 防止日语项目中的纯汉字句（如 "太郎丸"）因 Hani 被误切为中文 zh
    inh_scripts = set(LANGUAGE_PACKS[inh_base].scripts) if inh_base in LANGUAGE_PACKS else set()
    non_latn = {k: v for k, v in sc_counts.items() if k != 'Latn'}
    if non_latn and (not inh_scripts or any(sc not in inh_scripts for sc in non_latn)):
        res = detect_language([probe_text], min_tokens=1)
        if res.language != 'und' and res.confidence in ('high', 'medium'):
            # 只允许新出现的文字系统触发切换。混入汉字不能把已锁定的英语切成波兰语。
            detected_pack = LANGUAGE_PACKS.get(base_language(res.language))
            if detected_pack and any(sc in non_latn and sc not in inh_scripts for sc in detected_pack.scripts):
                return res.language, 'local_script_switch'

    # 同拉丁脚本内检测局部英语短句（如西语项目中夹杂的引擎 UI 或 "May I go?"）
    if inh_base != 'en' and sc_counts.get('Latn', 0) >= 3:
        en_hits = len(_LOCAL_EN_SIGNAL_RE.findall(visible_raw))
        has_en_idiom = bool(_LOCAL_EN_IDIOM_RE.search(visible_raw)) if en_hits < 2 else False
        if en_hits == 0 and not has_en_idiom:
            return inherited, 'inherited'
        es_hits = len(_LOCAL_ES_SIGNAL_RE.findall(visible_raw))
        if es_hits > 0:
            return inherited, 'inherited'
        inh_hits = 0
        if inh_base != 'und':
            inh_pack = LANGUAGE_PACKS.get(inh_base)
            if inh_pack and 'Latn' in inh_pack.scripts:
                if any(ch in inh_pack.detect_distinctive_chars for ch in visible_raw):
                    return inherited, 'inherited'
                raw_tokens = [w.lower() for w in _WORD_RE.findall(visible_raw)]
                excl_fw = (inh_pack.detect_function_words - _EN_SHARED_SHORT_WORDS)
                inh_hits = sum(1 for tk in raw_tokens if tk in excl_fw)
        if inh_hits > 0:
            return inherited, 'inherited'
        if en_hits >= 2:
            res = detect_language([visible_raw], min_tokens=2)
            if res.language == 'en' and res.confidence in ('high', 'medium'):
                return 'en', 'local_english_segment'
        if has_en_idiom:
            return 'en', 'local_english_idiom'
        if inh_base == 'und' and en_hits >= 1:
            res = detect_language([visible_raw], min_tokens=2)
            if res.language == 'en' and res.confidence in ('high', 'medium'):
                return 'en', 'local_english_segment'

    return inherited, 'inherited'


def _stratified_sample(rows: list[dict], limit: int = 200) -> list[str]:
    """跨文件与位置均匀分层抽样，折叠重复原文。"""
    by_file: dict[str, list[str]] = defaultdict(list)
    seen_global: set[str] = set()
    for r in rows:
        orig = (r.get('original') or r.get('original_text') or '').strip()
        if not orig or orig in seen_global:
            continue
        seen_global.add(orig)
        f = r.get('file') or r.get('file_path') or ''
        by_file[f].append(orig)
    if not by_file:
        return []
    files = sorted(by_file.keys())
    out: list[str] = []
    # 从每个文件的头/中/尾轮询采样
    cursors: dict[str, list[str]] = {}
    for f in files:
        arr = by_file[f]
        if len(arr) <= 12:
            cursors[f] = list(arr)
        else:
            step = max(1, len(arr) // 12)
            cursors[f] = arr[::step]
    idx = 0
    while len(out) < limit:
        added = False
        for f in files:
            bucket = cursors[f]
            if idx < len(bucket):
                out.append(bucket[idx])
                added = True
                if len(out) >= limit:
                    break
        if not added:
            break
        idx += 1
    return out


def is_engine_common_ui(file_path: str) -> bool:
    norm = (file_path or '').replace('\\', '/').lower()
    return ('renpy/common' in norm or norm.endswith('/common.rpy') or norm == 'common.rpy')


def detect_project_language_profiles(
    rows: list[dict],
    *,
    known_names: Iterable[str] = (), progress=None,
) -> dict:
    """按游戏正文、游戏 UI、引擎公共 UI 与文件分桶进行离线语言识别（零模型调用）。"""
    dialogue_rows: list[dict] = []
    ui_rows: list[dict] = []
    engine_ui_rows: list[dict] = []
    by_file: dict[str, list[dict]] = defaultdict(list)

    from services.transfer_progress import tracked, subprogress
    for r in tracked(rows, subprogress(progress, 0., .25), '正在整理语言样本'):
        kind = r.get('kind', 'dialogue')
        fpath = r.get('file') or r.get('file_path') or ''
        if fpath:
            by_file[fpath].append(r)
        if kind == 'ui':
            if is_engine_common_ui(fpath):
                engine_ui_rows.append(r)
            else:
                ui_rows.append(r)
        else:
            dialogue_rows.append(r)

    kn = tuple(known_names)
    dlg_det = detect_language(_stratified_sample(dialogue_rows, 200), known_names=kn)
    ui_det = detect_language(_stratified_sample(ui_rows, 200), known_names=kn)
    eng_det = detect_language(_stratified_sample(engine_ui_rows, 200), known_names=kn)

    # 项目主语言优先以剧情正文为准，无正文时回退游戏 UI
    project_det = dlg_det if dlg_det.language != 'und' else ui_det

    file_profiles: dict[str, dict] = {}
    for fpath, frows in tracked(by_file.items(), subprogress(progress, .25, 1.), '正在离线检测原文语言'):
        if is_engine_common_ui(fpath):
            continue
        fdet = detect_language(_stratified_sample(frows, 100), known_names=kn)
        if fdet.language != 'und' and base_language(fdet.language) != base_language(project_det.language):
            file_profiles[fpath] = fdet.to_dict()

    # 生成简洁中文汇总（如 "正文主要为西班牙语，公共界面含英语"）
    def _zh_name(code: str) -> str:
        if code == 'und':
            return '未确定'
        p = LANGUAGE_PACKS.get(base_language(code))
        return p.name_zh if p else code

    summary_parts = [f'正文主要为{_zh_name(project_det.language)}']
    if eng_det.language != 'und' and base_language(eng_det.language) != base_language(project_det.language):
        summary_parts.append(f'公共界面含{_zh_name(eng_det.language)}')
    elif ui_det.language != 'und' and base_language(ui_det.language) != base_language(project_det.language):
        summary_parts.append(f'界面文本含{_zh_name(ui_det.language)}')

    return {
        'project': project_det.to_dict(),
        'dialogue': dlg_det.to_dict(),
        'ui': ui_det.to_dict(),
        'engine_ui': eng_det.to_dict(),
        'file_exceptions': file_profiles,
        'summary': '，'.join(summary_parts),
        'detector_version': DETECTOR_VERSION,
    }


@dataclass(frozen=True)
class LanguageConfig:
    """冻结的语言配置快照（供分析器、SQLite 触发器与批量翻译共享，不查数据库）。"""
    mode: str = 'auto'                     # 'auto' | 'locked' | 'und'
    project_language: str = 'und'          # 锁定或建议的项目主语言（BCP 47）
    ui_language: str = 'und'               # 游戏 UI 语言提示
    engine_ui_language: str = 'en'         # 引擎公共 UI（renpy/common）语言提示
    file_overrides: dict[str, str] = field(default_factory=dict)   # 人工文件覆盖 (Tier 2)
    scene_overrides: dict[str, str] = field(default_factory=dict)  # 人工场景覆盖 (Tier 2)
    row_overrides: dict[str, str] = field(default_factory=dict)    # 人工单行覆盖 (Tier 1)
    auto_file_profiles: dict[str, str] = field(default_factory=dict)   # 自动识别文件例外 (Tier 5)
    auto_scene_profiles: dict[str, str] = field(default_factory=dict)  # 自动识别场景继承 (Tier 5)

    def resolve(
        self,
        text: str,
        *,
        kind: str = 'dialogue',
        file_path: str = '',
        label: str = '',
        row_key: str = '',
        known_names: Iterable[str] = (),
    ) -> tuple[str, str]:
        """按第 4.2 节优先级解析单行有效源语言，返回 (bcp47_lang, resolution_source)。

        优先级：
        1. 人工单行覆盖
        2. 人工文件或场景覆盖
        3. 明确锁定的项目语言
        4. 可信局部检测（含引擎公共 UI 与跨文字/局部英语片段）
        5. 文件/同场景继承
        6. 项目主语言提示
        7. und
        """
        if row_key and row_key in self.row_overrides:
            return normalize_bcp47(self.row_overrides[row_key]), 'row_override'

        norm_file = (file_path or '').replace('\\', '/')
        if norm_file:
            if norm_file in self.file_overrides:
                return normalize_bcp47(self.file_overrides[norm_file]), 'file_override'
            # 支持相对路径后缀匹配
            for k, v in self.file_overrides.items():
                kn = k.replace('\\', '/')
                if norm_file == kn or norm_file.endswith('/' + kn):
                    return normalize_bcp47(v), 'file_override'

        if label and label in self.scene_overrides:
            return normalize_bcp47(self.scene_overrides[label]), 'scene_override'

        if self.mode == 'und':
            return 'und', 'project_und'

        if self.mode == 'locked':
            locked = normalize_bcp47(self.project_language)
            if is_engine_common_ui(norm_file) and self.engine_ui_language != 'und':
                return normalize_bcp47(self.engine_ui_language), 'engine_common_ui'
            # 快速路径：锁定为拉丁语种且文本全在拉丁字符范围内，不可能存在跨文字脚本切换
            locked_base = base_language(locked)
            locked_pack = LANGUAGE_PACKS.get(locked_base)
            if locked_pack and 'Latn' in locked_pack.scripts and _PURE_LATN_RANGE_RE.match(text):
                return locked, 'project_locked'
            # 即使锁定项目语言，不同文字系统的明确片段仍按该脚本语言处理
            local_lang, reason = detect_local_sentence_language(text, locked, known_names=known_names)
            if reason == 'local_script_switch':
                return local_lang, reason
            return locked, 'project_locked'

        # auto 模式：优先判断引擎公共 UI，其次按项目提示 + 局部检测
        if kind == 'ui' and is_engine_common_ui(norm_file):
            base_hint = normalize_bcp47(self.engine_ui_language or 'en')
            local_lang, reason = detect_local_sentence_language(text, base_hint, known_names=known_names)
            return local_lang, (reason if reason != 'inherited' else 'engine_common_ui')

        # Tier 5: 文件/同场景自动继承（优先于项目主语言提示，低于人工覆盖与可信局部检测）
        auto_inherited = 'und'
        auto_src = ''
        if label and label in self.auto_scene_profiles:
            auto_inherited = normalize_bcp47(self.auto_scene_profiles[label])
            auto_src = 'auto_scene_profile'
        elif norm_file and self.auto_file_profiles:
            if norm_file in self.auto_file_profiles:
                auto_inherited = normalize_bcp47(self.auto_file_profiles[norm_file])
                auto_src = 'auto_file_profile'
            else:
                for k, v in self.auto_file_profiles.items():
                    kn = k.replace('\\', '/')
                    if norm_file == kn or norm_file.endswith('/' + kn):
                        auto_inherited = normalize_bcp47(v)
                        auto_src = 'auto_file_profile'
                        break

        base_hint = (
            auto_inherited if auto_inherited != 'und'
            else (
                normalize_bcp47(self.ui_language)
                if (kind == 'ui' and self.ui_language and self.ui_language != 'und')
                else normalize_bcp47(self.project_language)
            )
        )
        local_lang, reason = detect_local_sentence_language(text, base_hint, known_names=known_names)
        if reason != 'inherited':
            return local_lang, reason
        if auto_inherited != 'und':
            return auto_inherited, auto_src
        if base_hint != 'und':
            return base_hint, 'project_hint'
        return 'und', 'und'


def plan_language_profile_updates(
    rows: list[dict],
    *,
    known_names: Iterable[str] = (),
    existing_profiles: list[dict] | None = None, progress=None,
) -> dict:
    """纯计算：离线检测项目源语言并规划差异写入（零 DB 写入，区分无语料/低置信/正常，严格保护用户锁定）。"""
    existing = {
        (p['scope_type'], p['scope_key']): p
        for p in (existing_profiles or ())
    }
    if not rows:
        return {
            'status': 'no_corpus',
            'detected': {
                'project': {'language': 'und', 'script': 'Common', 'confidence': 'none', 'candidates': [], 'evidence': [], 'sample_count': 0, 'detector_version': DETECTOR_VERSION},
                'dialogue': {'language': 'und', 'script': 'Common', 'confidence': 'none', 'candidates': [], 'evidence': [], 'sample_count': 0, 'detector_version': DETECTOR_VERSION},
                'ui': {'language': 'und', 'script': 'Common', 'confidence': 'none', 'candidates': [], 'evidence': [], 'sample_count': 0, 'detector_version': DETECTOR_VERSION},
                'engine_ui': {'language': 'en', 'script': 'Latn', 'confidence': 'none', 'candidates': [], 'evidence': [], 'sample_count': 0, 'detector_version': DETECTOR_VERSION},
                'file_exceptions': {},
                'summary': '暂无可检测语料',
                'detector_version': DETECTOR_VERSION,
            },
            'upserts': [],
            'deletes': [],
            'changed': False,
            'issues': [{'code': 'language_no_corpus', 'message': '暂无对话或界面原文可用于语言检测'}],
        }

    detected = detect_project_language_profiles(rows, known_names=known_names, progress=progress)
    det_ver = detected.get('detector_version') or DETECTOR_VERSION
    upserts: list[dict] = []
    deletes: list[tuple[str, str]] = []

    def _plan_upsert(scope_type: str, scope_key: str, det_obj: dict, *, default_lang: str = 'und'):
        prev = existing.get((scope_type, scope_key))
        prev_mode = (prev.get('mode') or 'auto') if prev else 'auto'
        prev_ovr = (prev.get('override_lang') or '') if prev else ''
        new_det_lang = normalize_bcp47(det_obj.get('language') or default_lang)
        if new_det_lang == 'und' and default_lang != 'und':
            new_det_lang = normalize_bcp47(default_lang)
        new_cands = det_obj.get('candidates') or []
        new_ev = det_obj.get('evidence') or []
        rec = {
            'scope_type': scope_type,
            'scope_key': scope_key,
            'mode': prev_mode if prev_mode in ('auto', 'locked', 'und') else 'auto',
            'detected_lang': new_det_lang,
            'override_lang': prev_ovr,
            'candidates': new_cands,
            'evidence': new_ev,
            'detector_version': det_ver,
        }
        same = (
            prev is not None
            and (prev.get('mode') or 'auto') == rec['mode']
            and normalize_bcp47(prev.get('detected_lang') or 'und') == rec['detected_lang']
            and (prev.get('override_lang') or '') == rec['override_lang']
            and (prev.get('candidates') or []) == rec['candidates']
            and (prev.get('evidence') or []) == rec['evidence']
            and (prev.get('detector_version') or '') == rec['detector_version']
        )
        if not same:
            upserts.append(rec)

    _plan_upsert('project', '', detected['project'])
    _plan_upsert('bucket', 'ui', detected['ui'])
    _plan_upsert('bucket', 'engine_ui', detected['engine_ui'], default_lang='en')

    new_file_exc = detected.get('file_exceptions') or {}
    for fpath, fdet in sorted(new_file_exc.items()):
        _plan_upsert('file', fpath, fdet)

    # 清理已失效的纯自动文件例外（绝不删除带人工 override_lang 或 mode!='auto' 的用户配置）
    for (st, sk), prev in sorted(existing.items()):
        if st != 'file' or sk in new_file_exc:
            continue
        if (prev.get('mode') or 'auto') == 'auto' and not (prev.get('override_lang') or ''):
            deletes.append((st, sk))

    proj_lang = normalize_bcp47(detected['project'].get('language') or 'und')
    status = 'low_confidence' if proj_lang == 'und' else 'ready'
    issues = []
    if proj_lang == 'und':
        issues.append({
            'code': 'language_low_confidence',
            'message': '源语言置信度不足，已保守回退为未确定（und），可手动指定语言',
        })
    return {
        'status': status,
        'detected': detected,
        'upserts': upserts,
        'deletes': deletes,
        'changed': bool(upserts or deletes),
        'issues': issues,
    }
