"""旧任务的只读归属。不得用于登记任务、恢复范围、抢占资源或权限判断。"""
from collections import defaultdict
import logging
import sqlite3


def migrate(conn: sqlite3.Connection) -> None:
    """与任务表迁移同事务。只取一次证据，避免清理明细后把原有冲突误判为唯一。"""
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='job_history_links'").fetchone():
        return
    conn.execute("""CREATE TABLE job_history_links(
        job_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, context TEXT NOT NULL)""")
    conn.execute("CREATE INDEX job_history_context ON job_history_links(context) WHERE context!=''")
    conn.execute("CREATE INDEX job_history_project ON job_history_links(project_id, context)")
    legacy = {r[0] for r in conn.execute(
        "SELECT id FROM jobs WHERE owner_kind='unknown' AND project_id='' AND generation IS NULL")}
    if not legacy:
        return

    # 只读服务端写入的标识和摘要，忽略用户可控的 payload、项目名称、路径及正文。
    evidence = defaultdict(set)
    for jid, pid in conn.execute("""
            SELECT json_extract(meta_json,'$.job_id'), json_extract(meta_json,'$.project_id')
            FROM api_log_entries WHERE json_valid(meta_json)"""):
        if jid in legacy and isinstance(pid, str) and pid and pid not in ('none', 'legacy', 'unknown'):
            evidence[jid].add(pid)

    links = []
    for jid, valid, pid, digest in conn.execute("""
            SELECT job_id, json_valid(scope_json),
                CASE WHEN json_valid(scope_json) THEN json_extract(scope_json,'$.project_id') END,
                CASE WHEN json_valid(scope_json) THEN json_extract(scope_json,'$.context') END
            FROM job_scopes"""):
        if jid not in legacy:
            continue
        legacy.remove(jid)
        if not valid or not isinstance(digest, str) or len(digest) != 64:
            continue
        ids = evidence[jid]
        if pid:
            ids.add(pid)
        if len(ids) > 1:
            continue
        # 有范围时必须另外核对包含持久 ID 的原摘要，即使明细中也有 ID。
        links.append((jid, next(iter(ids), ''), digest))
    for jid in legacy:
        if len(ids := evidence.get(jid, ())) == 1:
            links.append((jid, next(iter(ids)), ''))
    conn.executemany("INSERT INTO job_history_links VALUES(?,?,?)", links)


def match_context(app, db, name: str, identity: str) -> None:
    """只在目录核验项目后匹配旧范围。保留已核验的 ID，改名、清理明细后仍可查看。"""
    from .jobs.scope import _context

    try:
        with app._lock:
            if not app._conn.execute("SELECT 1 FROM job_history_links WHERE context!='' "
                                     "AND project_id IN ('',?) LIMIT 1", (identity,)).fetchone():
                return
        digest = _context(db, name)
        with app._lock, app._conn as conn:
            args = (digest, identity)
            where = "context=? AND project_id IN ('',?)"
            if conn.execute(f"SELECT 1 FROM job_history_links WHERE {where}", args).fetchone():
                conn.execute(f"UPDATE job_history_links SET project_id=?,context='' WHERE {where}",
                             (identity, *args))
    except (sqlite3.Error, ValueError, TypeError, RecursionError):
        # 目录身份已独立核验，辅助关联失败只影响可见性，下次打开项目再核对。
        logging.getLogger(__name__).warning('旧任务归属暂时无法核实，已保留在主页')


def visible(project_id: str, generation: int | None) -> tuple[str, list]:
    """列表、日志回放共用。旧代次及旧版关联仅可读取终态，过滤在分页之前。"""
    terminal = "status IN ('failed','succeeded','interrupted','cancelled')"
    legacy = """owner_kind='unknown' AND project_id='' AND generation IS NULL AND
                id IN (SELECT job_id FROM job_history_links WHERE project_id=? AND context='')"""
    if generation is None:  # 主页按稳定 ID 查看所有代次。
        return f"(project_id=? OR ({terminal} AND {legacy}))", [project_id, project_id]
    return f"""((project_id=? AND generation=?) OR (
        {terminal} AND (
            (project_id=? AND (generation IS NULL OR generation BETWEEN 1 AND ?)) OR ({legacy})
        )))""", [project_id, generation, project_id, generation - 1, project_id]


def mark_read_only(app, rows: list[dict]) -> None:
    """主页和项目页使用相同的只读标记，不修改持久任务或伪造代次。"""
    terminal = [row for row in rows if row['status'] in ('failed', 'succeeded', 'interrupted', 'cancelled')
                and row['owner_kind'] in ('project', 'unknown')]
    if not terminal:
        return
    ids = [row['id'] for row in terminal]
    with app._lock:
        projects = {r['id']: r for r in app._conn.execute(f"""
            SELECT j.id,p.project_id,p.name,p.generation
            FROM jobs j LEFT JOIN job_history_links h ON h.job_id=j.id AND h.context=''
            JOIN projects p ON p.project_id=COALESCE(NULLIF(j.project_id,''),h.project_id)
            WHERE p.status='active' AND j.id IN ({','.join('?' for _ in ids)})""", ids)}
    for row in terminal:
        project = projects.get(row['id'])
        if (not project or row['owner_kind'] != 'project' or row['project'] != project['name']
                or row['generation'] != project['generation'] or row['project_id'] != project['project_id']):
            row['history_only'] = True
        if project and row.get('history_only'):
            row['history_project'] = project['name']
