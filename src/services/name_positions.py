"""审查位置的服务端投影与提交校验。模板只承担渲染，决定独立保留。"""
from collections import defaultdict, deque
import re
from uuid import uuid4

from services.name_template import TOKEN, validate

OPEN = {'pending', 'deferred'}
IDENTITY = {'bind', 'omitted', 'pronoun'}


def _key(p):
    return p['source'], p.get('source_n', 1)


def _link(p):
    return dict(id=p['id'], source=p['source'], source_n=p['source_n'],
                target=p.get('target', ''), target_n=p.get('target_n', 1))


def _span(p):
    return p['start'], p['end']


def _legacy_spans(text, template, names):
    """仅还原能与原始文本逐字对齐的历史模板，绝不使用当前译名猜测旧位置。"""
    from services.name_review import binding_parts
    ids = iter(TOKEN.findall(template or ''))
    pos, result = 0, []
    for part in binding_parts(text, template, names):
        value = part['text']
        if part['marked']:
            n = next((n for n, match in enumerate(re.finditer(re.escape(value), text), 1)
                      if match.start() == pos), None)
            if n is None:
                return []
            result.append((int(next(ids)), pos, pos + len(value), value, n))
        pos += len(value)
    return result


def _legacy(item, raw_row, names, positions):
    source = _legacy_spans(item['original'], raw_row['src'], names)
    targets = defaultdict(deque)
    for cid, _, _, text, n in _legacy_spans(item['raw'], raw_row['dst'], names):
        targets[cid].append((text, n))
    seen = set()
    risk = not source and bool(raw_row['src'] or raw_row['dst'])
    for cid, start, end, text, n in source:
        seen.add((start, end))
        p = positions.setdefault((start, end), dict(
            occurrence_id=f"{item['key']}:{start}-{end}", source=text, source_n=n,
            start=start, end=end, candidates=[], excluded=False))
        target, target_n = targets[cid].popleft() if targets[cid] else ('', 1)
        valid = str(cid) in names.names and (not item['is_translated'] or target)
        p.update(origin='legacy', decision='bind' if valid else 'pending',
                 id=cid, target=target, target_n=target_n, reason='历史模板')
        risk |= not valid or p['excluded'] or cid not in p['candidates']
    # 只有新发现的重名位置未覆盖时，先核对角色身份。既有绑定不改，分组后仍复核遗漏。
    duplicate_spans = {_span(s) for s in item['role_unresolved_spans'] if s['reason_code'] == 'duplicate_name'}
    missing = {span for span, p in positions.items() if span not in seen and not p['excluded']}
    if (names.ruleset == 'v3' and not raw_row['reviewed'] and item['status'] == 'partial'
            and not risk and not any(targets.values()) and missing and missing == duplicate_spans
            and not item['occurrence_unresolved_spans'] and not item['invalid_binding']):
        item.update(action_scope='role', task_type='role')
    for span, p in positions.items():
        if span not in seen and not p['excluded']:
            # 旧模板没有记录这一处是有意排除还是漏绑，不能用新规则代替用户决定。
            p.update(decision='pending', target='', target_n=1, reason='旧模板未覆盖此处')
            risk = True
    item['positions'] = sorted(positions.values(), key=_span)
    if risk or any(targets.values()):
        item['reason_codes'].append('legacy_coverage')
        item['historical_risk'] = True


def project(item, analysis, raw_row, names):
    """显示真实命中位置，复核保留的决定。无历史的旧项目不从缺失链接猜测排除意图。"""
    from services.name_decisions import reconcile
    links = {_key(link): link for link in item['fixed_links']}
    positions = {}
    for o in analysis['occurrences']:
        start, end = o['start'], o['end']
        excluded = o['decision'] == 'excluded'
        link = links.get((o['text'], o['source_n']))
        ids = sorted(map(int, o['effective_candidates']))
        p = dict(occurrence_id=f"{item['key']}:{start}-{end}", source=o['text'],
                 source_n=o['source_n'], start=start, end=end, candidates=ids,
                 decision='ordinary' if excluded else ('bind' if link else 'pending'),
                 id=int(o.get('auto_id') or (ids[0] if len(ids) == 1 else 0)),
                 target='', target_n=1, excluded=excluded, origin='rule',
                 reason=o.get('rule_detail') or o.get('reason_code', ''))
        if link:
            p.update(_link(link))
        positions[start, end] = p
    record = raw_row.get('_decisions')
    item['positions'] = list(positions.values())
    if not record or raw_row['reviewed'] < 0:
        if not record and (raw_row['reviewed'] > 0 or raw_row['dst']):
            _legacy(item, raw_row, names, positions)
        return
    reconciled = reconcile(record, item, names)
    saved = [p for p in reconciled if p['start'] >= 0]
    if len(saved) != len(reconciled):
        item['historical_risk'] = True
    # 暂缓没有确定身份。新规则已排除的位置沿用当前规则，保留数据库中的原始决定及历史。
    current = [p for p in saved if not (
        p['decision'] == 'deferred' and positions.get(_span(p), {}).get('excluded')
    )]
    dropped_deferred = len(current) < len(saved)
    saved = current
    for p in saved:
        key = _span(p)
        cur = positions.get(key)
        if cur:
            p = dict(p, candidates=cur['candidates'], excluded=cur['excluded'])
        if p.get('review_scope') == 'target':
            p = dict(p, reason='译文已变化，原文角色保留，请重新选择译文对应位置')
        elif p.get('review_scope') == 'identity':
            p = dict(p, reason='角色已删除或合并，请重新选择角色')
        positions[key] = p
    item['positions'] = ordered = sorted(positions.values(), key=_span)
    if item.get('invalid_binding'):
        return
    # 新识别的位置同样需要复核，禁止旧的整句已确认状态覆盖它。
    saved_keys = {_span(p) for p in saved}
    missing = [p for p in ordered if p['decision'] in OPEN or
               (not p['excluded'] and _span(p) not in saved_keys)]
    if dropped_deferred and not missing and not item.get('historical_risk'):
        if saved:
            item.update(status='approved', action_scope='none', links=[], pending_fragment_count=0,
                        reason='其余位置已按规则排除', reason_codes=['manual_approved'],
                        bound=sorted({p['id'] for p in saved if p['id']}),
                        unresolved_spans=[], occurrence_unresolved_spans=[], role_unresolved_spans=[])
        return
    if not missing and raw_row['reviewed'] > 0 and saved and not item.get('historical_risk'):
        return
    locks = {_span(p) for p in saved if p['decision'] not in OPEN}
    fixed = [_link(p) for p in ordered if p['decision'] == 'bind' and _span(p) in locks]
    unresolved = [o for o in analysis['occurrences'] if (o['start'], o['end']) not in locks
                  and o['decision'] != 'excluded']
    item.update(status='partial' if locks else 'uncertain', action_scope='occurrence', task_type='fragment',
                reason='已保存部分决定，仍有位置需要核对', reason_codes=['position_pending'],
                fixed_links=fixed, links=[], pending_fragment_count=len(missing),
                unresolved_spans=unresolved,
                occurrence_unresolved_spans=[o for o in unresolved if o not in item['role_unresolved_spans']],
                role_unresolved_spans=[o for o in item['role_unresolved_spans']
                                       if (o['start'], o['end']) not in locks])
    if item.get('historical_risk'):
        item.update(invalid_binding=True, reason='历史位置无法安全迁移，请重新核对',
                    reason_codes=['invalid_binding'])
    if item['role_unresolved_spans'] and (not item['occurrence_unresolved_spans']
                                          or item['role_blocks_occurrence']):
        item.update(action_scope='role', task_type='role')


def present_suggestions(item):
    """把 AI 的建议填到同一位置，不从 hits 推导序号。"""
    if item['confidence'] == 'rule':
        return
    links = {_key(link): link for link in item['links']}
    answers = {_key(a): a for a in item.get('ai_position_answers') or ()}
    ordinary = {(s['start'], s['end']) for s in item.get('ordinary_spans', [])
                if isinstance(s, dict) and 'start' in s and 'end' in s}
    for p in item['positions']:
        if p['excluded'] or p['decision'] not in OPEN:
            continue
        answer = answers.get(_key(p))
        link = links.get(_key(p))
        if answer:
            p.update(**_link(answer), decision=answer['decision'], origin='ai',
                     reason=answer.get('reason') or item['reason'])
        elif link:
            p.update(**_link(link), decision='bind', origin='ai', reason=item['reason'])
        elif _span(p) in ordinary or item.get('unresolved_ordinary'):
            p.update(decision='ordinary', origin='ai', reason=item['reason'])


def _requests(row, change):
    # 兼容按 links 提交的快捷确认。服务端索引行本身也用于跨页确认。
    if change.get('positions') is not None and 'status' not in change:
        if change.get('links'):
            raise ValueError('请仅提交一份位置决定')
        return change['positions']
    links = change.get('links') or []
    if not links:
        raise ValueError('至少需要一处关联')
    out = [dict(l, decision='bind') for l in links if isinstance(l, dict)]
    if len(out) != len(links):
        raise ValueError('关联格式无效')
    if links == row['links']:
        draft = dict(row, positions=[dict(p) for p in row['positions']])
        present_suggestions(draft)
        out.extend(p for p in draft['positions'] if p['decision'] in ('ordinary', 'omitted', 'pronoun')
                   and p['origin'] in ('ai', 'manual'))
    return out


def prepare(row, change, names):
    """以服务端位置为准。手工例外只可放宽候选归属，不能放宽保护区与边界。"""
    from services.name_review import _resolve_link_span, _replace, build_templates
    known = {_span(p): p for p in row['positions']}
    received = {}
    has_tr = row['is_translated']
    for req in _requests(row, change):
        source, n = req.get('source'), req.get('source_n', 1)
        span = _resolve_link_span(row['original'], source, n)
        a, b = span
        action = req.get('decision')
        if not isinstance(action, str) or action not in OPEN | IDENTITY | {'ordinary'}:
            raise ValueError('未知的人名处理决定')
        expected = known.get(span)
        if span in received or (req.get('start', a), req.get('end', b)) != span:
            raise ValueError('原文位置重复或序号已变化')
        if expected and req.get('occurrence_id', expected['occurrence_id']) != expected['occurrence_id']:
            raise ValueError('位置标识已变化，请刷新后重新选择')
        if not expected and req.get('override') is not True:
            raise ValueError('新增位置需要明确手动覆盖')
        candidates = expected['candidates'] if expected else []
        cid = req.get('id', 0)
        if type(cid) is not int:
            raise ValueError('角色编号无效')
        if action in IDENTITY:
            if str(cid) not in names.names:
                raise ValueError('请指定有效角色')
            if action != 'bind' and not has_tr:
                raise ValueError('未译文本不能选择译文省略或代词')
            exception = not expected or expected['excluded'] or cid not in candidates
            previous = expected and expected['origin'] == 'manual' and expected['id'] == cid
            if exception and not previous and req.get('override') is not True:
                raise ValueError(f'「{source}」第 {n} 处已排除或角色不在候选中，请明确覆盖')
        elif (action == 'pending' and expected and expected.get('review_scope') == 'target'
              and cid and cid == expected['id']):
            # 编辑其他位置时保留已确认的原文身份。显式重置会清空角色 ID。
            received[span] = expected
            continue
        else:
            cid = 0
        target = req.get('target', '') if has_tr and action in ('bind', 'pronoun') else ''
        target_n = req.get('target_n', 1) if target else 1
        if not isinstance(target, str) or type(target_n) is not int or target_n < 1:
            raise ValueError('译文片段无效')
        evidence = 'manual'
        if expected and (action, cid, target, target_n) == (
                expected['decision'], expected['id'], expected['target'], expected['target_n']):
            evidence = expected.get('evidence', expected['origin'])
        if any(_key(answer) == (source, n) and action == answer.get('decision')
               and cid == answer.get('id') and target == answer.get('target', '')
               and target_n == answer.get('target_n', 1)
               for answer in row.get('ai_position_answers') or ()):
            evidence = 'ai'
        received[span] = dict(
            occurrence_id=expected['occurrence_id'] if expected else uuid4().hex,
            source=source, source_n=n, start=a, end=b, candidates=candidates,
            decision='deferred' if action == 'pending' else action, id=cid, target=target, target_n=target_n,
            excluded=bool(expected and expected['excluded']), origin='manual',
            override=req.get('override') is True or bool(expected and expected.get('override')),
            reason='人工确认' if action not in OPEN else '等待核对',
            evidence=evidence if evidence in ('rule', 'ai') else 'manual')
    if not received:
        raise ValueError('请选择需要处理的位置')
    for span, p in known.items():
        if span in received or (p['excluded'] and p['origin'] == 'rule'):
            continue
        if p['origin'] == 'manual':
            received[span] = p
        else:
            received[span] = dict(p, decision='deferred', id=0, target='', target_n=1, origin='manual')
    positions = sorted(received.values(), key=_span)
    missing = [p for p in positions if p['decision'] in OPEN]
    if missing and not change.get('partial_save'):
        detail = '、'.join(f"「{p['source']}」第 {p['source_n']} 处" for p in missing[:10])
        raise ValueError(f'尚有 {len(missing)} 处未处理：{detail}。请明确决定或保存进度')
    for left, right in zip(positions, positions[1:]):
        if left['end'] > right['start']:
            raise ValueError('原文位置重叠')
    translated = [_link(p) for p in positions if p['decision'] == 'bind']
    if has_tr:
        # 多次同角色提及合译为一个名字时，只在译文生成一个标记。
        translated = list({(l['id'], l['target'], l['target_n']): l for l in translated}.values())
    identities = [_link(p) for p in positions if p['decision'] in IDENTITY
                  or (p.get('review_scope') == 'target' and p['id'])]
    # 普通词和待处理的自选位置也不得绕过保护区。
    for p in positions:
        if _span(p) not in known and p['decision'] not in IDENTITY:
            _replace(row['original'], [p], 'source', lang=row['source_lang'])
    src = dst = ''
    if translated:
        src, dst = build_templates(row, translated, names)
    if len(identities) > len(translated):
        src, _ = build_templates(dict(row, is_translated=False), identities, names)
        validate(src, dst, allow_detached=True)
    return src, dst, int(not missing), positions
