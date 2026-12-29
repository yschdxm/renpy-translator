"""应用级 SQLite（data/app.db）：settings / jobs / job_events / scheduled_tasks

与项目库（projects/<name>/project.db）分离——任务可不属于任何项目（如建项目）。
任务与事件持久化：服务重启后 running/waiting_input 标为 interrupted
（终态，仅作历史记录；无断点续跑实现）。
"""
import json
import sqlite3
import threading
import uuid
from collections import OrderedDict
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from . import usage

ScheduledStart = Callable[[str], tuple[dict, dict]]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id            TEXT PRIMARY KEY,
    kind          TEXT NOT NULL,
    label         TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'running',
    progress      REAL NOT NULL DEFAULT 0,
    stage         TEXT NOT NULL DEFAULT '',
    payload_json  TEXT NOT NULL DEFAULT '{}',
    question_json TEXT,
    result_json   TEXT,
    error         TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS job_scopes (
    job_id TEXT PRIMARY KEY,
    scope_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS job_completed (
    job_id TEXT NOT NULL,
    item_id INTEGER NOT NULL,
    PRIMARY KEY(job_id, item_id)
);
CREATE TABLE IF NOT EXISTS job_events (
    job_id    TEXT NOT NULL,
    seq       INTEGER NOT NULL,
    kind      TEXT NOT NULL,
    data_json TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (job_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE TABLE IF NOT EXISTS api_usage_daily (
    day TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, task_type TEXT NOT NULL,
    calls INTEGER NOT NULL, failed INTEGER NOT NULL, known INTEGER NOT NULL,
    input INTEGER NOT NULL, output INTEGER NOT NULL, cached INTEGER NOT NULL,
    measured INTEGER NOT NULL, written INTEGER NOT NULL, cache_known INTEGER NOT NULL,
    input_known INTEGER NOT NULL DEFAULT 0, output_known INTEGER NOT NULL DEFAULT 0,
    uncached INTEGER NOT NULL DEFAULT 0, uncached_known INTEGER NOT NULL DEFAULT 0,
    write_known INTEGER NOT NULL DEFAULT 0, reasoning INTEGER NOT NULL DEFAULT 0,
    reasoning_known INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(day,provider,model,task_type)
);
CREATE TABLE IF NOT EXISTS api_log_entries (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            TEXT NOT NULL,
    duration_ms   INTEGER,
    ok            INTEGER NOT NULL DEFAULT 1,
    attempt       INTEGER NOT NULL DEFAULT 1,
    error         TEXT,
    task_type     TEXT,
    model         TEXT,
    usage_json    TEXT,
    request_json  TEXT,
    response_json TEXT,
    meta_json     TEXT DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS scheduled_tasks (
    id             TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    kind           TEXT NOT NULL,
    project        TEXT NOT NULL,
    params_json    TEXT NOT NULL DEFAULT '{}',
    schedule_type  TEXT NOT NULL,
    schedule_json  TEXT NOT NULL,
    repeat_policy  TEXT NOT NULL DEFAULT 'once',
    enabled        INTEGER NOT NULL DEFAULT 1,
    armed_at       TEXT,
    last_job_id    TEXT,
    last_status    TEXT,
    last_fired_at  TEXT,
    created_at     TEXT NOT NULL
);
"""

# 每任务保留的最近事件条数
EVENT_KEEP = 2000

_USAGE_MIGRATIONS = (
    ('input_known', 'INTEGER NOT NULL DEFAULT 0'),
    ('output_known', 'INTEGER NOT NULL DEFAULT 0'),
    ('uncached', 'INTEGER NOT NULL DEFAULT 0'),
    ('uncached_known', 'INTEGER NOT NULL DEFAULT 0'),
    ('write_known', 'INTEGER NOT NULL DEFAULT 0'),
    ('reasoning', 'INTEGER NOT NULL DEFAULT 0'),
    ('reasoning_known', 'INTEGER NOT NULL DEFAULT 0'),
)


def _now() -> str:
    return datetime.now().isoformat(timespec='seconds')


class AppDatabase:
    """线程安全（内锁）的应用级数据库；所有方法都是阻塞式，调用方自行放 executor"""

    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute('PRAGMA journal_mode=WAL')
        self._lock = threading.Lock()
        # 未定价仍保持 price=None。只承认通过当前配置校验的发送，排队的旧端点
        # 或查价失败不会在完成时被归入同名新配置。取消等无回调路径限制内存占用。
        self._unpriced: OrderedDict[tuple[str, str, str], int] = OrderedDict()
        with self._lock:
            self._conn.executescript(_SCHEMA)
            cols = {r[1] for r in self._conn.execute(
                'PRAGMA table_info(api_log_entries)').fetchall()}
            if 'meta_json' not in cols:
                self._conn.execute(
                    "ALTER TABLE api_log_entries ADD COLUMN meta_json TEXT DEFAULT '{}'")
                self._conn.commit()
            usage_cols = {r[1] for r in self._conn.execute(
                'PRAGMA table_info(api_usage_daily)').fetchall()}
            migrated_usage = False
            for col, col_def in _USAGE_MIGRATIONS:
                if col not in usage_cols:
                    self._conn.execute(
                        f'ALTER TABLE api_usage_daily ADD COLUMN {col} {col_def}')
                    migrated_usage = True
            if migrated_usage:
                if 'input_known' not in usage_cols:
                    self._conn.execute(
                        'UPDATE api_usage_daily SET input_known=known, output_known=known '
                        'WHERE input_known=0 AND output_known=0 AND known>0')
                self._conn.commit()

            usage.initialize(self._conn)

    def usage_prices(self, pairs: list[tuple[str, str]]) -> list[dict]:
        """读取每个现有配置和模型的最新价格，未设置时版本为零。"""
        with self._lock:
            return [usage.price_for(self._conn, *pair) for pair in pairs]

    def save_usage_price(self, price: dict) -> dict | None:
        """追加每百万 Token 单价，版本冲突返回 None。"""
        with self._lock, self._conn:
            return usage.save_price(self._conn, price)

    def retire_usage_prices(self, config: str) -> None:
        """删除配置后保留历史快照，同名新建的配置不沿用旧价格。"""
        with self._lock, self._conn:
            self._conn.execute('UPDATE usage_prices SET retired=1 WHERE config=?', (config,))
            self._conn.execute('''INSERT INTO usage_scopes VALUES(?,1)
                                  ON CONFLICT(config) DO UPDATE SET scope=scope+1''', (config,))

    def rename_usage_project(self, identity: str, name: str) -> None:
        """项目改名后更新显示名，不更改历史分组或费用。"""
        if identity:
            with self._lock, self._conn:
                # 显式改名优先于改名前发出、改名后才返回的请求。
                self._conn.execute('INSERT OR REPLACE INTO usage_projects VALUES(?,?,NULL)',
                                   (identity, name))

    def usage_snapshot(self, config: str, model: str) -> dict:
        """在价格写锁边界冻结本次发送的本地时间和单价。"""
        model = model.strip()  # 价格接口与调用诊断使用同一模型标识，不改变发送载荷。
        with self._lock:
            price = usage.price_for(self._conn, config, model)
            now = datetime.now().astimezone()
            started_at = now.isoformat()
            if not price['version']:
                # 同一时钟刻度内可有多个并发发送。
                while (config, model, started_at) in self._unpriced:
                    now += timedelta(microseconds=1)
                    started_at = now.isoformat()
                self._unpriced[config, model, started_at] = price.get('scope', 0)
                if len(self._unpriced) > 4096:
                    self._unpriced.popitem(last=False)
            return dict(started_at=started_at, price=usage.effective_price(price, started_at) if price['version'] else None)

    def usage_report(self, start: str = '', end: str = '', **filters) -> dict:
        """查询本地日期（两端包含），释放锁后再计算和排序。"""
        with self._lock, self._conn:
            data = usage.snapshot(self._conn, start, end)
        return usage.report(data, **filters)

    def close(self):
        with self._lock:
            self._conn.close()

    # ---- settings ----

    def get_setting(self, key: str, default: str = '') -> str:
        with self._lock:
            row = self._conn.execute(
                'SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        return row['value'] if row else default

    def set_setting(self, key: str, value: str):
        self.set_settings({key: value})

    def set_settings(self, values: dict[str, str]):
        """同一次保存的相关设置一起提交，任意一项失败时全部回滚。"""
        with self._lock, self._conn:
            self._conn.executemany(
                'INSERT INTO settings(key,value) VALUES(?,?) '
                'ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                values.items())

    # ---- jobs ----

    def create_job(self, kind: str, label: str, payload: dict, *,
                   scheduled_start: ScheduledStart | None = None) -> str | None:
        """计划核对、触发标记与任务范围在同一锁和事务内提交。计划过期返回 None。"""
        payload = dict(payload)
        scope = payload.pop('_scope', None)
        if scope:
            payload['resume_version'] = 1
        job_id = uuid.uuid4().hex[:12]
        with self._lock, self._conn:
            if scheduled_start:
                expected, fields = scheduled_start(job_id)
                if not self._update_schedule(expected['id'], expected, fields):
                    return None
            self._conn.execute(
                'INSERT INTO jobs(id,kind,label,status,payload_json,created_at,updated_at) '
                'VALUES(?,?,?,?,?,?,?)',
                (job_id, kind, label, 'running', json.dumps(payload, ensure_ascii=False),
                 _now(), _now()))
            if scope:
                self._conn.execute('INSERT INTO job_scopes VALUES (?, ?)', (
                    job_id, json.dumps(scope, separators=(',', ':'))))
        return job_id

    def update_job(self, job_id: str, **fields):
        """可更新字段: status/progress/stage/payload/question/result/error"""
        col_map = {
            'status': 'status', 'progress': 'progress', 'stage': 'stage',
            'payload': 'payload_json', 'question': 'question_json',
            'result': 'result_json', 'error': 'error',
        }
        sets, vals = [], []
        for k, v in fields.items():
            col = col_map[k]
            sets.append(f'{col}=?')
            if col.endswith('_json') and v is not None and not isinstance(v, str):
                v = json.dumps(v, ensure_ascii=False)
            vals.append(v)
        sets.append('updated_at=?')
        vals.append(_now())
        vals.append(job_id)
        with self._lock:
            self._conn.execute(
                f'UPDATE jobs SET {", ".join(sets)} WHERE id=?', vals)
            if fields.get('status') in ('succeeded', 'cancelled'):
                self._conn.execute('DELETE FROM job_scopes WHERE job_id=?', (job_id,))
                self._conn.execute('DELETE FROM job_completed WHERE job_id=?', (job_id,))
            self._conn.commit()

    def get_job(self, job_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                'SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
        return self._job_row(row) if row else None

    def job_scope(self, job_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute('SELECT scope_json FROM job_scopes WHERE job_id=?', (job_id,)).fetchone()
            if not row:
                return None
            scope = json.loads(row[0])
            for completed in self._conn.execute(
                    'SELECT item_id FROM job_completed WHERE job_id=?', (job_id,)):
                scope['entries'].pop(str(completed[0]), None)
            return scope

    def record_completed(self, job_id, ids):
        with self._lock, self._conn:
            self._conn.executemany('INSERT OR IGNORE INTO job_completed VALUES (?,?)',
                                   ((job_id, item) for item in ids))

    def list_jobs(self, active_only: bool = False, limit: int = 50) -> list:
        sql = 'SELECT * FROM jobs'
        if active_only:
            # interrupted 是终态（历史记录），不算活跃——
            # 前端恢复对话框只接管真正还在跑/等输入的任务
            sql += " WHERE status IN ('running','waiting_input')"
        sql += ' ORDER BY created_at DESC LIMIT ?'
        with self._lock:
            rows = self._conn.execute(sql, (limit,)).fetchall()
        return [self._job_row(r) for r in rows]

    def mark_interrupted(self) -> int:
        """启动时调用：所有 running/waiting_input → interrupted"""
        with self._lock:
            cur = self._conn.execute(
                "UPDATE jobs SET status='interrupted', question_json=NULL, updated_at=? "
                "WHERE status IN ('running','waiting_input')", (_now(),))
            self._conn.commit()
            return cur.rowcount

    @staticmethod
    def _job_row(row: sqlite3.Row) -> dict:
        d = dict(row)
        for col in ('payload_json', 'question_json', 'result_json'):
            raw = d.pop(col)
            key = col[:-5]  # 去掉 _json
            d[key] = json.loads(raw) if raw else None
        if d['status'] in ('interrupted', 'failed', 'cancelled', 'succeeded'):
            d['question'] = None
        return d

    # ---- job_events ----

    def add_event(self, job_id: str, kind: str, data: dict) -> int:
        """追加事件，返回 seq；超出 EVENT_KEEP 裁掉最旧的"""
        with self._lock:
            row = self._conn.execute(
                'SELECT COALESCE(MAX(seq),0)+1 AS seq FROM job_events WHERE job_id=?',
                (job_id,)).fetchone()
            seq = row['seq']
            self._conn.execute(
                'INSERT INTO job_events(job_id,seq,kind,data_json) VALUES(?,?,?,?)',
                (job_id, seq, kind, json.dumps(data, ensure_ascii=False)))
            self._conn.execute(
                'DELETE FROM job_events WHERE job_id=? AND seq <= ?',
                (job_id, seq - EVENT_KEEP))
            self._conn.commit()
        return seq

    def get_events(self, job_id: str, after_seq: int = 0) -> list:
        with self._lock:
            rows = self._conn.execute(
                'SELECT seq,kind,data_json FROM job_events '
                'WHERE job_id=? AND seq>? ORDER BY seq',
                (job_id, after_seq)).fetchall()
        return [{'seq': r['seq'], 'kind': r['kind'],
                 'data': json.loads(r['data_json'])} for r in rows]

    # ---- scheduled_tasks（定时任务） ----

    def list_scheduled_tasks(self, enabled_only: bool = False) -> list:
        sql = 'SELECT * FROM scheduled_tasks'
        if enabled_only:
            sql += ' WHERE enabled=1'
        sql += ' ORDER BY created_at'
        with self._lock:
            rows = self._conn.execute(sql).fetchall()
        return [self._sched_row(r) for r in rows]

    def get_scheduled_task(self, task_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                'SELECT * FROM scheduled_tasks WHERE id=?', (task_id,)).fetchone()
        return self._sched_row(row) if row else None

    def add_scheduled_task(self, task: dict) -> str:
        """task: name/kind/project/params/schedule_type/schedule/repeat_policy/enabled"""
        tid = task.get('id') or uuid.uuid4().hex[:12]
        now = _now()
        with self._lock:
            self._conn.execute(
                'INSERT INTO scheduled_tasks(id,name,kind,project,params_json,'
                'schedule_type,schedule_json,repeat_policy,enabled,armed_at,created_at) '
                'VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                (tid, task['name'], task['kind'], task['project'],
                 json.dumps(task.get('params') or {}, ensure_ascii=False),
                 task['schedule_type'],
                 json.dumps(task['schedule'], ensure_ascii=False),
                 task.get('repeat_policy', 'once'),
                 1 if task.get('enabled', True) else 0,
                 task.get('armed_at') or now, now))
            self._conn.commit()
        return tid

    def update_scheduled_task(self, task_id: str, *, expected: dict | None = None, **fields) -> bool:
        """可更新 name/kind/project/params/schedule_type/schedule/
        repeat_policy/enabled/armed_at/last_* 状态字段"""
        with self._lock, self._conn:
            return self._update_schedule(task_id, expected, fields)

    def _update_schedule(self, task_id: str, expected: dict | None, fields: dict) -> bool:
        sets, params = [], []
        for key in ('name', 'kind', 'project', 'schedule_type', 'repeat_policy',
                    'armed_at', 'last_job_id', 'last_status', 'last_fired_at'):
            if key in fields:
                sets.append(f'{key}=?')
                params.append(fields[key])
        if 'enabled' in fields:
            sets.append('enabled=?')
            params.append(1 if fields['enabled'] else 0)
        if 'params' in fields:
            sets.append('params_json=?')
            params.append(json.dumps(fields['params'], ensure_ascii=False))
        if 'schedule' in fields:
            sets.append('schedule_json=?')
            params.append(json.dumps(fields['schedule'], ensure_ascii=False))
        if not sets:
            return False
        params.append(task_id)
        if expected is not None:
            row = self._conn.execute(
                'SELECT * FROM scheduled_tasks WHERE id=?', (task_id,)).fetchone()
            if not row:
                return False
            current = self._sched_row(row)
            if any(current.get(k) != v for k, v in expected.items()):
                return False
        cur = self._conn.execute(
            f'UPDATE scheduled_tasks SET {", ".join(sets)} WHERE id=?', params)
        return cur.rowcount > 0

    def pause_project_schedules(self, ids: list[str], project: str, message: str) -> None:
        """按计划 ID 一次更新全部关联，空项目表示已解绑，禁止按旧名称重新定位。"""
        if ids:
            with self._lock, self._conn:
                self._conn.executemany(
                    'UPDATE scheduled_tasks SET enabled=0,project=?,last_status=? WHERE id=?',
                    [(project, message, tid) for tid in ids])

    def delete_scheduled_task(self, task_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                'DELETE FROM scheduled_tasks WHERE id=?', (task_id,))
            self._conn.commit()
        return cur.rowcount > 0

    @staticmethod
    def _sched_row(row: sqlite3.Row) -> dict:
        d = dict(row)
        d['params'] = json.loads(d.pop('params_json') or '{}')
        d['schedule'] = json.loads(d.pop('schedule_json') or '{}')
        d['enabled'] = bool(d['enabled'])
        return d

    # ---- api_log_entries（LLM 调用轨迹的生产存储） ----

    # 轨迹保留上限：DB 体积上界 ≈ 单条均值 × 该值（请求体大时单条可达数十 KB）
    API_LOG_KEEP = 500
    API_LOG_BYTES = 64 * 1024 * 1024
    # 每插入 N 条做一次裁剪（懒裁剪，避免每条都 DELETE）
    _API_LOG_PRUNE_EVERY = 20

    def insert_api_log_entry(self, record: dict) -> int:
        """插入一条轨迹记录（duration_ms 允许为 NULL=未知）；懒裁剪保留最近 N 条"""
        from usage_accounting import normalized
        counts = normalized(record.get('usage'))
        meta = dict(record.get('meta') or {})
        provider = (meta.get('provider') or '').strip() or 'unknown'
        model = (record.get('model') or '').strip() or 'unknown'
        task_type = (record.get('task_type') or '').strip() or 'unknown'
        with self._lock, self._conn:
            key = (meta.get('config'), model, record['ts'])
            scope = self._unpriced.get(key, -1) if not meta.get('price') else -1
            hour_id = usage.record_hour(self._conn, record, meta, counts, provider, model, task_type, scope)
            if not hour_id:
                return 0
            cur = self._conn.execute(
                'INSERT INTO api_log_entries('
                'ts,duration_ms,ok,attempt,error,task_type,model,'
                'usage_json,request_json,response_json,meta_json,usage_hour_id) '
                'VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                (record['ts'], record.get('duration_ms'),
                 1 if record.get('ok', True) else 0,
                 record.get('attempt', 1), record.get('error', '') or '',
                 record.get('task_type', '') or '', record.get('model', '') or '',
                 json.dumps(record.get('usage') or {}, ensure_ascii=False),
                 json.dumps(record.get('request'), ensure_ascii=False),
                 json.dumps(record.get('response'), ensure_ascii=False),
                 json.dumps(meta, ensure_ascii=False), hour_id))
            self._conn.execute('''
                INSERT INTO api_usage_daily(
                    day, provider, model, task_type,
                    calls, failed, known,
                    input, output, cached, measured, written, cache_known,
                    input_known, output_known, uncached, uncached_known,
                    write_known, reasoning, reasoning_known
                ) VALUES (?,?,?,?,1,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(day,provider,model,task_type) DO UPDATE SET
                    calls=calls+1, failed=failed+excluded.failed, known=known+excluded.known,
                    input=input+excluded.input, output=output+excluded.output,
                    cached=cached+excluded.cached, measured=measured+excluded.measured,
                    written=written+excluded.written, cache_known=cache_known+excluded.cache_known,
                    input_known=input_known+excluded.input_known,
                    output_known=output_known+excluded.output_known,
                    uncached=uncached+excluded.uncached,
                    uncached_known=uncached_known+excluded.uncached_known,
                    write_known=write_known+excluded.write_known,
                    reasoning=reasoning+excluded.reasoning,
                    reasoning_known=reasoning_known+excluded.reasoning_known
            ''', (record['ts'][:10], provider, model, task_type,
                  int(not record.get('ok', True)),
                  int(counts['input'] is not None and counts['output'] is not None),
                  counts['input'] or 0, counts['output'] or 0, counts['hit'] or 0,
                  counts['input'] if counts['hit'] is not None else 0,
                  counts['write'] or 0, int(counts['hit'] is not None),
                  int(counts['input'] is not None),
                  int(counts['output'] is not None),
                  counts['uncached'] or 0, int(counts['uncached'] is not None),
                  int(counts['write'] is not None),
                  counts['reasoning'] or 0, int(counts['reasoning'] is not None)))
            if cur.lastrowid % self._API_LOG_PRUNE_EVERY == 0:
                self._conn.execute('''
                    DELETE FROM api_log_entries WHERE id IN (
                        SELECT id FROM (
                            SELECT id, ROW_NUMBER() OVER w AS n,
                                SUM(length(CAST(request_json AS BLOB)) +
                                    length(CAST(response_json AS BLOB))) OVER w AS size
                            FROM api_log_entries WINDOW w AS (ORDER BY id DESC)
                        ) WHERE n>? OR (n>1 AND size>?)
                    )
                ''', (self.API_LOG_KEEP, self.API_LOG_BYTES))
            if scope >= 0:
                self._unpriced.pop(key, None)
            return cur.lastrowid

    def daily_usage(self, task_type=''):
        with self._lock:
            rows = self._conn.execute('''
                SELECT * FROM api_usage_daily WHERE (?='' OR task_type=?)
                ORDER BY day DESC, provider, model, task_type
            ''', (task_type, task_type)).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            calls = d['calls']
            measured = d['measured']
            d['input_total'] = d['input'] if d['input_known'] > 0 else None
            d['output_total'] = d['output'] if d['output_known'] > 0 else None
            d['cached_total'] = d['cached'] if d['cache_known'] > 0 else None
            d['written_total'] = d['written'] if d['write_known'] > 0 else None
            d['uncached_total'] = d['uncached'] if d['uncached_known'] > 0 else None
            d['reasoning_total'] = d['reasoning'] if d['reasoning_known'] > 0 else None
            d['cache_hit_rate'] = d['cached'] / measured if measured > 0 else None
            d['measurable_ratio'] = d['cache_known'] / calls if calls > 0 else None
            d['usage_known_ratio'] = d['known'] / calls if calls > 0 else None
            out.append(d)
        return out

    def clear_api_details(self):
        with self._lock, self._conn:
            self._conn.execute('DELETE FROM api_log_entries')

    def list_api_log_entries(self, limit: int = 50, task_type: str = '',
                             before_id: int = 0, *, summary=False, after_id=0) -> list:
        """轨迹列表（时间正序）；task_type 过滤、before_id 向前翻页"""
        columns = ('id,ts,duration_ms,ok,attempt,task_type,model,usage_json,meta_json'
                   if summary else '*')
        sql = f'SELECT {columns} FROM api_log_entries'
        conds, params = [], []
        if task_type:
            conds.append('task_type=?')
            params.append(task_type)
        if after_id:
            conds.append('id>?')
            params.append(after_id)
        if before_id:
            conds.append('id<?')
            params.append(before_id)
        if conds:
            sql += ' WHERE ' + ' AND '.join(conds)
        sql += ' ORDER BY id DESC LIMIT ?'
        params.append(max(1, limit))
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        out = []
        for r in reversed(rows):
            d = dict(r)
            d.pop('usage_hour_id', None)
            d['ok'] = bool(d['ok'])
            from usage_accounting import normalized
            d['usage'] = json.loads(d.pop('usage_json') or '{}')
            d['tokens'] = normalized(d['usage'])
            if not summary:
                d['request'] = json.loads(d.pop('request_json') or 'null')
                d['response'] = json.loads(d.pop('response_json') or 'null')
            d['meta'] = json.loads(d.pop('meta_json', None) or '{}')
            if summary:
                for field in ('price', 'project', 'project_id', 'config', 'cost'):
                    d['meta'].pop(field, None)
            out.append(d)
        return out
