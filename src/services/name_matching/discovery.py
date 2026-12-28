"""按源语言从原文提取待确认的专名，不参与角色自动绑定。"""
from functools import lru_cache
import re
import unicodedata

from .resources import LANGUAGE_PACKS, get_language_pack, normalize_bcp47, tag_script_subtag
from .unicode_text import is_unicode_word_char, safe_casefold, text_scripts

# 整词扫描，不在已知姓名、保护区或标识符边缘重新起词。下标始终指向原文。
_TOKEN = re.compile(r"[\w\u0300-\u036f]+(?:['’‐‑-][\w\u0300-\u036f]+)*")
_JOIN = re.compile(r'[^\S\r\n]+')
_CONTRACTION = re.compile(r"(?:n['’]t|['’](?:d|ll|re|m|ve))$", re.I)
_SOUND = re.compile(r"(?:[ahouem]+h+|h+m+|m{3,}|(?:ha|he|hi|ho){2,}|[a-z]*([a-z])\1{2,}[a-z]*)")
_HYPHEN = re.compile(r'[‐‑-]')
_EN_TITLE = re.compile(r'\b(?:Mr|Mrs|Ms|Dr|Prof)\.$', re.I)


@lru_cache(maxsize=40)
def _lexicon(code: str):
    pack = LANGUAGE_PACKS[code]
    stops = pack.unknown_stopwords | pack.speaker_label_hints | pack.exclamations
    titles = pack.titles
    if code == 'en':
        titles |= {'new'}
    pairs = {tuple(safe_casefold(w, code).split()) for w in stops | titles if ' ' in w}
    return (
        frozenset(safe_casefold(w, code) for w in stops if ' ' not in w),
        frozenset(safe_casefold(w, code) for w in titles),
        pairs,
    )


def _can_start(text: str, start: int, tags: dict[int, int], code: str) -> bool:
    """只接受句中、逗号后的词，不把换行后的首词视为证据。"""
    while start in tags:
        start = tags[start]
    prev = start
    while prev and text[prev - 1].isspace() and text[prev - 1] not in '\r\n':
        prev -= 1
    return 0 < prev < start and (
        text[prev - 1] == ',' or is_unicode_word_char(text[prev - 1])
        or (code == 'en' and _EN_TITLE.search(text, max(0, prev - 6), prev) is not None)
    )


def extract_unknown_proper_nouns(
    text: str,
    protected_spans: list[tuple[int, int]],
    known_spans: list[tuple[int, int]],
    *,
    lang: str = 'und',
) -> list[dict]:
    """在保护区和已知位置外返回原文半开区间及拼写。空文、无大小写和普通名词大写语言返回空列表。"""
    if not text or not any(ch.isupper() for ch in text):
        return []
    pack = get_language_pack(lang)
    if normalize_bcp47(lang) == 'und':
        pack = LANGUAGE_PACKS['en']
    if pack.code == 'und' or pack.capitalizes_common_nouns or not pack.has_case:
        return []

    code = pack.code
    script = tag_script_subtag(lang)
    scripts = {script} if script else set(pack.scripts)
    stops, titles, phrases = _lexicon(code)
    blocked = sorted(protected_spans + known_spans)
    tags = {b: a for a, b in protected_spans if a < b and text[a:b].startswith('{')}
    tag_ends = {a: b for b, a in tags.items()}
    cursor = 0
    skip_until = 0
    spans = []
    # 一组连续大写开头的完整单词。句中停用词会分开两个姓名，称谓须有后续姓名。
    run: list[tuple[int, int, str]] = []
    run_script = ''

    def flush():
        while run and run[-1][2] in titles:
            if code == 'vi' and len(run) > 1 and run[-1][2] == 'anh':
                break
            run.pop()
        if run and _can_start(text, run[0][0], tags, code):
            start, end = run[0][0], run[-1][1]
            spans.append(dict(start=start, end=end, text=text[start:end]))
        run.clear()

    for match in _TOKEN.finditer(text):
        start, end = match.span()
        if start < skip_until:
            continue
        if run and not _JOIN.fullmatch(text, run[-1][1], start):
            flush()
        if not text[start].isupper():
            continue
        while cursor < len(blocked) and blocked[cursor][1] <= start:
            cursor += 1
        if cursor < len(blocked) and blocked[cursor][0] < end:
            continue
        # 行内格式可能位于词中，不能把 John{b}son{/b} 的前半段当作完整姓名。
        right = end
        while right in tag_ends:
            right = tag_ends[right]
        if (start and is_unicode_word_char(text[start - 1])) or (
                right < len(text) and is_unicode_word_char(text[right])):
            continue
        word = match.group()
        if code == 'en':
            if _CONTRACTION.search(word):
                continue
            if word[-2:].lower() in ("'s", "’s"):
                word = word[:-2]
                end -= 2
        word = unicodedata.normalize('NFC', word)
        if not all(ch.isalpha() or ch in "'’‐‑-" for ch in word):
            continue
        found = text_scripts(word)
        if len(found) != 1 or not found.keys() <= scripts:
            continue
        word_script = next(iter(found))
        if run and run_script != word_script:
            flush()
        # 连字符姓名保留完整，结巴和普通复合词不切成几个假名。
        if _HYPHEN.search(word) and any(len(part) < 2 or not part[0].isupper()
                                         for part in _HYPHEN.split(word)):
            continue
        key = safe_casefold(word, code)
        # 双词通称须在过滤短词之前识别，包括 Cô Giáo、Bảo vệ、Orang Asing。
        if phrases and (space := _JOIN.match(text, end)):
            second = _TOKEN.match(text, space.end())
            if second and (key, safe_casefold(second.group(), code)) in phrases:
                skip_until = second.end()
                flush()
                continue
        if word.isupper() or (key in stops and key not in titles) or (code == 'en' and _SOUND.fullmatch(key)):
            flush()
            continue
        if sum(ch.isalpha() for ch in word) < (2 if code == 'vi' else 3):
            continue
        run_script = word_script
        run.append((start, end, key))
    flush()
    return spans
