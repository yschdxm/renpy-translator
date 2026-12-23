"""应用库的无正文用量统计。调用方持应用库锁并负责提交或回滚。"""
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime

from usage_accounting import PRICE_FIELDS, cost_units, format_cost, normalized

_SCHEMA = """
CREATE TABLE IF NOT EXISTS api_usage_baseline AS SELECT * FROM api_usage_daily;
CREATE TABLE IF NOT EXISTS usage_projects (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, last_hour TEXT
);
CREATE TABLE IF NOT EXISTS usage_prices (
    config TEXT NOT NULL, model TEXT NOT NULL, version INTEGER NOT NULL,
    effective_at TEXT NOT NULL, currency TEXT NOT NULL,
    input TEXT, output TEXT, cache_read TEXT, cache_write TEXT,
    retired INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(config,model,version)
);
CREATE TABLE IF NOT EXISTS usage_sends (digest BLOB PRIMARY KEY) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS usage_hourly (
    day TEXT NOT NULL, hour TEXT NOT NULL, offset TEXT NOT NULL,
    provider TEXT NOT NULL, model TEXT NOT NULL, task_type TEXT NOT NULL,
    project_id TEXT NOT NULL, config TEXT NOT NULL,
    ok INTEGER NOT NULL, status INTEGER NOT NULL, version INTEGER NOT NULL,
    currency TEXT NOT NULL, previous TEXT NOT NULL, amount TEXT NOT NULL,
    calls INTEGER NOT NULL, retries INTEGER NOT NULL, priced INTEGER NOT NULL,
    known INTEGER NOT NULL, cache_known INTEGER NOT NULL, measured INTEGER NOT NULL,
    input INTEGER, output INTEGER, cached INTEGER, written INTEGER,
    PRIMARY KEY(day,hour,offset,provider,model,task_type,project_id,config,
                ok,status,version,currency,previous)
) WITHOUT ROWID;
"""


def initialize(conn: sqlite3.Connection) -> None:
    """日表升级完成后只复制一次历史基线，之后日表继续供旧接口使用。"""
    conn.executescript(_SCHEMA)
    # 旧明细仅供查看，不能把残存样本当成某小时的完整用量。首次升级记录编号边界。
    # 已写入小时表的库跳过对应的最新明细，裁剪只会从最早的记录开始。
    with conn:
        conn.execute('''
            INSERT INTO settings(key, value)
            SELECT 'usage_daily_last_id', COALESCE((
                SELECT id FROM api_log_entries ORDER BY id DESC LIMIT 1
                OFFSET (SELECT COALESCE(SUM(calls), 0) FROM usage_hourly)
            ), 0)
            WHERE NOT EXISTS (SELECT 1 FROM settings WHERE key='usage_daily_last_id')
        ''')
    conn.create_function('add_units', 2, lambda a, b: str(int(a) + int(b)))


def price_for(conn: sqlite3.Connection, config: str, model: str) -> dict:
    """读取最新版本。未设价的配置返回空白模板，不落库。"""
    row = conn.execute('''SELECT config,model,version,effective_at,currency,
                                 input,output,cache_read,cache_write
                          FROM usage_prices WHERE config=? AND model=? AND retired=0
                          ORDER BY version DESC LIMIT 1''', (config, model)).fetchone()
    return dict(row) if row else dict(config=config, model=model, version=0,
                                      currency='CNY', **dict.fromkeys(PRICE_FIELDS))


def save_price(conn: sqlite3.Connection, price: dict) -> dict | None:
    """以事务内当前版本为前提追加新单价。冲突时不写入。"""
    conn.execute('BEGIN IMMEDIATE')
    current = price_for(conn, price['config'], price['model'])
    if current['version'] != price['version']:
        return None
    last = conn.execute('SELECT max(version) FROM usage_prices WHERE config=? AND model=?',
                        (price['config'], price['model'])).fetchone()[0]
    saved = dict(price, effective_at=datetime.now().astimezone().isoformat(), version=(last or 0) + 1)
    conn.execute('''INSERT INTO usage_prices(config,model,version,effective_at,currency,
                    input,output,cache_read,cache_write)
                    VALUES(:config,:model,:version,:effective_at,:currency,
                           :input,:output,:cache_read,:cache_write)''', saved)
    return saved


def record_hour(conn: sqlite3.Connection, record: dict, meta: dict, counts: dict,
                provider: str, model: str, task: str) -> bool:
    """登记一次发送，向明细写入其费用。重复回调返回 False，不再写任何表。"""
    if send_id := meta.get('send_id'):
        digest = hashlib.sha256(send_id.encode()).digest()
        if not conn.execute('INSERT OR IGNORE INTO usage_sends VALUES(?)', (digest,)).rowcount:
            return False
    price = meta.get('price') or {}
    amount = cost_units(counts, price, read_only_cache=record.get('read_only_cache', False))
    ts = record['ts']
    retry = int(record.get('attempt', 1) > 1)
    if amount is not None:
        meta['cost'] = format_cost(amount)
    # 老调用方没有项目身份，保持传入的诊断 meta 原样。非项目请求显式标为 none。
    project_id = meta.get('project_id', 'legacy')
    if project_id not in ('none', 'legacy'):
        conn.execute('''INSERT INTO usage_projects VALUES(?,?,?)
                        ON CONFLICT(id) DO UPDATE SET name=excluded.name,last_hour=excluded.last_hour
                        WHERE last_hour IS NOT NULL AND excluded.last_hour >= last_hour''',
                     (project_id, meta.get('project', ''), ts[:13]))
    conn.execute('''
        INSERT INTO usage_hourly(
            day,hour,offset,provider,model,task_type,project_id,config,ok,status,version,currency,
            previous,amount,calls,retries,priced,known,cache_known,measured,input,output,cached,written)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?,?,?,?,?,?,?,?,?)
        ON CONFLICT DO UPDATE SET
            calls=calls+1, retries=retries+excluded.retries, priced=priced+excluded.priced,
            amount=add_units(amount,excluded.amount),
            known=known+excluded.known, cache_known=cache_known+excluded.cache_known,
            measured=measured+excluded.measured,
            input=coalesce(input+excluded.input,input,excluded.input),
            output=coalesce(output+excluded.output,output,excluded.output),
            cached=coalesce(cached+excluded.cached,cached,excluded.cached),
            written=coalesce(written+excluded.written,written,excluded.written)
    ''', (ts[:10], ts[11:13], ts[-6:] if ts[-6:-5] in ('+', '-') and len(ts) >= 22 else '',
          provider, model, task, project_id, meta.get('config', ''),
          int(record.get('ok', True)), meta.get('status') or 0, price.get('version', 0),
          price.get('currency', ''), json.dumps(record.get('previous_attempts', [])),
          str(amount or 0), retry, int(amount is not None),
          int(counts['input'] is not None and counts['output'] is not None),
          int(counts['hit'] is not None), counts['input'] if counts['hit'] is not None else 0,
          counts['input'], counts['output'], counts['hit'], counts['write']))
    return True


def snapshot(conn: sqlite3.Connection, start: str, end: str) -> tuple:
    """同一读事务获取范围内聚合与受裁剪限制的明细列，不读取请求和响应正文。"""
    conn.execute('BEGIN')
    bounds = (start, end or '9999-12-31')
    hours = conn.execute('SELECT * FROM usage_hourly WHERE day BETWEEN ? AND ?', bounds).fetchall()
    old = conn.execute('SELECT * FROM api_usage_baseline WHERE day BETWEEN ? AND ?', bounds).fetchall()
    details = conn.execute('''SELECT id,ts,duration_ms,ok,attempt,task_type,model,usage_json,meta_json,
                                     id <= (SELECT CAST(value AS INTEGER) FROM settings
                                            WHERE key='usage_daily_last_id') AS daily_only
                              FROM api_log_entries WHERE substr(ts,1,10) BETWEEN ? AND ?''',
                           bounds).fetchall()
    names = conn.execute('SELECT id,name FROM usage_projects').fetchall()
    return hours, old, details, {r[0]: r[1] for r in names}, bounds


def _legacy(row):
    d = dict(row)
    for name, known in (('input', 'input_known'), ('output', 'output_known'),
                        ('cached', 'cache_known'), ('written', 'write_known')):
        if not d[known]:
            d[name] = None
    return dict(d, project_id='legacy', config='', hour='', status=0, retries=None, priced=0)


def _detail(row):
    meta = json.loads(row['meta_json'] or '{}')
    counts = normalized(json.loads(row['usage_json'] or '{}'))
    duration = row['duration_ms']
    output = counts['output']
    return dict(id=row['id'], ts=row['ts'].replace(' ', 'T', 1),
                project_id=meta.get('project_id', 'legacy'), provider=meta.get('provider') or 'unknown',
                model=row['model'] or 'unknown', task_type=row['task_type'] or 'unknown',
                status=meta.get('status'), ok=bool(row['ok']), input=counts['input'], output=output,
                cache_read=counts['hit'], cache_write=counts['write'], cost=meta.get('cost'),
                currency=(meta.get('price') or {}).get('currency'), duration_ms=duration,
                ttfb_ms=meta.get('ttfb_ms'), first_text_ms=meta.get('first_text_ms'),
                speed=output * 1000 / duration if duration and duration > 0 and output is not None else None,
                attempt=row['attempt'], config=meta.get('config', ''))


class _Metrics:
    def __init__(self):
        self.values = dict(count=0, failed=0, measured=0, cache_measured=0, priced=0,
                           input=None, output=None, cache_read=None, cache_write=None, retries=0, logical=0)
        self.denominator = 0
        self.amounts = defaultdict(int)

    def add(self, row, repeated=False):
        v = self.values
        v['count'] += row['calls']
        v['failed'] += row['failed']
        v['measured'] += row['known']
        v['cache_measured'] += row['cache_known']
        self.denominator += row['measured']
        for field, source in (('input', 'input'), ('output', 'output'),
                              ('cache_read', 'cached'), ('cache_write', 'written')):
            if row[source] is not None:
                v[field] = (v[field] or 0) + row[source]
        if row['retries'] is None:
            v['retries'] = v['logical'] = None
        elif v['retries'] is not None:
            v['retries'] += row['retries']
            if not repeated:
                v['logical'] += row['calls']
        if row['priced']:
            self.amounts[row['currency']] += int(row['amount'])
            v['priced'] += row['priced']

    def result(self):
        v = self.values
        tokens = None if v['input'] is None and v['output'] is None else (v['input'] or 0) + (v['output'] or 0)
        return dict(v, tokens=tokens, costs={k: format_cost(n) for k, n in self.amounts.items()},
                    cache_rate=v['cache_read'] / self.denominator if self.denominator else None)


def _paginate(details, sort, order, page, size):
    from decimal import Decimal
    key = 'ts' if sort == 'time' else sort

    def sort_key(row):
        # 夏令时回拨时，同一墙上小时可能对应两个不同的 UTC 偏移。
        try:
            instant = datetime.fromisoformat(row['ts']).timestamp()
        except (ValueError, OSError, OverflowError):
            instant = float('-inf')
        value = instant if key == 'ts' else row[key]
        if key == 'cost' and value is not None:
            value = row['currency'], Decimal(value)
        return value, instant, row['id']

    reverse = order == 'desc'
    rows = sorted((d for d in details if d[key] is not None), key=sort_key, reverse=reverse)
    rows.extend(sorted((d for d in details if d[key] is None), key=sort_key, reverse=reverse))
    return rows[(page - 1) * size:page * size]


def report(data: tuple, *, group='provider', bucket='day', project='', provider='', model='',
           task='', status='', config='', hour='', page=1, size=20, sort='time', order='desc') -> dict:
    """用同一筛选口径生成报表。历史日表无小时、HTTP 码和项目归属。"""
    hours, old, details, names, (start, end) = data
    names.update(legacy='历史未知项目', none='非项目请求')
    # 同名的不同项目仍可通过下拉菜单分别定位。
    duplicates = Counter(names.values())
    names = {key: name if duplicates[name] == 1 else f'{name} ({key[:8]})'
             for key, name in names.items()}
    summary = _Metrics()
    series = defaultdict(_Metrics)
    groups = defaultdict(_Metrics)
    channels = defaultdict(_Metrics)
    filters = defaultdict(set)
    missing_hours = 0

    def status_matches(ok, code):
        return (not status or (status == 'success' and ok) or
                (status == 'error' and ok == 0) or status == str(code))

    def matches(row):
        return (not provider or row['provider'] == provider) and (
            not model or model in (row['model'], row['provider'] + '/' + row['model'])) and (
            not task or row['task_type'] == task) and (not config or row['config'] == config) and (
            not project or project in (row['project_id'], names.get(row['project_id']))) and (
            not hour or row['hour'] == hour) and status_matches(row.get('ok'), row['status'])

    def accumulate(row):
        nonlocal missing_hours
        for key, field in (('providers', 'provider'), ('models', 'model'), ('tasks', 'task_type')):
            filters[key].add(row[field])
        filters['projects'].add(names[row['project_id']])
        if not matches(row):
            return
        # 同一逻辑请求仅在首次命中的尝试计数。按桶独立判断，允许重试跨午夜。
        previous = [stamp for stamp, ok, code in json.loads(row['previous'])
                    if start <= stamp[:10] <= end and (not hour or stamp[11:] == hour)
                    and status_matches(ok, code)] if row['retries'] else []
        repeated = bool(previous)
        summary.add(row, repeated)
        if bucket == 'hour' and not row['hour']:
            missing_hours += row['calls']
        else:
            point = row['day'] + ('T' + row['hour'] + ':00' if bucket == 'hour' else '')
            series[point].add(row, any(point.startswith(stamp if bucket == 'hour' else stamp[:10])
                                        for stamp in previous))
        if group == 'model':
            key = row['provider'] + '/' + row['model']
        elif group == 'project':
            key = row['project_id']
        else:
            key = row['provider']
            channels[key, row['config']].add(row, repeated)
        groups[key].add(row, repeated)

    for row in hours:
        accumulate(dict(row, failed=0 if row['ok'] else row['calls']))
    for row in old:
        legacy = _legacy(row)
        if status in ('success', 'error'):
            # 旧库仅有失败次数，无法把 token 分配给成功/失败子集。
            failed = status == 'error'
            count = row['failed'] if failed else row['calls'] - row['failed']
            if not count:
                continue
            if count != row['calls']:
                legacy.update(calls=count, failed=count if failed else 0, known=0, measured=0,
                              cache_known=0, input=None, output=None, cached=None, written=None)
            legacy['ok'] = not failed
        accumulate(legacy)

    records = []
    for row in details:
        item = _detail(row)
        item['hour'] = '' if row['daily_only'] else item['ts'][11:13]
        if matches(item):
            item.pop('hour')
            item['project'] = names.get(item['project_id'], '历史未知项目')
            item['task'] = item.pop('task_type')
            records.append(item)
    result = []
    for key, metrics in groups.items():
        label = names[key] if group == 'project' else key
        entry = dict(key=key, label=label, **metrics.result())
        if group == 'provider':
            entry['configs'] = [dict(key=c, label=c or '未知配置', **m.result())
                                for (p, c), m in channels.items() if p == key]
        result.append(entry)
    return dict(summary=summary.result(), series=[dict(bucket=k, **series[k].result()) for k in sorted(series)],
                groups=sorted(result, key=lambda g: (-g['count'], g['key'])),
                requests=_paginate(records, sort, order, page, size), total=len(records),
                filters={k: sorted(filters[k]) for k in ('providers', 'models', 'projects', 'tasks')},
                missing_hours=missing_hours)
