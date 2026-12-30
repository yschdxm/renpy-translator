"""版本更新仓库：obsolete_translations / update_review 表 + JSON 导出"""

import hashlib
import json
import re
from collections import defaultdict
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


def _file_profile_moves(conn, merged):
    """只迁移能唯一对应到新版真实来源的旧路径，已有正式键和歧义键保持原状。"""
    keys = {row[0] for row in conn.execute(
        "SELECT scope_key FROM source_language_profiles WHERE scope_type='file'")}
    if not keys:
        return []

    def normalized(name):
        return name.replace('\\', '/')

    files = {normalized(row['file_path']): row['file_path']
             for kind in ('dialogues', 'ui_texts') for row in merged[kind] if row.get('file_path')}
    strings = {normalized(row['file_path']) for row in merged['ui_texts']
               if row.get('file_path') and row.get('tl_block_type') == 'strings'}
    existing = {normalized(key) for key in keys}
    moves = defaultdict(list)
    attested = None
    staged = re.compile(r'(.+)/\.updating@/[a-f0-9]{12}/new/[^/]+/game/game/(.+)')
    destinations = defaultdict(set)
    for path in files:
        match = re.fullmatch(r'(.+?)/[^/]+/game/game/(.+)', path)
        if match:
            destinations[match.groups()].add(path)
    for key in keys:
        path = re.sub(r'/\.updating@/[a-f0-9]{12}/new/(?=[^/]+/game/game/)', '/', normalized(key))
        if path not in files and (match := staged.fullmatch(normalized(key))):
            # 改名前的暂存路径必须有本项目旧内容作证。只接受同项目根下唯一的相对路径。
            if attested is None:
                identity = conn.execute("SELECT value FROM project_meta WHERE key='translation_project_id'").fetchone()
                attested = {normalized(row[0]) for row in conn.execute(
                    'SELECT DISTINCT file_path FROM dialogues UNION SELECT DISTINCT file_path FROM ui_texts')
                    if row[0]} if identity and identity[0] else set()
            if normalized(key) in attested:
                root, rel = match.groups()
                candidates = destinations[root, rel].copy()
                if rel.startswith('game/'):
                    candidates.update(destinations[root, rel[5:]] & strings)
                if len(candidates) > 1:
                    continue
                if candidates:
                    path = candidates.pop()
        if path not in files:
            path = path.replace('/game/game/game/', '/game/game/', 1)
            if path not in strings:
                continue
        if path in files and path not in existing:
            moves[files[path]].append(key)
    return [(new, old[0]) for new, old in moves.items() if len(old) == 1]


class UpdateRepo:
    """版本更新相关表（失效译文 / 模糊复核）与 JSON 导出"""

    def replace_updated_content(self, merged, units, active_language, progress=None):
        """将新版内容、层关联、复核和归档作为一次写入提交。"""
        from services.transfer_progress import subprogress, tracked

        with self.exclusive_transaction() as conn:
            moves = _file_profile_moves(conn, merged)
            if moves:
                conn.executemany("UPDATE source_language_profiles SET scope_key=? "
                                 "WHERE scope_type='file' AND scope_key=?", moves)
                self._templates = None
            # 内容被整批替换后，旧任务和草稿的行号不再表示同一份内容。
            previous = conn.execute(
                "SELECT value FROM project_meta WHERE key='workspace_generation'").fetchone()
            self._set_meta_conn(conn, 'workspace_generation', str(int(previous[0] if previous else 1) + 1))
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

    def _review_versions(self, rows: list[dict]) -> list[dict]:
        """票据包含报告、项目、语言和目标行版本，不暴露人工绑定。"""
        report = hashlib.sha256(self.get_meta('last_update_report', '').encode()).hexdigest()
        scope = (self.get_meta('translation_project_id'), self.get_meta('workspace_generation'))
        for kind in ('dialogue', 'ui'):
            selected = [r for r in rows if r['target_kind'] == kind]
            if not selected:
                continue
            versions = self.editable_texts(kind, [r['target_id'] for r in selected])
            for row in selected:
                token = versions.get(row['target_id'], {}).get('edit_token')
                raw = json.dumps([scope, report, row, token], sort_keys=True)
                row['review_token'] = hashlib.sha256(raw.encode()).hexdigest()
        return rows

    def update_review_preview(self) -> list[dict]:
        with self.exclusive_transaction():
            return self._review_versions(self.get_update_review())

    def resolve_update_review(self, row_id: int, *, apply: bool, expected_token: str | None = None) -> str:
        """处理一条待复核建议。返回 ok、not_found 或 stale，写入异常则整体回滚。"""
        with self.exclusive_transaction() as conn:
            row = conn.execute("SELECT * FROM update_review WHERE id=?", (row_id,)).fetchone()
            if row is None:
                return 'not_found'
            if row['status'] != 'pending':
                return 'stale'
            if expected_token is not None:
                public = {k: row[k] for k in ('id', 'target_kind', 'target_id', 'new_original',
                                              'old_original', 'old_translation', 'ratio', 'status')}
                if not expected_token or self._review_versions([public])[0].get('review_token') != expected_token:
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
