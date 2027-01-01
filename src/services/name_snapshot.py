"""按需保存全量审查结果。概览和人名管理只读取小型摘要。"""
import json
import zlib
from itertools import islice

from services.name_matching.analyzer import ANALYZER_VERSION

VERSION = '4/positions/' + ANALYZER_VERSION


def read_summary(db):
    with db._lock:
        if db._conn is None:
            db.connect()
        row = db._conn.execute(
            'SELECT version,dirty,summary FROM name_scan_summary WHERE id=1'
        ).fetchone()
    if row:
        try:
            result = json.loads(row[2])
            if isinstance(result, dict) and 'row_count' in result:
                return dict(result, scanned=True, stale=bool(row[1] or row[0] != VERSION))
        except (TypeError, ValueError):
            pass
    return dict(scanned=False, stale=False, count=0, occurrence_check=0, role_check=0,
                conflict=0, role_issues=0, discovery_words=0, buckets={})


def read_pages(conn):
    row = conn.execute(
        'SELECT summary FROM name_scan_summary WHERE id=1 AND version=? AND dirty=0', (VERSION,)
    ).fetchone()
    if not row:
        return None
    pages = conn.execute('SELECT payload FROM name_scan_pages ORDER BY seq').fetchall()
    # 后读的单行覆盖相同 key，保留基础页中的顺序。
    pages.extend(conn.execute('SELECT payload FROM name_scan_edits'))
    return row[0], pages


def decode_index(snapshot):
    summary, pages = snapshot
    try:
        index = {}
        for (payload,) in pages:
            for item in json.loads(zlib.decompress(payload)):
                if item['proposed']:
                    item['proposed'] = {int(k): v for k, v in item['proposed'].items()}
                index[item['key']] = item
        if len(index) == json.loads(summary)['row_count']:
            return index
    except (zlib.error, ValueError, KeyError, TypeError):
        pass
    return None


def save_scan(db, *, force=False, cancel=None, progress=None):
    """建项或用户发起审查/刷新时运行。计算期间若有编辑，不发布过期快照。"""
    from services.name_review import group, build_discovery_summary, compute_mutually_exclusive_buckets
    from services.name_policy import build_role_report

    def check_cancel():
        if cancel and cancel.is_set():
            raise InterruptedError('扫描已取消')

    def report(value, text):
        check_cancel()
        if progress:
            progress(value, text)

    def phase(start, end, label):
        def advance(done, total):
            report(start + (end - start) * done / max(1, total),
                   f'{label}... ({done}/{total})' if total else f'{label}...')
        return advance

    check_cancel()
    with db._lock:
        if db._conn is None:
            db.connect()
        stamp = db._review_stamp(True, True)
    report(0, '正在读取审查文本…')
    classify_progress = phase(.05, .67, '正在匹配人名')
    rows = db.review_index(True, True, rescan=force, progress=classify_progress).values()
    classify_progress(len(rows), len(rows))
    role_progress = phase(.68, .82, '正在统计角色提及')
    roles_report = build_role_report(db, progress=role_progress)
    report(.82, '正在汇总审查分类…')
    disc = build_discovery_summary(rows)
    layers = db.get_tl_layer_summary()
    occurrence = sum(group(r) == 'check' and r['action_scope'] == 'occurrence' for r in rows)
    roles = sum(group(r) == 'check' and r['action_scope'] == 'role' for r in rows)
    conflicts = [r for r in rows if group(r) == 'conflict']
    summary = dict(
        row_count=len(rows), count=occurrence, occurrence_check=occurrence,
        role_check=roles, role_affected_rows=roles, role_issues=roles_report['role_issues_count'],
        shared_dynamic_issues=sum(g['pending'] for g in roles_report['shared_dynamic_groups']),
        conflict=len(conflicts), historical_risk=sum(
            r['status'] == 'wrong' or 'invalid_binding' in r['reason_codes']
            or bool(r.get('historical_risk')) for r in rows),
        discovery_words=disc['word_count'], discovery_rows=disc['row_count'],
        buckets=compute_mutually_exclusive_buckets(rows),
        project_language=roles_report.get('project_language', 'und'),
        tl_target_language=layers['target_language'], has_multiple_layers=layers['has_multiple_layers'],
    )
    pages = []
    it = iter(rows)
    pack_progress = phase(.85, .98, '正在整理审查结果')
    packed = 0
    while chunk := list(islice(it, 512)):
        check_cancel()
        raw = json.dumps(chunk, ensure_ascii=False, separators=(',', ':')).encode()
        pages.append(zlib.compress(raw, 1))
        packed += len(chunk)
        pack_progress(packed, len(rows))
    report(.99, '正在保存审查结果…')
    with db.exclusive_transaction() as conn:
        if db._review_stamp(True, True) != stamp:
            raise ValueError('项目数据已变化，请重新打开人名关联审查')
        # 单条人工处理通常只改变一个分页，避免重写整库审查历史。
        conn.execute('DELETE FROM name_scan_edits')
        conn.execute('DELETE FROM name_scan_pages WHERE seq>=?', (len(pages),))
        conn.executemany('''INSERT INTO name_scan_pages(seq,payload) VALUES (?,?)
                            ON CONFLICT(seq) DO UPDATE SET payload=excluded.payload
                            WHERE payload<>excluded.payload''', enumerate(pages))
        conn.execute('''INSERT INTO name_scan_summary(id,version,dirty,summary) VALUES(1,?,0,?)
                        ON CONFLICT(id) DO UPDATE SET version=excluded.version, dirty=0, summary=excluded.summary
                        WHERE dirty<>0 OR version<>excluded.version OR summary<>excluded.summary''',
                     (VERSION, json.dumps(summary, ensure_ascii=False)))
        check_cancel()
    return dict(summary, scanned=True, stale=False)


def refresh_stale_scan(db):
    """合并快速切换分类时同时到达的保存请求。"""
    with db._review_save_lock:
        summary = read_summary(db)
        return save_scan(db) if summary['stale'] else summary


def patch_review_pages(conn, before, after, touched, summary):
    """只在干净、顺序未变的完整快照上应用人工处理差异，与处理本身一起提交。"""
    from services.name_review import group, compute_mutually_exclusive_buckets
    if (not summary or not summary['scanned'] or summary['stale']
            or len(before) != len(after) or len(after) != summary['row_count']):
        return
    keys = {r['key'] for r in touched}

    def pending_roles(row):
        if group(row) == 'check':
            return row.get('role_unresolved_spans') or row.get('reverse_role')
        return None

    if len(keys) > 512 or any(k not in after or (pending_roles(before[k]) or []) !=
                             (pending_roles(after[k]) or []) for k in keys):
        return
    if any(before[k]['discovery_refs'] != after[k]['discovery_refs'] for k in keys):
        refs = [r['discovery_refs'] for r in after.values() if r['discovery_refs']]
        summary['discovery_rows'] = len(refs)
        summary['discovery_words'] = len({w.casefold() for words in refs for w in words})
    new = [after[k] for k in keys]
    for sign, rows in ((-1, touched), (1, new)):
        for bucket, count in compute_mutually_exclusive_buckets(rows).items():
            summary['buckets'][bucket] += sign * count
        for r in rows:
            if r.get('historical_risk') or r['status'] == 'wrong' or 'invalid_binding' in r['reason_codes']:
                summary['historical_risk'] += sign
    summary['count'] = summary['occurrence_check'] = summary['buckets']['occurrence']
    summary['role_affected_rows'] = summary['role_check'] = summary['buckets']['role_only']
    summary['conflict'] = summary['buckets']['conflict']
    summary.pop('scanned')
    summary.pop('stale')
    # 分散在数十页的少量变动只保存行差异，下次完整保存时合并。
    conn.executemany('INSERT OR REPLACE INTO name_scan_edits(row_key,payload) VALUES(?,?)',
                     ((r['key'], zlib.compress(json.dumps([r], ensure_ascii=False,
                                                          separators=(',', ':')).encode(), 1)) for r in new))
    conn.execute('UPDATE name_scan_summary SET dirty=0,summary=? WHERE id=1',
                 (json.dumps(summary, ensure_ascii=False),))
