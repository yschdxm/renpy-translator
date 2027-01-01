"""Internal character references. Only model requests and the two template columns use tokens.

v3 重构后作为 `services.name_matching` 统一 Unicode 位置分析器的对外适配器，
确保 SQLite 触发器、规则预览、AI 审查、翻译提示词与导出校验消费完全一致的区间与语言证据。
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache

from prompt_protocols import NAME_MARKERS
from services.name_matching.analyzer import (
    ANALYZER_VERSION,
    SpellingTrie,
    _build_folded_with_map,
    extract_unknown_proper_nouns,
    get_allowed_suffixes_for_occurrence,
    occurrence_number,
    resolve_effective_language_for_analysis,
)
from services.name_matching.language import LanguageConfig
from services.name_matching.plugins import (
    build_russian_inflection_index,
    check_spaceless_token_boundary,
    is_plugin_enabled,
    iter_cyrillic_word_tokens,
)
from services.name_matching.resources import (
    LANGUAGE_PACKS,
    base_language,
    get_language_pack,
    normalize_bcp47,
)
from services.name_matching.rules import (
    check_ordinary_word_context,
    has_positive_person_context,
    is_sentence_pronoun,
    is_vietnamese_compound_place_collision,
)
from services.name_matching.target_spellings import TargetSpellingTrie
from services.name_matching.review_labels import review_label_kind
from services.name_matching.unicode_text import (
    RESERVED_RE,
    TOKEN_RE,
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

RULESET_V3 = 'v3'
RULESET_V2 = 'v2'
RULESET_LEGACY = 'legacy'
VALID_RULESETS = (RULESET_V3, RULESET_V2, RULESET_LEGACY)
VALID_POLICY_MODES = ('auto', 'speaker_only', 'proper', 'review')

TOKEN = TOKEN_RE
RESERVED = RESERVED_RE
# 兼容导出：新代码统一调用 scan_protected_spans() 处理嵌套插值与转义括号
PROTECTED = re.compile(r'\[(?:[^\[\]]|\[[^\]]*\])*\]|\{[^{}]*\}|\\.')

LEGACY_AMBIGUOUS = frozenset(
    'may will rose mark bill hope grace summer dawn april june joy '
    'jack faith lily grant pat guy miss sir mom dad unknown narrator '
    'player you me i she he her him man woman girl boy'.split()
)

AMBIGUOUS = LANGUAGE_PACKS['en'].ambiguous_words
SPEAKER_LABEL_HINTS = LANGUAGE_PACKS['en'].speaker_label_hints


@lru_cache(maxsize=64)
def _folded_lexicon(code: str) -> tuple[frozenset[str], frozenset[str]]:
    """候选和词表使用同一折叠方式，尤其是希腊语词尾 ς 和 σ。"""
    pack = LANGUAGE_PACKS[code]
    hints = frozenset(safe_casefold(w, code) for w in pack.body_labels)
    return hints.union(safe_casefold(w, code) for w in pack.ambiguous_words), hints


def speaker_kind(label: str, lang: str) -> str:
    """按显示名和源语言细分角色报告中的通称，不修改策略。空名称按单独处理。"""
    script = dominant_script(label)
    pack = get_language_pack(lang, text_script=script)
    if pack.code == 'und':
        if script != 'Latn' or base_language(lang) != 'und':
            return 'individual'
        pack = LANGUAGE_PACKS['en']
    folded = safe_casefold(label, pack.code)
    if folded not in _folded_lexicon(pack.code)[1]:
        return 'individual'
    if any(folded == safe_casefold(w, pack.code) for w in pack.occupation_labels):
        return 'occupation'
    return 'generic'


_HIDDEN_DYNAMIC_VALUES = frozenset((
    '?', '??', '???', '????', '...', '…',
    'unknown', 'desconocido', 'desconocida',
))


def collect_shared_dynamic_groups(characters: list[dict]) -> dict[str, list[dict]]:
    """统一按 dynamic_source_var 收集共享动态变量角色组（保留全部非占位非匿名成员，含 speaker_only）。

    报告、预览、直接 API 提交与 NameTemplates 四处共用此收集口径，避免因过滤 speaker_only
    导致界面阻止而 API 绕过生效。
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    for c in (characters or ()):
        if not c.get('id') or c.get('is_placeholder') or not c.get('is_dynamic'):
            continue
        dn = (c.get('display_name') or '').strip()
        sv = (c.get('dynamic_source_var') or '').strip()
        if not sv or not dn or is_anonymous_label(dn):
            continue
        groups[sv].append(c)
    return {sv: members for sv, members in groups.items() if len(members) >= 2}


def evaluate_shared_dynamic_group(
    source_var: str,
    members: list[dict],
    *,
    policy_modes: dict[str, str] | dict[int, str] | None = None,
    distinct_display_names: set[str] | frozenset[str] | None = None,
) -> dict:
    """统一评估共用动态变量角色组是否允许角色级确认正文拼写。

    报告、策略预览、策略提交、模板命中全部共用本函数，确保界面阻止的危险组无法通过直接 API 生效。
    """
    src_var = (source_var or '').strip()
    valid_members = [
        m for m in (members or ())
        if m.get('id') and not m.get('is_placeholder') and (m.get('display_name') or '').strip()
    ]
    member_ids = sorted({str(m['id']) for m in valid_members}, key=int)
    dns = sorted({unicodedata.normalize('NFC', (m.get('display_name') or '').strip()) for m in valid_members})
    dn = dns[0] if len(dns) == 1 else ' / '.join(dns)

    block_reasons: list[str] = []
    if not src_var:
        block_reasons.append('缺少共享动态变量来源')
    if len(member_ids) < 2:
        block_reasons.append('共用动态变量组至少需要 2 个有效角色')
    if len(dns) > 1:
        block_reasons.append('动态角色当前显示名不一致')

    real_names: set[str] = set()
    has_input = False
    has_hidden = False
    has_scope_conflict = False
    has_partial_parse = False
    conflict_details: list[str] = []
    for m in valid_members:
        if m.get('has_hidden_state'):
            has_hidden = True
        p_state = (m.get('player_input_state') or '').strip()
        if m.get('has_player_input') or p_state == 'true':
            has_input = True
        if m.get('parse_completeness') == 'partial':
            has_partial_parse = True
        if m.get('scope_conflict'):
            has_scope_conflict = True
            cr = (m.get('conflict_reason') or '').strip()
            if cr and cr not in conflict_details:
                conflict_details.append(cr)
        mdn = unicodedata.normalize('NFC', (m.get('display_name') or '').strip())
        if mdn and mdn.lower() not in _HIDDEN_DYNAMIC_VALUES and not is_anonymous_label(mdn):
            real_names.add(mdn)
        for cand in (m.get('name_candidates') or ()):
            cc = unicodedata.normalize('NFC', (cand or '').strip())
            if cc and cc.lower() not in _HIDDEN_DYNAMIC_VALUES and not is_anonymous_label(cc):
                real_names.add(cc)
        for al in (m.get('aliases') or ()):
            aa = unicodedata.normalize('NFC', (al or '').strip())
            if aa and aa.lower() not in _HIDDEN_DYNAMIC_VALUES and not is_anonymous_label(aa):
                real_names.add(aa)

    if len(real_names) > 1:
        block_reasons.append(f"该动态角色存在多个交替真实名称（{' / '.join(sorted(real_names)[:4])}），保持待定")
    if has_input:
        block_reasons.append('该变量可能允许玩家自定义输入，保持待定')
    if has_scope_conflict:
        block_reasons.append(conflict_details[0] if conflict_details else '动态变量存在多处不一致定义或作用域冲突，保持待定')
    if has_partial_parse:
        block_reasons.append('动态变量源码解析不完整，暂不自动归组')

    modes: set[str] = set()
    pmap = policy_modes or {}
    for m in valid_members:
        mid_str = str(m['id'])
        mid_int = int(m['id'])
        mode = pmap.get(mid_str) if mid_str in pmap else pmap.get(mid_int, 'auto')
        modes.add(mode or 'auto')
    if len(modes) > 1:
        block_reasons.append('这些角色的正文关联策略不一致，请先统一设置')

    if len(dns) == 1 and distinct_display_names and dn in distinct_display_names:
        block_reasons.append('已显式标为不同人，保持待定')

    eligible = len(block_reasons) == 0
    return {
        'source_var': src_var,
        'display_name': dn,
        'member_ids': member_ids,
        'real_names': sorted(real_names),
        'has_hidden_state': has_hidden,
        'has_player_input': has_input,
        'eligible': eligible,
        'allowed_actions': ['confirm_spelling'] if eligible else [],
        'block_reasons': block_reasons,
    }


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
            or any(TOKEN.search(target[a:b]) for a, b in scan_protected_spans(target)
                   if not target.startswith('@@RTN', a))):
        raise ValueError('人名标记缺失、重复或格式错误，请重新翻译')


def _words(values):
    """兼容构造多词正则（采用 Unicode 词字符边界而非 ASCII-only 边界）。"""
    words = sorted(values, key=lambda w: (-len(w), w))
    if not words:
        return None
    return re.compile(
        r'(?<![^\W_])(?:' + '|'.join(map(re.escape, words)) + r')(?![^\W_])',
        re.UNICODE,
    )


def _outside(text, pattern, replace):
    if not pattern:
        return text
    pspans = scan_protected_spans(text)
    parts, pos = [], 0
    for a, b in pspans:
        if pos < a:
            parts.append(pattern.sub(replace, text[pos:a]))
        parts.append(text[a:b])
        pos = b
    if pos < len(text):
        parts.append(pattern.sub(replace, text[pos:]))
    return ''.join(parts)


class NameTemplates:
    def __init__(
        self,
        characters,
        history=None,
        *,
        policies=None,
        identity_map=None,
        distinct_display_names=None,
        ruleset: str = RULESET_V3,
        language_config: LanguageConfig | None = None,
        surface_forms: list[dict] | None = None,
    ):
        self.characters = list(characters)
        self.ruleset = ruleset if ruleset in VALID_RULESETS else RULESET_V3
        self.language_config = language_config
        self.surface_forms = list(surface_forms or ())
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
        self.names_nfc: dict[str, str] = {}
        self.values: dict[str, str] = {}
        self.char_by_id: dict[str, dict] = {}
        self.speaker_only_ids: set[str] = set()
        self.anonymous_ids: set[str] = set()
        self.proper_ids: set[str] = set()
        self.review_ids: set[str] = set()
        self._explicit_aliases: set[str] = set()

        raw_exact_owners: dict[str, set[str]] = defaultdict(set)
        body_exact_owners: dict[str, set[str]] = defaultdict(set)
        all_targets: dict[str, set[str]] = defaultdict(set)
        reverse_targets: dict[str, set[str]] = defaultdict(set)

        for c in self.characters:
            name = (c.get('display_name') or '').strip()
            if not name or not c.get('id') or c.get('is_placeholder'):
                continue
            key = str(c['id'])
            name_nfc = unicodedata.normalize('NFC', name)
            self.char_by_id[key] = c
            self.names[key] = name
            self.names_nfc[key] = name_nfc
            self.values[key] = effective(c).strip() or name

            mode = self.policy_modes.get(key, 'auto')
            if mode == 'speaker_only':
                self.speaker_only_ids.add(key)
            elif mode == 'proper':
                self.proper_ids.add(key)
            elif mode == 'review':
                self.review_ids.add(key)
            elif self.ruleset in (RULESET_V2, RULESET_V3) and is_anonymous_label(name):
                self.anonymous_ids.add(key)

            eff_key = self.resolve_id(key)
            is_excluded_from_body = (key in self.speaker_only_ids or key in self.anonymous_ids)

            if key not in self.anonymous_ids:
                raw_exact_owners[name_nfc].add(key)
                for alias in c.get('aliases') or ():
                    if alias and alias.strip():
                        raw_exact_owners[unicodedata.normalize('NFC', alias.strip())].add(key)

            if not is_excluded_from_body:
                body_exact_owners[name_nfc].add(eff_key)
                for alias in c.get('aliases') or ():
                    if alias and alias.strip():
                        spelling = unicodedata.normalize('NFC', alias.strip())
                        body_exact_owners[spelling].add(eff_key)
                        self._explicit_aliases.add(spelling)

            for value in (name, c.get('cn_name'), (history or {}).get(name)):
                if value:
                    all_targets[value].add(eff_key)
                    if not is_excluded_from_body:
                        reverse_targets[value].add(eff_key)

        # 处理已确认的表面形式规则（如共用动态拼写、跨语种别名、独立短称译法）
        # 与 build_role_report 共用同一 identity_snapshot + has_player_input 有效性校验，防止过期确认继续生效
        import json as _json
        self.shared_dynamic_spelling_primary: dict[str, str] = {}  # surface_nfc -> confirmed primary cid
        self.confirmed_alias_forms: dict[tuple[str, str], set[str]] = defaultdict(set)  # (lang, surface_nfc) -> cids
        for sf in self.surface_forms:
            cid = str(sf.get('character_id') or '')
            form = unicodedata.normalize('NFC', (sf.get('surface_form') or '').strip())
            ftype = sf.get('form_type') or ''
            if not cid or cid not in self.char_by_id or not form:
                continue
            c_obj = self.char_by_id[cid]
            raw_snap = sf.get('identity_snapshot') or ''
            if raw_snap:
                try:
                    stored_snap = _json.loads(raw_snap) if isinstance(raw_snap, str) else raw_snap
                except (TypeError, ValueError):
                    stored_snap = None
                if isinstance(stored_snap, dict) and stored_snap and stored_snap != character_identity_snapshot(c_obj):
                    continue
            if ftype == 'shared_dynamic_spelling' and sf.get('auto_link'):
                if c_obj.get('has_player_input'):
                    continue
                self.shared_dynamic_spelling_primary[form] = cid
            elif ftype == 'alias' and sf.get('auto_link'):
                flang = normalize_bcp47(sf.get('lang') or 'und')
                self.confirmed_alias_forms[(flang, form)].add(self.resolve_id(cid))
                if cid not in self.speaker_only_ids and cid not in self.anonymous_ids:
                    raw_exact_owners[form].add(cid)
                    body_exact_owners[form].add(self.resolve_id(cid))

        # owners: 正文有效映射（casefold -> effective_ids），排除 speaker_only 和匿名标签
        self.owners: dict[str, set[str]] = defaultdict(set)
        self.owners_tr: dict[str, set[str]] = defaultdict(set)
        for spelling, ids in body_exact_owners.items():
            self.owners[spelling.casefold()].update(ids)
            self.owners_tr[safe_casefold(spelling, 'tr')].update(ids)

        # raw_owners: 含 speaker_only 的原始 ID 归属
        self.raw_owners: dict[str, set[str]] = defaultdict(set)
        self.raw_owners_tr: dict[str, set[str]] = defaultdict(set)
        for spelling, ids in raw_exact_owners.items():
            self.raw_owners[spelling.casefold()].update(ids)
            self.raw_owners_tr[safe_casefold(spelling, 'tr')].update(ids)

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

        self.targets: dict[str, set[str]] = reverse_targets
        self.all_targets: dict[str, set[str]] = all_targets

        # 检测「共用同一动态显示名变量」的候选动态角色组（如 PocketRainFiles 的 er / erg -> Erik_name）
        # 与 build_role_report / set_shared_dynamic_spelling 共用 collect_shared_dynamic_groups + evaluate_shared_dynamic_group
        dyn_by_var = collect_shared_dynamic_groups(list(self.char_by_id.values()))
        self.shared_dynamic_var_by_spelling: dict[str, dict] = {}
        for src_var, members in dyn_by_var.items():
            # 若整组所有成员均已设为 speaker_only，不进入正文匹配
            if all(str(m['id']) in self.speaker_only_ids for m in members):
                continue
            ev = evaluate_shared_dynamic_group(
                src_var,
                members,
                policy_modes=self.policy_modes,
                distinct_display_names=self.distinct_display_names,
            )
            if ev['eligible']:
                self.shared_dynamic_var_by_spelling[ev['display_name']] = {
                    'source_var': src_var,
                    'member_ids': ev['member_ids'],
                    'has_hidden_state': ev['has_hidden_state'],
                }

        # 二次校验已保存的 shared_dynamic_spelling：若其对应组不再满足统一 eligibility，则失效（防止过期/危险确认继续生效）
        self.shared_dynamic_spelling_primary = {
            sp: cid for sp, cid in self.shared_dynamic_spelling_primary.items()
            if sp in self.shared_dynamic_var_by_spelling
            and cid in self.shared_dynamic_var_by_spelling[sp]['member_ids']
        }

        # 检测短称与全名冲突（如 Archival 与 Archival Prestor 同属一个角色或共享动态变量，禁止用全名无条件替换短称）
        self.short_full_conflicts: dict[str, set[str]] = defaultdict(set)
        for key, c in self.char_by_id.items():
            if key in self.speaker_only_ids or key in self.anonymous_ids:
                continue
            dn = self.names_nfc[key]
            aliases = [unicodedata.normalize('NFC', a.strip()) for a in (c.get('aliases') or ()) if a and a.strip()]
            all_forms = [dn] + aliases
            for short_f in all_forms:
                for full_f in all_forms:
                    if len(full_f) > len(short_f) and (
                        full_f.startswith(short_f + ' ') or full_f.endswith(' ' + short_f)
                    ):
                        self.short_full_conflicts[short_f].add(key)

        # keys: 基础精确唯一角色映射（不含语言特定歧义词过滤，v3 在 _classify_occurrence 按有效语种动态判定）
        self.keys: dict[str, str] = {}
        self._v3_unique_exact: dict[str, str] = {}
        for name, ids in body_exact_owners.items():
            if len(ids) != 1:
                continue
            cid = next(iter(ids))
            if name != self.names_nfc.get(cid):
                continue
            if cid in self.review_ids:
                continue
            if re.search(r'[\[\]{}@\n]', name):
                continue
            if grapheme_count(name) < 2 and cid not in self.proper_ids:
                continue
            self._v3_unique_exact[name] = cid
            if name.lower() in self.ambiguous_words and cid not in self.proper_ids:
                continue
            self.keys[name] = cid

        # 前缀树索引（支持 O(N) 最长优先与土耳其语安全折叠）
        self._trie = SpellingTrie(set(raw_exact_owners.keys()), lang='und')
        self._trie_tr = SpellingTrie(set(raw_exact_owners.keys()), lang='tr')
        self._known_name_set: tuple[str, ...] = tuple(sorted(raw_exact_owners.keys(), key=len, reverse=True))
        self._cyrillic_lexicon: tuple[str, ...] = tuple(
            sp for sp in self._known_name_set if dominant_script(sp) == 'Cyrl'
        )
        self._ru_inflection_index: dict[str, list[tuple[str, str]]] | None = None

        # 兼容属性
        self.pattern = _words(body_exact_owners)
        self.loose = re.compile(self.pattern.pattern, re.I | re.UNICODE) if self.pattern else None
        all_pattern = _words(raw_exact_owners)
        self.all_loose = re.compile(all_pattern.pattern, re.I | re.UNICODE) if all_pattern else None

        # spellings: 每个有效角色对应的唯一可绑定写法（含历史成员 ID 兼容及已确认共用动态拼写组；
        # 单字汉字译名仅允许独立标点边界绑定）
        confirmed_dyn_member_groups: list[tuple[str, set[str]]] = [
            (primary_cid, set(self.shared_dynamic_var_by_spelling[sp]['member_ids']))
            for sp, primary_cid in self.shared_dynamic_spelling_primary.items()
            if sp in self.shared_dynamic_var_by_spelling
        ]
        self.spellings: dict[str, set[str]] = defaultdict(set)
        for value, ids in all_targets.items():
            if RESERVED.search(value):
                continue
            if not (grapheme_count(value) >= 2 or (len(value) == 1 and char_script(value) == 'Hani')):
                continue
            if len(ids) == 1:
                self.spellings[next(iter(ids))].add(value)
            elif confirmed_dyn_member_groups:
                matched_primaries = {
                    pcid for pcid, mset in confirmed_dyn_member_groups if ids <= mset
                }
                if len(matched_primaries) == 1:
                    self.spellings[next(iter(matched_primaries))].add(value)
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

    def _effective_ambiguous_and_hints(self, eff_lang: str, matched_script: str) -> tuple[frozenset[str], frozenset[str]]:
        """根据规则集与当前有效语种返回 (ambiguous_words, speaker_label_hints)。

        - v2 / legacy：沿用原英文词表保持旧规则回退兼容。
        - v3：按有效语种加载对应语言包；未知语种 (und) 对拉丁文采用保守歧义集合，
          绝不因关闭英文黑名单就把 Jack/May 无条件当姓名，也绝不把英文黑名单套给西语！
        """
        if self.ruleset != RULESET_V3:
            return self.ambiguous_words, SPEAKER_LABEL_HINTS
        base = base_language(eff_lang)
        if base == 'und':
            if matched_script == 'Latn':
                return _folded_lexicon('en')
            return frozenset(), frozenset()
        pack = get_language_pack(eff_lang, text_script=matched_script)
        if pack.code == 'und':
            # 混排只对拉丁通称保留待判，不把 Jack 等普通歧义词跨语言套用。
            if matched_script == 'Latn':
                return SPEAKER_LABEL_HINTS, SPEAKER_LABEL_HINTS
            return frozenset(), frozenset()
        return _folded_lexicon(pack.code)

    def allows_reverse_lookup(self, cid: str, lang: str) -> bool:
        """仅限译文反查，原文命中、模板对齐和人工绑定仍使用完整译名表。"""
        return (
            self.ruleset != RULESET_V3
            or self.policy_modes.get(cid, 'auto') != 'auto'
            or self.char_by_id[cid].get('is_dynamic')
            or speaker_kind(self.names_nfc[cid], lang) == 'individual'
        )

    def review_identity_is_simple(self, cid: str) -> bool:
        c = self.char_by_id.get(cid)
        return bool(c and self.ruleset == RULESET_V3 and cid not in self.policy_modes
                    and cid not in self.identity_map and not c.get('is_dynamic')
                    and not c.get('aliases') and not c.get('has_player_input')
                    and self.names[cid] not in self.distinct_display_names
                    and self.names[cid] not in self.unclustered_duplicate_names
                    and not any(str(s.get('character_id')) == cid for s in self.surface_forms))

    def reverse_label(self, cid: str, lang: str) -> str:
        if self.review_identity_is_simple(cid):
            return review_label_kind(self.names_nfc[cid], lang)
        return ''

    def _lowercase_ordinary(self, word: str, lang: str, ids: list[str] | set[str]) -> bool:
        """在区分大小写的文字中，排除小写通称和仅因折叠命中的大写姓名。"""
        if not word.islower() or self.ruleset != RULESET_V3:
            return False
        script = dominant_script(word)
        pack = get_language_pack(lang, text_script=script)
        if not pack.has_case or script not in ('Latn', 'Cyrl', 'Grek'):
            return False
        # 冲突中只要有一个明确例外，就保留整个候选集，不能替用户选另一个角色。
        if word in self._explicit_aliases:
            return False
        generic = word in pack.body_labels or word in pack.common_nouns
        if pack.code == 'und' and script == 'Latn':
            # 短句和无拉丁词表的混排片段只沿用通称提示，不推断整句为英语。
            generic = word in LANGUAGE_PACKS['en'].body_labels
        return all(
            self.policy_modes.get(cid, 'auto') == 'auto'
            and not self.char_by_id[cid].get('is_dynamic')
            and (generic or self.names_nfc[cid][:1].isupper())
            for cid in ids
        )

    def _classify_occurrence(
        self,
        text: str,
        start: int,
        end: int,
        matched: str,
        *,
        eff_lang: str,
        suffix: str = '',
    ) -> tuple[str, str | None, str, str, list[str], list[str]]:
        """判定单个已知人名出现位置，返回 (decision, auto_id, reason_code, detail, raw_ids, eff_ids)。"""
        matched_nfc = unicodedata.normalize('NFC', matched)
        base = base_language(eff_lang)
        if base in ('tr', 'az'):
            cf = safe_casefold(matched_nfc, base)
            raw_ids = sorted(self.raw_owners_tr.get(cf, ()), key=int)
            eff_ids = sorted(self.owners_tr.get(cf, ()), key=int)
        else:
            cf = matched_nfc.casefold()
            raw_ids = sorted(self.raw_owners.get(cf, ()), key=int)
            eff_ids = sorted(self.owners.get(cf, ()), key=int)

        if not eff_ids:
            return (
                'excluded',
                None,
                'speaker_only',
                '已设置为正文不关联',
                raw_ids,
                [],
            )

        # 折叠索引只负责召回。先看原文写法，再做短称、重名和角色级歧义判断。
        confirmed_alias = (
            self.confirmed_alias_forms.get((normalize_bcp47(eff_lang), matched_nfc))
            or self.confirmed_alias_forms.get((base, matched_nfc))
            or self.confirmed_alias_forms.get(('und', matched_nfc))
        )
        explicit = self.ruleset == RULESET_V3 and (
            bool(confirmed_alias) or not self.review_ids.isdisjoint(eff_ids) or not self.proper_ids.isdisjoint(eff_ids)
        )
        if not explicit and self._lowercase_ordinary(matched_nfc, eff_lang, eff_ids):
            return ('excluded', None, 'ordinary_word_context',
                    f'「{matched}」为小写通称或与大写姓名写法不符', raw_ids, eff_ids)

        if (self.ruleset == RULESET_V3 and not explicit
                and matched_nfc not in self._explicit_aliases
                and is_sentence_pronoun(text, start, end, matched_nfc, eff_lang)
                and all(not self.char_by_id[cid].get('is_dynamic') for cid in eff_ids)):
            return ('excluded', None, 'ordinary_word_context',
                    f'「{matched}」用作句首代词', raw_ids, eff_ids)

        all_proper = all(cid in self.proper_ids for cid in eff_ids)

        # 语言感知的局部普通词/感叹语语法排除
        if not explicit and self.ruleset in (RULESET_V2, RULESET_V3):
            rule_lang = 'en' if self.ruleset == RULESET_V2 else eff_lang
            is_ord, ord_code, detail = check_ordinary_word_context(
                text, start, end, matched_nfc,
                lang=rule_lang,
                is_proper_policy=all_proper,
            )
            if is_ord:
                return 'excluded', None, ord_code, detail, raw_ids, eff_ids

        # 越南语单音节地名/多音节复合词保守防误绑（如 Hà Nội 中的 Hà）
        if self.ruleset == RULESET_V3 and is_vietnamese_compound_place_collision(text, start, end, matched_nfc, eff_lang):
            return (
                'ambiguous', None, 'compound_name_boundary',
                f'越南语相邻大写音节（{matched}），需结合语境确认是否为人名',
                raw_ids, eff_ids,
            )

        # 短称与全名冲突（如 Archival vs Archival Prestor）：
        # 仅当用户尚未显式确认该拼写的共用动态主角色时，禁止用全名角色 ID 无条件自动遮罩短称
        if matched_nfc in self.short_full_conflicts:
            confirmed_dyn_primary = self.shared_dynamic_spelling_primary.get(matched_nfc)
            dyn_info = self.shared_dynamic_var_by_spelling.get(matched_nfc)
            if not (confirmed_dyn_primary and confirmed_dyn_primary in eff_ids and dyn_info and set(eff_ids) <= set(dyn_info['member_ids'])):
                conflict_ids = self.short_full_conflicts[matched_nfc] & set(eff_ids)
                if conflict_ids and (len(eff_ids) > 1 or any(self.names_nfc.get(k) != matched_nfc for k in conflict_ids)):
                    return (
                        'ambiguous', None, 'short_full_name_conflict',
                        f'「{matched}」存在短称与全名冲突，禁止自动替换为全名，请单独维护短称译法或逐句确认',
                        raw_ids, eff_ids,
                    )

        # 多角色候选判定
        if len(eff_ids) > 1:
            # 1) 检查是否已由用户确认“仅共用这一正文拼写”的动态角色组
            confirmed_dyn_primary = self.shared_dynamic_spelling_primary.get(matched_nfc)
            if confirmed_dyn_primary and confirmed_dyn_primary in eff_ids:
                dyn_info = self.shared_dynamic_var_by_spelling.get(matched_nfc)
                if dyn_info and set(eff_ids) <= set(dyn_info['member_ids']):
                    return (
                        'auto', confirmed_dyn_primary, 'shared_dynamic_confirmed',
                        f'已确认共用正文拼写「{matched}」（动态变量 {dyn_info["source_var"]}）',
                        raw_ids, [confirmed_dyn_primary],
                    )
            # 2) 检查是否属于「共用同一动态显示名变量」的未确认组（如 Erik_name 的 er / erg）
            dyn_info = self.shared_dynamic_var_by_spelling.get(matched_nfc)
            if dyn_info and set(eff_ids) <= set(dyn_info['member_ids']):
                return (
                    'ambiguous', None, 'shared_dynamic_name_ref',
                    f'多个动态角色共用变量 {dyn_info["source_var"]}（当前显示名「{matched}」），可在角色级确认正文拼写',
                    raw_ids, eff_ids,
                )

            same_display = {self.names_nfc.get(cid) for cid in eff_ids}
            if len(same_display) == 1 and next(iter(same_display)) == matched_nfc:
                if matched_nfc in self.unclustered_duplicate_names:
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
        canonical = self.names_nfc.get(cid, '')
        if cid in self.review_ids:
            return 'ambiguous', None, 'policy_review', '角色策略设为逐句确认', raw_ids, eff_ids

        # 检查是否命中已按语种确认的别名表面形式（如确认过的无重音 Jose -> José 或跨脚本别名）
        if confirmed_alias and cid in confirmed_alias and len(confirmed_alias) == 1:
            return 'auto', cid, 'confirmed_surface_form', '命中已确认的角色词形', raw_ids, eff_ids

        m_script = dominant_script(matched_nfc)
        ambig_words, spk_hints = self._effective_ambiguous_and_hints(eff_lang, m_script)

        # 精确匹配（NFC 等价）：如 José 与 Jose + U+0301 等价
        if matched_nfc == canonical:
            low = safe_casefold(matched_nfc, eff_lang)
            # 单个字素也可能是完整的通称（如高棉语守卫），仍需在角色策略中统一核对。
            if (grapheme_count(matched_nfc) < 2 and cid not in self.proper_ids
                    and not (self.ruleset == RULESET_V3 and low in spk_hints)):
                return 'ambiguous', None, 'short_name', '短人名需逐句确认', raw_ids, eff_ids
            if low in ambig_words and cid not in self.proper_ids:
                if (self.ruleset in (RULESET_V2, RULESET_V3)
                        and self.policy_modes.get(cid, 'auto') == 'auto'
                        and low in spk_hints):
                    return (
                        'ambiguous', None, 'ambiguous_word' if cid in self.policy_modes else 'speaker_label_candidate',
                        f'「{canonical}」可能是通用称呼，请核对正文中是否指某位角色',
                        raw_ids, eff_ids,
                    )
                # Batch F 正向人名语境证据（德语称谓 Herr Wolf / 西语呼语 ¡Luna, ven aquí!）
                if self.ruleset == RULESET_V3:
                    pos_ok, _pos_code, pos_detail = has_positive_person_context(
                        text, start, end, matched_nfc, lang=eff_lang,
                    )
                    if pos_ok:
                        return 'auto', cid, 'exact_unique', pos_detail, raw_ids, eff_ids
                return 'ambiguous', None, 'ambiguous_word', '人名与常见普通词同形，需结合语境判断', raw_ids, eff_ids
            if re.search(r'[\[\]{}@\n]', matched_nfc):
                return 'ambiguous', None, 'ambiguous_word', '人名含特殊符号，需逐句确认', raw_ids, eff_ids
            detail = f'原文与已知人名精确匹配（含敬称/助词 {suffix}）' if suffix else '原文与已知人名精确匹配'
            return 'auto', cid, 'exact_unique', detail, raw_ids, eff_ids

        # 大小写变体 vs 别名命中
        if safe_casefold(matched_nfc, eff_lang) == safe_casefold(canonical, eff_lang):
            low = safe_casefold(canonical, eff_lang)
            if (self.ruleset in (RULESET_V2, RULESET_V3)
                    and self.policy_modes.get(cid, 'auto') == 'auto'
                    and low in spk_hints):
                return (
                    'ambiguous', None, 'ambiguous_word' if cid in self.policy_modes else 'speaker_label_candidate',
                    f'「{canonical}」可能是通用称呼，请核对正文中是否指某位角色',
                    raw_ids, eff_ids,
                )
            return 'ambiguous', None, 'case_variant', '大小写与角色显示名不一致', raw_ids, eff_ids

        return 'ambiguous', None, 'alias_match', '命中角色别名，需确认是否绑定', raw_ids, eff_ids

    def analyze(
        self,
        text: str,
        *,
        include_unknown: bool = True,
        kind: str = 'dialogue',
        lang: str | None = None,
        file_path: str = '',
        label: str = '',
        row_key: str = '',
    ) -> dict:
        """按出现位置统一扫描文本：单次遍历产出保护区、有效语种、已知位置、来源模板与未知专名跨度。"""
        text = text or ''
        protected_spans = scan_protected_spans(text)
        has_reserved = bool(RESERVED.search(text))
        eff_lang, lang_source = resolve_effective_language_for_analysis(
            text,
            kind=kind,
            language_config=self.language_config,
            explicit_lang=lang,
            file_path=file_path,
            label=label,
            row_key=row_key,
            known_names=self._known_name_set,
        )
        pack = get_language_pack(eff_lang)
        occurrences: list[dict] = []
        known_spans: list[tuple[int, int]] = []

        # 独立 UI 文本若同时命中 speaker_only 角色显示名与其他有效角色（同名或别名），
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
                        'rule_detail': '界面文字对应多个角色，无法确定使用谁的译名，需人工核对',
                        'lang': eff_lang,
                        'script': dominant_script(stripped),
                        'core_span': [sp[0], sp[1]],
                        'suffix': '',
                        'suffix_span': None,
                        'rule_version': ANALYZER_VERSION,
                    })
                    known_spans.append(sp)
                    ui_conflict_handled = True

        base = base_language(eff_lang)
        trie = self._trie_tr if base in ('tr', 'az') else self._trie

        if not ui_conflict_handled and not trie.empty and text:
            # C 级预筛快路径：先检查折叠后的 NFC 文本是否包含任何已知拼写；
            # 若无任何候选子串（约占真实剧本 85%+ 的行），直接跳过 NFC 映射与逐字符 Trie 扫描
            prefilter = trie.prefilter_re
            fast_nfc = text if unicodedata.is_normalized('NFC', text) else unicodedata.normalize('NFC', text)
            fast_folded = safe_casefold(fast_nfc, eff_lang) if base in ('tr', 'az') else fast_nfc.casefold()
            first_hit = prefilter.search(fast_folded) if prefilter is not None else None
            if first_hit is not None:
                nfc_view = build_nfc_view(text)
                folded, fold_to_nfc, valid_fold_bounds = _build_folded_with_map(nfc_view.nfc_text, eff_lang)
                n_fold = len(folded)
                # 仅跳转到 prefilter_re 命中的起始位置，100% 等价于逐字符扫描但提速 20x+
                pos = 0
                while pos < n_fold:
                    m_pre = prefilter.search(folded, pos)
                    if m_pre is None:
                        break
                    pos = m_pre.start()
                    if pos not in valid_fold_bounds:
                        pos += 1
                        continue
                    nfc_start = fold_to_nfc[pos]
                    if nfc_start not in nfc_view.valid_nfc_bounds:
                        pos += 1
                        continue
                    orig_start = nfc_view.nfc_to_orig[nfc_start]
                    # 快速跳过保护区内部
                    in_prot = False
                    for pa, pb in protected_spans:
                        if pa <= orig_start < pb:
                            in_prot = True
                            break
                    if in_prot:
                        pos += 1
                        continue

                    hits = trie.matches_at(folded, pos)
                    if not hits:
                        pos += 1
                        continue

                    # 最长优先；若长候选因词界或保护区被拒，仍依次评估较短候选
                    chosen = None
                    spaceless_candidate = None
                    for fold_end, _spellings in hits:
                        if fold_end not in valid_fold_bounds:
                            continue
                        nfc_end = fold_to_nfc[fold_end]
                        mapped = nfc_view.map_span(nfc_start, nfc_end)
                        if mapped is None:
                            continue
                        abs_start, abs_end = mapped
                        matched = text[abs_start:abs_end]
                        allowed_sufs = get_allowed_suffixes_for_occurrence(matched, eff_lang)
                        # 对日语/韩语：即使项目未设语言，若原文本含假名/韩文助词也提供合法右侧后缀表
                        if not allowed_sufs and abs_end < len(text):
                            nxt_sc = char_script(text[abs_end])
                            if nxt_sc in ('Hira', 'Kana'):
                                allowed_sufs = LANGUAGE_PACKS['ja'].allowed_right_suffixes
                            elif nxt_sc == 'Hang' and is_plugin_enabled('ko'):
                                allowed_sufs = LANGUAGE_PACKS['ko'].allowed_right_suffixes

                        allow_elision = pack.allow_elision_left or base in ('fr', 'it', 'und')
                        ok, breason, suf_span = check_word_boundaries(
                            text,
                            abs_start,
                            abs_end,
                            protected_spans=protected_spans,
                            grapheme_bounds=nfc_view.orig_grapheme_bounds,
                            lang=eff_lang,
                            allow_elision_left=allow_elision,
                            allow_arabic_proclitic_left=(base == 'ar'),
                            allowed_right_suffixes=allowed_sufs,
                        )
                        if ok:
                            chosen = (fold_end, abs_start, abs_end, matched, suf_span)
                            break
                        # Batch F：连续无空格文字（zh/ja/th）先查询离线分词边界证据，再降级到保守待判
                        if breason == 'intraword' and self.ruleset == RULESET_V3 and grapheme_count(matched) >= 2:
                            m_dom = dominant_script(matched)
                            if m_dom in ('Hani', 'Thai', 'Khmr', 'Mymr') or (base == 'ja' and m_dom in ('Hira', 'Kana')):
                                tok_lang = base if base in ('zh', 'ja', 'th') else (
                                    'th' if m_dom == 'Thai' else ('zh' if m_dom == 'Hani' and base != 'ja' else base)
                                )
                                verdict, _tdetail, tok_suf = check_spaceless_token_boundary(
                                    text,
                                    abs_start,
                                    abs_end,
                                    matched,
                                    tok_lang,
                                    lexicon=self._known_name_set,
                                    protected_spans=protected_spans,
                                    grapheme_bounds=nfc_view.orig_grapheme_bounds,
                                )
                                if verdict == 'reliable':
                                    chosen = (fold_end, abs_start, abs_end, matched, tok_suf)
                                    break
                                if verdict == 'blocked_longer_name':
                                    # 明确命中更长姓名内部（如 张三丰 中的 张三、太郎丸 中的 太郎），禁止截断
                                    continue
                                if spaceless_candidate is None and base != 'ja':
                                    spaceless_candidate = (fold_end, abs_start, abs_end, matched)

                    if chosen is None:
                        if spaceless_candidate is not None:
                            s_fold_end, abs_start, abs_end, matched = spaceless_candidate
                            decision, _, reason, detail, raw_ids, eff_ids = self._classify_occurrence(
                                text, abs_start, abs_end, matched, eff_lang=eff_lang, suffix='',
                            )
                            if eff_ids:
                                known_spans.append((abs_start, abs_end))
                                occurrences.append({
                                    'start': abs_start,
                                    'end': abs_end,
                                    'text': matched,
                                    'source_n': occurrence_number(text, matched, abs_start),
                                    'raw_candidates': raw_ids,
                                    'effective_candidates': eff_ids,
                                    'decision': 'excluded' if decision == 'excluded' else 'ambiguous',
                                    'auto_id': None,
                                    'reason_code': reason if decision == 'excluded' else 'spaceless_boundary_uncertain',
                                    'rule_detail': detail if decision == 'excluded' else
                                                   f'无空格文字「{matched}」词界不确定，保留待确认，不自动替换',
                                    'lang': eff_lang,
                                    'script': dominant_script(matched),
                                    'core_span': [abs_start, abs_end],
                                    'suffix': '',
                                    'suffix_span': None,
                                    'rule_version': ANALYZER_VERSION,
                                })
                                pos = s_fold_end
                                continue
                        pos += 1
                        continue

                    fold_end, abs_start, abs_end, matched, suf_span = chosen
                    suffix_text = text[suf_span[0]:suf_span[1]] if suf_span else ''
                    known_spans.append((abs_start, abs_end))
                    decision, auto_id, reason_code, detail, raw_ids, eff_ids = (
                        self._classify_occurrence(
                            text, abs_start, abs_end, matched,
                            eff_lang=eff_lang,
                            suffix=suffix_text,
                        )
                    )
                    if has_reserved and decision == 'auto':
                        decision = 'ambiguous'
                        auto_id = None
                        reason_code = 'reserved_conflict'
                        detail = '原文含保留标记，无法自动生成模板'
                    # 土耳其语撇号格/所有格后缀（Ahmet’in / Ali'nin）：识别姓名核心并保留所有格信息，
                    # 避免盲目自动替换破坏元音和谐，交由审查/确认处理（同时保留 suffix 与 suffix_span）
                    if base == 'tr' and suffix_text and decision == 'auto':
                        decision = 'ambiguous'
                        auto_id = None
                        reason_code = 'inflected_form_candidate'
                        detail = f'土耳其语专名所有格/格后缀「{matched}{suffix_text}」，已识别姓名核心并保留后缀，请结合译文确认'
                    occurrences.append({
                        'start': abs_start,
                        'end': abs_end,
                        'text': matched,
                        'source_n': occurrence_number(text, matched, abs_start),
                        'raw_candidates': raw_ids,
                        'effective_candidates': eff_ids,
                        'decision': decision,
                        'auto_id': auto_id,
                        'reason_code': reason_code,
                        'rule_detail': detail,
                        'lang': eff_lang,
                        'script': dominant_script(matched),
                        'core_span': [abs_start, abs_end],
                        'suffix': suffix_text,
                        'suffix_span': list(suf_span) if suf_span else None,
                        'rule_version': ANALYZER_VERSION,
                    })
                    pos = fold_end

        # Batch F：俄语受控变格候选召回（惰性缓存变格索引，经 check_word_boundaries 校验数字/下划线/字素簇，
        # 仅回映到项目已知西里尔角色词典，同形多解保留全部候选歧义）
        if (not ui_conflict_handled and self.ruleset == RULESET_V3
                and base == 'ru' and self._cyrillic_lexicon and is_plugin_enabled('ru') and text):
            if self._ru_inflection_index is None:
                self._ru_inflection_index = build_russian_inflection_index(self._cyrillic_lexicon)
            ru_idx = self._ru_inflection_index
            if ru_idx:
                ru_gbounds = build_nfc_view(text).orig_grapheme_bounds
                occ_by_span = {(o['start'], o['end']): o for o in occurrences}
                added_ru = False
                for t_start, t_end, tok in iter_cyrillic_word_tokens(text):
                    ok_ru, _ru_reason, _ru_suf = check_word_boundaries(
                        text,
                        t_start,
                        t_end,
                        protected_spans=protected_spans,
                        grapheme_bounds=ru_gbounds,
                        lang=eff_lang,
                        allow_elision_left=False,
                    )
                    if not ok_ru:
                        continue
                    matches_ru = ru_idx.get(unicodedata.normalize('NFC', tok).casefold())
                    if not matches_ru:
                        continue
                    inf_raw: set[str] = set()
                    inf_eff: set[str] = set()
                    lemmas_hit: list[str] = []
                    for lemma_nfc, case_lbl in matches_ru:
                        cf_l = lemma_nfc.casefold()
                        l_raw = self.raw_owners.get(cf_l, ())
                        l_eff = self.owners.get(cf_l, ())
                        if l_eff:
                            inf_raw.update(l_raw)
                            inf_eff.update(l_eff)
                            lemmas_hit.append(f'{lemma_nfc}({case_lbl})')
                    if not inf_eff:
                        continue
                    excluded = self._lowercase_ordinary(tok, eff_lang, inf_eff)
                    sp_key = (t_start, t_end)
                    if sp_key in occ_by_span:
                        # 同形冲突：原文既是某角色原形又是另一角色的变格形式 -> 合并候选并保持歧义
                        existing = occ_by_span[sp_key]
                        if excluded and existing['decision'] != 'excluded':
                            continue
                        merged_eff = sorted(set(existing['effective_candidates']) | inf_eff, key=int)
                        if len(merged_eff) > len(existing['effective_candidates']):
                            existing['raw_candidates'] = sorted(set(existing['raw_candidates']) | inf_raw, key=int)
                            existing['effective_candidates'] = merged_eff
                            if excluded:
                                continue
                            existing['decision'] = 'ambiguous'
                            existing['auto_id'] = None
                            existing['reason_code'] = 'inflected_form_candidate'
                            existing['rule_detail'] = f'俄语受控变格同形多解「{tok}」→ {", ".join(lemmas_hit)}'
                        continue
                    if any(t_start < b and a < t_end for a, b in known_spans):
                        continue
                    known_spans.append(sp_key)
                    occurrences.append({
                        'start': t_start,
                        'end': t_end,
                        'text': tok,
                        'source_n': occurrence_number(text, tok, t_start),
                        'raw_candidates': sorted(inf_raw, key=int),
                        'effective_candidates': sorted(inf_eff, key=int),
                        'decision': 'excluded' if excluded else 'ambiguous',
                        'auto_id': None,
                        'reason_code': 'ordinary_word_context' if excluded else 'inflected_form_candidate',
                        'rule_detail': ('小写词形与大写姓名写法不符' if excluded else
                                        f'俄语受控变格候选「{tok}」→ {", ".join(lemmas_hit)}'),
                        'lang': eff_lang,
                        'script': 'Cyrl',
                        'core_span': [t_start, t_end],
                        'suffix': '',
                        'suffix_span': None,
                        'rule_version': ANALYZER_VERSION,
                    })
                    added_ru = True
                if added_ru:
                    occurrences.sort(key=lambda o: (o['start'], o['end']))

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
                'suffix': o.get('suffix', ''),
            }
            for o in auto_occs
        ]
        unresolved_spans = [o for o in occurrences if o['decision'] == 'ambiguous']
        excluded_spans = [o for o in occurrences if o['decision'] == 'excluded']
        unknown_spans = (
            extract_unknown_proper_nouns(text, protected_spans, known_spans, lang=eff_lang)
            if include_unknown and text
            else []
        )

        return {
            'ruleset': self.ruleset,
            'lang': eff_lang,
            'lang_source': lang_source,
            'analyzer_version': ANALYZER_VERSION,
            'protected_spans': protected_spans,
            'has_reserved': has_reserved,
            'occurrences': occurrences,
            'source_template': source_template,
            'auto_links': auto_links,
            'unresolved_spans': unresolved_spans,
            'excluded_spans': excluded_spans,
            'unknown_spans': unknown_spans,
        }

    def mentions(self, text, *, kind: str = 'dialogue', lang: str | None = None,
                 file_path: str = '', label: str = '', row_key: str = ''):
        analysis = self.analyze(
            text, include_unknown=False, kind=kind, lang=lang,
            file_path=file_path, label=label, row_key=row_key,
        )
        return [o['text'] for o in analysis['occurrences'] if o['decision'] != 'excluded']

    def incomplete(self, text, template, *, kind: str = 'dialogue', lang: str | None = None,
                   file_path: str = '', label: str = '', row_key: str = ''):
        return len(self.mentions(
            text, kind=kind, lang=lang, file_path=file_path, label=label, row_key=row_key,
        )) != len(TOKEN.findall(template))

    def source(self, text, *, kind: str = 'dialogue', lang: str | None = None,
               file_path: str = '', label: str = '', row_key: str = ''):
        if not text or self._trie.empty or RESERVED.search(text):
            return ''
        return self.analyze(
            text, include_unknown=False, kind=kind, lang=lang,
            file_path=file_path, label=label, row_key=row_key,
        )['source_template']

    def render(self, template):
        def replace(m):
            value = self.values.get(m[1])
            if not value or RESERVED.search(value):
                raise ValueError('人名引用无效，请检查角色表并重新翻译')
            return value
        return TOKEN.sub(replace, template)

    def bind(self, source, text):
        """反向译名绑定：区分中文词界与外文保留原名词界，支持 NFC 等价，绝不截断长词或切开字素。"""
        template, _ = self.bind_with_spans(source, text)
        return template

    def bind_with_spans(self, source, text):
        """Return the target template and its (start, end, character ID) spans."""
        if not source or not text or RESERVED.search(text):
            return '', []
        wanted = Counter(TOKEN.findall(source))
        candidates: dict[str, str] = {}
        for k in wanted:
            for v in self.spellings.get(k, ()):
                nfc_v = unicodedata.normalize('NFC', v)
                if nfc_v:
                    candidates[nfc_v] = k
        if not candidates:
            return '', []

        spans = list(TargetSpellingTrie(candidates).find(text))
        if not spans:
            return '', []
        parts = []
        cursor = 0
        for a, b, cid in spans:
            parts.append(text[cursor:a])
            parts.append(f'@@RTN{cid}@@')
            cursor = b
        parts.append(text[cursor:])
        result = ''.join(parts)
        return (result, spans) if Counter(TOKEN.findall(result)) == wanted else ('', [])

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
        protected = scan_protected_spans(text)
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
            row_key = f'{kind}-{key}' if key is not None else ''
            fpath = item.get('file_path', '') or ''
            lbl = item.get('label', '') or ''
            template = (
                approved[key] if approved and key in approved
                else self.source(item['original_text'], kind=kind, file_path=fpath, label=lbl, row_key=row_key)
            )
            if template and not set(TOKEN.findall(template)) <= self.names.keys():
                template = self.source(item['original_text'], kind=kind, file_path=fpath, label=lbl, row_key=row_key)
            if template:
                used.update(TOKEN.findall(template))
                item = dict(item, original_text=template, name_template=template)
            else:
                item = dict(item, name_template='')
            masked.append(item)
        if used:
            prompt += NAME_MARKERS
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
