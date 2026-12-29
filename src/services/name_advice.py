"""AI advice for role policy tasks and suspected new names.

``collect`` reads local project evidence without calling a model. ``analyze``
asks the configured model to classify bounded batches and validates its answer
strictly. ``apply_advice`` is the synchronous write boundary used by the main
thread: it re-checks current repository state and refuses to overwrite any
existing human decision.
"""

from __future__ import annotations

from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
import hashlib
import json
import unicodedata
from typing import Any

from services.name_discovery import history as discovery_history
from services.name_discovery import process as process_discovery
from services.name_matching.resources import normalize_bcp47
from services.name_policy import (
    apply_policy_changes,
    build_role_report,
    preview_policy_changes,
    validate_policies,
)
from services.name_template import (
    RESERVED,
    character_identity_snapshot,
)
import prompt_store
from prompts import get_analysis_system_prompt
from token_budget import count_tokens, estimate_messages_tokens


WORKSPACES = frozenset({'project', 'role', 'discovery', 'occurrence'})
CONFIDENCE_LEVELS = frozenset({'high', 'medium', 'low'})
POLICY_ADVICE_MODES = ('speaker_only', 'proper', 'review')
ROLE_TASK_ACTIONS = {
    'speaker_policy': frozenset({'set_policy'}),
    'duplicate_names': frozenset({'set_identity_group', 'mark_distinct'}),
    'shared_dynamic_spelling': frozenset({'set_shared_dynamic_spelling'}),
}
DISCOVERY_ACTIONS = ('add_character', 'add_alias', 'to_glossary', 'dismiss')
ALL_ACTIONS = frozenset().union(*ROLE_TASK_ACTIONS.values()) | frozenset(DISCOVERY_ACTIONS)

# Bounds are deliberately modest: a batch is small enough for strict JSON and
# cheap cancellation, while large evidence snapshots are only truncated in the
# model view. The returned item keeps the complete original evidence.
MAX_EVIDENCE_ROWS = 8
MAX_ALIAS_CANDIDATES = 20
MAX_BATCH_ITEMS = 12
MAX_BATCH_CHARS = 18_000
MAX_ITEM_MODEL_CHARS = 6_000
MAX_REASON_CHARS = 1_000


def _nfc(value: Any) -> str:
    return unicodedata.normalize('NFC', str(value or '').strip())


def _norm(value: Any) -> str:
    return _nfc(value).casefold()


def _plain_int(value: Any, label: str, *, minimum: int = 1) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f'{label} 必须是大于等于 {minimum} 的整数')
    return value


def _row_key(row: dict) -> str:
    key = row.get('key')
    if isinstance(key, str) and key:
        return key
    return f"{row.get('kind', '')}-{row.get('id', '')}"


def _snapshot_row(row: dict) -> dict:
    """Return an isolated plain-dict snapshot of a review_index row."""
    return deepcopy(dict(row))


def _is_manual_policy(db, character_id: int) -> bool:
    return any(int(r['character_id']) == int(character_id)
               for r in db.get_name_mention_policies())


def _role_evidence_rows(rows: list[dict], reason_code: str, candidate_ids: set[int],
                        *, primary_id: int | None = None) -> tuple[list[dict], int]:
    matched = []
    for row in rows:
        found = False
        for span in row.get('role_unresolved_spans') or ():
            if span.get('reason_code') != reason_code:
                continue
            ids = set()
            for raw in span.get('effective_candidates') or ():
                try:
                    ids.add(int(raw))
                except (TypeError, ValueError):
                    continue
            if candidate_ids and not (ids & candidate_ids):
                continue
            if primary_id is not None and primary_id not in ids:
                continue
            found = True
            break
        if found:
            matched.append(row)
    return matched, len(matched)


def _evidence_pack(task: dict, rows: list[dict], total: int, report_revision: Any) -> dict:
    selected = rows[:MAX_EVIDENCE_ROWS]
    return {
        'source': 'role_report',
        'task': deepcopy(task),
        'report_revision': report_revision,
        'rows': [_snapshot_row(row) for row in selected],
        'row_count': total,
        'evidence_truncated': total > len(selected),
    }


def _collect_roles(db, rows: list[dict], report: dict, *,
                   require_row_evidence: bool = False) -> list[dict]:
    items: list[dict] = []
    report_revision = report.get('revision')

    raw_policy_ids = {int(r['character_id']) for r in db.get_name_mention_policies()}
    raw_identity = db.get_name_identity_members()
    raw_distinct = db.get_name_identity_distinct()
    raw_distinct_names = {_norm(r.get('display_name')) for r in raw_distinct}
    raw_shared_forms = [
        r for r in db.get_name_surface_forms()
        if r.get('form_type') == 'shared_dynamic_spelling'
    ]

    # 1) Speaker/ordinary-word role policy suggestions.
    seen_speaker_ids: set[int] = set()
    for suggestion in report.get('speaker_suggestions') or ():
        # 跨语言同形词不能只根据通称样例向全项目推荐排除。
        if suggestion.get('suggested_mode') == 'auto':
            continue
        try:
            cid = int(suggestion['id'])
        except (KeyError, TypeError, ValueError):
            continue
        if cid in seen_speaker_ids or cid in raw_policy_ids:
            continue
        if suggestion.get('policy_paused') or suggestion.get('identity_paused'):
            continue
        seen_speaker_ids.add(cid)
        task = deepcopy(dict(suggestion))
        matched, total = _role_evidence_rows(
            rows, 'speaker_label_candidate', {cid}, primary_id=cid,
        )
        if require_row_evidence and total <= 0:
            continue
        display_name = str(task.get('display_name') or '').strip()
        key = f'role:policy:{cid}'
        items.append({
            'id': key,
            'key': key,
            'kind': 'role',
            'task_type': 'speaker_policy',
            'title': f'确认角色「{display_name or cid}」的正文关联策略',
            'character_id': cid,
            'display_name': display_name,
            'allowed_actions': ['set_policy'],
            'allowed_modes': list(POLICY_ADVICE_MODES),
            'evidence': _evidence_pack(task, matched, total, report_revision),
        })

    # 2) Unresolved duplicate-display-name groups. Paused/grouped/distinct groups
    # already contain a human identity decision and are never emitted for writes.
    for group in report.get('duplicate_groups') or ():
        if group.get('status') != 'suggested':
            continue
        if 'pending' in group and not group.get('pending'):
            continue
        if group.get('pending_rows') is not None and int(group.get('pending_rows') or 0) <= 0:
            continue
        raw_member_ids = [m.get('id') for m in (group.get('members') or ())]
        try:
            member_ids = sorted({int(mid) for mid in raw_member_ids})
        except (TypeError, ValueError):
            continue
        if len(member_ids) < 2:
            continue
        member_set = set(member_ids)
        display_name = str(group.get('display_name') or '').strip()
        if not display_name:
            continue
        if any(int(r['character_id']) in member_set or int(r['primary_id']) in member_set
               for r in raw_identity):
            continue
        if _norm(display_name) in raw_distinct_names:
            continue
        task = deepcopy(dict(group))
        try:
            primary_id = int(task.get('primary_id'))
        except (TypeError, ValueError):
            primary_id = member_ids[0]
        if primary_id not in member_set:
            primary_id = member_ids[0]
        task['primary_id'] = primary_id
        task['member_ids'] = list(member_ids)
        allowed = ['mark_distinct']
        if task.get('can_group'):
            allowed.insert(0, 'set_identity_group')
        matched, total = _role_evidence_rows(
            rows, 'duplicate_name', member_set,
        )
        if require_row_evidence and total <= 0:
            continue
        key = f"role:duplicates:{primary_id}:" + '-'.join(map(str, member_ids))
        items.append({
            'id': key,
            'key': key,
            'kind': 'role',
            'task_type': 'duplicate_names',
            'title': f'判断同名角色「{display_name}」是否为同一人物',
            'display_name': display_name,
            'primary_id': primary_id,
            'member_ids': list(member_ids),
            'can_group': bool(task.get('can_group')),
            'allowed_actions': allowed,
            'evidence': _evidence_pack(task, matched, total, report_revision),
        })

    # 3) Safe shared dynamic-name spelling suggestions.
    for group in report.get('shared_dynamic_groups') or ():
        if group.get('status') != 'suggested' or not group.get('can_confirm_spelling'):
            continue
        if 'pending' in group and not group.get('pending'):
            continue
        if group.get('pending_rows') is not None and int(group.get('pending_rows') or 0) <= 0:
            continue
        source_var = str(group.get('source_var') or '').strip()
        display_name = str(group.get('display_name') or '').strip()
        if not source_var or not display_name:
            continue
        try:
            primary_id = int(group.get('primary_id'))
            member_ids = sorted({int(m['id']) for m in (group.get('members') or ())})
        except (KeyError, TypeError, ValueError):
            continue
        if len(member_ids) < 2 or primary_id not in member_ids:
            continue
        spelling_norm = _norm(display_name)
        if any(_norm(sf.get('surface_form')) == spelling_norm for sf in raw_shared_forms):
            continue
        task = deepcopy(dict(group))
        task['member_ids'] = list(member_ids)
        matched, total = _role_evidence_rows(
            rows, 'shared_dynamic_name_ref', set(member_ids),
        )
        if require_row_evidence and total <= 0:
            continue
        key = f'role:dynamic:{source_var}'
        items.append({
            'id': key,
            'key': key,
            'kind': 'role',
            'task_type': 'shared_dynamic_spelling',
            'title': f'确认共享动态角色在正文中的拼写「{display_name}」',
            'source_var': source_var,
            'display_name': display_name,
            'primary_id': primary_id,
            'member_ids': list(member_ids),
            'allowed_actions': ['set_shared_dynamic_spelling'],
            'evidence': _evidence_pack(task, matched, total, report_revision),
        })

    return items


def _discovery_exclusions(db) -> set[str]:
    excluded = {_norm(r.get('norm_word')) for r in discovery_history(db)}
    excluded.update(_norm(r.get('norm_word')) for r in db.get_dismissed_discovery_words())
    return {word for word in excluded if word}


def _known_character_forms(characters: list[dict]) -> set[str]:
    forms: set[str] = set()
    for char in characters:
        display = _norm(char.get('display_name'))
        if display:
            forms.add(display)
        for alias in char.get('aliases') or ():
            norm = _norm(alias)
            if norm:
                forms.add(norm)
    return forms


def _discovery_row_state(row: dict) -> tuple:
    # 同批其他词的处理可能改变行指纹和候选列表，只固定原选行的文本与语言。
    return (_row_key(row), row.get('original'), row.get('raw') or '',
            (row.get('source_lang') or 'und').lower(), row.get('tl_language') or '')


def _discovery_rows_digest(rows: list[dict]) -> str:
    digest = hashlib.sha256()
    for row in rows:
        digest.update(json.dumps(_discovery_row_state(row), ensure_ascii=False).encode())
    return digest.hexdigest()


def _collect_discovery(db, rows: list[dict], characters: list[dict]) -> list[dict]:
    excluded = _discovery_exclusions(db)
    known_forms = _known_character_forms(characters)
    candidates = []
    for char in characters:
        if char.get('is_placeholder') or not char.get('id'):
            continue
        candidates.append({
            'id': int(char['id']),
            'display_name': str(char.get('display_name') or '').strip(),
            'variable': str(char.get('variable') or '').strip(),
            'cn_name': str(char.get('cn_name') or '').strip(),
            'aliases': [str(a) for a in (char.get('aliases') or ()) if str(a).strip()],
        })
    candidates.sort(key=lambda c: c['id'])
    # Keep validation and prompt candidates identical. Index once so a large
    # cast isn't copied for every discovered word.
    prefixes = {}
    if len(candidates) > MAX_ALIAS_CANDIDATES:
        for candidate in candidates:
            for form in (candidate['display_name'], candidate['variable'],
                         candidate['cn_name'], *candidate['aliases']):
                normalized = _norm(form)
                for size in range(1, min(4, len(normalized)) + 1):
                    bucket = prefixes.setdefault(normalized[:size], {})
                    if len(bucket) < MAX_ALIAS_CANDIDATES:
                        bucket[candidate['id']] = candidate

    def shortlist(norm):
        selected = {}
        for size in range(min(4, len(norm)), 0, -1):
            selected.update(prefixes.get(norm[:size], {}))
        for candidate in candidates[:MAX_ALIAS_CANDIDATES]:
            selected[candidate['id']] = candidate
        return deepcopy(list(selected.values())[:MAX_ALIAS_CANDIDATES])

    aggregates: dict[str, dict] = {}
    for row in rows:
        refs = row.get('discovery_refs') or ()
        if not refs:
            continue
        seen_in_row: set[str] = set()
        for raw_word in refs:
            word = _nfc(raw_word)
            norm = _norm(word)
            if not word or not norm or norm in excluded or norm in known_forms:
                continue
            entry = aggregates.get(norm)
            if entry is None:
                entry = {
                    'norm': norm,
                    'word': word,
                    'variants': Counter(),
                    'count': 0,
                    'row_count': 0,
                    'speakers': Counter(),
                    'files': set(),
                    'source_langs': Counter(),
                    'rows': [],
                    'row_keys': [],
                }
                aggregates[norm] = entry
            entry['variants'][word] += 1
            entry['count'] += 1
            if norm not in seen_in_row:
                seen_in_row.add(norm)
                entry['row_count'] += 1
                entry['row_keys'].append(_row_key(row))
                entry['rows'].append(row)
                speaker = str(row.get('speaker') or '').strip()
                if speaker:
                    entry['speakers'][speaker] += 1
                file_name = str(row.get('file') or '').strip()
                if file_name:
                    entry['files'].add(file_name)
                source_lang = str(row.get('source_lang') or '').strip()
                if source_lang:
                    entry['source_langs'][source_lang] += 1

    items: list[dict] = []
    for entry in aggregates.values():
        # Counter.most_common keeps first-seen order on ties; sorting by count
        # then NFC spelling makes the canonical form stable for normal inputs.
        variants = sorted(entry['variants'].items(), key=lambda kv: (-kv[1], kv[0]))
        canonical_word = variants[0][0]
        langs = sorted(entry['source_langs'].items(), key=lambda kv: (-kv[1], kv[0]))
        source_lang = langs[0][0] if langs else 'und'
        all_rows = entry['rows']
        evidence_rows = [_snapshot_row(row) for row in all_rows[:MAX_EVIDENCE_ROWS]]
        norm = entry['norm']
        key = f'discovery:{norm}'
        items.append({
            'id': key,
            'key': key,
            'kind': 'discovery',
            'task_type': 'unknown_name',
            'title': f'判断疑似新名「{canonical_word}」的类型与去向',
            'word': canonical_word,
            'norm': norm,
            'source_lang': source_lang,
            'allowed_actions': list(DISCOVERY_ACTIONS),
            'candidates': shortlist(norm),
            'variants': [word for word, _ in variants],
            'count': int(entry['count']),
            'row_count': int(entry['row_count']),
            'speakers': dict(sorted(entry['speakers'].items(), key=lambda kv: (-kv[1], kv[0]))),
            'files': sorted(entry['files']),
            'evidence': {
                'source': 'review_index',
                'word': canonical_word,
                'norm': norm,
                'variants': {word: count for word, count in variants},
                'count': int(entry['count']),
                'row_count': int(entry['row_count']),
                'speakers': dict(sorted(entry['speakers'].items(), key=lambda kv: (-kv[1], kv[0]))),
                'files': sorted(entry['files']),
                'source_lang': source_lang,
                'source_langs': dict(langs),
                'rows': evidence_rows,
                'row_keys': list(entry['row_keys']),
                'rows_digest': _discovery_rows_digest(all_rows),
                'evidence_truncated': len(all_rows) > len(evidence_rows),
            },
        })
    items.sort(key=lambda item: (-item['row_count'], -item['count'], item['word'].casefold(), item['word']))
    return items


def collect(db, workspace: str, rows) -> list[dict]:
    """Collect scoped role-policy tasks and suspected new names as JSON-safe dicts."""
    if not isinstance(workspace, str) or workspace not in WORKSPACES:
        raise ValueError('workspace 必须是 project、role、discovery 或 occurrence')
    rows_list = list(rows or ())
    for index, row in enumerate(rows_list):
        if not isinstance(row, dict):
            raise ValueError(f'rows[{index}] 必须是 review_index 行字典')

    include_role = workspace in ('project', 'role', 'occurrence')
    include_discovery = workspace in ('project', 'discovery', 'occurrence')
    result: list[dict] = []

    if include_role:
        report = build_role_report(db)
        result.extend(_collect_roles(
            db, rows_list, report, require_row_evidence=workspace == 'occurrence',
        ))
    if include_discovery:
        characters = db.get_characters()
        result.extend(_collect_discovery(db, rows_list, characters))
    return result


# ---------------------------------------------------------------------------
# Model analysis
# ---------------------------------------------------------------------------


def _shrink(value: Any, *, depth: int = 0, str_limit: int = 520, item_limit: int = 10) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        if len(value) <= str_limit:
            return value
        return value[:str_limit] + '…'
    if depth >= 4:
        return None
    if isinstance(value, dict):
        result = {}
        for index, (key, item) in enumerate(value.items()):
            if index >= 48:
                break
            if ((isinstance(key, str) and key.startswith('_'))
                    or key in ('fingerprint', 'evidence', 'samples', 'spoken_samples')):
                continue
            result[str(key)] = _shrink(item, depth=depth + 1, str_limit=str_limit, item_limit=item_limit)
        return result
    if isinstance(value, (list, tuple, set)):
        values = list(value)
        return [_shrink(item, depth=depth + 1, str_limit=str_limit, item_limit=item_limit)
                for item in values[:item_limit]]
    return _shrink(str(value), depth=depth, str_limit=str_limit, item_limit=item_limit)


def _compact_rows(rows: list[dict], *, str_limit: int, limit: int) -> list[dict]:
    compact = []
    for row in rows[:limit]:
        compact.append({
            'key': _row_key(row),
            'kind': row.get('kind'),
            'id': row.get('id'),
            'file': row.get('file'),
            'line': row.get('line'),
            'label': row.get('label'),
            'speaker': row.get('speaker'),
            'original': _shrink(row.get('original'), str_limit=str_limit),
            'raw': _shrink(row.get('raw'), str_limit=str_limit),
            'source_lang': row.get('source_lang'),
            'reason_codes': _shrink(row.get('reason_codes') or [], str_limit=80, item_limit=12),
            'role_unresolved_spans': _shrink(row.get('role_unresolved_spans') or [],
                                              str_limit=160, item_limit=8),
        })
    return compact


def _role_model_task(task_type: str, task: dict) -> dict:
    """Whitelist report metadata for the model and drop unrelated example sentences."""
    if task_type == 'speaker_policy':
        fields = (
            'id', 'variable', 'display_name', 'cn_name', 'keep_original', 'effective_name',
            'is_dynamic', 'dynamic_source_var', 'has_hidden_state', 'has_player_input',
            'aliases', 'lines_count', 'is_anonymous', 'mention_rows', 'case_counts',
            'policy_mode', 'suggested_mode', 'suggest_reason', 'pending_rows',
        )
        return {key: deepcopy(task[key]) for key in fields if key in task}
    if task_type == 'duplicate_names':
        result = {
            key: deepcopy(task[key])
            for key in ('display_name', 'status', 'primary_id', 'can_group', 'block_reasons',
                        'impact_rows', 'pending_rows', 'pending')
            if key in task
        }
        result['members'] = [
            {key: deepcopy(member[key]) for key in (
                'id', 'variable', 'display_name', 'cn_name', 'keep_original', 'effective_name',
                'is_dynamic', 'aliases', 'lines_count', 'policy_mode',
            ) if key in member}
            for member in (task.get('members') or ()) if isinstance(member, dict)
        ]
        return result
    result = {
        key: deepcopy(task[key])
        for key in ('source_var', 'display_name', 'status', 'primary_id',
                    'can_confirm_spelling', 'allowed_actions', 'block_reasons',
                    'has_hidden_state', 'has_player_input', 'impact_rows',
                    'pending_rows', 'pending')
        if key in task
    }
    result['members'] = [
        {key: deepcopy(member[key]) for key in (
            'id', 'variable', 'display_name', 'cn_name', 'keep_original',
            'lines_count', 'def_file', 'def_line',
        ) if key in member}
        for member in (task.get('members') or ()) if isinstance(member, dict)
    ]
    return result


def _model_view(item: dict, *, str_limit: int, row_limit: int) -> dict:
    view = {
        'key': item['key'],
        'kind': item['kind'],
        'task_type': item['task_type'],
        'allowed_actions': list(item['allowed_actions']),
    }
    evidence = item.get('evidence') or {}
    if item['kind'] == 'role':
        if item.get('allowed_modes'):
            view['allowed_modes'] = list(item['allowed_modes'])
        view['task'] = _shrink(
            _role_model_task(item['task_type'], evidence.get('task') or {}),
            str_limit=str_limit, item_limit=8,
        )
        view['evidence_rows'] = _compact_rows(evidence.get('rows') or [],
                                               str_limit=str_limit, limit=row_limit)
        view['evidence_row_count'] = evidence.get('row_count', 0)
    else:
        for key in ('word', 'norm', 'source_lang', 'variants', 'count', 'row_count',
                    'speakers', 'files', 'candidates'):
            if key in item:
                view[key] = _shrink(item[key], str_limit=str_limit, item_limit=20)
        view['evidence_rows'] = _compact_rows(evidence.get('rows') or [],
                                               str_limit=str_limit, limit=row_limit)
    return view


def _model_json(item: dict) -> str:
    attempts = ((520, MAX_EVIDENCE_ROWS), (320, 4), (180, 2), (90, 1))
    best = None
    for str_limit, row_limit in attempts:
        text = json.dumps(_model_view(item, str_limit=str_limit, row_limit=row_limit),
                          ensure_ascii=False, separators=(',', ':'))
        best = text
        if len(text) <= MAX_ITEM_MODEL_CHARS:
            return text
    return best or '{}'


def _validate_collected_item(item: Any, index: int) -> dict:
    if not isinstance(item, dict):
        raise ValueError(f'items[{index}] 必须是字典')
    key = item.get('key')
    item_id = item.get('id', key)
    if not isinstance(key, str) or not key or not isinstance(item_id, str) or item_id != key:
        raise ValueError(f'items[{index}] 缺少一致的 id/key')
    kind = item.get('kind')
    task_type = item.get('task_type')
    if kind not in ('role', 'discovery'):
        raise ValueError(f'items[{index}] 的 kind 无效')
    allowed = item.get('allowed_actions')
    if not isinstance(allowed, (list, tuple)) or not allowed:
        raise ValueError(f'items[{index}] 缺少 allowed_actions')
    if any(not isinstance(action, str) or action not in ALL_ACTIONS for action in allowed):
        raise ValueError(f'items[{index}] 包含未知动作')
    if len(set(allowed)) != len(allowed):
        raise ValueError(f'items[{index}] 的 allowed_actions 重复')
    if kind == 'role':
        if task_type not in ROLE_TASK_ACTIONS:
            raise ValueError(f'items[{index}] 的角色 task_type 无效')
        expected = ROLE_TASK_ACTIONS[task_type]
    else:
        if task_type != 'unknown_name':
            raise ValueError(f'items[{index}] 的新名 task_type 无效')
        expected = frozenset(DISCOVERY_ACTIONS)
    if not set(allowed) <= expected:
        raise ValueError(f'items[{index}] 的 allowed_actions 与任务类型不符')
    evidence = item.get('evidence')
    if not isinstance(evidence, dict):
        raise ValueError(f'items[{index}] 缺少 evidence')
    if kind == 'role':
        task = evidence.get('task')
        if not isinstance(task, dict):
            raise ValueError(f'items[{index}] 缺少角色报告证据')
        if task_type == 'speaker_policy':
            if 'set_policy' not in allowed:
                raise ValueError(f'items[{index}] 缺少 set_policy')
            modes = item.get('allowed_modes') or list(POLICY_ADVICE_MODES)
            if (not isinstance(modes, (list, tuple)) or not modes
                    or any(mode not in POLICY_ADVICE_MODES for mode in modes)):
                raise ValueError(f'items[{index}] 的 allowed_modes 无效')
        elif task_type == 'duplicate_names':
            members = task.get('members')
            if not isinstance(members, list) or len(members) < 2:
                raise ValueError(f'items[{index}] 缺少同名组成员证据')
        elif task_type == 'shared_dynamic_spelling':
            if 'set_shared_dynamic_spelling' not in allowed:
                raise ValueError(f'items[{index}] 缺少共享动态拼写动作')
            if not str(task.get('display_name') or '').strip():
                raise ValueError(f'items[{index}] 缺少共享动态拼写证据')
    else:
        word = item.get('word')
        norm = item.get('norm')
        if not isinstance(word, str) or not word.strip() or not isinstance(norm, str) or not norm:
            raise ValueError(f'items[{index}] 缺少疑似新名词形')
        if _norm(word) != _norm(norm):
            raise ValueError(f'items[{index}] 的词形与规范形式不一致')
    return item


def _make_batches(items: list[dict]) -> list[list[tuple[dict, str]]]:
    batches: list[list[tuple[dict, str]]] = []
    current: list[tuple[dict, str]] = []
    current_chars = 0
    for item in items:
        rendered = _model_json(item)
        cost = len(rendered)
        # Avoid mixing the policy-only mode field into identity decisions.
        if current and (current[0][0]['task_type'] != item['task_type']
                        or len(current) >= MAX_BATCH_ITEMS
                        or current_chars + cost > MAX_BATCH_CHARS):
            batches.append(current)
            current = []
            current_chars = 0
        current.append((item, rendered))
        current_chars += cost
    if current:
        batches.append(current)
    return batches


def _batch_prompt(batch: list[tuple[dict, str]]) -> str:
    batch_json = '[' + ','.join(rendered for _, rendered in batch) + ']'
    return prompt_store.render('name_advice.batch', items_json=batch_json)


def _output_skeleton(item: dict) -> dict:
    """One likely-answer shape used only for output-token estimation."""
    if item['kind'] == 'discovery':
        if 'add_alias' in item['allowed_actions'] and item.get('candidates'):
            return {
                'key': item['key'], 'action': 'add_alias', 'confidence': 'high',
                'reason': '依据上下文判断为现有角色的别名',
                'character_id': item['candidates'][0]['id'],
            }
        return {'key': item['key'], 'action': item['allowed_actions'][0],
                'confidence': 'high', 'reason': '依据上下文判断词条类型与去向'}
    if item['task_type'] == 'speaker_policy':
        return {'key': item['key'], 'action': 'set_policy', 'confidence': 'high',
                'reason': '依据正文中的称呼和专名用法判断角色策略', 'mode': 'speaker_only'}
    if item['task_type'] == 'duplicate_names':
        return {'key': item['key'], 'action': item['allowed_actions'][-1],
                'confidence': 'high', 'reason': '依据角色资料与上下文判断同名角色身份'}
    return {'key': item['key'], 'action': 'set_shared_dynamic_spelling',
            'confidence': 'high', 'reason': '依据动态角色资料判断是否共用该正文拼写'}


def estimate_advice_tokens(items) -> dict:
    """Estimate input/output tokens and requests using the exact analyze batching."""
    materialized = list(items or ())
    if not materialized:
        return {'input': 0, 'output': 0, 'requests': 0}
    validated = [_validate_collected_item(item, index) for index, item in enumerate(materialized)]
    batches = _make_batches(validated)
    system = get_analysis_system_prompt()
    input_tokens = 0
    output_tokens = 0
    for batch in batches:
        prompt = _batch_prompt(batch)
        input_tokens += estimate_messages_tokens([
            {'role': 'system', 'content': system},
            {'role': 'user', 'content': prompt},
        ])
        # Estimate response JSON using the same conditional fields the strict
        # validator requires, rather than counting input characters.
        expected = json.dumps([_output_skeleton(item) for item, _ in batch],
                              ensure_ascii=False, separators=(',', ':'))
        output_tokens += count_tokens(expected) + len(batch) * 2
    return {'input': input_tokens, 'output': output_tokens, 'requests': len(batches)}


def _strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'模型 JSON 对象存在重复字段：{key}')
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f'模型 JSON 不允许非标准常量：{value}')


def _parse_model_json(response: Any) -> list:
    if not isinstance(response, str) or not response.strip():
        raise ValueError('模型返回为空或不是字符串')
    try:
        payload = json.loads(response.strip(), object_pairs_hook=_strict_object,
                             parse_constant=_reject_constant)
    except (ValueError, TypeError) as exc:
        raise ValueError(f'模型建议不是严格 JSON：{exc}') from exc
    if not isinstance(payload, list):
        raise ValueError('模型建议顶层必须是 JSON 数组')
    return payload


def _validate_answer(entry: Any, item: dict) -> dict:
    if not isinstance(entry, dict):
        raise ValueError('模型建议数组元素必须是对象')
    action = entry.get('action')
    if not isinstance(action, str) or action not in item['allowed_actions']:
        raise ValueError(f"{item['key']} 返回了未允许的 action")
    confidence = entry.get('confidence')
    if not isinstance(confidence, str) or confidence not in CONFIDENCE_LEVELS:
        raise ValueError(f"{item['key']} 返回了非法 confidence")
    reason = entry.get('reason')
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError(f"{item['key']} 缺少非空 reason")
    reason = reason.strip()
    if len(reason) > MAX_REASON_CHARS:
        raise ValueError(f"{item['key']} 的 reason 过长")

    expected_keys = {'key', 'action', 'confidence', 'reason'}
    answer = {'key': item['key'], 'action': action, 'confidence': confidence, 'reason': reason}
    if action == 'set_policy':
        expected_keys.add('mode')
        mode = entry.get('mode')
        allowed_modes = item.get('allowed_modes') or list(POLICY_ADVICE_MODES)
        if not isinstance(mode, str) or mode not in allowed_modes:
            raise ValueError(f"{item['key']} 返回了非法 set_policy mode")
        answer['mode'] = mode
    elif action == 'add_alias':
        expected_keys.add('character_id')
        cid = entry.get('character_id')
        # Some providers quote integer IDs. Accept only exact decimal IDs;
        # bool, floats, names and IDs outside this item's prompt stay invalid.
        if isinstance(cid, str) and cid.isascii() and cid.isdecimal() and len(cid) <= 19:
            cid = int(cid)
        if type(cid) is not int or cid <= 0:
            raise ValueError(f"{item['key']} 模型未提供有效的别名角色编号")
        candidate_ids = {int(c['id']) for c in (item.get('candidates') or ())
                         if isinstance(c, dict) and type(c.get('id')) is int}
        if cid not in candidate_ids:
            raise ValueError(f"{item['key']} 模型指定的别名角色不在候选中")
        answer['character_id'] = cid
    # Some structured-output providers emit mode on every item in mixed
    # batches. It cannot select policy or identity for a duplicate group.
    if action in ('mark_distinct', 'set_identity_group') and 'mode' in entry:
        entry = {k: v for k, v in entry.items() if k != 'mode'}
    if set(entry) != expected_keys:
        missing = sorted(expected_keys - set(entry))
        extra = sorted(set(entry) - expected_keys)
        raise ValueError(f"{item['key']} 字段不符合动作结构（缺少 {missing}，多出 {extra}）")
    return answer


def _validate_batch_response(payload, batch, errors=None) -> dict[str, dict]:
    """Match by key only. Ambiguous keys never reach the write path."""
    grouped = {item['key']: [] for item, _ in batch}
    for entry in payload:
        key = entry.get('key') if isinstance(entry, dict) else None
        if not isinstance(key, str) or key not in grouped:
            if errors is None:
                raise ValueError('模型建议包含未知 key')
            continue
        grouped[key].append(entry)
    answers = {}
    for item, _ in batch:
        key = item['key']
        entries = grouped[key]
        try:
            if len(entries) != 1:
                raise ValueError('模型重复返回同一项' if entries else '模型未返回此项')
            answers[key] = _validate_answer(entries[0], item)
        except ValueError as exc:
            if errors is None:
                raise
            errors[key] = str(exc).removeprefix(key + ' ')
    return answers


def _member_ids_from_task(task: dict) -> list[int]:
    raw_members = task.get('members')
    if isinstance(raw_members, list) and raw_members:
        ids = []
        for member in raw_members:
            if not isinstance(member, dict):
                raise ValueError('角色报告成员证据无效')
            ids.append(_plain_int(member.get('id'), '成员 id'))
        return sorted(set(ids))
    raw_ids = task.get('member_ids')
    if not isinstance(raw_ids, list):
        raise ValueError('角色报告缺少成员 id')
    return sorted({_plain_int(cid, '成员 id') for cid in raw_ids})


def _payload_for(item: dict, answer: dict) -> dict:
    action = answer['action']
    evidence = item['evidence']
    if item['kind'] == 'role':
        task = evidence.get('task') or {}
        if action == 'set_policy':
            cid = _plain_int(task.get('id'), '角色 id')
            if 'character_id' in item and item['character_id'] != cid:
                raise ValueError('角色证据 id 与任务不一致')
            return {'op': 'set_policy', 'character_id': cid, 'mode': answer['mode']}
        if action in ('set_identity_group', 'mark_distinct'):
            member_ids = _member_ids_from_task(task)
            if len(member_ids) < 2:
                raise ValueError('同名组至少需要两名成员')
            if action == 'set_identity_group':
                primary_id = _plain_int(task.get('primary_id'), '主角色 id')
                if primary_id not in member_ids:
                    raise ValueError('主角色不在同名组成员中')
                if not task.get('can_group'):
                    raise ValueError('角色报告不允许将该同名组确认成同一人物')
                return {'op': 'set_identity_group', 'primary_id': primary_id,
                        'member_ids': member_ids}
            display_name = str(task.get('display_name') or '').strip()
            if not display_name:
                raise ValueError('同名组缺少显示名')
            return {'op': 'mark_distinct', 'display_name': display_name,
                    'member_ids': member_ids}
        if action == 'set_shared_dynamic_spelling':
            primary_id = _plain_int(task.get('primary_id'), '主角色 id')
            member_ids = _member_ids_from_task(task)
            if primary_id not in member_ids:
                raise ValueError('主角色不在共享动态组中')
            display_name = str(task.get('display_name') or '').strip()
            if not display_name:
                raise ValueError('共享动态组缺少拼写')
            return {'op': 'set_shared_dynamic_spelling', 'primary_id': primary_id,
                    'surface_form': display_name}
        raise ValueError(f'角色任务不支持动作：{action}')

    word = item.get('word')
    if not isinstance(word, str) or not word.strip():
        raise ValueError('疑似新名条目缺少 word')
    if action == 'add_alias':
        cid = _plain_int(answer.get('character_id'), '角色 id')
        lang = normalize_bcp47(item.get('source_lang') or evidence.get('source_lang') or 'und')
        return {'character_id': cid, 'surface_form': word, 'lang': lang,
                'form_type': 'alias', 'auto_link': True}
    if action in ('add_character', 'to_glossary', 'dismiss'):
        return {'word': word}
    raise ValueError(f'新名任务不支持动作：{action}')


def _check_cancelled(job) -> None:
    if job is not None:
        checker = getattr(job, 'check_cancelled', None)
        if callable(checker):
            checker()


def analyze(translator, items, job, *, errors: dict[str, str] | None = None) -> list[dict]:
    """Classify collected advice items with the real configured model in batches."""
    materialized = list(items or ())
    if not materialized:
        return []
    validated = [_validate_collected_item(item, index) for index, item in enumerate(materialized)]
    by_key = {item['key']: item for item in validated}
    answers: dict[str, dict] = {}
    analyze_text = getattr(translator, 'analyze_text', None)
    if not callable(analyze_text):
        raise ValueError('translator 缺少 analyze_text')

    progress = getattr(job, 'emit_progress', None)
    done = 0
    batches = _make_batches(validated)
    labels = {'speaker_policy': '角色与称呼', 'duplicate_names': '重名角色',
              'shared_dynamic_spelling': '共用动态名称', 'unknown_name': '疑似新名'}
    for index, batch in enumerate(batches, 1):
        label = labels.get(batch[0][0]['task_type'], '角色与疑似新名')
        stage = f'正在审查{label}（第 {index}/{len(batches)} 批，已完成 {done}/{len(validated)} 项）'
        if callable(getattr(job, 'emit_stage', None)):
            job.emit_stage(stage)
        elif callable(progress):
            progress(done / len(validated), stage)
        _check_cancelled(job)
        prompt = _batch_prompt(batch)
        if hasattr(type(translator), 'analyze_review_batch'):
            response = translator.analyze_review_batch(
                [item['key'] for item, _ in batch], prompt, temperature=0, task_type='name_advice')
        else:
            response = analyze_text(prompt, temperature=0, task_type='name_advice')
        _check_cancelled(job)
        try:
            parsed = _parse_model_json(response)
        except ValueError:
            if errors is None:
                raise
            errors.update((item['key'], '本批模型响应格式无效，未应用') for item, _ in batch)
        else:
            answers.update(_validate_batch_response(parsed, batch, errors))
        done += len(batch)
        if callable(progress):
            progress(done / len(validated), f'角色与疑似新名审查... ({done}/{len(validated)})')

    outputs: list[dict] = []
    for original in validated:
        if original['key'] not in answers:
            continue
        answer = answers[original['key']]
        payload = _payload_for(original, answer)
        output = deepcopy(original)
        output.update({
            'action': answer['action'],
            'confidence': answer['confidence'],
            'reason': answer['reason'],
            'payload': payload,
            'applicable': answer['confidence'] in ('high', 'medium'),
        })
        outputs.append(output)
    return outputs


# ---------------------------------------------------------------------------
# Advice application
# ---------------------------------------------------------------------------


def _require_exact_keys(mapping: dict, expected: set[str], label: str) -> None:
    if set(mapping) != expected:
        raise ValueError(f'{label} 字段无效：需要 {sorted(expected)}')


def _validate_word_value(word: Any) -> str:
    if not isinstance(word, str):
        raise ValueError('词条必须是字符串')
    clean = word.strip()
    if (not clean or clean != word or len(clean) > 100 or RESERVED.search(clean)
            or any(ch in clean for ch in '[]{}\r\n')):
        raise ValueError('词条为空、过长或包含保留字符')
    return clean


def _validate_advice_envelope(item: Any) -> dict:
    if not isinstance(item, dict):
        raise ValueError('建议项必须是字典')
    confidence = item.get('confidence')
    if confidence not in CONFIDENCE_LEVELS:
        raise ValueError('建议 confidence 无效')
    if confidence == 'low':
        raise ValueError('低置信建议仅供查看，不能自动应用')
    if 'applicable' in item and item.get('applicable') is not True:
        raise ValueError('该建议标记为不可应用')
    reason = item.get('reason')
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError('建议缺少非空 reason')
    action = item.get('action')
    if not isinstance(action, str) or action not in ALL_ACTIONS:
        raise ValueError('建议 action 无效')
    kind = item.get('kind')
    task_type = item.get('task_type')
    evidence = item.get('evidence')
    payload = item.get('payload')
    if kind not in ('role', 'discovery') or not isinstance(task_type, str):
        raise ValueError('建议缺少有效 kind/task_type')
    if not isinstance(evidence, dict) or not isinstance(payload, dict):
        raise ValueError('建议缺少 evidence 或 payload')
    if action == 'set_policy':
        if kind != 'role' or task_type != 'speaker_policy':
            raise ValueError('set_policy 只能应用于角色正文策略待办')
    elif action in ('set_identity_group', 'mark_distinct'):
        if kind != 'role' or task_type != 'duplicate_names':
            raise ValueError('同名组动作与任务类型不匹配')
    elif action == 'set_shared_dynamic_spelling':
        if kind != 'role' or task_type != 'shared_dynamic_spelling':
            raise ValueError('共享动态拼写动作与任务类型不匹配')
    elif kind != 'discovery' or task_type != 'unknown_name':
        raise ValueError('新名动作只能应用于 unknown_name 待办')
    return item


def _advice_result(action: str, *, applied: bool, kind: str, result: Any) -> dict:
    return {'ok': True, 'applied': applied, 'kind': kind, 'action': action, 'result': result}


def _role_task_from_evidence(item: dict) -> dict:
    task = item['evidence'].get('task')
    if not isinstance(task, dict):
        raise ValueError('角色建议缺少原始角色报告证据')
    return task


def _same_int_set(left, right) -> bool:
    try:
        return {int(x) for x in left} == {int(x) for x in right}
    except (TypeError, ValueError):
        return False


def _apply_policy_advice(db, item: dict) -> dict:
    payload = item['payload']
    _require_exact_keys(payload, {'op', 'character_id', 'mode'}, 'set_policy payload')
    if payload['op'] != 'set_policy':
        raise ValueError('payload.op 与 action 不一致')
    cid = _plain_int(payload.get('character_id'), '角色 id')
    mode = payload.get('mode')
    if mode not in POLICY_ADVICE_MODES:
        raise ValueError('角色策略 mode 无效')
    task = _role_task_from_evidence(item)
    if _plain_int(task.get('id'), '证据角色 id') != cid:
        raise ValueError('payload 角色 id 与原始证据不一致')
    display_name = str(task.get('display_name') or '').strip()
    if item.get('display_name') is not None and item.get('display_name') != display_name:
        raise ValueError('建议显示名与原始证据不一致')

    lock = getattr(db, '_lock', None)
    guard = lock if lock is not None else nullcontext()
    with guard:
        characters = db.get_characters()
        by_id = {int(c['id']): c for c in characters if c.get('id')}
        char = by_id.get(cid)
        if not char or char.get('is_placeholder') or not str(char.get('display_name') or '').strip():
            raise ValueError('目标角色不存在、为占位符或缺少显示名')
        if (char.get('display_name') or '').strip() != display_name:
            raise ValueError('角色身份已变化，请重新收集建议')
        raw_policies = db.get_name_mention_policies()
        raw_by_id = {int(r['character_id']): r for r in raw_policies}
        if cid in raw_by_id:
            raise ValueError('该角色已有策略记录，不能自动覆盖人工决定')
        raw_identity = db.get_name_identity_members()
        if any(int(r['character_id']) == cid or int(r['primary_id']) == cid for r in raw_identity):
            raise ValueError('该角色已属于人工同名组记录，不能自动变更策略')
        validation = validate_policies(
            characters, raw_policies, raw_identity,
            db.get_name_identity_distinct(),
        )
        primary = validation['active_identity_map'].get(cid)
        target_ids = set(validation['active_groups'].get(primary, ())) if primary else {cid}
        if target_ids & set(raw_by_id):
            raise ValueError('同组角色已有策略记录，不能自动覆盖人工决定')
        report = build_role_report(db)
        still_suggested = any(
            int(s['id']) == cid and not s.get('policy_paused') and not s.get('identity_paused')
            for s in report.get('speaker_suggestions') or ()
        )
        if not still_suggested:
            raise ValueError('角色报告状态已变化，请重新收集建议')
        _ensure_role_evidence_current(db, item, 'speaker_label_candidate', {cid})
        operations = [dict(payload)]
        preview = preview_policy_changes(db, operations)
        if preview.get('conflicts') or not preview.get('can_apply'):
            detail = '；'.join(preview.get('conflicts') or ()) or '预览未通过'
            raise ValueError(f'角色策略无法应用：{detail}')
        result = apply_policy_changes(db, operations, preview['digest'])
    return _advice_result('set_policy', applied=True, kind='role', result=result)


def _find_report_group(report: dict, key: str, display_name: str, member_ids: set[int]) -> dict | None:
    for group in report.get(key) or ():
        if str(group.get('display_name') or '').strip() != display_name:
            continue
        try:
            ids = {int(m['id']) for m in (group.get('members') or ())}
        except (KeyError, TypeError, ValueError):
            continue
        if ids == member_ids:
            return group
    return None


def _apply_identity_advice(db, item: dict) -> dict:
    action = item['action']
    payload = item['payload']
    if action == 'set_identity_group':
        _require_exact_keys(payload, {'op', 'primary_id', 'member_ids'}, 'set_identity_group payload')
        if payload['op'] != action:
            raise ValueError('payload.op 与 action 不一致')
        primary_id = _plain_int(payload.get('primary_id'), '主角色 id')
        member_ids = sorted({_plain_int(cid, '成员 id') for cid in payload.get('member_ids') or ()})
        if len(member_ids) < 2 or primary_id not in member_ids:
            raise ValueError('同名组主角色或成员无效')
        display_name = str((_role_task_from_evidence(item)).get('display_name') or '').strip()
        if _plain_int(_role_task_from_evidence(item).get('primary_id'), '证据主角色 id') != primary_id:
            raise ValueError('payload 主角色与原始证据不一致')
        if not _same_int_set(_member_ids_from_task(_role_task_from_evidence(item)), member_ids):
            raise ValueError('payload 成员与原始证据不一致')
        if not _role_task_from_evidence(item).get('can_group'):
            raise ValueError('原始证据不允许确认该同名组')
    else:
        _require_exact_keys(payload, {'op', 'display_name', 'member_ids'}, 'mark_distinct payload')
        if payload['op'] != action:
            raise ValueError('payload.op 与 action 不一致')
        display_name = str(payload.get('display_name') or '').strip()
        if not display_name:
            raise ValueError('mark_distinct 缺少显示名')
        raw_ids = payload.get('member_ids')
        if not isinstance(raw_ids, list) or not raw_ids:
            raise ValueError('mark_distinct 缺少成员列表')
        member_ids = sorted({_plain_int(cid, '成员 id') for cid in raw_ids})
        if len(member_ids) < 2:
            raise ValueError('标记不同人至少需要两个角色')
        task = _role_task_from_evidence(item)
        if str(task.get('display_name') or '').strip() != display_name:
            raise ValueError('payload 显示名与原始证据不一致')
        if not _same_int_set(_member_ids_from_task(task), member_ids):
            raise ValueError('payload 成员与原始证据不一致')

    lock = getattr(db, '_lock', None)
    guard = lock if lock is not None else nullcontext()
    with guard:
        characters = db.get_characters()
        by_id = {int(c['id']): c for c in characters if c.get('id')}
        if any(cid not in by_id or by_id[cid].get('is_placeholder') for cid in member_ids):
            raise ValueError('同名组成员已变化，请重新收集建议')
        if any(str(by_id[cid].get('display_name') or '').strip() != display_name for cid in member_ids):
            raise ValueError('同名组成员显示名已变化，请重新收集建议')
        if any(str(by_id[cid].get('display_name') or '').strip() == display_name
               for cid in by_id if cid not in member_ids):
            raise ValueError('同名组成员集合已变化，请重新收集建议')

        raw_identity = db.get_name_identity_members()
        raw_distinct = db.get_name_identity_distinct()
        involved_identity = [r for r in raw_identity
                             if int(r['character_id']) in member_ids or int(r['primary_id']) in member_ids]
        raw_distinct_row = next((r for r in raw_distinct
                                 if _norm(r.get('display_name')) == _norm(display_name)), None)
        validation = validate_policies(
            characters, db.get_name_mention_policies(), raw_identity, raw_distinct,
        )
        if action == 'set_identity_group':
            if raw_distinct_row is not None:
                raise ValueError('同名组已有“不同人”记录，不能自动覆盖人工决定')
            exact_group = bool(involved_identity) and all(
                int(r['primary_id']) == primary_id and int(r['character_id']) in member_ids
                for r in involved_identity
            ) and {int(r['character_id']) for r in involved_identity} == set(member_ids)
            if exact_group:
                return _advice_result(action, applied=False, kind='role',
                                      result={'status': 'already_present'})
            if involved_identity:
                raise ValueError('同名组已有身份记录，不能自动覆盖人工决定')
        else:
            if raw_distinct_row is not None:
                if display_name in validation['active_distinct_names'] and set(member_ids) == {
                    int(cid) for cid, char in by_id.items()
                    if (char.get('display_name') or '').strip() == display_name
                }:
                    return _advice_result(action, applied=False, kind='role',
                                          result={'status': 'already_present'})
                raise ValueError('该同名组已有“不同人”记录，不能自动覆盖人工决定')
            if involved_identity:
                raise ValueError('同名组已有身份记录，不能自动覆盖人工决定')

        report = build_role_report(db)
        current = _find_report_group(report, 'duplicate_groups', display_name, set(member_ids))
        if current is None or current.get('status') != 'suggested':
            raise ValueError('同名组状态已变化，请重新收集建议')
        if action == 'set_identity_group' and not current.get('can_group'):
            raise ValueError('当前角色资料不允许确认该同名组')
        _ensure_role_evidence_current(db, item, 'duplicate_name', set(member_ids))
        operations = [dict(payload)]
        preview = preview_policy_changes(db, operations)
        if preview.get('conflicts') or not preview.get('can_apply'):
            detail = '；'.join(preview.get('conflicts') or ()) or '预览未通过'
            raise ValueError(f'同名组建议无法应用：{detail}')
        result = apply_policy_changes(db, operations, preview['digest'])
    return _advice_result(action, applied=True, kind='role', result=result)


def _apply_shared_dynamic_advice(db, item: dict) -> dict:
    payload = item['payload']
    _require_exact_keys(payload, {'op', 'primary_id', 'surface_form'}, 'set_shared_dynamic_spelling payload')
    if payload['op'] != 'set_shared_dynamic_spelling':
        raise ValueError('payload.op 与 action 不一致')
    primary_id = _plain_int(payload.get('primary_id'), '主角色 id')
    spelling = str(payload.get('surface_form') or '').strip()
    if not spelling:
        raise ValueError('共享动态拼写不能为空')
    task = _role_task_from_evidence(item)
    if _plain_int(task.get('primary_id'), '证据主角色 id') != primary_id:
        raise ValueError('payload 主角色与原始证据不一致')
    if str(task.get('display_name') or '').strip() != spelling:
        raise ValueError('payload 拼写与原始证据不一致')
    source_var = str(task.get('source_var') or '').strip()
    if not source_var:
        raise ValueError('原始证据缺少共享动态变量')

    lock = getattr(db, '_lock', None)
    guard = lock if lock is not None else nullcontext()
    with guard:
        forms = db.get_name_surface_forms()
        same = [sf for sf in forms
                if _norm(sf.get('surface_form')) == _norm(spelling)]
        shared_same = [sf for sf in same if sf.get('form_type') == 'shared_dynamic_spelling']
        if shared_same:
            exact = any(int(sf.get('character_id') or 0) == primary_id and bool(sf.get('auto_link'))
                        for sf in shared_same)
            if exact:
                return _advice_result('set_shared_dynamic_spelling', applied=False, kind='role',
                                      result={'status': 'already_present'})
            raise ValueError('该动态拼写已有其他确认记录，不能自动覆盖人工决定')
        if same:
            raise ValueError('该拼写已有表面形式/别名记录，不能自动覆盖人工决定')

        report = build_role_report(db)
        current = next((g for g in report.get('shared_dynamic_groups') or ()
                        if str(g.get('source_var') or '').strip() == source_var),
                       None)
        if current is None or current.get('status') != 'suggested' or not current.get('can_confirm_spelling'):
            raise ValueError('共享动态角色组状态已变化，请重新收集建议')
        if str(current.get('display_name') or '').strip() != spelling:
            raise ValueError('共享动态拼写已变化，请重新收集建议')
        try:
            current_ids = {int(m['id']) for m in current.get('members') or ()}
        except (KeyError, TypeError, ValueError):
            current_ids = set()
        if primary_id not in current_ids:
            raise ValueError('主角色已不属于该共享动态组')
        _ensure_role_evidence_current(db, item, 'shared_dynamic_name_ref', current_ids)
        operations = [dict(payload)]
        preview = preview_policy_changes(db, operations)
        if preview.get('conflicts') or not preview.get('can_apply'):
            detail = '；'.join(preview.get('conflicts') or ()) or '预览未通过'
            raise ValueError(f'共享动态拼写建议无法应用：{detail}')
        result = apply_policy_changes(db, operations, preview['digest'])
    return _advice_result('set_shared_dynamic_spelling', applied=True, kind='role', result=result)


def _discovery_history_match(db, norm: str) -> dict | None:
    for record in discovery_history(db):
        if _norm(record.get('norm_word')) == norm:
            return record
    return None


def _ensure_role_evidence_current(db, item: dict, reason_code: str, candidate_ids: set[int]) -> None:
    """Reject advice whose saved raw role evidence has since changed."""
    saved_rows = item['evidence'].get('rows') or []
    if not saved_rows:
        return
    index = db.review_index(True, True)
    for saved in saved_rows:
        if not isinstance(saved, dict):
            raise ValueError('原始角色证据行无效')
        current = index.get(_row_key(saved))
        if current is None:
            raise ValueError('原始角色证据行已不存在，请重新收集建议')
        if current.get('original') != saved.get('original') or (current.get('raw') or '') != (saved.get('raw') or ''):
            raise ValueError('原始角色证据文本已变化，请重新收集建议')
        still_applies = False
        for span in current.get('role_unresolved_spans') or ():
            if span.get('reason_code') != reason_code:
                continue
            try:
                span_ids = {int(raw) for raw in (span.get('effective_candidates') or ())}
            except (TypeError, ValueError):
                continue
            if span_ids & candidate_ids:
                still_applies = True
                break
        if not still_applies:
            raise ValueError('角色证据状态已变化，请重新收集建议')


def _legacy_dismissed(db, norm: str) -> bool:
    return any(_norm(r.get('norm_word')) == norm for r in db.get_dismissed_discovery_words())


def _ensure_discovery_evidence_current(db, item: dict, norm: str) -> None:
    evidence = item['evidence']
    samples = evidence.get('rows') or []
    if not isinstance(samples, list) or not samples or not all(isinstance(row, dict) for row in samples):
        raise ValueError('原始证据行无效，请重新收集建议')
    sample_keys = [_row_key(row) for row in samples]
    keys = evidence.get('row_keys', sample_keys)
    if (not isinstance(keys, list) or not all(isinstance(k, str) and k for k in keys)
            or keys[:len(samples)] != sample_keys or len(set(keys)) != len(keys)
            or len(keys) != evidence.get('row_count', len(keys))):
        raise ValueError('原始证据范围不完整，请重新收集建议')
    expected = evidence.get('rows_digest')
    # 旧建议只有样例，截断后无法证明其余行仍与送审时一致。
    if expected is None and (evidence.get('evidence_truncated') or len(samples) != len(keys)):
        raise ValueError('原始证据不完整，请重新收集建议')

    index = db.review_index(True, True)
    try:
        rows = [index[key] for key in keys]
    except KeyError:
        raise ValueError('原始证据行已不存在，请重新收集建议') from None
    if (any(_discovery_row_state(saved) != _discovery_row_state(current)
            for saved, current in zip(samples, rows))
            or (expected is not None and _discovery_rows_digest(rows) != expected)):
        raise ValueError('原始证据文本已变化或语言已切换，请重新收集建议')
    for row in rows:
        if not any(_norm(word) == norm for word in row.get('discovery_refs') or ()):
            raise ValueError('该词条在当前范围中已不再疑似新名，请重新收集建议')


def _apply_discovery_advice(db, item: dict) -> dict:
    action = item['action']
    payload = item['payload']
    _require_exact_keys(payload, {'word'}, f'{action} payload')
    word = _validate_word_value(payload.get('word'))
    evidence_word = item['evidence'].get('word')
    evidence_norm = item['evidence'].get('norm')
    if not isinstance(evidence_word, str) or evidence_word != word:
        raise ValueError('payload 词条与原始证据不一致')
    if not isinstance(evidence_norm, str) or _norm(evidence_norm) != _norm(word):
        raise ValueError('原始证据规范词形不一致')
    norm = _norm(word)
    kind = {'add_character': 'add', 'to_glossary': 'to-glossary', 'dismiss': 'dismiss'}[action]

    lock = getattr(db, '_lock', None)
    guard = lock if lock is not None else nullcontext()
    with guard:
        existing = _discovery_history_match(db, norm)
        if existing is not None:
            if existing.get('kind') == kind:
                return _advice_result(action, applied=False, kind='discovery',
                                      result={'status': 'already_present', 'action': deepcopy(existing)})
            raise ValueError('该名称已有其他处理记录，不能自动覆盖人工决定')
        if _legacy_dismissed(db, norm):
            if kind == 'dismiss':
                return _advice_result(action, applied=False, kind='discovery',
                                      result={'status': 'already_present'})
            raise ValueError('该名称已被忽略，不能自动覆盖人工决定')

        if kind == 'add':
            for char in db.get_characters():
                forms = [char.get('display_name')] + list(char.get('aliases') or ())
                if any(_norm(form) == norm for form in forms):
                    raise ValueError('该名称已存在于角色或别名中，不能自动新建角色')
        elif kind == 'to-glossary':
            if any(_norm(row.get('en_term')) == norm for row in db.get_glossary_rows()):
                return _advice_result(action, applied=False, kind='discovery',
                                      result={'status': 'already_present'})

        _ensure_discovery_evidence_current(db, item, norm)
        result = process_discovery(db, word, kind)
        applied = True
    return _advice_result(action, applied=applied, kind='discovery', result=result)


def _existing_alias_conflict(db, item: dict, char_id: int, word: str, lang: str) -> bool:
    chars = db.get_characters()
    by_id = {int(c['id']): c for c in chars if c.get('id')}
    target = by_id.get(char_id)
    if not target or target.get('is_placeholder'):
        raise ValueError('别名目标角色不存在或为占位符')
    norm = _norm(word)
    for char in chars:
        cid = int(char['id'])
        display_norm = _norm(char.get('display_name'))
        alias_norms = {_norm(a) for a in (char.get('aliases') or ()) if _norm(a)}
        if cid == char_id:
            if display_norm == norm or norm in alias_norms:
                raise ValueError('目标角色已有手工名称或别名记录，不能自动覆盖')
        elif display_norm == norm or norm in alias_norms:
            raise ValueError('该名称已属于其他角色，不能自动添加别名')

    forms = db.get_name_surface_forms()
    for sf in forms:
        if _norm(sf.get('surface_form')) != norm:
            continue
        sf_cid = int(sf.get('character_id') or 0)
        same = (sf_cid == char_id and sf.get('form_type') == 'alias'
                and normalize_bcp47(sf.get('lang') or 'und') == lang
                and bool(sf.get('auto_link')))
        if same and sf.get('confirmed_source') == 'ai_advice':
            return True
        raise ValueError('该词形已有表面形式或别名记录，不能自动覆盖人工决定')
    return False


def _apply_alias_advice(db, item: dict) -> dict:
    payload = item['payload']
    _require_exact_keys(payload, {'character_id', 'surface_form', 'lang', 'form_type', 'auto_link'},
                        'add_alias payload')
    cid = _plain_int(payload.get('character_id'), '角色 id')
    word = _validate_word_value(payload.get('surface_form'))
    if payload.get('form_type') != 'alias' or payload.get('auto_link') is not True:
        raise ValueError('add_alias payload 的类型或关联标记无效')
    lang = payload.get('lang')
    if not isinstance(lang, str) or normalize_bcp47(lang) != lang:
        raise ValueError('add_alias payload 的语言标识未规范化')
    evidence_word = item['evidence'].get('word')
    evidence_norm = item['evidence'].get('norm')
    if evidence_word != word or not isinstance(evidence_norm, str) or _norm(evidence_norm) != _norm(word):
        raise ValueError('别名 payload 与原始证据不一致')
    candidate_ids = {int(c['id']) for c in item.get('candidates') or ()
                     if isinstance(c, dict) and type(c.get('id')) is int}
    if cid not in candidate_ids:
        raise ValueError('别名的角色 id 不在原始候选中')
    norm = _norm(word)

    lock = getattr(db, '_lock', None)
    guard = lock if lock is not None else nullcontext()
    with guard:
        if _discovery_history_match(db, norm) is not None or _legacy_dismissed(db, norm):
            raise ValueError('该名称已有处理记录，不能自动改作别名')
        if _existing_alias_conflict(db, item, cid, word, lang):
            return _advice_result('add_alias', applied=False, kind='discovery',
                                  result={'status': 'already_present'})
        _ensure_discovery_evidence_current(db, item, norm)
        char = next(c for c in db.get_characters() if int(c['id']) == cid)
        snapshot = json.dumps(character_identity_snapshot(char), ensure_ascii=False, sort_keys=True)
        db.set_name_surface_form(
            cid, word, lang=lang, form_type='alias', auto_link=True,
            confirmed_source='ai_advice', identity_snapshot=snapshot,
        )
    return _advice_result('add_alias', applied=True, kind='discovery',
                          result={'character_id': cid, 'surface_form': word, 'lang': lang,
                                  'form_type': 'alias', 'confirmed_source': 'ai_advice'})


def apply_advice(db, item) -> dict:
    """Apply one validated advice item without overwriting existing human decisions."""
    validated = _validate_advice_envelope(item)
    action = validated['action']
    if action == 'set_policy':
        return _apply_policy_advice(db, validated)
    if action in ('set_identity_group', 'mark_distinct'):
        return _apply_identity_advice(db, validated)
    if action == 'set_shared_dynamic_spelling':
        return _apply_shared_dynamic_advice(db, validated)
    if action == 'add_alias':
        return _apply_alias_advice(db, validated)
    if action in ('add_character', 'to_glossary', 'dismiss'):
        return _apply_discovery_advice(db, validated)
    raise ValueError('不支持的建议动作')


__all__ = ['collect', 'analyze', 'apply_advice', 'estimate_advice_tokens']
