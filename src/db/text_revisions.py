"""项目内人工编辑基线。版本与内容由同一 SQLite 语句读取、同一事务更新。"""
import hashlib
import json
import sqlite3


class TextConflict(ValueError):
    """条目已删除或编辑基线失效。"""


def ensure_revisions(conn: sqlite3.Connection) -> None:
    """首次签发编辑版本前安装持久触发器，旧行从零开始，无需回填整库。"""
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='text_revisions'").fetchone():
        return
    own_transaction = not conn.in_transaction
    if own_transaction:
        conn.execute('BEGIN IMMEDIATE')
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS text_revisions (
            kind TEXT NOT NULL, item_id INTEGER NOT NULL, revision INTEGER NOT NULL,
            PRIMARY KEY (kind, item_id)
        ) WITHOUT ROWID""")
        for table in ('dialogues', 'ui_texts'):
            # 删除后保留计数，同号重建也会使原票据失效。包括模板绑定、导入与直接 SQL。
            for operation in ('INSERT', 'UPDATE'):
                conn.execute(f"""CREATE TRIGGER IF NOT EXISTS revision_{table}_{operation}
                    AFTER {operation} ON {table} BEGIN
                        INSERT INTO text_revisions VALUES ('{table}', new.id, 1)
                        ON CONFLICT(kind, item_id) DO UPDATE SET revision=revision+1;
                    END""")
        if own_transaction:
            conn.commit()
    except BaseException:
        if own_transaction:
            conn.rollback()
        raise


def versioned_select(table: str) -> str:
    """生成包含行修订和项目身份的查询，后续可直接拼接原有筛选和分页。"""
    if table not in ('dialogues', 'ui_texts'):
        raise ValueError('未知内容类型')
    return f"""SELECT t.*,
        COALESCE((SELECT revision FROM text_revisions
                  WHERE kind='{table}' AND item_id=t.id), 0) AS row_revision,
        (SELECT value FROM project_meta WHERE key='translation_project_id') AS project_id,
        (SELECT value FROM project_meta WHERE key='workspace_generation') AS generation,
        (SELECT value FROM project_meta WHERE key='tl_target_language') AS active_language
        FROM rendered_{table} AS t"""


def _digest(*values: object) -> str:
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()


def versions(kind: str, row: sqlite3.Row) -> dict:
    """原文签名绑定项目、代次、语言与条目；批量票据同时核对实际显示的译文。"""
    source = _digest(row['project_id'], row['generation'], row['active_language'],
                     kind, row['id'], row['tl_language'], row['original_text'])
    revision = row['row_revision']
    return dict(row_revision=revision, source_version=source,
                edit_token=_digest(source, revision, row['translated_text'] or ''))
