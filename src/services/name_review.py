"""人名审查。模型只提交原译文片段和出现序号，不能提交整句改写。"""
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
import hashlib
import json
import re
import threading
import time

import prompt_store
from llm_client import (
    OutputTruncatedError, RequestCancelledError, get_request_context,
    run_with_request_context,
)
from services.name_template import PROTECTED, RESERVED, TOKEN, _words, validate
from token_budget import (
    RUNTIME_TRACKER, SingleItemOverflowError, count_tokens, plan_dynamic_batch,
)

# 算法与缓存版本；变更时自动使旧缓存失效
ALGO_VERSION = '2'
NAME_REVIEW_PROMPTS = (
    'name_review.initial', 'name_review.refine', 'name_review.verify',
)
# 默认并发 2，与内嵌审查及其他审查任务共享全局并发限额
NAME_REVIEW_CONCURRENCY = 2
GLOBAL_REVIEW_SEMAPHORE = threading.Semaphore(NAME_REVIEW_CONCURRENCY)


def current_prompt_version() -> str:
    return prompt_store.prompt_signature(*NAME_REVIEW_PROMPTS)


def model_cache_id(translator) -> str:
    cfg = getattr(translator, 'config', None)
    if cfg is None:
        return ''
    return '|'.join([
        str(getattr(cfg, 'config_name', '') or ''),
        str(getattr(cfg, 'provider', '') or ''),
        str(getattr(cfg, 'model', '') or ''),
        str(getattr(cfg, 'thinking', 'default') or 'default'),
    ])


def canonical_links(links: list) -> list:
    """规范化关联列表顺序，避免仅因数组顺序不同而误判为分歧。"""
    if not links:
        return []
    return sorted(
        links,
        key=lambda l: (
            int(l.get('id', 0)),
            str(l.get('source', '')),
            int(l.get('source_n', 1)),
            str(l.get('target', '')),
            int(l.get('target_n', 1)),
        ),
    )


def _vote_key(item: dict) -> tuple:
    return (
        item['status'],
        fingerprint(canonical_links(item.get('links') or [])),
        item.get('name', ''),
    )


def has_substantive_conflict(first: dict, second: dict) -> bool:
    """仅在角色、身份、关联片段、出现序号、未收录姓名或语义结论出现实质冲突时返回 True。

    - 两轮均为 uncertain：直接转人工，不发起第三轮；
    - 两轮规范化结论一致（即使均为低置信）：直接转人工，不发起第三轮。
    """
    if not first or not second:
        return False
    if first['status'] == 'uncertain' and second['status'] == 'uncertain':
        return False
    return _vote_key(first) != _vote_key(second)


def _compute_cache_tier(item: dict) -> str:
    if (item.get('confidence') == 'high'
            and item.get('status') in ('bind', 'ordinary', 'omit', 'wrong', 'missing')):
        return 'high'
    return 'low'


def is_cache_reusable(row: dict, *, policy: str = 'skip_high',
                      mode: str = 'smart', model_id: str = '',
                      prompt_ver: str = '') -> bool:
    """按缓存策略、模型标识、提示词/算法版本与模式判断已有 AI 判定是否可复用。

    - 单条模式（mode == 'one'）永远绕过缓存；
    - 旧记录缺少 cache_tier 时绝不当作高置信；
    - smart 初审缓存不能替代 deep 深度审查。
    """
    if mode == 'one' or policy == 'rerun':
        return False
    if row.get('confidence') == 'rule':
        return False
    tier = row.get('cache_tier') or 'legacy'
    # 校验算法/提示词/模型版本（若记录中带有版本信息则必须匹配）
    cached_algo = row.get('cache_algo_version') or ''
    if cached_algo and cached_algo != ALGO_VERSION:
        return False
    cached_prompt = row.get('cache_prompt_version') or ''
    if prompt_ver and cached_prompt and cached_prompt != prompt_ver:
        return False
    cached_model = row.get('cache_model_id') or ''
    if model_id and cached_model and cached_model != model_id:
        return False
    # 避免用低信息量的 smart 粗审缓存替代 deep 深度审查
    cached_stage = row.get('cache_review_stage') or ''
    if mode == 'deep' and cached_stage == 'smart':
        return False
    if policy == 'skip_all':
        return True
    # 默认 skip_high：只跳过带有显式高置信等级的有效记录（旧记录缺等级不可跳过）
    return tier == 'high' and bool(cached_algo)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _replace(text, links, field):
    if RESERVED.search(text):
        raise ValueError('文本与内部标记冲突')
    spans = []
    protected = [m.span() for m in PROTECTED.finditer(text)]
    for link in links:
        value = link.get(field)
        number = link.get(field + '_n', 1)
        if not isinstance(value, str) or not value.strip() or type(number) is not int or number < 1:
            raise ValueError('请填写实际出现的人名和有效的出现序号')
        matches = list(re.finditer(re.escape(value), text))
        if number > len(matches):
            raise ValueError('找不到该人名或出现序号超出范围')
        a, b = matches[number - 1].span()
        if any(a < y and x < b for x, y in protected):
            raise ValueError('人名范围与插值、标签或另一处关联重叠')
        if field == 'source' and not _words([value]).match(text, a):
            raise ValueError('不能关联单词的一部分')
        protected.append((a, b))
        spans.append((a, b, link['id']))
    for a, b, key in sorted(spans, reverse=True):
        text = text[:a] + f'@@RTN{key}@@' + text[b:]
    return text


def build_templates(row, links, names):
    if not isinstance(links, list) or not links:
        raise ValueError('至少需要一处关联')
    for link in links:
        if (not isinstance(link, dict) or type(link.get('id')) is not int
                or str(link['id']) not in names.names):
            raise ValueError('角色不存在')
    src = _replace(row['original'], links, 'source')
    dst = _replace(row['raw'], links, 'target') if row['raw'] else ''
    if dst:
        validate(src, dst)
        names.render(dst)
    return src, dst


def rule_links(original, raw, source, target, names):
    """Reconstruct exact occurrence numbers for deterministic suggestions."""
    def collect(text, template, values):
        result, offset, start = [], 0, 0
        for match in TOKEN.finditer(template):
            offset += match.start() - start
            key = match[1]
            value = next((v for v in sorted(values[key], key=len, reverse=True)
                          if text.startswith(v, offset)), None)
            if not value:
                return []
            result.append((key, value, text[:offset].count(value) + 1))
            offset += len(value)
            start = match.end()
        return result
    left = collect(original, source, {k: [names.names[k]] for k in TOKEN.findall(source)})
    right = collect(raw, target, names.spellings)
    out = []
    for key, value, n in left:
        entry = dict(id=int(key), source=value, source_n=n, target='', target_n=1)
        if raw:
            pair = next((x for x in right if x[0] == key), None)
            if not pair:
                return []
            right.remove(pair)
            entry.update(target=pair[1], target_n=pair[2])
        out.append(entry)
    return out


def binding_parts(text, template, names, rendered=False):
    """Highlight saved references without matching every copy of the same word."""
    matches = list(TOKEN.finditer(template or ''))
    if not matches:
        return []
    parts = []
    pos = prev = 0
    for i, match in enumerate(matches):
        literal = template[prev:match.start()]
        if not text.startswith(literal, pos):
            return []
        if literal:
            parts.append(dict(text=literal, marked=False))
        pos += len(literal)
        key = match[1]
        end = matches[i+1].start() if i+1 < len(matches) else len(template)
        tail = template[match.end():end]
        value = (names.values if rendered else names.names).get(key, '')
        if not rendered and (not value or not text.startswith(value + tail, pos)):
            # Aliases, case changes and manual bindings may differ from the canonical name.
            if i == len(matches)-1:
                value = text[pos:len(text)-len(tail)]
            elif tail:
                stop = text.find(tail, pos+1)
                value = text[pos:stop] if stop >= 0 else ''
            else:
                return []
        if not value or not text.startswith(value, pos):
            return []
        parts.append(dict(text=value, marked=True))
        pos += len(value)
        prev = match.end()
    if text[pos:] != template[prev:]:
        return []
    if text[pos:]:
        parts.append(dict(text=text[pos:], marked=False))
    return parts


def _version(names):
    return fingerprint([names.names, names.values,
                           {k: sorted(v) for k, v in names.owners.items()},
                           {k: sorted(v) for k, v in names.spellings.items()}])


def _suggestions(names, rows):
    """独立人名条目有唯一中文译法时，在同一审查列表中提供补全建议。"""
    from collections import defaultdict
    from services.name_template import NameTemplates
    history = defaultdict(set)
    for r in rows:
        n, t = r['original'], r['raw']
        if (n in names.keys and t and not r['reviewed'] and not r['dst'] and len(t) <= 32
                and all('\u3400' <= c <= '\u9fff' or c == '·' for c in t)):
            history[n].add(t)
    if not history:
        return names, {}
    proposed, spellings = {}, {}
    chars = []
    for c in names.characters:
        n = c['display_name']
        if n in history and len(history[n]) == 1 and names.keys[n] == str(c['id']):
            t = next(iter(history[n]))
            if not c['cn_name'] and not names.targets.get(t):
                proposed[c['id']] = t
                c = dict(c, cn_name=t)
            if c['cn_name'] and c['cn_name'] != n:
                spellings[n] = t
        chars.append(c)
    return NameTemplates(chars, spellings), proposed


def scan(db, include_pending=False, deep=False):
    return list(db.review_index(include_pending, deep).values())


def classify(names, rows, cache, deep, contexts=None, suggestions=None):
    version = _version(names)
    matcher, proposed = suggestions or (names, {})
    known = set(names.names.values())
    reverse = _words([v for v in names.targets if len(v) >= 2 and v not in known])
    result = []
    for i, r in enumerate(rows):
        original, raw = r['original'], r['raw'] or ''
        hits = names.mentions(original)
        candidates = {k for value in hits for k in names.owners[value.casefold()]}
        if reverse and raw:
            for match in reverse.finditer(raw):
                candidates.update(names.targets[match[0]])
        # Sentence-initial capitalization alone isn't evidence of a name.
        # Deep review still includes every row, even with no candidate.
        unknown = [m[0] for m in re.finditer(r'(?<![A-Za-z])(?:[A-Z][a-z]{2,}|[A-Z]{3,})\b', original)
                   if re.search(r'[\w,]\s+$', original[:m.start()])]
        unknown = [w for w in unknown if w not in ('The', 'She', 'You', 'That', 'This', 'What',
                   'Where', 'Hello', 'Why', 'When', 'How', 'But', 'Yes', 'Are', 'Can', 'Did',
                   'And', 'Not', 'Who', 'Don', 'Please', 'Let', 'Thank', 'Thanks')]
        if not (deep or candidates or r['dst'] or r['reviewed'] or unknown):
            continue
        key = f"{r['kind']}-{r['id']}"
        context = contexts[key] if contexts is not None else [item['original'] for item in rows[max(i-1, 0):i+2]
                   if item is not r and item['kind'] == r['kind'] and item['file'] == r['file']
                   and item['label'] == r['label']]
        sig = fingerprint([version, r, context])
        source = names.source(original) if hits else ''
        target = matcher.bind(source, raw)
        links = []
        status, reason = 'unknown', '规则未识别人名'
        if unknown:
            reason = '可能含未收录的专名或大小写变体'
        if candidates and not hits:
            status, reason = 'uncertain', '仅译文命中已知人名'
        if hits:
            if len(hits) != len(TOKEN.findall(source)):
                status = 'partial' if source else 'uncertain'
                reason = '有歧义词、同名、大小写变体、别名或短名'
            elif raw and not target:
                status, reason = 'uncertain', '译名缺失、写法不同、重名或出现次数不一致'
            else:
                status, reason = 'rule', '原文与已知人名匹配'
                links = rule_links(original, raw, source, target, matcher)
        before = raw
        if r['dst']:
            try:
                before = names.render(r['dst'])
            except ValueError:
                status, reason = 'uncertain', '关联已失效'
            else:
                status, reason = 'linked', '已有关联'
                if len(hits) != len(TOKEN.findall(r['dst'])):
                    status, reason = 'partial', '仍有未绑定的提及或人工改写'
            links = []
        unmatched = [word for word in unknown if word.casefold() not in names.owners
                     and not any(word in hit for hit in hits)]
        if unmatched and status in ('rule', 'linked'):
            status, reason, links = 'partial', '可能还含有未收录的专名：' + '、'.join(unmatched), []
        invalid_binding = bool(set(TOKEN.findall((r['src'] or '') + (r['dst'] or ''))) - names.names.keys())
        if invalid_binding:
            status, reason, links = 'uncertain', '角色已失效，请重新指定关联', []
        elif r['reviewed']:
            status = 'ignored' if r['reviewed'] < 0 else 'approved'
            reason = '已人工忽略' if r['reviewed'] < 0 else '已人工确认'
            links = []
        item = dict(key=key, kind=r['kind'], id=r['id'],
                    file=r['file'], line=r['line'], original=original, raw=raw,
                    before=before, speaker=r['speaker'], context=context, fingerprint=sig,
                    bound=list(dict.fromkeys(map(int,TOKEN.findall(r['dst'] or
                        (r['src'] if r['reviewed'] > 0 and not raw else ''))))),
                    candidates=sorted(map(int, candidates)), hits=hits,
                    status=status, reason=reason, links=links, linked=bool(r['dst']),
                    confidence='rule', weak=status == 'unknown' and not unknown)
        # Project updates allocate new row IDs. Keep AI evidence tied to the
        # original, translation, surrounding dialogue and relevant roles only.
        ai_key = fingerprint([r['kind'], r['file'], r['label'], r['speaker'], original, raw,
                              context, hits, status, item['bound'],
                              [(k, names.names.get(k), names.values.get(k)) for k in sorted(candidates)]])
        item['invalid_binding'] = invalid_binding or (status == 'uncertain' and bool(r['dst']))
        item['ai_key'] = ai_key
        item['smart_candidate'] = needs_ai(item, False)
        if (ai_key in cache or sig in cache) and (not r['reviewed'] or status == 'uncertain'):
            cached_payload = json.loads(cache.get(ai_key) or cache[sig])
            # 旧缓存缺少等级字段时显式标为 legacy，避免在 skip_high 策略下误作高置信跳过
            cached_payload.setdefault('cache_tier', 'legacy')
            item.update(cached_payload)
        item['proposed'] = {l['id']: proposed[l['id']] for l in item['links']
                            if l['id'] in proposed and item['status'] == 'rule'}
        item['after'] = before
        if item['links']:
            try:
                src, dst = build_templates(item, item['links'], names)
                item['after'] = (matcher if item['proposed'] else names).render(dst or src)
            except ValueError as exc:
                item.update(status='uncertain', reason=str(exc), links=[], proposed={}, invalid_binding=True)
        if item['status'] == 'rule' and item['links']:
            item['batch_key'] = fingerprint([sig, item['links'], item['proposed']])
        if r['dst'] or r['reviewed'] > 0:
            item['source_parts'] = binding_parts(original, r['src'], names)
            item['target_parts'] = binding_parts(before, r['dst'], names, rendered=True)
        result.append(item)
    return result


def group(row):
    if row.get('invalid_binding') or row['status'] == 'wrong':
        return 'conflict'
    if row['status'] in ('ordinary', 'omit') and row['confidence'] == 'high' and not row['linked']:
        return 'ignore'
    if row['status'] == 'unknown':
        return 'more'
    if row['status'] in ('approved', 'ignored', 'linked'):
        return 'done'
    if (row['status'] in ('rule', 'bind') and row['confidence'] != 'low'
            and row['links'] and not row['linked']):
        return 'ready'
    return 'check'


def page(db, request, *, batch=False, review_scope=False):
    """只把当前页传给界面。跨页批量确认在服务端按相同条件重取并校验。"""
    index = db.review_index(request.pending, request.deep, getattr(request, 'rescan', False))
    q = request.search.strip().casefold()
    roles = set()
    if q:
        for c in db.get_characters():
            if any(q in (c.get(k) or '').casefold() for k in ('display_name','variable','cn_name')):
                roles.add(c['id'])
    groups = {'ready': [], 'check': [], 'conflict': [], 'ignore': [], 'more': [], 'done': []}
    keys = getattr(request, 'result_keys', None)
    if keys is not None:
        keys = set(keys)
    ai_count = smart_count = 0
    for r in index.values():
        if keys is not None and r['key'] not in keys:
            continue
        if needs_ai(r, request.deep):
            ai_count += 1
            smart_count += int(needs_ai(r, False))
        if request.kind and r['kind'] != request.kind:
            continue
        if request.confidence and r['confidence'] != request.confidence:
            continue
        if request.status and r['status'] != request.status:
            continue
        if q and roles.isdisjoint(r['candidates']) and roles.isdisjoint(r['bound']) and not any(
                q in r[k].casefold() for k in ('original','before','file','raw','reason','speaker')):
            continue
        groups[group(r)].append(r)
    counts = {k:len(v) for k,v in groups.items()}
    tab = request.tab or next((k for k in groups if counts[k]), 'ready')
    matches = groups[tab]
    if review_scope:
        return matches
    if batch:
        if tab != 'ready':
            raise ValueError('仅可批量确认可关联项')
        return matches
    offset = min((request.page-1)*request.size, max(0, (len(matches)-1)//request.size*request.size))
    chosen = []
    if getattr(request, 'selection', False):
        chosen = [{k:r[k] for k in ('key','fingerprint','links','proposed','linked','status')} for r in matches]
    return dict(chosen=chosen, ai_count=ai_count, smart_count=smart_count, rows=matches[offset:offset+request.size], counts=counts, tab=tab,
                page=offset//request.size+1, total=len(matches),
                digest=batch_digest(matches) if tab == 'ready' else '',
                proposed={i:v for r in matches for i,v in r['proposed'].items()} if tab=='ready' else {})


def batch_digest(rows):
    h = hashlib.sha256()
    for r in rows:
        h.update(r['fingerprint'].encode())
        h.update((r.get('batch_key') or fingerprint([r['links'], r['proposed']])).encode())
    return h.hexdigest()


# 兼容导出：正文已迁入 prompt_store（name_review.initial / refine / verify）
PROMPT = prompt_store.REGISTRY['name_review.initial'].default_text


def _tracker_model_info(translator) -> tuple[str, str]:
    cfg = getattr(translator, 'config', None)
    raw_thinking = getattr(cfg, 'thinking', 'default')
    thinking = raw_thinking if isinstance(raw_thinking, str) else 'default'
    return model_cache_id(translator) or 'default', thinking


def _ask(translator, batch, names, refine=False, *, prompt_id=None,
         stage_label='name_review_smart', include_context=False,
         tracker=None, trunc_flag: list = None):
    pid = prompt_id or ('name_review.refine' if refine else 'name_review.initial')
    with_ctx = bool(refine or include_context)
    data = []
    src_tokens = 0
    for r in batch:
        record = {k: r[k] for k in ('key', 'original', 'raw', 'speaker', 'hits')}
        record['characters'] = {str(k): [names.names[str(k)], names.values[str(k)]]
                                for k in r['candidates'] if str(k) in names.names}
        if with_ctx:
            record.update(context=r['context'], file=r['file'], reason=r['reason'])
        data.append(record)
        src_tokens += count_tokens(r.get('original', '')) + count_tokens(r.get('raw', '')) + 24
    items_json = json.dumps(data, ensure_ascii=False)
    prompt = prompt_store.render(pid, items_json=items_json)

    req_ctx = dict(get_request_context())
    req_ctx['stage'] = stage_label
    req_ctx['batch_size'] = len(batch)
    rt = tracker or RUNTIME_TRACKER
    model_key, thinking = _tracker_model_info(translator)
    started_at = time.monotonic()

    try:
        with GLOBAL_REVIEW_SEMAPHORE:
            response = run_with_request_context(
                req_ctx,
                translator.analyze_text,
                prompt, temperature=0, task_type='name_review',
            )
    except OutputTruncatedError as exc:
        if trunc_flag is not None:
            trunc_flag.append(True)
        rt.record(
            model_key, stage_label, thinking,
            sent_items=len(batch),
            missing_items=len(batch),
            src_tokens=src_tokens,
            usage=exc.usage,
            truncated=True,
            latency_ms=int((time.monotonic() - started_at) * 1000),
        )
        return {}

    meta = getattr(translator, 'last_response_meta', None)
    meta = meta if isinstance(meta, dict) else {}
    usage = meta.get('usage') if isinstance(meta.get('usage'), dict) else None
    truncated = str(meta.get('finish_reason') or '').lower() in ('length', 'max_tokens')
    if truncated and trunc_flag is not None:
        trunc_flag.append(True)

    def _record_stats(valid_count: int):
        rt.record(
            model_key, stage_label, thinking,
            sent_items=len(batch),
            missing_items=max(0, len(batch) - valid_count),
            src_tokens=src_tokens,
            usage=usage,
            truncated=truncated,
            latency_ms=int((time.monotonic() - started_at) * 1000),
        )

    try:
        payload = re.sub(r'^\s*`{3}(?:json)?\s*|\s*`{3}\s*$', '', response.strip(), flags=re.I)
        entries = json.loads(payload)
    except (ValueError, AttributeError):
        _record_stats(0)
        return {}
    if not isinstance(entries, list):
        _record_stats(0)
        return {}
    entries = [e for e in entries if isinstance(e, dict) and isinstance(e.get('key'), str)]
    counts = Counter(e['key'] for e in entries)
    by_key = {r['key']: r for r in batch}
    valid = {}
    for e in entries:
        key = e['key']
        if key not in by_key or counts[key] != 1:
            continue
        r = by_key[key]
        status = e.get('status')
        if status not in ('bind', 'uncertain', 'ordinary', 'omit', 'wrong', 'missing'):
            continue
        links = e.get('links') or []
        if status == 'bind':
            try:
                build_templates(r, links, names)
                if any(l['id'] not in r['candidates'] for l in links):
                    continue
                if any(l['source'].casefold() not in names.owners or
                       str(l['id']) not in names.owners[l['source'].casefold()] for l in links):
                    continue
                if r['raw'] and any(
                        (l['target'].strip() == r['raw'].strip()
                         and l['source'].strip() != r['original'].strip())
                        or len(l['target']) > max(10, len(l['source']) * 2)
                        or not re.fullmatch(r"[\w ·.'’-]+", l['target'])
                        or l['target'] in ('他', '她', '它', '你', '我', '他们', '她们')
                        for l in links):
                    # A model can echo a whole sentence as the target. Never
                    # offer such a span for one-click or bulk application.
                    status, links = 'uncertain', []
                    e['reason'] = '建议片段过长、含标点或疑似代词，请人工指定人名范围'
                elif Counter(l['source'] for l in links) != Counter(r['hits']):
                    status = 'partial'
                else:
                    links = canonical_links([
                        dict(id=l['id'], source=l['source'], source_n=l.get('source_n', 1),
                             target=l.get('target', '') if r['raw'] else '',
                             target_n=l.get('target_n', 1) if r['raw'] else 1)
                        for l in links
                    ])
            except ValueError:
                continue
        elif links:
            continue
        name = e.get('name')
        if not isinstance(name, str) or name not in r['original']:
            name = ''
        valid[key] = dict(
            status=status, links=links,
            confidence='high' if e.get('confidence') == 'high' else 'low',
            reason=str(e.get('reason') or '请人工确认')[:240],
            name=name,
        )
    _record_stats(len(valid))
    return valid


def needs_ai(r, deep):
    return (r['status'] not in ('ignored', 'approved') and r['confidence'] == 'rule'
            and (deep or (not r.get('weak') and r['status'] in ('uncertain', 'partial', 'unknown'))))


def _plan_next_name_batch(remaining: list, *, stage: str, translator,
                          include_ctx: bool, tracker=None) -> list:
    """从剩余队列头部按当前动态预算规划下一批；单条超限直接抛出 SingleItemOverflowError 不绕过。"""
    if not remaining:
        return []
    cfg = getattr(translator, 'config', None)
    raw_win = getattr(cfg, 'max_context', None)
    raw_out = getattr(cfg, 'max_tokens', None)
    window = raw_win if (type(raw_win) is int and raw_win > 0) else 65536
    max_out = raw_out if (type(raw_out) is int and raw_out > 0) else 8192
    model_key, thinking = _tracker_model_info(translator)

    def _item_tokens(r: dict) -> int:
        base = count_tokens(r.get('original', '')) + count_tokens(r.get('raw', '')) + 40
        if include_ctx:
            base += sum(count_tokens(c) for c in (r.get('context') or [])) + 24
        return base

    try:
        return plan_dynamic_batch(
            remaining,
            window_tokens=int(window),
            max_output_tokens=int(max_out),
            fixed_tokens=600,
            item_tokens_fn=_item_tokens,
            boundary_key_fn=lambda r: r.get('file', ''),
            stage=stage,
            model_key=model_key,
            thinking=thinking,
            tracker=tracker or RUNTIME_TRACKER,
        )
    except SingleItemOverflowError as exc:
        head = remaining[0]
        key = head.get('key', head.get('id', '?'))
        raise SingleItemOverflowError(
            key, exc.needed_tokens, exc.available_tokens,
            detail=f'人名审查候选 {key} 超出模型配置容量，请调大上下文窗口/最大输出长度。',
        ) from exc


def _plan_name_batches(rows: list, *, stage: str, translator, include_ctx: bool,
                       tracker=None) -> list[list]:
    """按动态 token 预算与阶段条数上限把人名审查候选分成多批。"""
    if not rows:
        return []
    batches = []
    rem = list(rows)
    while rem:
        b = _plan_next_name_batch(
            rem, stage=stage, translator=translator,
            include_ctx=include_ctx, tracker=tracker,
        )
        if not b:
            break
        batches.append(b)
        rem = rem[len(b):]
    return batches


def _verify_unchanged_before_commit(db, pending_rows: list[tuple[dict, dict]]) -> dict:
    """提交前批量核对原文、译文、角色及人工状态是否未变，跳过已变更/已人工确认项。"""
    if not pending_rows:
        return {}
    by_kind: dict[str, list[tuple[dict, dict]]] = {'dialogue': [], 'ui': []}
    for r, item in pending_rows:
        by_kind.setdefault(r['kind'], []).append((r, item))

    safe_map = {}
    for kind, pairs in by_kind.items():
        getter = getattr(db, 'get_dialogue' if kind == 'dialogue' else 'get_ui_text', None)
        for r, item in pairs:
            if callable(getter):
                cur = getter(r['id'])
                if not cur:
                    continue
                if cur.get('original_text', '') != r.get('original', ''):
                    continue
                if (cur.get('translated_text') or '') != (r.get('raw') or ''):
                    continue
                if kind == 'dialogue' and (cur.get('character') or '') != (r.get('speaker') or ''):
                    continue
                if cur.get('name_reviewed', 0) != 0:
                    continue
            safe_map[r['ai_key']] = item
    return safe_map


def review(db, translator, mode, pending, keys, job, full_scope=False):
    names = db.name_templates()
    rows = scan(db, pending, full_scope or mode == 'deep')
    targets = [r for r in rows if r['status'] not in ('ignored', 'approved') and
               (r['key'] in keys if keys is not None else
                needs_ai(r, mode == 'deep'))]
    return review_targets(
        db, translator, targets, job,
        force=(keys is not None or mode != 'smart'),
        mode=mode,
        single=(mode == 'one'),
    )


def review_targets(db, translator, targets, job, force=False, *,
                   mode: str = '', single: bool = False):
    """分阶段批量人名关联审查（并发默认 2，阶段结束/取消/异常前批量校验写库）。

    - 单条模式（single=True）：强制独立精审，不混入其他条目
    - 阶段 1（初审）：smart 32/80，deep 20/40（首轮带上下文与文件信息）
    - 阶段 2（精审队列）：汇总所有低置信/不确定/缺失项按 8/16 批量精审
    - 阶段 3（实质分歧核实）：规范化 links 顺序后仅对实质分歧按 4/8 批量独立核实；
      两轮同为 uncertain 或一致低置信直接转人工，不触发第三轮
    """
    names = db.name_templates()
    eff_mode = mode or ('one' if single else ('deep' if force else 'smart'))
    m_id = model_cache_id(translator)
    p_ver = current_prompt_version()
    total = len(targets)
    if not total:
        return dict(reviewed=0, decided=0, manual_needed=0, failed=0, requests=0)

    def _stamp_item(item: dict) -> dict:
        out = dict(item)
        out['links'] = canonical_links(out.get('links') or [])
        out['cache_tier'] = _compute_cache_tier(out)
        out['cache_model_id'] = m_id
        out['cache_prompt_version'] = p_ver
        out['cache_algo_version'] = ALGO_VERSION
        out['cache_review_stage'] = eff_mode
        out['reviewed_at'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
        return out

    pending_commit: list[tuple[dict, dict]] = []
    committed_keys: set[str] = set()
    decided_count = 0
    manual_count = 0
    failed = 0
    request_count = 0

    def _flush_commits():
        nonlocal pending_commit
        if not pending_commit:
            return
        safe_map = _verify_unchanged_before_commit(db, pending_commit)
        if safe_map:
            db.cache_reviews(safe_map)
        pending_commit = []

    def _record_final(r: dict, item: dict):
        nonlocal decided_count, manual_count
        stamped = _stamp_item(item)
        pending_commit.append((r, stamped))
        committed_keys.add(r['key'])
        if stamped['cache_tier'] == 'high' and stamped['status'] != 'uncertain':
            decided_count += 1
        else:
            manual_count += 1

    def _run_stage_batches(stage_rows: list, *, stage_name: str, prompt_id: str,
                           include_ctx: bool, stage_label_cn: str,
                           base_progress: float, span_progress: float,
                           on_batch_done=None) -> dict:
        nonlocal request_count
        if not stage_rows:
            return {}
        answers: dict = {}
        parent_ctx = get_request_context()
        remaining = list(stage_rows)
        total_rows = len(stage_rows)
        done_rows = 0

        def _exec(batch):
            trunc_flag: list = []
            got = run_with_request_context(
                parent_ctx,
                _ask, translator, batch, names, include_ctx,
                prompt_id=prompt_id, stage_label=stage_name,
                include_context=include_ctx,
                trunc_flag=trunc_flag,
            )
            return got, bool(trunc_flag)

        def _retry_empty(batch, was_truncated: bool):
            nonlocal request_count
            if was_truncated and len(batch) > 1:
                # 输出截断时二分拆批重试，避免按原大批量反复超限
                mid = len(batch) // 2
                combined = {}
                for sub in (batch[:mid], batch[mid:]):
                    job.check_cancelled()
                    request_count += 1
                    sub_got, _ = _exec(sub)
                    combined.update(sub_got)
                return combined
            job.check_cancelled()
            request_count += 1
            retry_got, _ = _exec(batch)
            return retry_got

        def _finish_batch(batch, got, was_truncated: bool):
            nonlocal done_rows
            if not got:
                got = _retry_empty(batch, was_truncated)
            answers.update(got)
            if on_batch_done is not None:
                on_batch_done(batch, got)
            done_rows += len(batch)
            frac = done_rows / max(1, total_rows)
            job.emit_progress(
                min(0.99, base_progress + span_progress * frac),
                f'{stage_label_cn} {done_rows}/{total_rows}')

        max_workers = max(1, NAME_REVIEW_CONCURRENCY)
        if max_workers <= 1:
            while remaining:
                job.check_cancelled()
                b = _plan_next_name_batch(
                    remaining, stage=stage_name, translator=translator,
                    include_ctx=include_ctx,
                )
                remaining = remaining[len(b):]
                request_count += 1
                got, was_trunc = _exec(b)
                _finish_batch(b, got, was_trunc)
            return answers

        # 有限并发滚动提交：每次仅提交至多 NAME_REVIEW_CONCURRENCY 批，
        # 每完成一批立刻落库/分流，并基于最新 RUNTIME_TRACKER 统计动态规划下一批。
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            in_flight: dict = {}

            def _fill_slots():
                nonlocal remaining, request_count
                while remaining and len(in_flight) < max_workers:
                    job.check_cancelled()
                    b = _plan_next_name_batch(
                        remaining, stage=stage_name, translator=translator,
                        include_ctx=include_ctx,
                    )
                    remaining = remaining[len(b):]
                    request_count += 1
                    in_flight[pool.submit(_exec, b)] = b

            try:
                _fill_slots()
                while in_flight:
                    done_set, _ = wait(in_flight, return_when=FIRST_COMPLETED)
                    for fut in done_set:
                        b = in_flight.pop(fut)
                        got, was_trunc = fut.result()
                        _finish_batch(b, got, was_trunc)
                        job.check_cancelled()
                    _fill_slots()
            except Exception:
                for fut in in_flight:
                    fut.cancel()
                raise
        return answers

    try:
        # 单条核对：强制精审且绝不混入其他条目
        if single or (eff_mode == 'one' and len(targets) == 1):
            for idx, r in enumerate(targets, 1):
                job.check_cancelled()
                request_count += 1
                ans = _ask(
                    translator, [r], names, True,
                    prompt_id='name_review.refine',
                    stage_label='name_review_r2',
                    include_context=True,
                ).get(r['key'])
                if not ans:
                    job.check_cancelled()
                    request_count += 1
                    ans = _ask(
                        translator, [r], names, True,
                        prompt_id='name_review.refine',
                        stage_label='name_review_r2',
                        include_context=True,
                    ).get(r['key'])
                if not ans:
                    failed += 1
                else:
                    _record_final(r, ans)
                    _flush_commits()
                job.emit_progress(idx / max(1, total), f'单条精审 {idx}/{total}')
            _flush_commits()
        else:
            # 阶段 1：初审（smart 32/80；deep 20/40 且首轮带上下文与文件信息）
            # 每完成一批立即分流：明确高置信直接入库，疑难项进二轮队列
            is_deep = (eff_mode == 'deep' or force)
            r1_stage = 'name_review_deep' if is_deep else 'name_review_smart'
            r1_prompt = 'name_review.refine' if is_deep else 'name_review.initial'
            r2_queue = []

            def _on_r1_batch(batch, got):
                for r in batch:
                    first = got.get(r['key'])
                    if (first and first['confidence'] == 'high'
                            and first['status'] not in ('uncertain', 'partial')):
                        _record_final(r, first)
                    else:
                        r2_queue.append(r)
                _flush_commits()

            r1_answers = _run_stage_batches(
                targets,
                stage_name=r1_stage,
                prompt_id=r1_prompt,
                include_ctx=is_deep,
                stage_label_cn='人名初审',
                base_progress=0.0,
                span_progress=0.5,
                on_batch_done=_on_r1_batch,
            )

            # 阶段 2：汇总疑难项批量精审（8/16），每批完成即落库或进入三轮队列
            r3_queue = []  # list of (row, first_ans, second_ans)
            if r2_queue:
                job.check_cancelled()

                def _on_r2_batch(batch, got):
                    nonlocal failed
                    for r in batch:
                        first = r1_answers.get(r['key'])
                        second = got.get(r['key'])
                        if not second:
                            if first:
                                _record_final(r, first)
                            else:
                                failed += 1
                            continue
                        if first and has_substantive_conflict(first, second):
                            r3_queue.append((r, first, second))
                        else:
                            # 两轮均为 uncertain 或规范化结论一致（含一致低置信）→ 直接落库转人工，不发第三轮
                            _record_final(r, second)
                    _flush_commits()

                _run_stage_batches(
                    r2_queue,
                    stage_name='name_review_r2',
                    prompt_id='name_review.refine',
                    include_ctx=True,
                    stage_label_cn='人名精审',
                    base_progress=0.5,
                    span_progress=0.3,
                    on_batch_done=_on_r2_batch,
                )

            # 阶段 3：仅对实质分歧项按 4/8 批量独立核实，每批完成即落库
            if r3_queue:
                job.check_cancelled()
                r3_meta = {r['key']: (r, first, second) for r, first, second in r3_queue}
                r3_rows = [
                    dict(r, reason='独立核实语义、角色身份与出现位置')
                    for r, _, _ in r3_queue
                ]

                def _on_r3_batch(batch, got):
                    for row in batch:
                        orig_r, first, second = r3_meta[row['key']]
                        third = got.get(row['key'])
                        if third and _vote_key(third) in (_vote_key(first), _vote_key(second)):
                            _record_final(orig_r, third)
                        else:
                            _record_final(orig_r, dict(
                                status='uncertain', confidence='low', links=[],
                                reason='多轮判定不一致，请人工核对', name='',
                            ))
                    _flush_commits()

                _run_stage_batches(
                    r3_rows,
                    stage_name='name_review_r3',
                    prompt_id='name_review.verify',
                    include_ctx=True,
                    stage_label_cn='人名独立核实',
                    base_progress=0.8,
                    span_progress=0.19,
                    on_batch_done=_on_r3_batch,
                )

            job.emit_progress(1.0, f'人名审查完成 {len(committed_keys)}/{total}')
    except (RequestCancelledError, Exception):
        # 取消或异常前仍批量提交本阶段已通过校验的有效结果
        try:
            _flush_commits()
        except Exception:
            pass
        raise

    if failed:
        raise ValueError(f'{failed} 条未获得有效的人名判定，其他结果已保存，可重新审查')
    return dict(
        reviewed=len(committed_keys),
        decided=decided_count,
        manual_needed=manual_count,
        failed=failed,
        requests=request_count,
    )
