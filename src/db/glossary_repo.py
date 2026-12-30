"""术语仓库：glossary 表（静态 UI 参考译表见 prompt_data.UI_GLOSSARY）"""

import hashlib
import json

from .base import _auto_reconnect
from prompt_data import UI_GLOSSARY


class GlossarySelectionChanged(ValueError):
    """选中术语不存在或已被改写，调用方应重新载入后再选择。"""


def glossary_selection_id(row: dict) -> str:
    """原文是主键。前缀绑定整行快照，防止同名术语被重建或编辑后仍被旧选区覆盖。"""
    payload = json.dumps(row, sort_keys=True, ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(payload).hexdigest() + ':' + row['en_term']


class GlossaryRepo:
    """glossary 表"""

    # 常见游戏 UI 标准翻译（静态参考，不存入数据库）
    # 数据本体在 prompt_data.py（prompt 参考数据，不属于 DB 层），
    # 此处保留类属性别名以维持 ProjectDatabase.UI_GLOSSARY 公共面不变
    UI_GLOSSARY = UI_GLOSSARY

    @_auto_reconnect
    def get_glossary(self, term_type: str = None) -> dict[str, str]:
        """获取术语表"""
        if term_type:
            rows = self._conn.execute(
                "SELECT en_term, cn_term FROM glossary WHERE term_type=?",
                (term_type,)
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT en_term, cn_term FROM glossary"
            ).fetchall()
        return {r["en_term"]: r["cn_term"] for r in rows}

    @_auto_reconnect
    def get_glossary_rows(self) -> list[dict]:
        """全量术语完整行（en/cn/类型/来源/语言作用域），翻译文本导出用"""
        rows = self._conn.execute(
            "SELECT en_term, cn_term, term_type, source, source_lang "
            "FROM glossary ORDER BY en_term"
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def add_glossary_term(self, en: str, cn: str, term_type: str = 'other',
                           source: str = 'manual', user_confirmed: bool | None = None,
                           source_lang: str = ''):
        """添加或更新术语；手工新增默认 user_confirmed=1，编辑已有 AI 术语时保留原 source 并标记 user_confirmed=1。"""
        from datetime import datetime
        confirmed = 1 if (user_confirmed if user_confirmed is not None else source == 'manual') else 0
        self._conn.execute(
            """INSERT OR REPLACE INTO glossary
               (en_term, cn_term, term_type, source, created_at, user_confirmed, source_lang)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (en, cn, term_type, source, datetime.now().isoformat(), confirmed, (source_lang or '').strip())
        )
        self._conn.commit()

    @_auto_reconnect
    def save_glossary_draft(self, en: str, cn: str, term_type: str | None, expected_id: str | None) -> None:
        """原子提交术语草稿。无预期标识仅能新增，版本或存在性失配时拒绝覆盖。"""
        from datetime import datetime
        with self.exclusive_transaction() as conn:
            existing = self.get_glossary_term(en)
            if (glossary_selection_id(existing) if existing else None) != expected_id:
                raise GlossarySelectionChanged
            now = datetime.now().isoformat()
            if existing:
                conn.execute("""UPDATE glossary SET cn_term=?, term_type=COALESCE(?, term_type),
                                created_at=?, user_confirmed=1 WHERE en_term=?""", (cn, term_type, now, en))
            else:
                conn.execute("""INSERT INTO glossary (en_term, cn_term, term_type, source, created_at, user_confirmed)
                                VALUES (?, ?, ?, 'manual', ?, 1)""", (en, cn, term_type, now))

    @_auto_reconnect
    def add_glossary_batch(self, terms: list[dict], *, default_source_lang: str = ''):
        """批量添加术语（去重，不覆盖已有，保留语言作用域）"""
        from datetime import datetime
        now = datetime.now().isoformat()
        with self._transaction():
            for t in terms:
                en = t.get("en_term", "").strip()
                cn = t.get("cn_term", "").strip()
                if not en or not cn:
                    continue
                # 大小写不敏感去重
                existing = self._conn.execute(
                    "SELECT en_term, cn_term FROM glossary WHERE LOWER(en_term)=LOWER(?)",
                    (en,)
                ).fetchone()
                if existing:
                    continue
                slang = (t.get("source_lang") or default_source_lang or "").strip()
                self._conn.execute(
                    """INSERT OR REPLACE INTO glossary
                       (en_term, cn_term, term_type, source, created_at, source_lang)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (en, cn, t.get("term_type", "other"),
                     t.get("source", "auto"), now, slang)
                )

    @_auto_reconnect
    def upsert_glossary_batch(self, pairs: list[tuple[str, str]]) -> tuple[int, int]:
        """写入已确认的导入计划。覆盖时保留原类型、来源和时间。"""
        from datetime import datetime
        now = datetime.now().isoformat()
        updated = inserted = 0
        with self._transaction():
            for en, cn in pairs:
                cur = self._conn.execute(
                    "UPDATE glossary SET cn_term=?, user_confirmed=1 WHERE en_term=?", (cn, en))
                if cur.rowcount:
                    updated += 1
                else:
                    self._conn.execute(
                        """INSERT INTO glossary
                           (en_term, cn_term, term_type, source, created_at, user_confirmed)
                           VALUES (?, ?, 'other', 'import', ?, 1)""",
                        (en, cn, now))
                    inserted += 1
        return updated, inserted

    # 排序列白名单：SQL ORDER BY 只拼接白名单内的列名，防注入
    _GLOSSARY_SORT_COLUMNS = {'en_term', 'cn_term', 'created_at', 'source'}

    @_auto_reconnect
    def get_glossary_page(self, page: int = 0, size: int = 50,
                          search: str = '', source: str = '',
                          sort_by: str = 'en_term',
                          sort_order: str = 'asc') -> tuple[list[dict], int]:
        """分页查询术语表（搜索/来源筛选/排序），返回 (行列表, 总数)"""
        where_clauses = []
        params = []

        if search:
            # LIKE 大小写不敏感（SQLite 对 ASCII 默认如此，显式 LOWER 保证一致）
            where_clauses.append(
                "(LOWER(en_term) LIKE LOWER(?) OR LOWER(cn_term) LIKE LOWER(?))")
            params.extend([f"%{search}%", f"%{search}%"])

        if source == 'candidate':
            where_clauses.append("source='discovery' AND TRIM(COALESCE(cn_term,''))=''")
        elif source:
            where_clauses.append("source=?")
            params.append(source)

        where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        count_row = self._conn.execute(
            f"SELECT COUNT(*) as cnt FROM glossary{where_sql}", params
        ).fetchone()
        total = count_row["cnt"]

        # sort_by 不在白名单回落 en_term；sort_order 仅 asc/desc
        sort_col = sort_by if sort_by in self._GLOSSARY_SORT_COLUMNS else 'en_term'
        order = 'DESC' if sort_order.lower() == 'desc' else 'ASC'

        offset = page * size
        rows = self._conn.execute(
            f"SELECT en_term, cn_term, term_type, source, created_at, user_confirmed, source_lang "
            f"FROM glossary{where_sql} ORDER BY {sort_col} {order}, en_term LIMIT ? OFFSET ?",
            params + [size, offset]
        ).fetchall()
        return [dict(r) for r in rows], total

    def apply_glossary_selection(self, ids: list[str], action: str) -> int:
        """按完整快照清空译文或删除术语。无效、重复或过期选择会回滚整批。返回匹配数。"""
        if not ids or len(ids) != len(set(ids)) or action not in ('clear', 'delete'):
            raise GlossarySelectionChanged
        sql = ("UPDATE glossary SET cn_term='' WHERE en_term=?" if action == 'clear'
               else "DELETE FROM glossary WHERE en_term=?")
        with self.exclusive_transaction() as conn:
            for key in ids:
                term = key.partition(':')[2]
                row = self.get_glossary_term(term)
                if not row or glossary_selection_id(row) != key:
                    raise GlossarySelectionChanged
                if conn.execute(sql, (term,)).rowcount != 1:
                    raise GlossarySelectionChanged
        return len(ids)

    @_auto_reconnect
    def get_glossary_term(self, en_term: str) -> dict | None:
        """按主键取单条术语（编辑时用于保留原 source）"""
        row = self._conn.execute(
            "SELECT en_term, cn_term, term_type, source, created_at, user_confirmed, source_lang "
            "FROM glossary WHERE en_term=?",
            (en_term,)
        ).fetchone()
        return dict(row) if row else None

    @_auto_reconnect
    def delete_glossary_term(self, en_term: str):
        """删除术语"""
        self._conn.execute(
            "DELETE FROM glossary WHERE en_term=?", (en_term,))
        self._conn.commit()

    def get_glossary_rows_for_prompt(self) -> list[dict]:
        """全量术语行（rowid 序，与缓存前缀契约一致）：en/cn/type/source/user_confirmed/source_lang"""
        rows = self._conn.execute(
            "SELECT en_term, cn_term, term_type, source, user_confirmed, source_lang FROM glossary "
            "WHERE cn_term != '' AND cn_term IS NOT NULL ORDER BY rowid"
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def get_glossary_for_prompt(self, *, include_ui: bool = True) -> str:
        """按 rowid 顺序追加项目术语。include_ui 仅控制内置参考，不按提取来源排除术语。"""
        from services.translation_terms import format_translation_references, translation_references

        builtin, terms = translation_references(self, self.get_glossary_rows_for_prompt(), include_ui=include_ui)
        return format_translation_references(builtin, terms)
