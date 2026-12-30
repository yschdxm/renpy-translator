"""预算只存标识、单价及 10^-18 币种单位整数。调用方负责短事务。"""
import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone

from usage_accounting import format_cost

from .errors import ApiError


SCHEMA = """
CREATE TABLE IF NOT EXISTS quota_revisions (
    config TEXT PRIMARY KEY, revision INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS quota_policies (
    id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL, settings TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quota_ledger (
    send_id TEXT PRIMARY KEY, ts TEXT NOT NULL, stamp REAL NOT NULL,
    project_id TEXT NOT NULL, job_id TEXT NOT NULL, config TEXT NOT NULL,
    account TEXT NOT NULL, model TEXT NOT NULL, kind TEXT NOT NULL, tokens INTEGER NOT NULL,
    currency TEXT NOT NULL, price TEXT NOT NULL, reserved TEXT, actual TEXT,
    status TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, warning INTEGER NOT NULL,
    overrun INTEGER NOT NULL DEFAULT 0, cooldown REAL NOT NULL DEFAULT 0,
    owner TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS quota_period ON quota_ledger(currency,stamp);
CREATE INDEX IF NOT EXISTS quota_recent ON quota_ledger(stamp);
CREATE INDEX IF NOT EXISTS quota_cooldown ON quota_ledger(cooldown);
CREATE INDEX IF NOT EXISTS quota_status ON quota_ledger(status,stamp);
CREATE INDEX IF NOT EXISTS quota_blocked ON quota_ledger(overrun) WHERE overrun=1;
CREATE TABLE IF NOT EXISTS quota_corrections (
    dedup TEXT PRIMARY KEY, send_id TEXT NOT NULL, version INTEGER NOT NULL, evidence TEXT NOT NULL,
    currency TEXT NOT NULL, actual TEXT NOT NULL, prior TEXT, ts TEXT NOT NULL,
    UNIQUE(send_id,version)
);
"""

_COLUMNS = {'group': 'account', 'job': 'job_id', 'project': 'project_id'}


def units(amount: str) -> int:
    """已校验的非负定点十进制金额转整数，无浮点中间值。"""
    whole, _, part = amount.partition('.')
    return int(whole + part.ljust(18, '0'))


def settings(db: sqlite3.Connection) -> dict:
    """读取当前版本，无配置时仅限制并发。"""
    row = db.execute('SELECT version,settings FROM quota_policies').fetchone()
    if not row:
        return dict(version=0, concurrency=5, rpm=0, tpm=0, groups={}, limits=[], budgets=[])
    return dict(json.loads(row[1]), version=row[0])


def blocked(db: sqlite3.Connection) -> bool:
    """超出预留需用户确认，不随预算周期重置。"""
    return bool(db.execute('SELECT 1 FROM quota_ledger WHERE overrun=1 LIMIT 1').fetchone())


def revision(db: sqlite3.Connection, config: str) -> int:
    """读取同一数据根所有实例共享的配置撤销代次，初始为零。"""
    row = db.execute('SELECT revision FROM quota_revisions WHERE config=?', (config,)).fetchone()
    return row[0] if row else 0


def job_scope(db: sqlite3.Connection, job_id: str) -> sqlite3.Row | None:
    """从任务登记读取持久归属，未初始化任务模块的独立数据根返回空。"""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='jobs'").fetchone():
        return None
    row = db.execute('SELECT project_id,generation,schedule_id,status,kind FROM jobs WHERE id=?',
                     (job_id,)).fetchone()
    if row is None:
        raise LookupError('任务不存在')
    return row


def period_range(budget: dict, now: float) -> tuple[float, float]:
    """给出发送所在预算周期的 Unix 时间范围，包含起点。"""
    period = budget['period']
    start, end = 0, 1e12
    if period != 'all':
        zone = timezone(timedelta(minutes=budget['utc_offset']))
        day = datetime.fromtimestamp(now, zone).replace(hour=0, minute=0, second=0, microsecond=0)
        if period == 'month':
            day = day.replace(day=1)
            until = (day + timedelta(days=32)).replace(day=1)
        else:
            until = day + timedelta(days=1)
        start, end = day.timestamp(), until.timestamp()
    return start, end


def balance(db: sqlite3.Connection, budget: dict, now: float) -> dict:
    """按发送时间重建当前周期。无币种的未知费用不能归入任何币种，也不能放行严格预算。"""
    start, end = period_range(budget, now)
    sql = """SELECT status,reserved,actual,warning,
                    CASE WHEN status!='settled' THEN json_extract(price,'$.verified') END
             FROM quota_ledger
             WHERE currency IN (?, '') AND stamp>=? AND stamp<? AND status!='released'"""
    args = [budget['currency'], start, end]
    if column := _COLUMNS.get(budget['scope']):
        sql += f' AND {column}=?'
        args.append(budget['key'])
    totals = dict(settled=0, reserved=0, pending=0)
    flagged = False
    for status, reserve, actual, warning, verified in db.execute(sql, args):
        bucket = 'reserved' if status == 'sending' else status
        value = actual if status == 'settled' else reserve
        if budget['mode'] == 'strict' and status != 'settled' and not verified:
            value = None
        flagged |= bool(warning)
        if value is None:
            totals[bucket] = None
        elif totals[bucket] is not None:
            totals[bucket] += int(value)
    remaining = None if None in totals.values() else units(budget['limit']) - sum(totals.values())
    return dict(**budget, **{k: None if v is None else format_cost(v) for k, v in totals.items()},
                remaining=None if remaining is None else format_cost(max(0, remaining)),
                warning=flagged or remaining is None or remaining <= 0)


def public(row: sqlite3.Row) -> dict:
    """仅返回管理页需要的非敏感字段。"""
    item = {k: row[k] for k in ('send_id', 'ts', 'project_id', 'job_id', 'config', 'model',
                                'kind', 'currency', 'status', 'version')}
    for key in ('reserved', 'actual'):
        item[key] = None if row[key] is None else format_cost(int(row[key]))
    return dict(item, warning=bool(row['warning']), overrun=bool(row['overrun']))


def reconcile(db: sqlite3.Connection, send_id: str, *, version: int, currency: str,
              actual: str, idempotency_key: str, evidence: str) -> dict:
    """核对费用与更正凭据原子写入。只存证据指纹，避免自由文本、令牌进入应用库。"""
    amount = str(units(actual))
    dedup = hashlib.sha256(idempotency_key.encode()).hexdigest()
    proof = hashlib.sha256(evidence.strip().encode()).hexdigest()
    previous = db.execute('''SELECT send_id,version,evidence,currency,actual FROM quota_corrections
                             WHERE dedup=?''', (dedup,)).fetchone()
    row = db.execute('SELECT * FROM quota_ledger WHERE send_id=?', (send_id,)).fetchone()
    if not row:
        raise ApiError(404, 'QUOTA_NOT_FOUND', '没有这条发送记录')
    if previous:
        if tuple(previous) != (send_id, version, proof, currency, amount):
            raise ApiError(409, 'QUOTA_CONFLICT', '核对请求已变更，请刷新')
        return public(row)
    if (row['version'] != version or row['currency'] not in ('', currency)
            or (row['status'] != 'pending' and not row['overrun'])):
        raise ApiError(409, 'QUOTA_CONFLICT', '费用已核对、币种不符或请求尚未结束')
    db.execute('INSERT INTO quota_corrections VALUES(?,?,?,?,?,?,?,?)',
               (dedup, send_id, version, proof, currency, amount, row['actual'],
                datetime.now(timezone.utc).isoformat()))
    db.execute("""UPDATE quota_ledger SET actual=?,currency=?,status='settled',
                  version=version+1,warning=0,overrun=0 WHERE send_id=?""",
               (amount, currency, send_id))
    return public(db.execute('SELECT * FROM quota_ledger WHERE send_id=?', (send_id,)).fetchone())
