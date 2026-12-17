"""Internal character references. Only model requests and the two template columns use tokens."""
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher

RULESET_V2 = 'v2'
RULESET_LEGACY = 'legacy'
VALID_RULESETS = (RULESET_V2, RULESET_LEGACY)
VALID_POLICY_MODES = ('auto', 'speaker_only', 'proper', 'review')

TOKEN = re.compile(r'@@RTN([0-9]+)@@')
RESERVED = re.compile(r'@@\s*RTN|@\s*RTN\s*[0-9]+@', re.I)
# Never match inside Ren'Py interpolation, text tags or format placeholders.
PROTECTED = re.compile(r'\[(?:[^\[\]]|\[[^\]]*\])*\]|\{[^{}]*\}|\\.')

LEGACY_AMBIGUOUS = frozenset(
    'may will rose mark bill hope grace summer dawn april june joy '
    'jack faith lily grant pat guy miss sir mom dad unknown narrator '
    'player you me i she he her him man woman girl boy'.split()
)

# v2 补充高风险普通词/代词/泛指说话人标签（防止像 "All is well." 被直接自动遮罩）
AMBIGUOUS = LEGACY_AMBIGUOUS | frozenset(
    'all both everyone everybody someone somebody anyone anybody nobody '
    'nothing none other others they them we us it its who '
    'mother father baby girls boys men women thing things '
    'voice voices crowd stranger strangers system lake'.split()
)

# 系统建议“可能仅作说话人”的常见英文泛指标签/代词词表（只用于建议和分类，不自动写入策略）
SPEAKER_LABEL_HINTS = frozenset(
    'you me i we us they them he she him her it '
    'all both everyone everybody someone somebody anyone anybody nobody others '
    'unknown narrator player system voice voices crowd stranger strangers '
    'man woman men women boy boys girl girls baby thing things '
    'mother father mom dad sir miss guy guys kid kids '
    'guard guards doctor nurse teacher student students class group '
    'waiter waitress clerk boss soldier officer bartender driver maid butler '
    'person people figure shadow monster creature'.split()
)

# 窄范围英文普通词语法排除仅用于明确英文词性结构
_COMMON_NOUN_WORDS = frozenset(
    'lake rose lily hope grace faith joy dawn summer mark bill grant '
    'guy miss sir mom dad mother father man woman girl boy men women '
    'girls boys baby thing things voice voices crowd stranger strangers '
    'player narrator unknown will may jack pat'.split()
)

_PRONOUN_WORDS = frozenset(
    'you me i he she her him we us they them it'.split()
)

_MODAL_AFTER_RE = re.compile(
    r'^\s+(?:I|we|you|he|she|they|it)\s+(?:not\s+)?[a-z]{2,}\b'
)
_LOWER_MODAL_AFTER_RE = re.compile(
    r'^\s+(?:not\s+)?(?:be|have|do|get|go|come|take|make|see|know|want|need|'
    r'like|think|feel|seem|look|find|give|tell|ask|work|try|leave|call|keep|'
    r'let|begin|help|show|hear|play|run|move|live|believe|hold|bring|happen|'
    r'never|always|still|just|also|even|only|soon|already|[a-z]{3,})\b'
)
_LOWER_MODAL_BEFORE_RE = re.compile(
    r'(?:^|[\s,;(—–-])(?:i|we|you|he|she|they|it|who|that|this|there|'
    r'one|anyone|everyone|someone|nobody|nothing|everything|something|all)\s+$',
    re.I,
)
_DET_BEFORE_RE = re.compile(
    r'\b(?:the|a|an|this|that|these|those|my|your|his|her|its|our|their|'
    r'some|any|every|each|another|no|one|two|three|many|few|several|such|'
    r'good|bad|old|young|little|big|small|sweet|poor|dear|dead|real|true|'
    r'same|other|next|last|first|only|own|whole|entire|new|tall|short|'
    r'pretty|cute|nice|strange|weird|creepy|random|single)\s+$',
    re.I,
)
_ALL_BEFORE_RE = re.compile(
    r'\b(?:we|they|you|us|them|it|that|this|these|those|at|after|above|'
    r'for|in|of|not|with|without|from|by|to|on|over|almost|nearly|just|'
    r'about|were|are|is|was|be|been|have|had|has|do|did|can|could|will|'
    r'would|should|got|get|know|see|want|need|like|love|hate|take|give|'
    r'make|keep|lost|lose|left|done|gone|here|there|where)\s+$',
    re.I,
)
_ALL_AFTER_RE = re.compile(
    r'^\s+(?:of|the|my|your|his|her|its|our|their|this|that|these|those|'
    r'right|good|well|day|night|time|year|years|life|way|ways|over|around|'
    r'along|about|alone|together|kinds|sorts|things|people|men|women|girls|'
    r'boys|week|month|morning|evening|afternoon|ready|set|done|gone|here|'
    r'there|out|in|up|down|off|back|because|while|when|if|though|for|to|'
    r'at|with|by|from|is|are|was|were|be|been|have|has|had|will|would|'
    r'can|could|should|must|might|may|do|does|did|just|so|very|too|still|'
    r'even|more|most|less|else)\b'
)
_PRONOUN_BEFORE_RE = re.compile(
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
_PRONOUN_AFTER_RE = re.compile(
    r"^(?:'re|'ve|'ll|'d|'m|'s|\s+(?:are|were|am|is|was|have|has|had|"
    r'do|does|did|don\'t|doesn\'t|didn\'t|can|can\'t|could|couldn\'t|'
    r'will|won\'t|would|wouldn\'t|should|shouldn\'t|shall|must|may|might|'
    r'know|think|want|need|see|saw|mean|say|said|go|went|come|came|get|'
    r'got|make|made|take|took|give|gave|feel|felt|look|seem|like|love|'
    r'hate|just|really|actually|even|still|never|always|ever|already|'
    r'also|too|only|all|both|guys|two|here|there|okay|ok|sure|alright|'
    r'ready|fine|good|not|no))\b'
)

# 未知专名提取（仅在保护区与已知人名跨度之外按原偏移扫描）
_UNKNOWN_PROPER_RE = re.compile(
    r'(?<![A-Za-z])(?:[A-Z][a-z]{2,}|[A-Z]{3,})(?:\s+(?:[A-Z][a-z]{2,}|[A-Z]{3,}))*\b'
)
_UNKNOWN_STOPWORDS = frozenset((
    'The', 'She', 'You', 'That', 'This', 'What',
    'Where', 'Hello', 'Why', 'When', 'How', 'But', 'Yes', 'Are', 'Can', 'Did',
    'And', 'Not', 'Who', 'Don', 'Please', 'Let', 'Thank', 'Thanks',
))


def is_anonymous_label(name: str) -> bool:
    """纯问号、省略号、符号等明确匿名说话人标签（无任何字母或数字）。"""
    s = (name or '').strip()
    if not s:
        return True
    return not any(unicodedata.category(ch)[0] in ('L', 'N') for ch in s)


def character_identity_snapshot(c: dict) -> dict:
    """角色身份的规范化快照，用于检测策略/同名组是否因刷新或改名而失效。"""
    aliases = sorted({
        a.strip() for a in (c.get('aliases') or ())
        if isinstance(a, str) and a.strip()
    })
    return {
        'variable': (c.get('variable') or '').strip(),
        'display_name': (c.get('display_name') or '').strip(),
        'aliases': aliases,
        'is_dynamic': bool(c.get('is_dynamic')),
        'is_placeholder': bool(c.get('is_placeholder')),
    }


def effective(c):
    return c['display_name'] if c.get('keep_original') else c.get('cn_name') or ''


def validate(source, target, *, allow_detached=False):
    expected, actual = Counter(TOKEN.findall(source)), Counter(TOKEN.findall(target))
    if ((actual != expected and not (allow_detached and not actual - expected))
            or RESERVED.search(TOKEN.sub('', target))
            or any(TOKEN.search(m[0]) for m in PROTECTED.finditer(target))):
        raise ValueError('人名标记缺失、重复或格式错误，请重新翻译')


def _words(values):
    words = sorted(values, key=lambda w: (-len(w), w))
    if not words:
        return None
    return re.compile(r'(?<![a-zA-Z0-9_])(?:' + '|'.join(map(re.escape, words))
                      + r')(?![a-zA-Z0-9_])')


def _outside(text, pattern, replace):
    if not pattern:
        return text
    parts, pos = [], 0
    for match in PROTECTED.finditer(text):
        parts.extend((pattern.sub(replace, text[pos:match.start()]), match[0]))
        pos = match.end()
    return ''.join(parts) + pattern.sub(replace, text[pos:])


def _occurrence_number(text: str, value: str, start: int) -> int:
    """返回 value 在全文（含保护区）中位于偏移 start 处的 1-based 出现序号。"""
    if text.find(value) == start and text.find(value, start + 1) == -1:
        return 1
    for idx, m in enumerate(re.finditer(re.escape(value), text), 1):
        if m.start() == start:
            return idx
    return text[:start].count(value) + 1


def _has_cjk_nearby(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - 16):min(len(text), end + 16)]
    return any('\u3040' <= ch <= '\u9fff' or '\uac00' <= ch <= '\ud7af' for ch in window)


def _is_quoted_standalone(text: str, start: int, end: int) -> bool:
    left = text[start - 1] if start > 0 else ''
    right = text[end] if end < len(text) else ''
    return (left in ('"', "'", '“', '‘') and right in ('"', "'", '”', '’'))


def _is_english_ordinary_occurrence(
    text: str,
    start: int,
    end: int,
    matched: str,
    *,
    is_proper_policy: bool = False,
) -> tuple[bool, str]:
    """窄范围英文普通词语法排除。保守处理：句首大写、全大写、引号呼语、非英文一律不排除。"""
    if not matched or not matched.isascii() or not matched.isalpha():
        return False, ''
    # 全大写喊话保持保守
    if len(matched) >= 2 and matched.isupper():
        return False, ''
    if _has_cjk_nearby(text, start, end):
        return False, ''
    if _is_quoted_standalone(text, start, end):
        return False, ''
    lower = matched.lower()
    if lower not in AMBIGUOUS:
        return False, ''
    # 显式设为 proper 的角色，精确大写出现不被普通词语法排除
    if is_proper_policy and matched[0].isupper():
        return False, ''

    before = text[:start]
    after = text[end:]

    # 1) 情态动词 May / Will 问句倒装（如 May I speak to May? / May I go? / Will you come?）
    if lower in ('may', 'will'):
        if _MODAL_AFTER_RE.match(after):
            return True, f'英文情态动词问句结构（{matched} + 代词 + 动词）'
        if matched == lower and _LOWER_MODAL_AFTER_RE.match(after) and _LOWER_MODAL_BEFORE_RE.search(before):
            return True, f'英文小写情态动词用法（{matched}）'

    # 2) 冠词/限定词 + 小写普通名词（如 the lake, a rose, my mother, that man）
    if matched == lower and lower in _COMMON_NOUN_WORDS:
        if _DET_BEFORE_RE.search(before):
            return True, f'英文限定词后的小写普通名词（{matched}）'

    # 3) 小写 all 在明确英文语法位置（如 we all, all of, at all, all the）
    if matched == lower and lower == 'all':
        if _ALL_BEFORE_RE.search(before) or _ALL_AFTER_RE.search(after):
            return True, '英文常见限定/代词结构（all）'

    # 4) 小写代词在明确英文语法位置（如 Are you okay?, thank you, tell me）
    if matched == lower and lower in _PRONOUN_WORDS:
        if _PRONOUN_BEFORE_RE.search(before) or _PRONOUN_AFTER_RE.search(after):
            return True, f'英文代词语法位置（{matched}）'

    return False, ''


def _iter_unprotected_segments(text: str, protected_spans: list[tuple[int, int]]):
    pos = 0
    for a, b in protected_spans:
        if pos < a:
            yield pos, a
        pos = b
    if pos < len(text):
        yield pos, len(text)


def _extract_unknown_spans(
    text: str,
    protected_spans: list[tuple[int, int]],
    known_spans: list[tuple[int, int]],
) -> list[dict]:
    """在保护区与已知人名跨度之外提取连续专名，按原文精确偏移返回。"""
    # 合并屏蔽区间（保护区 + 已知跨度）
    blocked = sorted(protected_spans + known_spans)
    merged: list[tuple[int, int]] = []
    for a, b in blocked:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))

    spans = []
    for seg_start, seg_end in _iter_unprotected_segments(text, merged):
        seg = text[seg_start:seg_end]
        for m in _UNKNOWN_PROPER_RE.finditer(seg):
            abs_start = seg_start + m.start()
            abs_end = seg_start + m.end()
            # 句首大写不作为未知专名证据；要求前文是词或逗号后跟空白
            if not re.search(r'[\w,]\s+$', text[:abs_start]):
                continue
            phrase = m[0]
            # 去掉短语首尾的常见非专名停用词（如 "And John Smith" -> "John Smith"）
            words = list(re.finditer(r'\S+', phrase))
            lo = 0
            hi = len(words)
            while lo < hi and words[lo][0] in _UNKNOWN_STOPWORDS:
                lo += 1
            while hi > lo and words[hi - 1][0] in _UNKNOWN_STOPWORDS:
                hi -= 1
            if lo >= hi:
                continue
            sub_start = abs_start + words[lo].start()
            sub_end = abs_start + words[hi - 1].end()
            sub_text = text[sub_start:sub_end]
            # 再次确保截断后仍在句中（非句首）
            if not re.search(r'[\w,]\s+$', text[:sub_start]):
                continue
            spans.append({
                'start': sub_start,
                'end': sub_end,
                'text': sub_text,
            })
    return spans


class NameTemplates:
    def __init__(
        self,
        characters,
        history=None,
        *,
        policies=None,
        identity_map=None,
        distinct_display_names=None,
        ruleset: str = RULESET_V2,
    ):
        self.characters = list(characters)
        self.ruleset = ruleset if ruleset in VALID_RULESETS else RULESET_V2
        self.ambiguous_words = LEGACY_AMBIGUOUS if self.ruleset == RULESET_LEGACY else AMBIGUOUS

        # 规范化策略与同名映射（仅接收调用方已校验通过的有效策略）
        self.policy_modes: dict[str, str] = {}
        for cid, mode in (policies or {}).items():
            if mode in VALID_POLICY_MODES:
                self.policy_modes[str(cid)] = mode
        self.identity_map: dict[str, str] = {
            str(mid): str(pid) for mid, pid in (identity_map or {}).items()
        }
        self.distinct_display_names: set[str] = {
            str(n) for n in (distinct_display_names or ())
        }

        self.names: dict[str, str] = {}
        self.values: dict[str, str] = {}
        self.char_by_id: dict[str, dict] = {}
        self.speaker_only_ids: set[str] = set()
        self.anonymous_ids: set[str] = set()
        self.proper_ids: set[str] = set()
        self.review_ids: set[str] = set()

        # 全部非占位角色的拼写归属（含 speaker_only，用于判定排除原因与防止漏收误报）
        raw_exact_owners: dict[str, set[str]] = defaultdict(set)
        body_exact_owners: dict[str, set[str]] = defaultdict(set)
        all_targets: dict[str, set[str]] = defaultdict(set)
        reverse_targets: dict[str, set[str]] = defaultdict(set)

        for c in self.characters:
            name = (c.get('display_name') or '').strip()
            if not name or not c.get('id') or c.get('is_placeholder'):
                continue
            key = str(c['id'])
            self.char_by_id[key] = c
            self.names[key] = name
            self.values[key] = effective(c).strip() or name

            mode = self.policy_modes.get(key, 'auto')
            if mode == 'speaker_only':
                self.speaker_only_ids.add(key)
            elif mode == 'proper':
                self.proper_ids.add(key)
            elif mode == 'review':
                self.review_ids.add(key)
            elif self.ruleset == RULESET_V2 and is_anonymous_label(name):
                self.anonymous_ids.add(key)

            eff_key = self.resolve_id(key)
            is_excluded_from_body = (key in self.speaker_only_ids or key in self.anonymous_ids)

            if key not in self.anonymous_ids:
                raw_exact_owners[name].add(key)
                for alias in c.get('aliases') or ():
                    if alias and alias.strip():
                        raw_exact_owners[alias].add(key)

            if not is_excluded_from_body:
                body_exact_owners[name].add(eff_key)
                for alias in c.get('aliases') or ():
                    if alias and alias.strip():
                        body_exact_owners[alias].add(eff_key)

            for value in (name, c.get('cn_name'), (history or {}).get(name)):
                if value:
                    all_targets[value].add(eff_key)
                    if not is_excluded_from_body:
                        reverse_targets[value].add(eff_key)

        # owners: 正文有效映射（casefold -> effective_ids），排除 speaker_only 和匿名标签
        self.owners: dict[str, set[str]] = defaultdict(set)
        for spelling, ids in body_exact_owners.items():
            self.owners[spelling.casefold()].update(ids)

        # raw_owners: 含 speaker_only 的原始 ID 归属（用于诊断、展示和防止发现误报）
        self.raw_owners: dict[str, set[str]] = defaultdict(set)
        for spelling, ids in raw_exact_owners.items():
            self.raw_owners[spelling.casefold()].update(ids)

        # speaker_only 精确显示名映射（用于独立 UI 字符串单独复核）
        self.speaker_only_display_names: dict[str, list[str]] = defaultdict(list)
        for key in sorted(self.speaker_only_ids, key=int):
            self.speaker_only_display_names[self.names[key]].append(key)

        # 存在独立 UI 身份冲突（同时命中 speaker_only 显示名与其他有效角色）的规范化词形集合
        self.ui_conflict_spellings_cf: set[str] = set()
        for dn, spk_ids in self.speaker_only_display_names.items():
            cf = dn.casefold()
            if self.owners.get(cf, set()) - set(spk_ids):
                self.ui_conflict_spellings_cf.add(cf)

        # targets: 有效反向译名映射（正文发现/译名反查排除 speaker_only）
        self.targets: dict[str, set[str]] = reverse_targets
        self.all_targets: dict[str, set[str]] = all_targets

        # keys: 自动遮罩的安全精确映射
        self.keys: dict[str, str] = {}
        for name, ids in body_exact_owners.items():
            if len(ids) != 1:
                continue
            cid = next(iter(ids))
            if name != self.names.get(cid):
                continue
            if cid in self.review_ids:
                continue
            if re.search(r'[\[\]{}@\n]', name):
                continue
            if len(name) < 2 and cid not in self.proper_ids:
                continue
            if name.lower() in self.ambiguous_words and cid not in self.proper_ids:
                continue
            self.keys[name] = cid

        self.pattern = _words(body_exact_owners)
        self.loose = re.compile(self.pattern.pattern, re.I) if self.pattern else None
        # all_loose 包含 speaker_only（不含匿名符号），以便在 analyze() 中记录被排除跨度
        all_pattern = _words(raw_exact_owners)
        self.all_loose = re.compile(all_pattern.pattern, re.I) if all_pattern else None

        # spellings: 每个有效角色对应的唯一可绑定写法（含历史成员 ID 兼容）
        self.spellings: dict[str, set[str]] = defaultdict(set)
        for value, ids in all_targets.items():
            if len(ids) == 1 and len(value) >= 2 and not RESERVED.search(value):
                self.spellings[next(iter(ids))].add(value)
        for mid, pid in self.identity_map.items():
            if mid != pid and pid in self.spellings:
                self.spellings[mid].update(self.spellings[pid])

        # 标记存在重名静态角色（未分组且未标“不同人”）的显示名
        static_by_name: dict[str, list[str]] = defaultdict(list)
        for key, c in self.char_by_id.items():
            if (key in self.speaker_only_ids or key in self.anonymous_ids
                    or c.get('is_dynamic')):
                continue
            static_by_name[self.names[key]].append(key)
        self.unclustered_duplicate_names: set[str] = set()
        for dname, ids in static_by_name.items():
            if dname in self.distinct_display_names:
                continue
            eff_ids = {self.resolve_id(k) for k in ids}
            if len(eff_ids) > 1:
                self.unclustered_duplicate_names.add(dname)

    def resolve_id(self, character_id: str | int) -> str:
        key = str(character_id)
        return self.identity_map.get(key, key)

    def ui_speaker_conflict_ids(self, text: str) -> tuple[list[str], list[str]]:
        """检测独立 UI 文本是否同时命中 speaker_only 显示名与其他有效角色（同名或别名）。"""
        stripped = (text or '').strip()
        if not stripped:
            return [], []
        ui_spk = list(self.speaker_only_display_names.get(stripped, ()))
        if not ui_spk:
            return [], []
        other = sorted(
            self.owners.get(stripped.casefold(), set()) - set(ui_spk),
            key=int,
        )
        return ui_spk, other

    def _classify_occurrence(
        self,
        text: str,
        start: int,
        end: int,
        matched: str,
    ) -> tuple[str, str | None, str, str, list[str], list[str]]:
        """判定单个已知人名出现位置，返回 (decision, auto_id, reason_code, detail, raw_ids, eff_ids)。"""
        cf = matched.casefold()
        raw_ids = sorted(self.raw_owners.get(cf, ()), key=int)
        eff_ids = sorted(self.owners.get(cf, ()), key=int)

        if not eff_ids:
            # 仅命中 speaker_only 角色
            return (
                'excluded',
                None,
                'speaker_only',
                '已设为仅作说话人，正文不自动匹配',
                raw_ids,
                [],
            )

        # 检查是否所有有效候选均为 proper
        all_proper = all(cid in self.proper_ids for cid in eff_ids)

        # v2 窄范围英文普通词语法排除（即使重名或歧义词，在明确语法位置如 "the lake" / "we all" / "May I go?" 也可排除）
        if self.ruleset == RULESET_V2:
            is_ord, detail = _is_english_ordinary_occurrence(
                text, start, end, matched, is_proper_policy=all_proper,
            )
            if is_ord:
                return 'excluded', None, 'ordinary_word_context', detail, raw_ids, eff_ids

        # 精确、唯一、非歧义且未被设为 review → auto
        auto_id = self.keys.get(matched)
        if auto_id and auto_id in eff_ids and len(eff_ids) == 1:
            return 'auto', auto_id, 'exact_unique', '原文与已知人名精确匹配', raw_ids, eff_ids

        # 下面判定歧义的具体原因码（优先级从角色级问题到逐句问题）
        if len(eff_ids) > 1:
            # 判断是否为同名显示名碰撞
            same_display = {self.names.get(cid) for cid in eff_ids}
            if len(same_display) == 1 and next(iter(same_display)) == matched:
                if matched in self.unclustered_duplicate_names:
                    return (
                        'ambiguous', None, 'duplicate_name',
                        f'存在多个同名角色「{matched}」，可在角色级确认是否为同一人',
                        raw_ids, eff_ids,
                    )
                return (
                    'ambiguous', None, 'duplicate_name_distinct',
                    f'存在多个不同的同名角色「{matched}」，需逐句确认身份',
                    raw_ids, eff_ids,
                )
            return (
                'ambiguous', None, 'name_collision',
                '多个角色共享该拼写或别名，需逐句确认',
                raw_ids, eff_ids,
            )

        cid = eff_ids[0]
        canonical = self.names.get(cid, '')
        if cid in self.review_ids:
            return 'ambiguous', None, 'policy_review', '角色策略设为逐处判断', raw_ids, eff_ids
        if matched != canonical:
            if matched.casefold() == canonical.casefold():
                # 若是泛指说话人标签（如 All / You / Man）且未设策略，仍归入 speaker_label_candidate
                if (self.ruleset == RULESET_V2
                        and self.policy_modes.get(cid, 'auto') == 'auto'
                        and canonical.lower() in SPEAKER_LABEL_HINTS):
                    return (
                        'ambiguous', None, 'speaker_label_candidate',
                        f'「{canonical}」可能是仅作说话人的通用标签，建议先在角色级确认',
                        raw_ids, eff_ids,
                    )
                return 'ambiguous', None, 'case_variant', '大小写与角色显示名不一致', raw_ids, eff_ids
            return 'ambiguous', None, 'alias_match', '命中角色别名，需确认是否绑定', raw_ids, eff_ids
        if len(matched) < 2:
            return 'ambiguous', None, 'short_name', '短人名需逐句确认', raw_ids, eff_ids
        if matched.lower() in self.ambiguous_words:
            if (self.ruleset == RULESET_V2
                    and self.policy_modes.get(cid, 'auto') == 'auto'
                    and matched.lower() in SPEAKER_LABEL_HINTS):
                return (
                    'ambiguous', None, 'speaker_label_candidate',
                    f'「{canonical}」可能是仅作说话人的通用标签，建议先在角色级确认',
                    raw_ids, eff_ids,
                )
            return 'ambiguous', None, 'ambiguous_word', '人名与常见普通词同形，需结合语境判断', raw_ids, eff_ids
        return 'ambiguous', None, 'ambiguous_word', '需逐句确认人名归属', raw_ids, eff_ids

    def analyze(self, text: str, *, include_unknown: bool = True, kind: str = 'dialogue') -> dict:
        """按出现位置统一扫描文本：单次遍历产出保护区、已知位置、来源模板与未知专名跨度。"""
        text = text or ''
        protected_spans = [m.span() for m in PROTECTED.finditer(text)]
        has_reserved = bool(RESERVED.search(text))
        occurrences: list[dict] = []
        known_spans: list[tuple[int, int]] = []

        # P2-1：独立 UI 文本若同时命中 speaker_only 角色显示名与其他有效角色（同名或别名），
        # 在本地分类与翻译前模板阶段统一识别为身份冲突，禁止自动遮罩给其他角色。
        ui_conflict_handled = False
        if kind == 'ui' and text:
            ui_spk_ids, ui_other_ids = self.ui_speaker_conflict_ids(text)
            if ui_spk_ids and ui_other_ids:
                stripped = text.strip()
                st_idx = text.find(stripped)
                sp = (st_idx, st_idx + len(stripped))
                if not any(a < sp[1] and b > sp[0] for a, b in protected_spans):
                    all_conflict_ids = sorted(set(ui_spk_ids) | set(ui_other_ids), key=int)
                    occurrences.append({
                        'start': sp[0],
                        'end': sp[1],
                        'text': stripped,
                        'source_n': 1,
                        'raw_candidates': all_conflict_ids,
                        'effective_candidates': all_conflict_ids,
                        'decision': 'ambiguous',
                        'auto_id': None,
                        'reason_code': 'ui_identity_conflict',
                        'rule_detail': '独立 UI 与仅说话人角色及其他角色存在身份冲突，需人工核对',
                    })
                    known_spans.append(sp)
                    ui_conflict_handled = True

        if not ui_conflict_handled and self.all_loose and text:
            for seg_start, seg_end in _iter_unprotected_segments(text, protected_spans):
                seg = text[seg_start:seg_end]
                for m in self.all_loose.finditer(seg):
                    abs_start = seg_start + m.start()
                    abs_end = seg_start + m.end()
                    matched = m[0]
                    known_spans.append((abs_start, abs_end))
                    decision, auto_id, reason_code, detail, raw_ids, eff_ids = (
                        self._classify_occurrence(text, abs_start, abs_end, matched)
                    )
                    if has_reserved and decision == 'auto':
                        decision = 'ambiguous'
                        auto_id = None
                        reason_code = 'reserved_conflict'
                        detail = '原文含保留标记，无法自动生成模板'
                    occurrences.append({
                        'start': abs_start,
                        'end': abs_end,
                        'text': matched,
                        'source_n': _occurrence_number(text, matched, abs_start),
                        'raw_candidates': raw_ids,
                        'effective_candidates': eff_ids,
                        'decision': decision,
                        'auto_id': auto_id,
                        'reason_code': reason_code,
                        'rule_detail': detail,
                    })

        # 由 decision == 'auto' 的出现位置直接拼装来源模板
        auto_occs = [o for o in occurrences if o['decision'] == 'auto' and o['auto_id']]
        if auto_occs and not has_reserved:
            parts = []
            cursor = 0
            for o in auto_occs:
                parts.append(text[cursor:o['start']])
                parts.append(f"@@RTN{o['auto_id']}@@")
                cursor = o['end']
            parts.append(text[cursor:])
            source_template = ''.join(parts)
            if source_template == text:
                source_template = ''
        else:
            source_template = ''

        auto_links = [
            {
                'id': int(o['auto_id']),
                'source': o['text'],
                'source_n': o['source_n'],
                'target': '',
                'target_n': 1,
                'start': o['start'],
                'end': o['end'],
            }
            for o in auto_occs
        ]
        unresolved_spans = [o for o in occurrences if o['decision'] == 'ambiguous']
        excluded_spans = [o for o in occurrences if o['decision'] == 'excluded']
        unknown_spans = (
            _extract_unknown_spans(text, protected_spans, known_spans)
            if include_unknown and text
            else []
        )

        return {
            'ruleset': self.ruleset,
            'protected_spans': protected_spans,
            'has_reserved': has_reserved,
            'occurrences': occurrences,
            'source_template': source_template,
            'auto_links': auto_links,
            'unresolved_spans': unresolved_spans,
            'excluded_spans': excluded_spans,
            'unknown_spans': unknown_spans,
        }

    def mentions(self, text, *, kind: str = 'dialogue'):
        analysis = self.analyze(text, include_unknown=False, kind=kind)
        return [o['text'] for o in analysis['occurrences'] if o['decision'] != 'excluded']

    def incomplete(self, text, template, *, kind: str = 'dialogue'):
        return len(self.mentions(text, kind=kind)) != len(TOKEN.findall(template))

    def source(self, text, *, kind: str = 'dialogue'):
        if not text or not self.pattern or RESERVED.search(text):
            return ''
        return self.analyze(text, include_unknown=False, kind=kind)['source_template']

    def render(self, template):
        def replace(m):
            value = self.values.get(m[1])
            if not value or RESERVED.search(value):
                raise ValueError('人名引用无效，请检查角色表并重新翻译')
            return value
        return TOKEN.sub(replace, template)

    def bind(self, source, text):
        """Only link unique known spellings with the same occurrence count."""
        if not source or not text or RESERVED.search(text):
            return ''
        wanted = Counter(TOKEN.findall(source))
        candidates = {v: k for k in wanted for v in self.spellings.get(k, ())}
        pattern = _words(candidates)
        if not pattern:
            return ''

        def replace(m):
            return f'@@RTN{candidates[m[0]]}@@'

        result = _outside(text, pattern, replace)
        return result if Counter(TOKEN.findall(result)) == wanted else ''

    def edit(self, previous, text):
        """Preserve unchanged visible spans. A changed name becomes literal text."""
        if not previous or not text or RESERVED.search(text):
            return ''
        try:
            before = self.render(previous)
        except ValueError:
            return ''
        blocks = SequenceMatcher(None, before, text, autojunk=False).get_matching_blocks()
        offset = 0
        changes = []
        protected = [m.span() for m in PROTECTED.finditer(text)]
        for match in TOKEN.finditer(previous):
            start = match.start() + offset
            size = len(self.values[match[1]])
            offset += size - len(match[0])
            for a, b, count in blocks:
                if a <= start and start + size <= a + count:
                    pos = b + start - a
                    if not any(x < pos + size and y > pos for x, y in protected):
                        changes.append((pos, size, match[0]))
                    break
        if not changes:
            return ''
        for pos, size, marker in reversed(changes):
            text = text[:pos] + marker + text[pos + size:]
        return text

    def prepare(self, items, prompt, approved=None, *, content_type: str = 'dialogue'):
        masked, used = [], set()
        kind = 'ui' if content_type == 'ui' else 'dialogue'
        for item in items:
            key = item.get('id')
            template = (approved[key] if approved and key in approved
                        else self.source(item['original_text'], kind=kind))
            if template and not set(TOKEN.findall(template)) <= self.names.keys():
                template = self.source(item['original_text'], kind=kind)
            if template:
                used.update(TOKEN.findall(template))
                item = dict(item, original_text=template, name_template=template)
            else:
                item = dict(item, name_template='')
            masked.append(item)
        if used:
            prompt += '\n人名标记必须逐字保留，允许调整语序，不得增删、翻译或写入术语表：\n'
            prompt += '\n'.join(f'@@RTN{k}@@ = {self.names[k]}' for k in sorted(used))
        return masked, prompt


def validate_result(item, target):
    if item.get('name_template'):
        validate(item['name_template'], target)
    elif RESERVED.search(target) or RESERVED.search(item['original_text']):
        # A literal token in game text is never interpreted as our reference.
        if (Counter(TOKEN.findall(item['original_text'])) != Counter(TOKEN.findall(target))
                or RESERVED.search(TOKEN.sub('', target))):
            raise ValueError('译文含有异常的人名标记')


def clean_terms(terms):
    return [t for t in terms or [] if not RESERVED.search(str(t))]
