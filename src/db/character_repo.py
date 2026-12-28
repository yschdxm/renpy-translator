"""角色仓库：characters 表（含分析档案 profile 与变量名映射）"""

import hashlib
import json
import sqlite3
from typing import Optional

from .base import _auto_reconnect


def _parse_aliases(raw) -> list:
    """aliases 列（JSON 数组）容错解析：NULL / 空串 / 坏 JSON 都当空列表"""
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(value, list):
        return []
    return [str(v) for v in value if isinstance(v, str) and v.strip()]


class CharacterSelectionChanged(ValueError):
    """角色身份或待保护的角色内容已变化。"""


class PartialNameGroup(ValueError):
    """已确认的同名组必须整体修改译名。"""


def character_revision(row: dict) -> str:
    """将选择绑定到角色身份、译名、保留原名状态及分析内容。"""
    fields = ('id', 'variable', 'display_name', 'created_at', 'cn_name', 'profile_json', 'keep_original')
    return hashlib.sha256(json.dumps([row.get(k) for k in fields], ensure_ascii=False).encode()).hexdigest()


class CharacterRepo:
    """characters 表（合并 characters + char_dict + char_profiles）"""

    def clear_character_fields(self, targets: dict[int, str], field: str) -> int:
        """显式选区单事务清除。冲突整批回滚，不改变原名开关或关联文本。"""
        if not targets or field not in ('translation', 'analysis'):
            raise CharacterSelectionChanged
        column = 'cn_name' if field == 'translation' else 'profile_json'
        with self.exclusive_transaction() as conn:
            rows = {r['id']: r for r in self.get_characters() if not r['is_placeholder']}
            if any(cid not in rows or character_revision(rows[cid]) != rev for cid, rev in targets.items()):
                raise CharacterSelectionChanged
            if field == 'translation':
                for members in self.validated_name_policies()['active_groups'].values():
                    group = set(members)
                    if group.intersection(targets) and not group.issubset(targets):
                        raise PartialNameGroup
            result = conn.executemany(
                f"UPDATE characters SET {column}='' WHERE id=? AND {column}!=''",
                [(cid,) for cid in targets])
        self.invalidate_name_caches()
        return result.rowcount

    def _find_character_id(self, key: str) -> Optional[int]:
        """按变量名或显示名查找角色 id（变量名优先，精确匹配身份）"""
        row = self._conn.execute(
            "SELECT id FROM characters WHERE variable=?", (key,)
        ).fetchone()
        if not row:
            row = self._conn.execute(
                "SELECT id FROM characters WHERE display_name=?", (key,)
            ).fetchone()
        return row["id"] if row else None

    @_auto_reconnect
    def insert_characters(self, characters: list[dict]):
        """批量插入角色（按变量名去重——角色身份是 Character() 变量；
        无变量名时按显示名去重。同名显示名不再互相吞并）

        已有行同步更新显示名、占位标记、动态标记与别名：解析器升级后
        名字可能从变量名变成真名（diegoName → Diego），或从占位符变成
        已解析 / 反向。旧译名只在「旧显示名非空白且译名等于旧显示名」
        时跟随到新显示名——那是旧的保留原名标记，跟随后才不会留下
        「Diego → diegoName」这种误导 AI 的条目；真正的译名不动。
        """
        keep_new = self.get_meta('keep_new_names') == '1'
        with self._transaction():
            for c in characters:
                display_name = c.get("display_name", c.get("name", ""))
                variable = c.get("variable", "")
                if not display_name and not variable:
                    continue
                if variable:
                    existing = self._conn.execute(
                        "SELECT id, display_name, cn_name FROM characters "
                        "WHERE variable=?",
                        (variable,)
                    ).fetchone()
                else:
                    existing = self._conn.execute(
                        "SELECT id, display_name, cn_name FROM characters "
                        "WHERE display_name=? AND (variable='' OR variable IS NULL)",
                        (display_name,)
                    ).fetchone()
                is_placeholder = 1 if c.get("is_placeholder") else 0
                is_dynamic = 1 if c.get("is_dynamic") else 0
                aliases = json.dumps(c.get("aliases") or [], ensure_ascii=False)
                if existing:
                    old_display = existing["display_name"] or ""
                    cn_name = existing["cn_name"] or ""
                    if old_display.strip() and cn_name == old_display:
                        cn_name = display_name
                    if not display_name.strip() and not cn_name.strip():
                        cn_name = ""
                    self._conn.execute(
                        "UPDATE characters SET display_name=?, cn_name=?, "
                        "is_placeholder=?, is_dynamic=?, aliases=? WHERE id=?",
                        (display_name, cn_name, is_placeholder, is_dynamic,
                         aliases, existing["id"])
                    )
                else:
                    self._conn.execute(
                        """INSERT INTO characters
                           (variable, display_name, cn_name, lines_count,
                            profile_json, is_placeholder, created_at,
                            is_dynamic, aliases, keep_original)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            variable,
                            display_name,
                            c.get("cn_name", ""),
                            c.get("lines_count", 0),
                            c.get("profile_json", ""),
                            is_placeholder,
                            c.get("created_at", ""),
                            is_dynamic,
                            aliases, int(bool(c.get("keep_original",
                                keep_new and display_name.strip() and not is_placeholder
                                and not (c.get("cn_name") or "").strip()))),
                        )
                    )

    @staticmethod
    def _write_character_name_sources_conn(conn, sources: list[dict], *,
                                           replace_stale: bool = False,
                                           now: str = '') -> int:
        """无提交的事务内角色静态来源写入（供统一准备事务与 save_character_name_sources 共用）。"""
        from datetime import datetime, timezone
        ts = now or datetime.now(timezone.utc).isoformat(timespec='seconds')
        var_to_id = {
            r['variable']: r['id']
            for r in conn.execute("SELECT id, variable FROM characters WHERE variable != ''").fetchall()
        }
        rows = []
        seen_vars: set[str] = set()
        for s in (sources or ()):
            var = (s.get('variable') or '').strip()
            if not var:
                continue
            seen_vars.add(var)
            p_state = s.get('player_input_state')
            if p_state not in ('true', 'false', 'unknown'):
                p_state = 'true' if s.get('has_player_input') else 'false'
            p_comp = s.get('parse_completeness') or 'complete'
            if p_comp not in ('complete', 'partial', 'missing'):
                p_comp = 'complete'
            rows.append((
                var,
                int(var_to_id.get(var, s.get('character_id', 0) or 0)),
                s.get('def_file', ''),
                int(s.get('def_line', 0) or 0),
                s.get('name_kind', ''),
                s.get('name_source_var', ''),
                s.get('kind_ref', ''),
                json.dumps(s.get('candidates') or [], ensure_ascii=False),
                1 if s.get('has_hidden_state') else 0,
                1 if (s.get('has_player_input') or p_state == 'true') else 0,
                p_comp,
                p_state,
                1 if s.get('scope_conflict') else 0,
                s.get('conflict_reason', ''),
                ts,
            ))
        if rows:
            conn.executemany(
                """INSERT OR REPLACE INTO character_name_sources
                   (variable, character_id, def_file, def_line, name_kind,
                    name_source_var, kind_ref, candidates_json,
                    has_hidden_state, has_player_input,
                    parse_completeness, player_input_state,
                    scope_conflict, conflict_reason, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                rows,
            )
        if replace_stale:
            existing_vars = [
                r[0] for r in conn.execute("SELECT variable FROM character_name_sources").fetchall()
            ]
            stale = [(v,) for v in existing_vars if v not in seen_vars]
            if stale:
                conn.executemany("DELETE FROM character_name_sources WHERE variable=?", stale)
        return len(rows)

    @_auto_reconnect
    def save_character_name_sources(self, sources: list[dict], *,
                                    replace_stale: bool = False):
        """保存角色静态定义与动态名变量引用来源（刷新角色时同步，不覆盖人工策略）。"""
        with self._transaction():
            self._write_character_name_sources_conn(
                self._conn, sources, replace_stale=replace_stale,
            )
            if hasattr(self, '_templates'):
                self._templates = None

    @_auto_reconnect
    def get_character_name_sources(self) -> dict[str, dict]:
        """读取所有角色的动态引用与定义来源（按 variable 键索引）。"""
        try:
            rows = self._conn.execute("SELECT * FROM character_name_sources").fetchall()
        except sqlite3.OperationalError:
            return {}
        out: dict[str, dict] = {}
        for r in rows:
            keys = r.keys()
            try:
                cands = json.loads(r['candidates_json'] or '[]')
            except (TypeError, ValueError):
                cands = []
            has_pi = bool(r['has_player_input'])
            p_state = (r['player_input_state'] if 'player_input_state' in keys else '') or ('true' if has_pi else 'unknown')
            p_comp = (r['parse_completeness'] if 'parse_completeness' in keys else '') or 'complete'
            scope_conflict = bool(r['scope_conflict']) if 'scope_conflict' in keys else False
            conflict_reason = (r['conflict_reason'] if 'conflict_reason' in keys else '') or ''
            out[r['variable']] = {
                'variable': r['variable'],
                'character_id': int(r['character_id'] or 0),
                'def_file': r['def_file'] or '',
                'def_line': int(r['def_line'] or 0),
                'name_kind': r['name_kind'] or '',
                'name_source_var': r['name_source_var'] or '',
                'kind_ref': r['kind_ref'] or '',
                'candidates': cands if isinstance(cands, list) else [],
                'has_hidden_state': bool(r['has_hidden_state']),
                'has_player_input': has_pi or p_state == 'true',
                'player_input_state': p_state,
                'parse_completeness': p_comp,
                'scope_conflict': scope_conflict,
                'conflict_reason': conflict_reason,
            }
        return out

    @_auto_reconnect
    def get_characters(self) -> list[dict]:
        """获取所有角色（自动附加静态解析的动态引用来源元数据）"""
        rows = self._conn.execute("SELECT * FROM characters ORDER BY id").fetchall()
        sources = self.get_character_name_sources()
        out = []
        for r in rows:
            d = self._row_to_character_dict(r)
            src = sources.get(d['variable']) if d['variable'] else None
            if src:
                d['dynamic_source_var'] = src['name_source_var']
                d['name_candidates'] = src['candidates']
                d['has_hidden_state'] = src['has_hidden_state']
                d['has_player_input'] = src['has_player_input']
                d['player_input_state'] = src['player_input_state']
                d['parse_completeness'] = src['parse_completeness']
                d['scope_conflict'] = src['scope_conflict']
                d['conflict_reason'] = src['conflict_reason']
                d['def_file'] = src['def_file']
                d['def_line'] = src['def_line']
            else:
                d['dynamic_source_var'] = ''
                d['name_candidates'] = []
                d['has_hidden_state'] = False
                d['has_player_input'] = False
                d['player_input_state'] = 'unknown'
                d['parse_completeness'] = 'missing'
                d['scope_conflict'] = False
                d['conflict_reason'] = ''
                d['def_file'] = ''
                d['def_line'] = 0
            out.append(d)
        return out

    @_auto_reconnect
    def get_character_by_name(self, display_name: str) -> Optional[dict]:
        char_id = self._find_character_id(display_name)
        if char_id is None:
            return None
        row = self._conn.execute(
            "SELECT * FROM characters WHERE id=?", (char_id,)
        ).fetchone()
        return self._row_to_character_dict(row) if row else None

    @_auto_reconnect
    def single_character_snapshot(self, display_name: str, variable: str | None = None) -> dict | None:
        """按变量或唯一显示名读取单条翻译的写回条件，身份不符或不唯一时返回 None。"""
        if variable:
            rows = self._conn.execute(
                "SELECT * FROM characters WHERE variable=? LIMIT 2", (variable,)).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM characters WHERE display_name=? OR (display_name='' AND variable=?) LIMIT 2",
                (display_name, display_name)).fetchall()
        if len(rows) != 1 or (rows[0]['display_name'] and rows[0]['display_name'] != display_name):
            return None
        return self._row_to_character_dict(rows[0])

    @_auto_reconnect
    def save_single_character_result(self, original: dict, cn_name: str, profile: dict | None) -> bool:
        """单角色重译允许替换旧值。按字段保护等待期间的人工编辑，任一写入冲突返回 False。"""
        identity = (original['id'], original['variable'], original['display_name'],
                    original['created_at'], original['is_placeholder'])
        match = "id=? AND variable IS ? AND display_name IS ? AND created_at IS ? AND is_placeholder=?"
        with self._transaction() as conn:
            saved = True
            if cn_name:
                changed = conn.execute(
                    f"UPDATE characters SET cn_name=? WHERE {match} AND cn_name IS ? AND keep_original=?",
                    (cn_name, *identity, original['cn_name'], original['keep_original']))
                saved = changed.rowcount == 1
            if profile:
                changed = conn.execute(
                    f"UPDATE characters SET profile_json=? WHERE {match} AND profile_json IS ?",
                    (json.dumps(profile, ensure_ascii=False), *identity, original['profile_json']))
                saved = changed.rowcount == 1 and saved
            return saved

    @_auto_reconnect
    def save_character_result(self, original: dict, cn_name: str, profile: dict | None) -> bool:
        """按任务快照补空缺。原角色已变更时放弃，模型执行期间写入的人工结果优先。"""
        with self._transaction() as conn:
            saved = conn.execute("""
                UPDATE characters SET
                    cn_name=CASE WHEN keep_original=0 AND trim(coalesce(cn_name, ''))='' AND ?!=''
                                 THEN ? ELSE cn_name END,
                    profile_json=CASE WHEN coalesce(profile_json,'')='' THEN ? ELSE profile_json END
                WHERE id=? AND variable=? AND display_name=? AND is_placeholder=0
                RETURNING cn_name, keep_original, profile_json
            """, (cn_name, cn_name, json.dumps(profile, ensure_ascii=False) if profile else '',
                  original['id'], original['variable'], original['display_name'])).fetchone()
        if not saved:
            return False
        action = original['resume_action']
        return (action == 'analyze' or bool((saved['cn_name'] or '').strip() or saved['keep_original'])) and (
            action == 'name' or bool(saved['profile_json']))

    @_auto_reconnect
    def update_cn_names_batch(self, updates: list[tuple[int, str]]):
        """批量按 id 更新译名（翻译文本导入用）"""
        with self._transaction():
            self._conn.executemany(
                "UPDATE characters SET cn_name=? WHERE id=?",
                [(cn_name, char_id) for char_id, cn_name in updates]
            )

    @_auto_reconnect
    def update_character_cn_name(self, display_name: str, cn_name: str,
                                 variable: str = None):
        """更新角色中文名（优先按变量名定位，避免同名角色互相覆盖）"""
        if variable:
            row = self._conn.execute(
                "SELECT id FROM characters WHERE variable=?", (variable,)
            ).fetchone()
            char_id = row["id"] if row else None
        else:
            char_id = self._find_character_id(display_name)
        if char_id is not None:
            self._conn.execute(
                "UPDATE characters SET cn_name=? WHERE id=?",
                (cn_name, char_id)
            )
        else:
            self._conn.execute(
                "INSERT INTO characters (variable, display_name, cn_name) VALUES (?, ?, ?)",
                (variable or "", display_name, cn_name)
            )
        self._conn.commit()

    @_auto_reconnect
    def update_character_profile(self, display_name: str, profile: dict,
                                 variable: str = None):
        """更新角色分析档案（优先按变量名定位）"""
        profile_json = json.dumps(profile, ensure_ascii=False)
        if variable:
            row = self._conn.execute(
                "SELECT id FROM characters WHERE variable=?", (variable,)
            ).fetchone()
            char_id = row["id"] if row else None
        else:
            char_id = self._find_character_id(display_name)
        if char_id is not None:
            self._conn.execute(
                "UPDATE characters SET profile_json=? WHERE id=?",
                (profile_json, char_id)
            )
        else:
            self._conn.execute(
                "INSERT INTO characters (variable, display_name, profile_json) VALUES (?, ?, ?)",
                (variable or "", display_name, profile_json)
            )
        self._conn.commit()

    @_auto_reconnect
    def update_character_lines_count(self, display_name: str, count: int):
        """更新角色台词数（调用方传入的是对话 speaker 变量名，双键查找）"""
        char_id = self._find_character_id(display_name)
        if char_id is not None:
            self._conn.execute(
                "UPDATE characters SET lines_count=? WHERE id=?",
                (count, char_id)
            )
        self._conn.commit()

    @_auto_reconnect
    def reset_character_lines_count(self):
        """版本更新重算台词数前清零（update_character_lines_count 只 set 不清零）"""
        self._conn.execute("UPDATE characters SET lines_count=0")
        self._conn.commit()

    @_auto_reconnect
    def get_characters_for_prompt(self) -> str:
        """获取人名翻译词典文本（用于提示词，供 AI 参考）

        ORDER BY rowid：顺序确定（prompt 缓存按 token 0 起严格前缀
        匹配，乱序会断前缀）；人名在对话翻译前已定型，段内容天然稳定"""
        rows = self._conn.execute(
            "SELECT display_name, CASE WHEN keep_original THEN display_name ELSE cn_name END AS cn_name, aliases FROM characters "
            "WHERE (keep_original OR trim(cn_name) != '') AND is_placeholder=0 "
            "AND trim(display_name) != '' "
            "ORDER BY rowid"
        ).fetchall()
        if not rows:
            return ""
        lines = ["人名对照表（翻译时请使用以下译名，保持一致性）："]
        for r in rows:
            lines.append(f"  {r['display_name']} → {r['cn_name']}")
            # 保留原名（译名等于原名）的角色：别名（动态名变量的其他取值）
            # 同样要求正文保留，否则 AI 会自行音译
            if r["cn_name"] == r["display_name"]:
                for alias in _parse_aliases(r["aliases"]):
                    lines.append(f"  {alias} → {alias}")
        return "\n".join(lines)

    @_auto_reconnect
    def get_variable_map(self) -> dict[str, str]:
        """获取变量名 -> 显示名映射（无显示名的角色不含——调用方
        兜底显示变量名）"""
        rows = self._conn.execute(
            "SELECT variable, display_name FROM characters "
            "WHERE variable != '' AND display_name != ''"
        ).fetchall()
        return {r["variable"]: r["display_name"] for r in rows}

    @_auto_reconnect
    def get_untranslated_characters(self) -> list[dict]:
        """获取未翻译的角色（无显示名角色不需要翻译人名——仅分析，
        由批量的"补充分析"路径覆盖，不算未翻译）"""
        rows = self._conn.execute(
            "SELECT * FROM characters WHERE NOT keep_original AND coalesce(trim(cn_name),'')='' "
            "AND is_placeholder=0 AND display_name != ''"
        ).fetchall()
        return [self._row_to_character_dict(r) for r in rows]

    @_auto_reconnect
    def keep_original_names(self, enabled=True, untranslated_only=True, ids=None) -> int:
        """仅修改开关，中文名始终保留。空选区不能退化成全选。"""
        where = ["trim(display_name) != ''", "is_placeholder=0", "keep_original != ?"]
        params = [int(enabled), int(enabled)]
        if untranslated_only:
            where.append("coalesce(trim(cn_name),'')=''")
        if ids is not None:
            if not ids:
                return 0
            where.append("id IN (" + ",".join("?" for _ in ids) + ")")
            params.extend(ids)
        with self._transaction():
            return self._conn.execute(
                "UPDATE characters SET keep_original=? WHERE " + " AND ".join(where),
                params).rowcount

    @_auto_reconnect
    def get_char_dict_count(self) -> dict:
        """统计角色翻译（无显示名角色没有可翻译的名字，
        不计入总数也不算未翻译——否则永远凑不齐"人名全部翻译"，
        对话翻译前置检查会被它们卡死）"""
        row = self._conn.execute(
            """SELECT COUNT(*) as total,
               SUM(CASE WHEN keep_original OR trim(cn_name) != '' THEN 1 ELSE 0 END) as translated
               FROM characters WHERE is_placeholder=0 AND display_name != ''"""
        ).fetchone()
        total = row["total"] or 0
        translated = row["translated"] or 0
        return {"total": total, "translated": translated, "untranslated": total - translated}

    @_auto_reconnect
    def get_profile(self, display_name: str) -> Optional[dict]:
        """获取角色分析档案

        人名表/分析面板按显示名（Ria）存取，对话翻译按说话者变量名
        （ria/mc/neto）查询，两种键都要能命中。
        """
        row = self._conn.execute(
            "SELECT profile_json FROM characters WHERE display_name=? OR variable=?",
            (display_name, display_name)
        ).fetchone()
        if row and row["profile_json"]:
            return json.loads(row["profile_json"])
        return None

    @_auto_reconnect
    def save_profile(self, display_name: str, profile: dict, variable: str = None):
        """保存角色分析档案"""
        self.update_character_profile(display_name, profile, variable=variable)

    @_auto_reconnect
    def get_all_profiles(self) -> dict[str, dict]:
        """获取所有角色分析档案"""
        rows = self._conn.execute(
            "SELECT display_name, profile_json FROM characters WHERE profile_json != ''"
        ).fetchall()
        result = {}
        for r in rows:
            try:
                result[r["display_name"]] = json.loads(r["profile_json"])
            except json.JSONDecodeError:
                pass
        return result

    @staticmethod
    def _row_to_character_dict(row: sqlite3.Row) -> dict:
        keys = row.keys()
        return {
            "id": row["id"],
            "variable": row["variable"],
            "display_name": row["display_name"],
            "cn_name": row["cn_name"],
            "keep_original": bool(row["keep_original"]),
            "lines_count": row["lines_count"],
            "profile_json": row["profile_json"],
            "is_placeholder": bool(row["is_placeholder"]),
            "created_at": row["created_at"],
            # faction / is_dynamic / aliases 是后迁移列，老库升级前可能无
            "faction": row["faction"] if "faction" in keys else "",
            "is_dynamic": bool(row["is_dynamic"]) if "is_dynamic" in keys else False,
            "aliases": _parse_aliases(row["aliases"]) if "aliases" in keys else [],
        }
