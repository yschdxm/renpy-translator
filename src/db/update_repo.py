"""版本更新仓库：obsolete_translations / update_review 表 + JSON 导出"""

import json
from datetime import datetime

from .base import _auto_reconnect


def _review_binding_sql(table: str) -> str:
    """生成和应用建议共用绑定快照。空串兼容无快照、无绑定的旧行。"""
    return f"""SELECT CASE
                 WHEN COALESCE(t.original_template, '')='' AND COALESCE(t.translated_template, '')=''
                      AND t.name_reviewed=0 AND t.ignored_binding='' AND d.current_snapshot IS NULL
                 THEN ''
                 ELSE json_array(t.translated_text, t.original_template, t.translated_template,
                                 t.name_reviewed, t.ignored_binding, d.current_snapshot)
               END
               FROM {table} AS t LEFT JOIN name_decision_rows AS d
                 ON d.kind=? AND d.row_id=t.id"""


class UpdateRepo:
    """版本更新相关表（失效译文 / 模糊复核）与 JSON 导出"""

    def replace_updated_content(self, merged, units, active_language, progress=None):
        """将新版内容、层关联、复核和归档作为一次写入提交。"""
        from services.transfer_progress import subprogress, tracked

        with self.exclusive_transaction() as conn:
            ids = {
                'dialogue': self._replace_dialogues_conn(
                    conn, merged['dialogues'], subprogress(progress, 0., .5)),
                'ui': self._replace_ui_texts_conn(
                    conn, merged['ui_texts'], subprogress(progress, .5, .8)),
            }
            if units is not None:
                self._save_tl_units_conn(conn, tracked(
                    units, subprogress(progress, .8, .95), '正在核对翻译层条目'))
                self._link_tl_units_to_rows_conn(conn)
            if active_language:
                self._set_meta_conn(conn, 'tl_target_language', active_language)
            reviews = [dict(row, target_id=ids[row['target_kind']][row['target_index']])
                       for row in tracked(merged['review'], subprogress(progress, .95, 1.),
                                          '正在整理复核记录')]
            self._save_update_review_conn(conn, reviews)
            # 只取回已经成功对齐的条目。保留其余记录的 ID 和首次失效时间。
            conn.executemany("DELETE FROM obsolete_translations WHERE id=?",
                             [(i,) for i in merged.get('restored_ids', ())])
            self._insert_obsolete_conn(conn, merged['obsolete'])

    @_auto_reconnect
    def save_obsolete(self, rows: list[dict]):
        """全量替换失效译文。版本更新使用 replace_updated_content 增量维护。"""
        with self._transaction() as conn:
            conn.execute("DELETE FROM obsolete_translations")
            self._insert_obsolete_conn(conn, rows)

    def _insert_obsolete_conn(self, conn, rows):
        now = datetime.now().isoformat()
        conn.executemany(
            """INSERT INTO obsolete_translations
               (kind, file_path, character, original_text, translated_text, created_at,
                tl_language, tl_unit_key, name_binding)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(
                r.get("kind", ""),
                r.get("file_path", ""),
                r.get("character", ""),
                r.get("original_text", ""),
                r.get("translated_text", ""),
                now,
                r.get("tl_language") or "",
                r.get("tl_unit_key") or "",
                json.dumps({k: r[k] for k in ('_name_binding', '_decision_stream') if k in r},
                           ensure_ascii=False) if '_name_binding' in r or '_decision_stream' in r else '',
            ) for r in rows]
        )

    @_auto_reconnect
    def get_obsolete(self, *, for_update: bool = False) -> list[dict]:
        """返回尚未恢复的失效译文。仅内部更新快照读取定位字段。"""
        fields = "id, kind, file_path, character, original_text, translated_text, created_at"
        if for_update:
            fields += ", tl_language, tl_unit_key, name_binding"
        rows = self._conn.execute(f"SELECT {fields} FROM obsolete_translations ORDER BY id").fetchall()
        result = [dict(r) for r in rows]
        if for_update:
            for row in result:
                raw = row.pop('name_binding')
                if raw:
                    data = json.loads(raw)
                    for k in ('_name_binding', '_decision_stream'):
                        if k in data:
                            row[k] = data[k]
        return result

    @_auto_reconnect
    def save_update_review(self, rows: list[dict]):
        """全量重建模糊复核表（每轮版本更新重写）"""
        with self._transaction() as conn:
            return self._save_update_review_conn(conn, rows)

    def _save_update_review_conn(self, conn, rows):
        conn.execute("DELETE FROM update_review")
        conn.executemany(
            """INSERT INTO update_review
               (target_kind, target_id, new_original, old_original,
                old_translation, ratio, status)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [(
                r.get("target_kind", ""),
                r.get("target_id", 0),
                r.get("new_original", ""),
                r.get("old_original", ""),
                r.get("old_translation", ""),
                r.get("ratio", 0),
                r.get("status", "pending"),
            ) for r in rows]
        )
        # 随包译文可能已有绑定。人工确认、忽略或调整位置后，显示文字可能完全相同。
        for kind, table in (('dialogue', 'dialogues'), ('ui', 'ui_texts')):
            conn.execute(
                f"""UPDATE update_review SET expected_translation=COALESCE(
                      (SELECT translated_text FROM rendered_{table} WHERE id=update_review.target_id), ''),
                      expected_binding=COALESCE(
                      ({_review_binding_sql(table)} WHERE t.id=update_review.target_id), '')
                    WHERE target_kind=? AND status='pending'""", (kind, kind))

    def resolve_update_review(self, row_id: int, *, apply: bool) -> str:
        """处理一条待复核建议。返回 ok、not_found 或 stale，写入异常则整体回滚。"""
        with self.exclusive_transaction() as conn:
            row = conn.execute("SELECT * FROM update_review WHERE id=?", (row_id,)).fetchone()
            if row is None:
                return 'not_found'
            if row['status'] != 'pending':
                return 'stale'
            if apply:
                from services.tl_layer_isolation import review_layer_scope
                table = {'dialogue': 'dialogues', 'ui': 'ui_texts'}.get(row['target_kind'])
                if not table or not (row['old_translation'] or '').strip():
                    return 'stale'
                where, params = review_layer_scope(conn).predicate()
                changed = conn.execute(
                    f"""UPDATE {table} SET translated_text=?, is_translated=1
                        WHERE id IN (SELECT id FROM rendered_{table}
                          WHERE id=? AND original_text=? AND COALESCE(translated_text, '')=?
                            AND ({where}))
                          AND ({_review_binding_sql(table)} WHERE t.id=?)=?""",
                    (row['old_translation'], row['target_id'], row['new_original'],
                     row['expected_translation'], *params, row['target_kind'],
                     row['target_id'], row['expected_binding']))
                if not changed.rowcount:
                    return 'stale'
            conn.execute("UPDATE update_review SET status=? WHERE id=?",
                         ('applied' if apply else 'dismissed', row_id))
            return 'ok'

    @_auto_reconnect
    def get_update_review(self, status: str = None) -> list[dict]:
        query = ("SELECT id, target_kind, target_id, new_original, old_original, old_translation, "
                 "ratio, status FROM update_review ")
        if status:
            query += "WHERE status=? "
        rows = self._conn.execute(query + "ORDER BY ratio DESC, id", (status,) if status else ()).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def set_review_status(self, row_id: int, status: str):
        self._conn.execute(
            "UPDATE update_review SET status=? WHERE id=?", (status, row_id)
        )
        self._conn.commit()

    # ========== JSON 导出（兼容） ==========

    @_auto_reconnect
    def to_json_dict(self) -> dict:
        """导出为 JSON 字典"""
        meta = self.get_all_meta()
        dialogues = self._conn.execute("SELECT * FROM rendered_dialogues ORDER BY id").fetchall()
        ui_texts = self._conn.execute("SELECT * FROM rendered_ui_texts ORDER BY id").fetchall()
        characters = self.get_characters()
        glossary_rows = self._conn.execute("SELECT * FROM glossary").fetchall()

        from services.name_template import effective
        char_dict = {}
        for c in characters:
            if effective(c):
                char_dict[c["display_name"]] = effective(c)

        return {
            "name": meta.get("name", ""),
            "game_dir": meta.get("game_dir", ""),
            "model_config_name": meta.get("model_config_name", ""),
            "dialogues": [self._row_to_dialogue_dict(r) for r in dialogues],
            "ui_texts": [self._row_to_ui_dict(r) for r in ui_texts],
            "characters": characters,
            "char_dict": char_dict,
            "glossary": [
                {"en_term": r["en_term"], "cn_term": r["cn_term"],
                 "term_type": r["term_type"], "source": r["source"]}
                for r in glossary_rows
            ],
            "last_position": json.loads(meta.get("last_position", "{}")),
            "created_at": meta.get("created_at", ""),
            "updated_at": meta.get("updated_at", ""),
        }
