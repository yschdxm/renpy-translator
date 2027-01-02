"""应用库的无正文用量统计。调用方持应用库锁并负责提交或回滚。"""
import hashlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime

from usage_accounting import PRICE_FIELDS, cost_units, format_cost, normalized

# -1 留给旧库中没有分项掩码的小时组，能否重算由升级时的核验结果决定。
_INCOMPLETE_MASK = -2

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
CREATE TABLE IF NOT EXISTS usage_scopes (
    config TEXT PRIMARY KEY, scope INTEGER NOT NULL
);
"""

_HOURS = """
CREATE TABLE IF NOT EXISTS usage_hourly (
    day TEXT NOT NULL, hour TEXT NOT NULL, offset TEXT NOT NULL,
    provider TEXT NOT NULL, model TEXT NOT NULL, task_type TEXT NOT NULL,
    project_id TEXT NOT NULL, config TEXT NOT NULL,
    ok INTEGER NOT NULL, status INTEGER NOT NULL, version INTEGER NOT NULL,
    currency TEXT NOT NULL, previous TEXT NOT NULL, amount TEXT NOT NULL,
    calls INTEGER NOT NULL, retries INTEGER NOT NULL, priced INTEGER NOT NULL,
    known INTEGER NOT NULL, cache_known INTEGER NOT NULL, measured INTEGER NOT NULL,
    input INTEGER, output INTEGER, cached INTEGER, written INTEGER,
    id INTEGER PRIMARY KEY, scope INTEGER NOT NULL DEFAULT -1, mask INTEGER NOT NULL DEFAULT -1,
    override_version INTEGER, override_amount TEXT, override_currency TEXT
);
"""


def _initialize_hours(conn: sqlite3.Connection) -> None:
    """按可计费维度细分小时。已覆盖的行封存，迟到的响应继续使用发送时的快照。"""
    if 'id' not in {r[1] for r in conn.execute('PRAGMA table_info(usage_hourly)')}:
        conn.execute('ALTER TABLE usage_hourly RENAME TO old_usage_hourly')
        conn.execute(_HOURS)
        conn.execute('''INSERT INTO usage_hourly(
            day,hour,offset,provider,model,task_type,project_id,config,ok,status,version,currency,
            previous,amount,calls,retries,priced,known,cache_known,measured,input,output,cached,written)
            SELECT * FROM old_usage_hourly''')
        conn.execute('DROP TABLE old_usage_hourly')
    columns = {r[1] for r in conn.execute('PRAGMA table_info(usage_hourly)')}
    if 'minute' not in columns:
        # -1 表示仅保留小时。明细完整且都落在同一分钟，才能还原到分钟。
        conn.execute('ALTER TABLE usage_hourly ADD COLUMN minute INTEGER NOT NULL DEFAULT -1')
        conn.execute('DROP INDEX IF EXISTS usage_open_hours')
    if 'uncached' not in columns:
        conn.execute('ALTER TABLE usage_hourly ADD COLUMN uncached INTEGER')
        # measured 是上报缓存命中的请求的总输入。旧组混有未报告命中的写入时无法归属。
        conn.execute('''UPDATE usage_hourly SET uncached=measured-cached-coalesce(written,0)
                        WHERE cached IS NOT NULL AND (cache_known=calls OR coalesce(written,0)=0)
                        AND measured>=cached+coalesce(written,0)''')
    conn.execute('''CREATE UNIQUE INDEX IF NOT EXISTS usage_open_hours ON usage_hourly(
        day,hour,offset,provider,model,task_type,project_id,config,ok,status,version,currency,
        previous,scope,mask,minute) WHERE override_version IS NULL''')
    conn.execute('CREATE INDEX IF NOT EXISTS usage_period ON usage_hourly(day)')
    conn.execute('CREATE INDEX IF NOT EXISTS usage_target ON usage_hourly(config,model,scope)')
    if 'usage_hour_id' not in {r[1] for r in conn.execute('PRAGMA table_info(api_log_entries)')}:
        conn.execute('ALTER TABLE api_log_entries ADD COLUMN usage_hour_id INTEGER')
        _link_original_hours(conn)
    if 'minute' not in columns:
        conn.execute('''WITH exact AS (
                            SELECT usage_hour_id, count(*) n, min(substr(ts,15,2)) minute
                            FROM api_log_entries WHERE usage_hour_id IS NOT NULL
                            GROUP BY usage_hour_id HAVING minute=max(substr(ts,15,2))
                        )
                        UPDATE usage_hourly SET minute=CAST(exact.minute AS INTEGER) FROM exact
                        WHERE id=usage_hour_id AND calls=n AND exact.minute GLOB '[0-5][0-9]' ''')


def _link_original_hours(conn):
    """旧组须版本仍有效，且整组已计价或每条明细都能证明用量完整。"""
    complete = Counter()
    ambiguous = set()
    # 旧明细没有重试链。相同维度有多个重试组时无法唯一对应，保留该范围的原价。
    rows = conn.execute('''SELECT id,ts,task_type,model,ok,meta_json,usage_json FROM api_log_entries
                           WHERE id > (SELECT CAST(value AS INTEGER) FROM settings
                                       WHERE key='usage_daily_last_id')''').fetchall()
    for row in rows:
        try:
            meta = json.loads(row['meta_json'] or '{}')
            counts = normalized(json.loads(row['usage_json'] or '{}'))
        except (TypeError, ValueError):
            continue
        if not isinstance(meta, dict):
            continue
        price = meta.get('price') or {}
        if not isinstance(price, dict) or not price.get('version'):
            continue
        ts = row['ts']
        ids = conn.execute('''SELECT id FROM usage_hourly WHERE day=? AND hour=? AND offset=?
            AND provider=? AND model=? AND task_type=? AND project_id=? AND config=?
            AND ok=? AND status=? AND version=? AND currency=?''',
            (ts[:10], ts[11:13], _offset(ts), meta.get('provider') or 'unknown',
             (row['model'] or '').strip() or 'unknown', (row['task_type'] or '').strip() or 'unknown',
             meta.get('project_id', 'legacy'),
             meta.get('config', ''), row['ok'], meta.get('status') or 0, price['version'],
             price.get('currency', ''))).fetchall()
        if len(ids) == 1:
            hour_id = ids[0][0]
            conn.execute('UPDATE api_log_entries SET usage_hour_id=? WHERE id=?', (hour_id, row['id']))
            if meta.get('cost') is not None or _billing_mask(counts, False) >= 0:
                complete[hour_id] += 1
        elif ids:
            ambiguous.update(r[0] for r in ids)
    conn.execute('UPDATE usage_hourly SET scope=0 WHERE calls=priced AND calls=known')
    conn.executemany('UPDATE usage_hourly SET scope=0 WHERE id=? AND calls=? AND calls=known',
                     complete.items())
    conn.executemany('UPDATE usage_hourly SET scope=-1 WHERE id=?', ((key,) for key in ambiguous))


def _offset(ts):
    if ts.endswith('Z'):
        return '+00:00'
    return ts[-6:] if ts[-6:-5] in ('+', '-') and len(ts) >= 22 else ''


def initialize(conn: sqlite3.Connection) -> None:
    """日表升级完成后只复制一次历史基线，之后日表继续供旧接口使用。"""
    conn.executescript(_SCHEMA)
    # 旧明细仅供查看，不能把残存样本当成某小时的完整用量。首次升级记录编号边界。
    # 已写入小时表的库跳过对应的最新明细，裁剪只会从最早的记录开始。
    with conn:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute(_HOURS)
        conn.execute('''
            INSERT INTO settings(key, value)
            SELECT 'usage_daily_last_id', COALESCE((
                SELECT id FROM api_log_entries ORDER BY id DESC LIMIT 1
                OFFSET (SELECT COALESCE(SUM(calls), 0) FROM usage_hourly)
            ), 0)
            WHERE NOT EXISTS (SELECT 1 FROM settings WHERE key='usage_daily_last_id')
        ''')
        if 'schedule' not in {row[1] for row in conn.execute('PRAGMA table_info(usage_prices)')}:
            conn.execute('ALTER TABLE usage_prices ADD COLUMN schedule TEXT')
        _initialize_hours(conn)
    conn.create_function('add_units', 2, lambda a, b: str(int(a) + int(b)))


def price_for(conn: sqlite3.Connection, config: str, model: str) -> dict:
    """读取最新版本。未设价的配置返回空白模板，不落库。"""
    row = conn.execute('''SELECT config,model,version,effective_at,currency,
                                 input,output,cache_read,cache_write,schedule
                          FROM usage_prices WHERE config=? AND model=? AND retired=0
                          ORDER BY version DESC LIMIT 1''', (config, model)).fetchone()
    price = dict(row) if row else dict(config=config, model=model, version=0,
                                       currency='CNY', **dict.fromkeys(PRICE_FIELDS))
    if schedule := price.pop('schedule', None):
        price.update(json.loads(schedule))
    scope = conn.execute('SELECT scope FROM usage_scopes WHERE config=?', (config,)).fetchone()
    if scope:
        price['scope'] = scope[0]
    return price


def save_price(conn: sqlite3.Connection, price: dict) -> dict | None:
    """以事务内当前版本为前提追加新单价。冲突时不写入。"""
    conn.execute('BEGIN IMMEDIATE')
    current = price_for(conn, price['config'], price['model'])
    price = dict(price)
    overwrite = price.pop('overwrite_history', False)
    scope = price.pop('scope', None)
    if current['version'] != price['version'] or (
            (overwrite or scope is not None) and (scope or 0) != current.get('scope', 0)):
        return None
    last = conn.execute('SELECT max(version) FROM usage_prices WHERE config=? AND model=?',
                        (price['config'], price['model'])).fetchone()[0]
    periods = price.pop('periods', [])
    utc_offset = price.pop('utc_offset', None)
    schedule = dict(periods=periods, utc_offset=utc_offset) if periods else {}
    saved = dict(price, effective_at=datetime.now().astimezone().isoformat(), version=(last or 0) + 1)
    conn.execute('''INSERT INTO usage_prices(config,model,version,effective_at,currency,
                    input,output,cache_read,cache_write,schedule)
                    VALUES(:config,:model,:version,:effective_at,:currency,
                           :input,:output,:cache_read,:cache_write,:schedule)''',
                 dict(saved, schedule=json.dumps(schedule) if schedule else None))
    saved.update(schedule)
    if 'scope' in current:
        saved['scope'] = current['scope']
    if overwrite:
        saved['history_updated'], saved['history_skipped'] = _reprice(conn, saved)
    return saved


def _rates_at(price: dict, hour: str, minute: int, offset: str) -> dict | None:
    """按请求发起时的墙钟或指定 UTC 偏移选择单价；旧小时跨价时保留原值。"""
    periods = price.get('periods')
    if not periods:
        return price
    if not re.fullmatch(r'(?:[01][0-9]|2[0-3])', hour):
        return None
    target = price.get('utc_offset')
    shift = 0
    if target is not None:
        if not re.fullmatch(r'[+-](?:[01][0-9]|2[0-3]):[0-5][0-9]', offset):
            return None
        recorded = (int(offset[1:3]) * 60 + int(offset[4:])) * (-1 if offset[0] == '-' else 1)
        shift = target - recorded

    def rates(m):
        h, m = divmod((int(hour) * 60 + m + shift) % 1440, 60)
        clock = f'{h:02}:{m:02}'
        for period in periods:
            start, end = period['start'], period['end']
            if (start <= clock < end if start < end else clock >= start or clock < end):
                return period
        return price

    selected = rates(max(0, minute))
    if minute < 0:
        for m in range(1, 60):
            other = rates(m)
            if other is not selected and any(other[k] != selected[k] for k in PRICE_FIELDS):
                return None
    return {k: selected[k] for k in PRICE_FIELDS}


def _minute(ts: str) -> int:
    return int(ts[14:16]) if re.fullmatch(r':[0-5][0-9]', ts[13:16]) else -1


def effective_price(price: dict, ts: str) -> dict:
    """只把生效的四个单价放入请求快照，不在每条记录复制整天的时段。"""
    if not price.get('periods'):
        return price
    rates = _rates_at(price, ts[11:13], _minute(ts), _offset(ts))
    base = {k: v for k, v in price.items() if k not in ('periods', 'utc_offset')}
    return base | (rates if rates is not None else dict.fromkeys(PRICE_FIELDS))


def server_fallback(provider: str, model: str) -> bool:
    """服务端可切换实际模型时，不能按请求型号推断费用或事后重估。"""
    return provider == 'anthropic' and model in ('claude-opus-5-5', 'claude-sonnet-5-5')


def reservation_units(price: dict, inputs: int | None, outputs: int | None,
                      read_only_cache: bool) -> int | None:
    """按可能的最高输入单价及完整输出上界预留。缺少适用单价或上界时返回未知。"""
    if not inputs or not outputs:
        return None
    fields = ['input', 'cache_read']
    if not read_only_cache:
        fields.append('cache_write')
    amounts = []
    for field in fields:
        counts = dict(input=inputs, output=outputs, uncached=inputs, hit=0, write=0)
        amount = cost_units(counts, dict(input=price.get(field), output=price.get('output')))
        if amount is None:
            return None
        amounts.append(amount)
    return max(amounts)


def _reprice(conn: sqlite3.Connection, price: dict) -> tuple[int, int]:
    """仅改变报表采用的版本，原始金额、单价和明细均不变。"""
    # 旧库的 scope=-1 可能是计量不完整，也可能无法确认归属。仅有效的价格版本
    # 能证明前者属于当前端点，此类请求只计入未重算数量，绝不套用新价。
    scope = price.get('scope', 0)
    rows = conn.execute('''SELECT id,calls,input,output,cached,written,scope,mask,hour,minute,offset
                           FROM usage_hourly h
                           WHERE config=? AND model=? AND scope IN (?,-1)
                           AND ((version=0 AND scope=?) OR EXISTS (
                               SELECT 1 FROM usage_prices p WHERE p.config=h.config AND p.model=h.model
                               AND p.version=h.version AND p.retired=0))''',
                        (price['config'], price['model'], scope, scope))
    total = updated = 0
    for row in rows:
        total += row['calls']
        if row['scope'] < 0 or row['mask'] == _INCOMPLETE_MASK:
            continue
        # 进入可重算组前已逐次校验。省略的写入量只能来自无需独立计费的协议。
        counts = normalized(dict(prompt_tokens=row['input'], completion_tokens=row['output'],
                                 prompt_cache_hit_tokens=row['cached'],
                                 cache_creation_input_tokens=row['written']))
        rates = _rates_at(price, row['hour'], row['minute'], row['offset'])
        amount = cost_units(counts, rates, read_only_cache=True)
        if amount is None:
            continue
        conn.execute('''UPDATE usage_hourly SET override_version=?,override_amount=?,
                       override_currency=? WHERE id=?''',
                     (price['version'], str(amount), price['currency'], row['id']))
        updated += row['calls']
    return updated, total - updated


def _billing_mask(counts: dict, read_only: bool) -> int:
    """相同非零项的请求能否按新单价计算，答案必然相同。"""
    if cost_units(counts, dict.fromkeys(PRICE_FIELDS, '0'), read_only_cache=read_only) is None:
        return _INCOMPLETE_MASK
    # 位序与 PRICE_FIELDS 一致，供报表定位缺失的单价。
    return sum(1 << i for i, k in enumerate(('uncached', 'output', 'hit', 'write')) if counts[k])


def record_hour(conn: sqlite3.Connection, record: dict, meta: dict, counts: dict,
                provider: str, model: str, task: str, scope: int) -> int:
    """登记一次发送，返回明细对应的小时行。重复回调返回 0。"""
    if send_id := meta.get('send_id'):
        digest = hashlib.sha256(send_id.encode()).digest()
        if not conn.execute('INSERT OR IGNORE INTO usage_sends VALUES(?)', (digest,)).rowcount:
            return 0
    price = effective_price(meta.get('price') or {}, record['ts'])
    if price:
        meta['price'] = price
    read_only = record.get('read_only_cache', False)
    amount = cost_units(counts, price, read_only_cache=read_only)
    if price.get('version') and price.get('config') == meta.get('config') and price.get('model') == model:
        scope = price.get('scope', 0)
    if server_fallback(provider, model):
        amount, scope = None, -1
    mask = _billing_mask(counts, read_only) if scope >= 0 else -1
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
    return conn.execute('''
        INSERT INTO usage_hourly(
            day,hour,offset,provider,model,task_type,project_id,config,ok,status,version,currency,
            previous,amount,calls,retries,priced,known,cache_known,measured,input,output,cached,written,
            scope,mask,minute,uncached)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT DO UPDATE SET
            calls=calls+1, retries=retries+excluded.retries, priced=priced+excluded.priced,
            amount=add_units(amount,excluded.amount),
            known=known+excluded.known, cache_known=cache_known+excluded.cache_known,
            measured=measured+excluded.measured,
            input=coalesce(input+excluded.input,input,excluded.input),
            output=coalesce(output+excluded.output,output,excluded.output),
            cached=coalesce(cached+excluded.cached,cached,excluded.cached),
            written=coalesce(written+excluded.written,written,excluded.written),
            uncached=coalesce(uncached+excluded.uncached,uncached,excluded.uncached)
        RETURNING id
    ''', (ts[:10], ts[11:13], _offset(ts),
          provider, model, task, project_id, meta.get('config', ''),
          int(record.get('ok', True)), meta.get('status') or 0, price.get('version', 0),
          price.get('currency', ''), json.dumps(record.get('previous_attempts', [])),
          str(amount or 0), retry, int(amount is not None),
          int(counts['input'] is not None and counts['output'] is not None),
          int(counts['hit'] is not None), counts['input'] if counts['hit'] is not None else 0,
          counts['input'], counts['output'], counts['hit'], counts['write'], scope, mask,
          _minute(ts), counts['uncached'])).fetchone()[0]


def snapshot(conn: sqlite3.Connection, start: str, end: str) -> tuple:
    """同一读事务获取范围内聚合与受裁剪限制的明细列，不读取请求和响应正文。"""
    conn.execute('BEGIN')
    bounds = (start, end or '9999-12-31')
    hours = conn.execute('''SELECT day,hour,minute,offset,provider,model,task_type,project_id,config,ok,status,
                                   version,mask,previous,calls,retries,known,cache_known,measured,input,output,cached,written,uncached,
                                   coalesce(override_amount,amount) AS amount,
                                   coalesce(override_currency,currency) AS currency,
                                   CASE WHEN override_version IS NULL THEN priced ELSE calls END AS priced
                            FROM usage_hourly WHERE day BETWEEN ? AND ?''', bounds).fetchall()
    old = conn.execute('SELECT * FROM api_usage_baseline WHERE day BETWEEN ? AND ?', bounds).fetchall()
    details = conn.execute('''SELECT l.id,ts,duration_ms,l.ok,attempt,l.task_type,l.model,usage_json,meta_json,
                                     p.currency,p.input,p.output,p.cache_read,p.cache_write,p.schedule,
                                     l.id <= (SELECT CAST(value AS INTEGER) FROM settings
                                            WHERE key='usage_daily_last_id') AS daily_only
                              FROM api_log_entries l LEFT JOIN usage_hourly h ON h.id=l.usage_hour_id
                              LEFT JOIN usage_prices p ON p.config=h.config AND p.model=h.model
                                  AND p.version=h.override_version
                              WHERE substr(ts,1,10) BETWEEN ? AND ?''',
                           bounds).fetchall()
    names = conn.execute('SELECT id,name FROM usage_projects').fetchall()
    prices = conn.execute('''SELECT config,model,version,input,output,cache_read,cache_write,schedule
                             FROM usage_prices WHERE (config,model,version) IN (
                                 SELECT config,model,version FROM usage_hourly
                                 WHERE day BETWEEN ? AND ? AND priced=0
                                   AND override_version IS NULL AND mask>0)''', bounds).fetchall()
    return hours, old, details, {r[0]: r[1] for r in names}, bounds, prices


def _legacy(row):
    d = dict(row)
    for name, known in (('input', 'input_known'), ('output', 'output_known'),
                        ('cached', 'cache_known'), ('written', 'write_known')):
        if not d[known]:
            d[name] = None
    if not d.get('uncached_known'):
        d['uncached'] = None
    return dict(d, project_id='legacy', config='', hour='', status=0, retries=None, priced=0)


def _detail(row):
    meta = json.loads(row['meta_json'] or '{}')
    counts = normalized(json.loads(row['usage_json'] or '{}'))
    duration = row['duration_ms']
    output = counts['output']
    cost = meta.get('cost')
    currency = (meta.get('price') or {}).get('currency')
    if row['currency']:
        price = {field: row[field] for field in PRICE_FIELDS}
        if row['schedule']:
            price = effective_price(price | json.loads(row['schedule']), row['ts'])
        units = cost_units(counts, price, read_only_cache=True)
        if units is not None:
            cost, currency = format_cost(units), row['currency']
    return dict(id=row['id'], ts=row['ts'].replace(' ', 'T', 1),
                project_id=meta.get('project_id', 'legacy'), provider=meta.get('provider') or 'unknown',
                model=row['model'] or 'unknown', task_type=row['task_type'] or 'unknown',
                status=meta.get('status'), ok=bool(row['ok']), input=counts['input'], output=output,
                cache_read=counts['hit'], cache_write=counts['write'], cost=cost,
                currency=currency, duration_ms=duration,
                ttfb_ms=meta.get('ttfb_ms'), first_text_ms=meta.get('first_text_ms'),
                speed=output * 1000 / duration if duration and duration > 0 and output is not None else None,
                attempt=row['attempt'], config=meta.get('config', ''))


class _Metrics:
    def __init__(self):
        self.values = dict(count=0, failed=0, measured=0, cache_measured=0, priced=0,
                           input=None, output=None, uncached=None, cache_read=None, cache_write=None, retries=0, logical=0)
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
                              ('cache_read', 'cached'), ('cache_write', 'written'), ('uncached', 'uncached')):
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
            value = row['currency'] or '', Decimal(value)
        return value, instant, row['id']

    reverse = order == 'desc'
    rows = sorted((d for d in details if d[key] is not None), key=sort_key, reverse=reverse)
    rows.extend(sorted((d for d in details if d[key] is None), key=sort_key, reverse=reverse))
    return rows[(page - 1) * size:page * size]


def report(data: tuple, *, group='provider', bucket='day', project='', provider='', model='',
           task='', status='', config='', hour='', page=1, size=20, sort='time', order='desc') -> dict:
    """用同一筛选口径生成报表。历史日表无小时、HTTP 码和项目归属。"""
    hours, old, details, names, (start, end), prices = data
    # 只诊断有完整分项的未计价组。按发送版本和分钟核对，不能拿当前价格解释旧请求。
    rates_by_version = {
        (p['config'], p['model'], p['version']): dict(p) | json.loads(p['schedule'] or '{}')
        for p in prices
    }
    missing_prices = Counter()
    names.update(legacy='历史未知项目', none='非项目请求')
    # 同名的不同项目仍可通过下拉菜单分别定位。
    duplicates = Counter(names.values())
    names = {key: name if duplicates[name] == 1 else f'{name} ({key[:8]})'
             for key, name in names.items()}
    summary = _Metrics()
    series = defaultdict(_Metrics)
    by_model = defaultdict(lambda: defaultdict(_Metrics))
    by_project = defaultdict(lambda: defaultdict(_Metrics))
    stamp_length = {'hour': 13, 'day': 10, 'month': 7, 'year': 4}[bucket]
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
        if not row['priced'] and row.get('mask', -1) > 0:
            price = rates_by_version.get((row['config'], row['model'], row['version']))
            rates = price and _rates_at(price, row['hour'], row['minute'], row['offset'])
            if rates:
                for i, field in enumerate(PRICE_FIELDS):
                    if row['mask'] & (1 << i) and rates[field] is None:
                        missing_prices[field] += row['calls']
        if bucket == 'hour' and not row['hour']:
            missing_hours += row['calls']
        else:
            point = (row['day'] + 'T' + row['hour'])[:stamp_length]
            retried = any(stamp[:stamp_length] == point for stamp in previous)
            series[point].add(row, retried)
            by_model[point][row['model']].add(row, retried)
            by_project[point][row['project_id']].add(row, retried)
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
                              cache_known=0, input=None, output=None, cached=None, written=None, uncached=None)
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
    points = [
        dict(bucket=point + (':00' if bucket == 'hour' else ''), **series[point].result(),
             models=[dict(key=k, label=k, **m.result()) for k, m in sorted(by_model[point].items())],
             projects=[dict(key=k, label=names[k], **m.result()) for k, m in sorted(by_project[point].items())])
        for point in sorted(series)
    ]
    # 时间轴覆盖筛选范围内的全部保留明细，不携带请求正文、响应或错误。
    timeline = [{k: item[k] for k in ('id', 'ts', 'duration_ms', 'ok', 'model', 'task')}
                for item in records]
    return dict(summary=summary.result(), series=points, timeline=timeline, bucket=bucket,
                groups=sorted(result, key=lambda g: (-g['count'], g['key'])),
                requests=_paginate(records, sort, order, page, size), total=len(records),
                filters={k: sorted(filters[k]) for k in ('providers', 'models', 'projects', 'tasks')},
                missing_hours=missing_hours, missing_prices=dict(missing_prices))
