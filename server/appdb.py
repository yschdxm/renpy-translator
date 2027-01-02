"""应用级 SQLite（data/app.db）：settings / jobs / job_events / scheduled_tasks

与项目库（projects/<name>/project.db）分离——任务可不属于任何项目（如建项目）。
任务与事件持久化：服务重启后 running/waiting_input 标为 interrupted
（终态，仅作历史记录；无断点续跑实现）。
"""
import json
import sqlite3
import threading
import uuid
from collections import Counter, OrderedDict
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from . import job_history, usage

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
    revision       INTEGER NOT NULL DEFAULT 1,
    created_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS project_schedule_targets (
    schedule_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL
);
"""

_SCHEDULE_SELECT = (
    "SELECT s.*,COALESCE(t.project_id,'') AS project_id FROM scheduled_tasks s "
    "LEFT JOIN project_schedule_targets t ON s.id=t.schedule_id"
)

RETIRED_RETRY = '旧失败列表定时重发已停用，请在任务中心按原任务重发'

# 每任务保留的最近事件条数
EVENT_KEEP = 2000

# 旧记录没有可靠归属，不能用名称或当前打开的项目补写。
_JOB_COLUMNS = {
    'owner_kind': "TEXT NOT NULL DEFAULT 'unknown'",
    'project': "TEXT NOT NULL DEFAULT ''",
    'project_id': "TEXT NOT NULL DEFAULT ''",
    'generation': 'INTEGER',
    'operation_id': "TEXT NOT NULL DEFAULT ''",
    'schedule_id': "TEXT NOT NULL DEFAULT ''",
    'schedule_revision': 'INTEGER',
    'last_seq': 'INTEGER NOT NULL DEFAULT 0',
    'stage_id': "TEXT NOT NULL DEFAULT ''",
    'stage_revision': 'INTEGER NOT NULL DEFAULT 0',
    'unit': "TEXT NOT NULL DEFAULT ''",
    'completed': 'INTEGER',
    'total': 'INTEGER',
}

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
        self._interruptions: Counter = Counter()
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
            self._migrate_jobs()
            self._migrate_schedules()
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

    def _migrate_jobs(self) -> None:
        with self._conn:
            self._conn.execute('BEGIN IMMEDIATE')
            columns = {row[1] for row in self._conn.execute('PRAGMA table_info(jobs)')}
            for key, definition in _JOB_COLUMNS.items():
                if key not in columns:
                    self._conn.execute(f'ALTER TABLE jobs ADD COLUMN {key} {definition}')
            if 'last_seq' not in columns:
                self._conn.execute('UPDATE jobs SET last_seq=COALESCE(('
                                   'SELECT MAX(seq) FROM job_events WHERE job_id=jobs.id),0)')
            self._conn.execute('CREATE INDEX IF NOT EXISTS idx_jobs_owner '
                               'ON jobs(project_id, generation, status, created_at DESC, id)')
            self._conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_schedule_trigger '
                               "ON jobs(schedule_id,schedule_revision) WHERE schedule_id!=''")
            job_history.migrate(self._conn)

    def create_job(self, kind: str, label: str, payload: dict, *,
                   project: str = '', project_id: str = '', generation: int | None = None,
                   owner_kind: str = '', operation_id: str = '',
                   scheduled_start: ScheduledStart | None = None) -> str | None:
        """计划核对、触发标记与任务范围在同一锁和事务内提交。计划过期返回 None。"""
        payload = dict(payload)
        scope = payload.pop('_scope', None)
        if scope:
            payload['resume_version'] = 1
        job_id = uuid.uuid4().hex[:12]
        schedule_id = ''
        schedule_revision = None
        with self._lock, self._conn:
            if scheduled_start:
                # 先拿写锁，再复查时窗和修订，避免等待其他 SQLite 写者时错过截止时间。
                self._conn.execute('BEGIN IMMEDIATE')
                expected, fields = scheduled_start(job_id)
                schedule_id = expected['id']
                schedule_revision = expected['revision']
                if project and expected['project'] != project:
                    return None
                project = expected['project']
                if not self._update_schedule(schedule_id, expected, fields):
                    return None
            owner_kind = owner_kind or ('project' if project or project_id else 'unknown')
            self._conn.execute(
                'INSERT INTO jobs(id,kind,label,status,payload_json,created_at,updated_at,'
                'owner_kind,project,project_id,generation,operation_id,schedule_id,schedule_revision) '
                'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (job_id, kind, label, 'running', json.dumps(payload, ensure_ascii=False),
                 _now(), _now(), owner_kind, project, project_id, generation, operation_id, schedule_id,
                 schedule_revision))
            if scope:
                self._conn.execute('INSERT INTO job_scopes VALUES (?, ?)', (
                    job_id, json.dumps(scope, separators=(',', ':'))))
        return job_id

    def update_job(self, job_id: str, *, published_owner: dict | None = None, **fields):
        """更新任务快照与阶段计数。终态清理和快照同事务提交。"""
        col_map = {
            'status': 'status', 'progress': 'progress', 'stage': 'stage',
            'stage_id': 'stage_id', 'stage_revision': 'stage_revision',
            'unit': 'unit', 'completed': 'completed', 'total': 'total',
            'payload': 'payload_json', 'question': 'question_json',
            'result': 'result_json', 'error': 'error',
        }
        sets, vals = [], []
        if published_owner:
            if fields.get('status') != 'succeeded':
                raise ValueError('仅发布成功的任务可以绑定项目')
            for col in ('owner_kind', 'project', 'project_id', 'generation'):
                sets.append(f'{col}=?')
                vals.append(published_owner[col])
        for k, v in fields.items():
            col = col_map[k]
            sets.append(f'{col}=?')
            if col.endswith('_json') and v is not None and not isinstance(v, str):
                v = json.dumps(v, ensure_ascii=False)
            vals.append(v)
        sets.append('updated_at=?')
        vals.append(_now())
        vals.append(job_id)
        with self._lock, self._conn:
            self._conn.execute(
                f'UPDATE jobs SET {", ".join(sets)} WHERE id=?', vals)
            if fields.get('status') in ('succeeded', 'cancelled'):
                self._conn.execute('DELETE FROM job_scopes WHERE job_id=?', (job_id,))
                self._conn.execute('DELETE FROM job_completed WHERE job_id=?', (job_id,))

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

    def list_jobs(self, active_only: bool = False, limit: int = 50, *,
                  offset: int = 0, project_id: str | None = None,
                  generation: int | None = None, project: str | None = None,
                  history: bool = False) -> list[dict]:
        """先按持久归属筛选，再分页。同秒登记的任务按插入顺序倒序。"""
        sql = 'SELECT * FROM jobs'
        where, args = [], []
        if history and not active_only and project_id:
            clause, args = job_history.visible(project_id, generation)
            where.append(clause)
            project_id = generation = None
        for key, value in (('project_id', project_id), ('generation', generation), ('project', project)):
            if value is not None:
                where.append(f'{key}=?')
                args.append(value)
        if active_only:
            # interrupted 是终态（历史记录），不算活跃——
            # 前端恢复对话框只接管真正还在跑/等输入的任务
            where.append("status IN ('running','waiting_input')")
        if where:
            sql += ' WHERE ' + ' AND '.join(where)
        sql += ' ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?'
        with self._lock:
            rows = self._conn.execute(sql, (*args, limit, offset)).fetchall()
        return [self._job_row(r) for r in rows]

    def interrupted_for(self, project_id: str, generation: int) -> int:
        """仅本次启动标记的中断数，旧身份和未归属任务只计入主页。"""
        return self._interruptions[project_id, generation]

    def mark_interrupted(self) -> int:
        """启动时原子标记并记住按项目代次分组的计数。"""
        with self._lock, self._conn:
            rows = self._conn.execute(
                "UPDATE jobs SET status='interrupted', question_json=NULL, updated_at=? "
                "WHERE status IN ('running','waiting_input') RETURNING project_id,generation",
                (_now(),)).fetchall()
            self._interruptions = Counter(tuple(row) for row in rows)
            return len(rows)

    @staticmethod
    def _job_row(row: sqlite3.Row) -> dict:
        d = dict(row)
        d['overall'] = d['progress']
        for col in ('payload_json', 'question_json', 'result_json'):
            raw = d.pop(col)
            key = col[:-5]  # 去掉 _json
            try:
                d[key] = json.loads(raw) if raw else None
            except (ValueError, RecursionError):
                if d['status'] not in ('interrupted', 'failed', 'cancelled', 'succeeded'):
                    raise
                # 旧快照的单个坏字段不应阻断整页。保留原始库值，禁止按残缺快照重发。
                d[key] = None
                d['history_only'] = True
        if d['status'] in ('interrupted', 'failed', 'cancelled', 'succeeded'):
            d['question'] = None
        return d

    # ---- job_events ----

    def add_event(self, job_id: str, kind: str, data: dict) -> int:
        """追加事件，返回 seq；超出 EVENT_KEEP 裁掉最旧的"""
        with self._lock, self._conn:
            row = self._conn.execute(
                'UPDATE jobs SET last_seq=last_seq+1 WHERE id=? RETURNING last_seq',
                (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            seq = row['last_seq']
            self._conn.execute(
                'INSERT INTO job_events(job_id,seq,kind,data_json) VALUES(?,?,?,?)',
                (job_id, seq, kind, json.dumps(data, ensure_ascii=False)))
            self._conn.execute(
                'DELETE FROM job_events WHERE job_id=? AND seq <= ?',
                (job_id, seq - EVENT_KEEP))
        return seq

    def get_events(self, job_id: str, after_seq: int = 0) -> list:
        return self.read_replay(job_id, after_seq)[1]

    def job_page(self, job_id: str, after: int, scope: dict, limit: int = 64) -> dict | None:
        """在同一水位取快照及一页日志。越权和不存在均返回 None，不回放过期问答。"""
        with self._lock:
            row = self._conn.execute(
                'SELECT id,project_id,generation,status,last_seq FROM jobs WHERE id=?',
                (job_id,)).fetchone()
            if not row:
                return None
            if any(row[key] != value for key, value in scope.items()):
                clause, args = job_history.visible(**scope)
                if not self._conn.execute(f'SELECT 1 FROM jobs WHERE id=? AND {clause}',
                                          (job_id, *args)).fetchone():
                    return None
            high = row['last_seq']
            # 等待审查的正文可能很大。游标已追平时只刷新活动、取消状态和版本。
            if after and high == after and row['status'] in ('running', 'waiting_input'):
                return dict(id=job_id, snapshot=dict(row), logs=[], next_seq=high,
                            gap=False, more=False)
            row = self._conn.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
            events = self._conn.execute(
                "SELECT seq, CASE WHEN kind='log' THEN data_json END AS log FROM job_events "
                "WHERE job_id=? AND seq>? ORDER BY seq LIMIT ?", (job_id, after, limit + 1)).fetchall()
        more = len(events) > limit
        events = events[:limit]
        end = events[-1]['seq'] if more else high
        logs = [dict(json.loads(ev['log']), seq=ev['seq']) for ev in events if ev['log']]
        return dict(id=job_id, snapshot=self._job_row(row), logs=logs, next_seq=end,
                    gap=end - after != len(events), more=more)

    def read_replay(self, job_id: str, after_seq: int) -> tuple[dict | None, list[dict]]:
        """在同一锁内读取状态、水位和增量事件。活动轮询不反复解析任务正文。"""
        with self._lock:
            head = self._conn.execute(
                'SELECT status,last_seq FROM jobs WHERE id=?', (job_id,)).fetchone()
            if not head:
                return None, []
            rows = self._conn.execute(
                'SELECT seq,kind,data_json FROM job_events '
                'WHERE job_id=? AND seq>? ORDER BY seq',
                (job_id, after_seq)).fetchall()
        return dict(head), [{'seq': r['seq'], 'kind': r['kind'],
                             'data': json.loads(r['data_json'])} for r in rows]

    # ---- scheduled_tasks（定时任务） ----

    def _migrate_schedules(self):
        # 改名、删除和恢复也会直接写计划。统一递增以识别改回原值的旧快照。
        with self._conn as conn:
            conn.execute('BEGIN IMMEDIATE')
            if 'revision' not in {r[1] for r in conn.execute('PRAGMA table_info(scheduled_tasks)')}:
                conn.execute('ALTER TABLE scheduled_tasks ADD COLUMN revision INTEGER NOT NULL DEFAULT 1')
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS bump_schedule_revision AFTER UPDATE ON scheduled_tasks
                WHEN NEW.revision=OLD.revision BEGIN
                    UPDATE scheduled_tasks SET revision=OLD.revision+1 WHERE id=NEW.id;
                END""")
            conn.execute("UPDATE scheduled_tasks SET enabled=0,last_status=? "
                         "WHERE enabled=1 AND kind GLOB 'texts.failed-retry.*'", (RETIRED_RETRY,))
            conn.execute("UPDATE scheduled_tasks SET enabled=0,last_status=? WHERE enabled=1 "
                         "AND NOT EXISTS (SELECT 1 FROM project_schedule_targets t "
                         "WHERE t.schedule_id=scheduled_tasks.id AND t.project_id!='')",
                         ('无法确认定时计划的项目身份，请重新创建计划',))

    def list_scheduled_tasks(self, enabled_only: bool = False) -> list:
        sql = _SCHEDULE_SELECT
        if enabled_only:
            sql += ' WHERE enabled=1'
        sql += ' ORDER BY created_at'
        with self._lock:
            rows = self._conn.execute(sql).fetchall()
        return [self._sched_row(r) for r in rows]

    def get_scheduled_task(self, task_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                _SCHEDULE_SELECT + ' WHERE s.id=?', (task_id,)).fetchone()
        return self._sched_row(row) if row else None

    def add_scheduled_task(self, task: dict) -> str:
        """task: name/kind/project/params/schedule_type/schedule/repeat_policy/enabled"""
        tid = task.get('id') or uuid.uuid4().hex[:12]
        now = _now()
        with self._lock, self._conn:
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
            # 在 INSERT 已取得写锁后核对目录触发器实际绑定的项目，失败连同绑定一起回滚。
            if task.get('project_id') and not self._conn.execute(
                    "SELECT 1 FROM project_schedule_targets t JOIN projects p USING(project_id) "
                    "WHERE t.schedule_id=? AND p.project_id=? AND p.name=? "
                    "AND p.generation=? AND p.status='active'",
                    (tid, task['project_id'], task['project'], task['generation'])).fetchone():
                from .errors import ApiError
                raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请刷新项目列表')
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
        condition = 'id=?'
        if expected is not None:
            row = self._conn.execute(
                _SCHEDULE_SELECT + ' WHERE s.id=?', (task_id,)).fetchone()
            if not row:
                return False
            current = self._sched_row(row)
            if any(current.get(k) != v for k, v in expected.items()):
                return False
            condition += ' AND revision=?'
            params.append(current['revision'])
        cur = self._conn.execute(
            f'UPDATE scheduled_tasks SET {", ".join(sets)} WHERE {condition}', params)
        return cur.rowcount > 0

    def pause_project_schedules(self, ids: list[str], project: str, message: str) -> None:
        """按计划 ID 一次更新全部关联，空项目表示已解绑，禁止按旧名称重新定位。"""
        if ids:
            with self._lock, self._conn:
                self._conn.executemany(
                    'UPDATE scheduled_tasks SET enabled=0,project=?,last_status=? WHERE id=?',
                    [(project, message, tid) for tid in ids])

    def delete_scheduled_task(self, task_id: str, revision: int | None = None) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute(
                'DELETE FROM scheduled_tasks WHERE id=? AND (? IS NULL OR revision=?)',
                (task_id, revision, revision))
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
