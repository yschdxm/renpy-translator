"""AI review's view of the row's authoritative occurrence decisions and display highlight helpers."""
from collections import defaultdict
from hashlib import sha256
import json
import re

from services.name_template import TOKEN
from services.name_matching.unicode_text import safe_casefold


POSITION_FIELDS = (
    'occurrence_id', 'source', 'source_n', 'start', 'end', 'candidates',
    'decision', 'id', 'target', 'target_n', 'excluded', 'origin', 'reason',
)
PENDING = ('pending', 'deferred')


def position_span(position):
    return position['start'], position['end']


def overlaps(span, other):
    return span[0] < other[1] and other[0] < span[1]


def manual_lock(position):
    return position['origin'] == 'manual' and position['decision'] not in PENDING


def position_input(row):
    """Distinguish a legacy row from a positional row with no occurrences."""
    positions = row.get('_ai_base_positions', row.get('positions'))
    if positions is None:
        return None
    if not isinstance(positions, list):
        raise ValueError('无效的人名位置列表')
    output = {}
    for p in positions:
        if (not isinstance(p, dict) or not all(k in p for k in POSITION_FIELDS)
                or not isinstance(p['occurrence_id'], str) or not p['occurrence_id']
                or p['occurrence_id'] in output
                or p['decision'] not in (*PENDING, 'bind', 'ordinary', 'omitted', 'pronoun')
                or not isinstance(p['source'], str) or not p['source'].strip()
                or any(type(p[k]) is not int for k in ('source_n', 'start', 'end', 'id', 'target_n'))
                or p['source_n'] < 1 or not (0 <= p['start'] < p['end'] <= len(row['original']))
                or row['original'][p['start']:p['end']] != p['source']
                or not isinstance(p['target'], str) or (p['target'] and p['target_n'] < 1)
                or not isinstance(p['candidates'], list)
                or any(type(cid) is not int or cid <= 0 for cid in p['candidates'])
                or type(p['excluded']) is not bool
                or not isinstance(p['origin'], str) or not isinstance(p['reason'], str)):
            raise ValueError('无效或重复的人名位置')
        output[p['occurrence_id']] = {k: p[k] for k in POSITION_FIELDS}
    return output


def describe_positions(row):
    positions = position_input(row)
    if positions is None:
        return None, {}
    # Role-level dependent positions remain unavailable even in deep/single review.
    role_spans = [
        position_span(p) for p in (row.get('role_unresolved_spans') or ())
    ] if (row.get('has_locked_role_spans') or row.get('role_blocks_occurrence')) else []
    fixed = {(p['source'], p.get('source_n', 1)) for p in row.get('fixed_links') or ()}
    locked = [
        position_span(p) for p in positions.values()
        if p['decision'] not in PENDING or p['excluded']
    ]
    questions = {
        oid: p for oid, p in positions.items()
        if p['decision'] in PENDING and not p['excluded']
        and (p['source'], p['source_n']) not in fixed
        and not any(overlaps(position_span(p), sp) for sp in (*locked, *role_spans))
    }
    return positions, questions


def position_signature(row):
    positions = position_input(row)
    if positions is None:
        return ''
    # The same evidence can occur in different physical rows with different local IDs.
    fields = sorted(
        ({k: v for k, v in p.items() if k != 'occurrence_id'} for p in positions.values()),
        key=lambda p: (p['start'], p['end'], p['source'], p['source_n']),
    )
    payload = json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return sha256(payload.encode()).hexdigest()


def group_review_targets(targets):
    """Reuse answers only when both legacy evidence and occurrence IDs agree."""
    groups = defaultdict(list)
    for row in targets:
        groups[row.get('ai_key') or row['key'], position_signature(row)].append(row)
    return groups


def validate_span(text: str, start: int, end: int, expected: str | None = None) -> bool:
    """Validate a Python code-point span [start, end) against text."""
    if not isinstance(text, str) or type(start) is not int or type(end) is not int:
        return False
    if not (0 <= start < end <= len(text)):
        return False
    if expected is not None and text[start:end] != expected:
        return False
    return True


def resolve_target_span(text: str, value: str, number: int = 1) -> tuple[int, int] | None:
    """Resolve the 1-based non-overlapping literal occurrence of value in text (code points)."""
    if not isinstance(text, str) or not text or not isinstance(value, str) or not value.strip():
        return None
    if type(number) is not int or number < 1:
        return None
    for idx, match in enumerate(re.finditer(re.escape(value), text), 1):
        if idx == number:
            return match.span()
    return None


def normalize_unknown_spans(
    text: str,
    spans,
    *,
    dismissed: set[str] | None = None,
) -> list[dict]:
    """Validate and filter unknown proper noun spans against text (code-point offsets)."""
    if not isinstance(text, str) or not text or not spans:
        return []
    dismissed_cf = {safe_casefold(w) for w in dismissed} if dismissed else set()
    out: list[dict] = []
    seen: set[tuple[int, int]] = set()
    for sp in spans:
        if not isinstance(sp, dict):
            continue
        start, end = sp.get('start'), sp.get('end')
        word = sp.get('text')
        if not isinstance(word, str) or not word.strip():
            continue
        if not validate_span(text, start, end, word):
            continue
        norm = safe_casefold(word)
        if norm in dismissed_cf:
            continue
        key = (start, end)
        if key in seen:
            continue
        seen.add(key)
        out.append({'start': start, 'end': end, 'text': word, 'norm': norm})
    out.sort(key=lambda s: (s['start'], s['end']))
    return out


def serialize_discovery_spans(
    text: str,
    spans,
    *,
    norm: str | None = None,
) -> list[dict]:
    """Serialize validated unknown_spans for API responses, optionally filtered by norm."""
    normalized = normalize_unknown_spans(text, spans)
    if norm is not None:
        target_norm = safe_casefold(norm)
        normalized = [s for s in normalized if s['norm'] == target_norm]
    return normalized


def template_token_spans(
    text: str,
    template: str,
    names,
    *,
    rendered: bool = False,
) -> list[dict]:
    """Extract exact code-point spans for each @@RTN<id>@@ token in a saved/rendered text."""
    if not isinstance(text, str) or not isinstance(template, str) or not template or names is None:
        return []
    matches = list(TOKEN.finditer(template))
    if not matches:
        return []
    spans: list[dict] = []
    pos = prev = 0
    for i, match in enumerate(matches):
        literal = template[prev:match.start()]
        if not text.startswith(literal, pos):
            return []
        pos += len(literal)
        key = match[1]
        end_idx = matches[i + 1].start() if i + 1 < len(matches) else len(template)
        tail = template[match.end():end_idx]
        value = (names.values if rendered else names.names).get(key, '')
        if not rendered and (not value or not text.startswith(value + tail, pos)):
            if i == len(matches) - 1:
                value = text[pos:len(text) - len(tail)]
            elif tail:
                stop = text.find(tail, pos + 1)
                value = text[pos:stop] if stop >= 0 else ''
            else:
                return []
        if not value or not text.startswith(value, pos):
            return []
        spans.append({
            'id': int(key),
            'start': pos,
            'end': pos + len(value),
            'text': value,
        })
        pos += len(value)
        prev = match.end()
    if text[pos:] != template[prev:]:
        return []
    return spans


def enrich_positions_for_display(
    row: dict,
    positions: list[dict] | None = None,
    *,
    names=None,
) -> list[dict]:
    """Return a non-mutating copy of positions enriched with validated target/rendered target spans."""
    source_positions = positions if positions is not None else row.get('positions')
    if not isinstance(source_positions, list):
        return []
    original = row.get('original') or ''
    raw = row.get('raw') or ''
    before = row.get('before') if row.get('before') is not None else raw
    has_tr = bool(raw.strip()) and (row.get('is_translated') is not False)
    dst_template = row.get('_dst_template') or ''

    copied: list[dict] = []
    for p in source_positions:
        if not isinstance(p, dict):
            continue
        item = dict(p)
        if isinstance(p.get('candidates'), list):
            item['candidates'] = list(p['candidates'])
        if not validate_span(original, item.get('start'), item.get('end')):
            copied.append(item)
            continue
        if has_tr and item.get('decision') in ('bind', 'pronoun') and item.get('target'):
            ts, te = item.get('target_start'), item.get('target_end')
            if not validate_span(raw, ts, te, item['target']):
                resolved = resolve_target_span(raw, item['target'], item.get('target_n', 1))
                if resolved is not None:
                    item['target_start'], item['target_end'] = resolved
                else:
                    item.pop('target_start', None)
                    item.pop('target_end', None)
        else:
            item.pop('target_start', None)
            item.pop('target_end', None)
        copied.append(item)

    if not has_tr or not before:
        for item in copied:
            item.pop('rendered_target_start', None)
            item.pop('rendered_target_end', None)
        return copied

    # A raw offset is valid in rendered text only if no substitution moved it.
    for item in copied:
        item.pop('rendered_target_start', None)
        item.pop('rendered_target_end', None)
    if before == raw:
        for item in copied:
            ts, te = item.get('target_start'), item.get('target_end')
            if validate_span(raw, ts, te, item.get('target')):
                item['rendered_target_start'], item['rendered_target_end'] = ts, te
        return copied

    # Reconstruct the saved template from explicit *target* anchors. Shared
    # mentions collapse onto the same token. Never infer order from source IDs.
    anchors = set()
    for item in copied:
        if item.get('decision') == 'bind' and type(item.get('id')) is int:
            start, end = item.get('target_start'), item.get('target_end')
            if validate_span(raw, start, end, item.get('target')):
                anchors.add((start, end, item['id']))
    ordered = sorted(anchors)
    tokens = template_token_spans(before, dst_template, names, rendered=True)
    if not ordered or len(ordered) != len(tokens):
        return copied
    cursor = 0
    rebuilt = []
    mapped = {}
    for (start, end, cid), token in zip(ordered, tokens):
        if start < cursor or token['id'] != cid:
            return copied
        rebuilt.extend([raw[cursor:start], f'@@RTN{cid}@@'])
        mapped[(start, end, cid)] = (token['start'], token['end'])
        cursor = end
    rebuilt.append(raw[cursor:])
    if ''.join(rebuilt) != dst_template:
        return copied

    for item in copied:
        start, end = item.get('target_start'), item.get('target_end')
        if not validate_span(raw, start, end, item.get('target')):
            continue
        match = None
        if item.get('decision') == 'bind':
            match = mapped.get((start, end, item.get('id')))
        elif item.get('decision') == 'pronoun':
            if any(a < end and start < b for a, b, _ in ordered):
                continue
            shift = sum((d - c) - (b - a) for (a, b, _), (c, d) in mapped.items() if b <= start)
            if validate_span(before, start + shift, end + shift, item['target']):
                match = start + shift, end + shift
        if match:
            item['rendered_target_start'], item['rendered_target_end'] = match
    return copied
