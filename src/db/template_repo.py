"""Keep raw text intact. Connection-local views render names for all text readers."""
import hashlib
import json
from collections import defaultdict

from services.name_template import NameTemplates, TOKEN, validate, validate_result
from .base import _auto_reconnect

TABLES = ('dialogues', 'ui_texts')


class TemplateRepo:
    def _install_name_templates(self):
        conn = self._conn
        from services.name_decisions import install
        install(conn)
        from services.name_auto_apply import install_undo_tables
        install_undo_tables(conn)
        self._templates = None
        self._review_index = None
        self._review_epoch = 0
        self._review_page_cache = self._prepared_policy = None
        self._review_external = conn.execute('PRAGMA data_version').fetchone()[0]

        def mark_changed():
            self._review_epoch += 1
            self._role_report_cache = None
            self._detected_lang_cache = None

        conn.create_function('review_changed', 0, mark_changed)

        def invalidate():
            mark_changed()
            self._templates = None

        conn.create_function('invalidate_names', 0, invalidate)
        conn.create_function('name_source', 1, lambda t: self.name_templates().source(t))
        conn.create_function('name_source_kind', 2, lambda t, k: self.name_templates().source(t, kind=k))
        conn.create_function(
            'name_source_ctx', 4,
            lambda t, k, f, l: self.name_templates().source(t, kind=k, file_path=f or '', label=l or ''),
        )
        conn.create_function(
            'name_source_ctx_row', 5,
            lambda t, k, f, l, rid: self.name_templates().source(
                t, kind=k, file_path=f or '', label=l or '',
                row_key=f'{k}-{rid}' if rid is not None else '',
            ),
        )
        conn.create_function('name_edit', 2, lambda prev, t: self.name_templates().edit(prev, t))

        def bind_visible(source, text):
            # Manual edits must read back exactly as typed, including local overrides.
            names = self.name_templates()
            target = names.bind(source, text)
            return target if target and display(target, None) == text else ''

        def display(template, fallback):
            try:
                return self.name_templates().render(template)
            except ValueError:
                # The character may have become a placeholder during refresh.
                # Keep the row editable. Strict validation still runs on export.
                return fallback

        conn.create_function('name_render', 2, display)
        conn.create_function('name_bind', 2, bind_visible)
        # 切换活动翻译层必须同时使内存索引和磁盘快照失效，包括 INSERT OR REPLACE。
        for op, ref in (('INSERT', 'new'), ('UPDATE', 'new'), ('DELETE', 'old')):
            conn.execute(f"""CREATE TEMP TRIGGER review_layer_{op} AFTER {op} ON project_meta
                             WHEN {ref}.key='tl_target_language'
                             BEGIN
                                 SELECT review_changed();
                                 UPDATE name_scan_summary SET dirty=1 WHERE id=1 AND dirty=0;
                             END""")
        # 只标记上次扫描过期，普通编辑和翻译不会触发人名扫描。
        for table in (*TABLES, 'characters', 'name_mention_policy', 'name_identity_member',
                      'name_identity_distinct', 'name_policy_meta', 'name_discovery_dismissed',
                      'source_language_profiles', 'character_name_sources', 'name_surface_forms',
                      'name_review_cache', 'tl_units', 'name_data_state', 'name_decision_rows'):
            for op in ('INSERT', 'DELETE', 'UPDATE'):
                conn.execute(f"""CREATE TEMP TRIGGER scan_dirty_{table}_{op} AFTER {op} ON {table}
                                 WHEN EXISTS(SELECT 1 FROM name_scan_summary WHERE dirty=0)
                                 BEGIN UPDATE name_scan_summary SET dirty=1 WHERE id=1; END""")
        for op in ('INSERT', 'DELETE', 'UPDATE OF display_name, cn_name, keep_original, aliases, is_placeholder, is_dynamic'):
            conn.execute(f"""CREATE TEMP TRIGGER names_{op.split()[0]} AFTER {op} ON characters
                             BEGIN SELECT invalidate_names(); END""")
        for ptable in ('name_mention_policy', 'name_identity_member',
                       'name_identity_distinct', 'name_policy_meta',
                       'name_discovery_dismissed', 'source_language_profiles',
                       'character_name_sources', 'name_surface_forms',
                       'name_data_state', 'name_data_component',
                       'name_ruleset_events', 'tl_units',
                       'tl_layer_archive', 'tl_layer_archive_batches'):
            for op in ('INSERT', 'DELETE', 'UPDATE'):
                conn.execute(f"""CREATE TEMP TRIGGER policy_{ptable}_{op} AFTER {op} ON {ptable}
                                 BEGIN SELECT invalidate_names(); END""")
        for table in TABLES:
            for op in ('INSERT', 'DELETE', 'UPDATE'):
                conn.execute(f'''CREATE TEMP TRIGGER review_{table}_{op} AFTER {op} ON {table}
                                 BEGIN SELECT review_changed(); END''')
            extra = 'character' if table == 'dialogues' else 'context_hint'
            conn.execute(f"""CREATE TEMP VIEW rendered_{table} AS
                SELECT id,file_path,line_number,label,{extra},original_text,is_translated,
                       tl_language,tl_identifier,tl_seq,tl_file,
                       tl_block_occ,tl_block_type,tl_unit_key,
                       CASE WHEN translated_template != '' THEN name_render(translated_template,translated_text)
                            ELSE translated_text END AS translated_text
                FROM {table}""")
            # Covers manual saves, bulk imports, replace, clear and game updates.
            kind = 'dialogue' if table == 'dialogues' else 'ui'
            for op in ('INSERT', 'UPDATE OF original_text, translated_text'):
                source = f"name_source_ctx_row(new.original_text, '{kind}', new.file_path, new.label, new.id)"
                bind = 'name_bind(original_template,new.translated_text)'
                if op.startswith('UPDATE'):
                    linked = f"""(old.translated_template!='' OR old.name_reviewed!=0 OR
                        EXISTS(SELECT 1 FROM name_decision_rows WHERE kind='{kind}' AND row_id=old.id
                               AND current_snapshot IS NOT NULL)) AND old.original_text=new.original_text"""
                    source = f'CASE WHEN {linked} THEN old.original_template ELSE {source} END'
                    bind = (f'CASE WHEN {linked} THEN name_edit(old.translated_template,'
                            f'new.translated_text) ELSE {bind} END')
                conn.execute(f"""CREATE TEMP TRIGGER bind_{table}_{op.split()[0]}
                    AFTER {op} ON {table} BEGIN
                    UPDATE {table} SET original_template={source}
                    WHERE id=new.id;
                    UPDATE {table} SET translated_template={bind}
                    WHERE id=new.id AND (original_template!='' OR translated_template!='');
                    END""")

    @_auto_reconnect
    def get_name_mention_policies(self) -> list[dict]:
        rows = self._conn.execute(
            'SELECT character_id, mode, identity_snapshot, updated_at '
            'FROM name_mention_policy ORDER BY character_id'
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def get_name_identity_members(self) -> list[dict]:
        rows = self._conn.execute(
            'SELECT character_id, primary_id, identity_snapshot, updated_at '
            'FROM name_identity_member ORDER BY primary_id, character_id'
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def get_name_identity_distinct(self) -> list[dict]:
        rows = self._conn.execute(
            'SELECT display_name, member_signature, updated_at '
            'FROM name_identity_distinct ORDER BY display_name'
        ).fetchall()
        return [dict(r) for r in rows]

    def invalidate_name_caches(self):
        """跨连接提交或状态更新后清理本连接的模板、角色报告、语言检测与审查索引缓存。"""
        with self._lock:
            self._templates = None
            self._review_index = self._review_page_cache = self._prepared_policy = None
            self._role_report_cache = None
            self._detected_lang_cache = None
            self._review_epoch = getattr(self, '_review_epoch', 0) + 1

    def _sync_external_changes_locked(self):
        """检查同连接 PRAGMA data_version 与持久化 generation，发现其他连接提交时立即失效缓存。"""
        if self._conn is None:
            return
        external = self._conn.execute('PRAGMA data_version').fetchone()[0]
        if external != getattr(self, '_review_external', None):
            self._review_external = external
            self._templates = None
            self._review_index = self._review_page_cache = self._prepared_policy = None
            self._role_report_cache = None
            self._detected_lang_cache = None
            self._review_epoch = getattr(self, '_review_epoch', 0) + 1

    @_auto_reconnect
    def get_name_policy_meta(self) -> dict:
        from services.name_matching.analyzer import ANALYZER_VERSION
        from services.name_matching.resources import RESOURCE_VERSION
        row = self._conn.execute(
            'SELECT revision, ruleset, ruleset_origin, ruleset_revision, '
            'lang_resource_version, analyzer_version, updated_at '
            'FROM name_policy_meta WHERE id=1'
        ).fetchone()
        if not row:
            return {
                'revision': 1, 'ruleset': 'v3',
                'ruleset_origin': 'default',
                'ruleset_revision': 1,
                'lang_resource_version': RESOURCE_VERSION,
                'analyzer_version': ANALYZER_VERSION,
                'updated_at': '',
            }
        d = dict(row)
        d.setdefault('ruleset_origin', '')
        d['ruleset_revision'] = int(d.get('ruleset_revision') or 1)
        if not d.get('lang_resource_version'):
            d['lang_resource_version'] = RESOURCE_VERSION
        if not d.get('analyzer_version'):
            d['analyzer_version'] = ANALYZER_VERSION
        return d

    @_auto_reconnect
    def get_name_data_state(self) -> dict:
        self._sync_external_changes_locked()
        row = self._conn.execute(
            'SELECT generation, status, last_success_generation, last_success_at, '
            'last_error, project_instance, coverage_json, issues_json, stats_json, updated_at '
            'FROM name_data_state WHERE id=1'
        ).fetchone()
        if not row:
            return {
                'generation': 0, 'status': 'unchecked',
                'last_success_generation': 0, 'last_success_at': '',
                'last_error': '', 'project_instance': '',
                'coverage': {}, 'issues': [], 'stats': {}, 'updated_at': '',
            }
        d = dict(row)
        for jcol, key, default in (
            ('coverage_json', 'coverage', {}),
            ('issues_json', 'issues', []),
            ('stats_json', 'stats', {}),
        ):
            raw = d.pop(jcol, '')
            try:
                val = json.loads(raw) if raw else default
            except (TypeError, ValueError):
                val = default
            d[key] = val if isinstance(val, type(default)) else default
        d['generation'] = int(d.get('generation') or 0)
        d['last_success_generation'] = int(d.get('last_success_generation') or 0)
        return d

    @_auto_reconnect
    def get_name_data_components(self) -> dict[str, dict]:
        self._sync_external_changes_locked()
        rows = self._conn.execute(
            'SELECT component, version, input_digest, status, '
            'coverage_json, issues_json, stats_json, generation, updated_at '
            'FROM name_data_component ORDER BY component'
        ).fetchall()
        out: dict[str, dict] = {}
        for r in rows:
            d = dict(r)
            for jcol, key, default in (
                ('coverage_json', 'coverage', {}),
                ('issues_json', 'issues', []),
                ('stats_json', 'stats', {}),
            ):
                raw = d.pop(jcol, '')
                try:
                    val = json.loads(raw) if raw else default
                except (TypeError, ValueError):
                    val = default
                d[key] = val if isinstance(val, type(default)) else default
            d['generation'] = int(d.get('generation') or 0)
            out[d['component']] = d
        return out

    @_auto_reconnect
    def get_name_ruleset_events(self, limit: int = 20) -> list[dict]:
        self._sync_external_changes_locked()
        rows = self._conn.execute(
            'SELECT id, before_ruleset, after_ruleset, before_origin, after_origin, '
            'ruleset_revision, trigger, summary, reverted_event_id, created_at '
            'FROM name_ruleset_events ORDER BY id DESC LIMIT ?',
            (int(limit),),
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def get_source_language_profiles(self) -> list[dict]:
        rows = self._conn.execute(
            'SELECT scope_type, scope_key, mode, detected_lang, override_lang, '
            'candidates_json, evidence_json, detector_version, revision, updated_at '
            'FROM source_language_profiles ORDER BY scope_type, scope_key'
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d['candidates'] = json.loads(d.pop('candidates_json') or '[]')
            except (TypeError, ValueError):
                d['candidates'] = []
            try:
                d['evidence'] = json.loads(d.pop('evidence_json') or '[]')
            except (TypeError, ValueError):
                d['evidence'] = []
            out.append(d)
        return out

    @staticmethod
    def _write_source_language_profile_conn(
        conn,
        scope_type: str,
        scope_key: str = '',
        *,
        mode: str = 'auto',
        detected_lang: str = 'und',
        override_lang: str = '',
        candidates: list | None = None,
        evidence: list | None = None,
        detector_version: str = '',
        now: str = '',
    ) -> None:
        from datetime import datetime, timezone
        from services.name_matching.resources import normalize_bcp47
        ts = now or datetime.now(timezone.utc).isoformat(timespec='seconds')
        norm_det = normalize_bcp47(detected_lang)
        norm_ovr = normalize_bcp47(override_lang) if override_lang else ''
        cur = conn.execute(
            'SELECT revision FROM source_language_profiles WHERE scope_type=? AND scope_key=?',
            (scope_type, scope_key),
        ).fetchone()
        rev = (int(cur['revision']) + 1) if cur else 1
        conn.execute(
            """INSERT OR REPLACE INTO source_language_profiles
               (scope_type, scope_key, mode, detected_lang, override_lang,
                candidates_json, evidence_json, detector_version, revision, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                scope_type,
                scope_key,
                mode if mode in ('auto', 'locked', 'und') else 'auto',
                norm_det,
                norm_ovr,
                json.dumps(candidates or [], ensure_ascii=False),
                json.dumps(evidence or [], ensure_ascii=False),
                detector_version,
                rev,
                ts,
            ),
        )

    @staticmethod
    def _delete_source_language_profile_conn(conn, scope_type: str, scope_key: str = '') -> bool:
        cur = conn.execute(
            'DELETE FROM source_language_profiles WHERE scope_type=? AND scope_key=?',
            (scope_type, scope_key),
        )
        return cur.rowcount > 0

    @_auto_reconnect
    def set_source_language_profile(
        self,
        scope_type: str,
        scope_key: str = '',
        *,
        mode: str = 'auto',
        detected_lang: str = 'und',
        override_lang: str = '',
        candidates: list | None = None,
        evidence: list | None = None,
        detector_version: str = '',
        commit: bool = True,
    ) -> None:
        def _exec():
            self._write_source_language_profile_conn(
                self._conn,
                scope_type,
                scope_key,
                mode=mode,
                detected_lang=detected_lang,
                override_lang=override_lang,
                candidates=candidates,
                evidence=evidence,
                detector_version=detector_version,
            )
            self._templates = None
            self._review_epoch += 1

        if commit:
            with self._transaction():
                _exec()
        else:
            _exec()

    @_auto_reconnect
    def delete_source_language_profile(self, scope_type: str, scope_key: str = '', *, commit: bool = True) -> bool:
        def _exec() -> bool:
            ok = self._delete_source_language_profile_conn(self._conn, scope_type, scope_key)
            self._templates = None
            self._review_epoch += 1
            return ok

        if commit:
            with self._transaction():
                return _exec()
        return _exec()

    @_auto_reconnect
    def build_language_config(self):
        from services.name_matching.language import LanguageConfig
        from services.name_matching.resources import normalize_bcp47

        profiles = self.get_source_language_profiles()
        mode = 'auto'
        project_lang = 'und'
        ui_lang = 'und'
        engine_ui_lang = 'en'
        file_overrides: dict[str, str] = {}
        scene_overrides: dict[str, str] = {}
        row_overrides: dict[str, str] = {}
        auto_file_profiles: dict[str, str] = {}
        auto_scene_profiles: dict[str, str] = {}

        for p in profiles:
            st = p['scope_type']
            sk = p['scope_key']
            override_val = normalize_bcp47(p['override_lang']) if p.get('override_lang') else 'und'
            detected_val = normalize_bcp47(p['detected_lang']) if p.get('detected_lang') else 'und'
            eff = override_val if override_val != 'und' else detected_val
            if st == 'project' and sk == '':
                mode = p['mode'] or 'auto'
                project_lang = 'und' if mode == 'und' else eff
            elif st == 'bucket' and sk == 'ui':
                ui_lang = 'und' if p.get('mode') == 'und' else eff
            elif st == 'bucket' and sk == 'engine_ui':
                engine_ui_lang = 'und' if p.get('mode') == 'und' else (eff if eff != 'und' else 'en')
            elif st == 'file' and sk:
                if p.get('mode') == 'und':
                    file_overrides[sk] = 'und'
                elif override_val != 'und':
                    file_overrides[sk] = override_val
                elif detected_val != 'und':
                    auto_file_profiles[sk] = detected_val
            elif st == 'scene' and sk:
                if p.get('mode') == 'und':
                    scene_overrides[sk] = 'und'
                elif override_val != 'und':
                    scene_overrides[sk] = override_val
                elif detected_val != 'und':
                    auto_scene_profiles[sk] = detected_val
            elif st == 'row' and sk:
                if p.get('mode') == 'und':
                    row_overrides[sk] = 'und'
                elif eff != 'und':
                    row_overrides[sk] = eff

        return LanguageConfig(
            mode=mode,
            project_language=project_lang,
            ui_language=ui_lang,
            engine_ui_language=engine_ui_lang,
            file_overrides=file_overrides,
            scene_overrides=scene_overrides,
            row_overrides=row_overrides,
            auto_file_profiles=auto_file_profiles,
            auto_scene_profiles=auto_scene_profiles,
        )

    @_auto_reconnect
    def get_name_surface_forms(self) -> list[dict]:
        rows = self._conn.execute(
            'SELECT id, character_id, lang, surface_form, form_type, auto_link, '
            'confirmed_source, custom_cn_name, identity_snapshot, updated_at '
            'FROM name_surface_forms ORDER BY id'
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def set_name_surface_form(
        self,
        character_id: int,
        surface_form: str,
        *,
        lang: str = 'und',
        form_type: str = 'alias',
        auto_link: bool = True,
        confirmed_source: str = 'manual',
        custom_cn_name: str = '',
        identity_snapshot: str = '{}',
    ) -> None:
        from datetime import datetime, timezone
        from services.name_matching.resources import normalize_bcp47
        now = datetime.now(timezone.utc).isoformat(timespec='seconds')
        with self._transaction():
            self._conn.execute(
                """INSERT OR REPLACE INTO name_surface_forms
                   (character_id, lang, surface_form, form_type, auto_link,
                    confirmed_source, custom_cn_name, identity_snapshot, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    int(character_id),
                    normalize_bcp47(lang),
                    surface_form.strip(),
                    form_type,
                    1 if auto_link else 0,
                    confirmed_source,
                    custom_cn_name.strip(),
                    identity_snapshot,
                    now,
                ),
            )
            self._templates = None
            self._review_epoch += 1

    @_auto_reconnect
    def delete_name_surface_form(self, form_id: int) -> bool:
        with self._transaction():
            cur = self._conn.execute('DELETE FROM name_surface_forms WHERE id=?', (int(form_id),))
            self._templates = None
            self._review_epoch += 1
            return cur.rowcount > 0

    @_auto_reconnect
    def get_name_policy_history(self, limit: int = 20) -> list[dict]:
        rows = self._conn.execute(
            'SELECT id, revision, action, summary, before_snapshot, after_snapshot, '
            'char_snapshot, created_at FROM name_policy_history ORDER BY id DESC LIMIT ?',
            (int(limit),),
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def get_dismissed_discovery_words(self) -> list[dict]:
        rows = self._conn.execute(
            'SELECT norm_word, word, updated_at FROM name_discovery_dismissed ORDER BY word'
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def dismiss_discovery_word(self, word: str, *, source_lang: str = '') -> bool:
        from datetime import datetime, timezone
        from services.name_discovery import discovery_keys
        from services.name_matching.unicode_text import safe_casefold
        clean = (word or '').strip()
        if not clean:
            return False
        now = datetime.now(timezone.utc).isoformat(timespec='seconds')
        with self.exclusive_transaction() as conn:
            # 不替换原忽略记录，撤销仍须校验原键和时间戳。
            keys = discovery_keys(conn, clean)
            if keys:
                check = 'SELECT 1 FROM name_discovery_dismissed WHERE norm_word=?'
                return any(conn.execute(check, (key,)).fetchone() for key in keys)
            conn.execute(
                'INSERT INTO name_discovery_dismissed (norm_word, word, source_lang, updated_at) '
                'VALUES (?, ?, ?, ?)',
                (safe_casefold(clean), clean, (source_lang or '').strip(), now),
            )
        return True

    @_auto_reconnect
    def restore_discovery_word(self, word: str) -> bool:
        from services.name_discovery import restore
        clean = (word or '').strip()
        if not clean:
            return False
        return restore(self, clean)

    @_auto_reconnect
    def validated_name_policies(self) -> dict:
        from services.name_policy import validate_policies
        return validate_policies(
            self.get_characters(),
            self.get_name_mention_policies(),
            self.get_name_identity_members(),
            self.get_name_identity_distinct(),
        )

    @_auto_reconnect
    def name_templates(self):
        self._sync_external_changes_locked()
        if self._templates is None:
            chars = self.get_characters()
            val = self.validated_name_policies()
            meta = self.get_name_policy_meta()
            lang_cfg = self.build_language_config()
            surface_forms = self.get_name_surface_forms()
            self._templates = NameTemplates(
                chars,
                policies=val['active_policies'],
                identity_map=val['active_identity_map'],
                distinct_display_names=val['active_distinct_names'],
                ruleset=meta['ruleset'],
                language_config=lang_cfg,
                surface_forms=surface_forms,
            )
        return self._templates

    @staticmethod
    def compute_template_diffs(names, rows: list[dict], *, cancel=None, progress=None) -> list[tuple[str, int, str, str, str]]:
        """锁外按拟提交的 NameTemplates 计算 original_template 差异列表。

        仅处理 translated_template 为空且 name_reviewed=0 的行；新旧一致直接跳过。
        返回 [(table, row_id, original_text, old_template, new_template), ...]。
        """
        import time
        diffs: list[tuple[str, int, str, str, str]] = []
        for idx, r in enumerate(rows):
            if progress and idx % 512 == 0:
                progress(idx, len(rows))
            if idx and (idx & 2047) == 0:
                if cancel is not None and cancel.is_set():
                    raise InterruptedError('模板差异计算已取消')
                time.sleep(0.001)
            if r.get('dst') or r.get('_decisions') or int(r.get('reviewed') or 0) != 0:
                continue
            kind = r.get('kind', 'dialogue')
            table = 'dialogues' if kind == 'dialogue' else 'ui_texts'
            orig = r.get('original') or ''
            old_src = r.get('src') or ''
            new_src = names.source(
                orig,
                kind=kind,
                file_path=r.get('file') or '',
                label=r.get('label') or '',
                row_key=f"{kind}-{r['id']}",
            )
            if new_src != old_src:
                diffs.append((table, int(r['id']), orig, old_src, new_src))
        return diffs

    @staticmethod
    def _apply_template_diffs_conn(conn, diffs: list[tuple[str, int, str, str, str]]) -> int:
        """在事务内按条件批量写入 original_template 差异；若受影响行旧值已变则抛 ValueError 触发整批回滚。"""
        if not diffs:
            return 0
        updated = 0
        for table in TABLES:
            batch = [d for d in diffs if d[0] == table]
            if not batch:
                continue
            kind = 'dialogue' if table == 'dialogues' else 'ui'
            for _tbl, rid, orig, old_src, new_src in batch:
                cur = conn.execute(
                    f"UPDATE {table} SET original_template=? "
                    "WHERE id=? AND original_text=? AND COALESCE(original_template,'')=? "
                    "AND COALESCE(translated_template,'')='' AND name_reviewed=0 "
                    "AND NOT EXISTS (SELECT 1 FROM name_decision_rows "
                    "WHERE kind=? AND row_id=? AND current_snapshot IS NOT NULL)",
                    (new_src, rid, orig, old_src, kind, rid),
                )
                if cur.rowcount != 1:
                    raise ValueError(f'{table} #{rid} 原文或人工绑定状态已变化，中止模板差异写入')
                updated += 1
        return updated

    def refresh_name_sources(self):
        """写锁外计算未人工锁定行的来源模板差异，仅在短事务内写入实际变化的行（冲突自动重试一次）。"""
        for attempt in range(2):
            with self._lock:
                if self._conn is None:
                    self.connect()
                names = self.name_templates()
                in_tx = self._conn.in_transaction
            rows = self._review_rows(True)
            diffs = self.compute_template_diffs(names, rows)
            if not diffs:
                return 0
            try:
                if in_tx:
                    with self._lock:
                        return self._apply_template_diffs_conn(self._conn, diffs)
                with self.exclusive_transaction() as conn:
                    return self._apply_template_diffs_conn(conn, diffs)
            except ValueError as exc:
                if attempt == 0 and not in_tx and '中止模板差异写入' in str(exc):
                    continue
                raise
        return 0

    @_auto_reconnect
    def snapshot_templates(self, table, items):
        """Private update snapshot. Only exact original matches may carry bindings."""
        if table not in TABLES:
            raise ValueError(table)
        saved = {r['id']: tuple(r)[1:] for r in self._conn.execute(
            f"""SELECT id,translated_text,original_template,translated_template,name_reviewed,ignored_binding
                FROM {table} WHERE translated_template!='' OR name_reviewed!=0""")}
        kind = 'dialogue' if table == 'dialogues' else 'ui'
        streams = {r[0]: (r[1], r[2]) for r in self._conn.execute(
            'SELECT row_id, stream_id, current_snapshot FROM name_decision_rows '
            'WHERE kind=? AND row_id IS NOT NULL', (kind,))}
        for item in items:
            if item['id'] in streams:
                item['_decision_row'] = item['id']
                item['_decision_stream'] = streams[item['id']]
            if item['id'] in saved:
                item['_name_binding'] = saved[item['id']]

    def _restore_binding(self, table, key, item):
        if '_name_binding' in item:
            raw, source, target, reviewed, backup = item['_name_binding']
            if not raw and item.get('translated_text'):
                # Exact source inherited a new official translation.
                raw = item['translated_text']
                target = self.name_templates().bind(source, raw) if reviewed > 0 else ''
            self._conn.execute(
                f'UPDATE {table} SET translated_text=? WHERE id=?', (raw, key))
            self._conn.execute(
                f'UPDATE {table} SET original_template=?, translated_template=?, name_reviewed=?, ignored_binding=? WHERE id=?',
                (source, target, reviewed, backup, key))

    def _remap_decisions(self, kind, items, ids):
        from services.name_decisions import remap
        remap(self._conn, kind, {item['_decision_row']: new_id for item, new_id in zip(items, ids)
                                 if '_decision_row' in item})
        # 失效条目的旧行 ID 可能已复用。仅恢复归档时解绑且仍未被占用的历史流。
        for item, new_id in zip(items, ids):
            if '_restore_stream' not in item:
                continue
            stream_id, snapshot = item['_restore_stream']
            updated = self._conn.execute(
                'UPDATE name_decision_rows SET row_id=?, current_snapshot=? '
                'WHERE stream_id=? AND kind=? AND row_id IS NULL AND current_snapshot IS NULL',
                (new_id, snapshot, stream_id, kind))
            if not updated.rowcount:
                raise ValueError('归档的人名审查记录已变化，无法安全恢复')

    @_auto_reconnect
    def bind_history(self, digest='', legacy_ids=None):
        """Preview first. Never replace literal translations or existing bindings."""
        from services.name_matching.analyzer import is_valid_standalone_translation_hint
        from services.tl_layer_isolation import review_layer_scope
        with (self.exclusive_transaction() if digest else self._transaction()) as conn:
            if not conn.in_transaction:
                conn.execute('BEGIN')
            scope = review_layer_scope(conn)
            layer_sql, layer_args = scope.predicate()
            names = self.name_templates()
            history = defaultdict(set)
            rows = []
            for table, kind in zip(TABLES, ('dialogue', 'ui')):
                for row in self._conn.execute(f"""SELECT id,file_path,label,original_text,translated_text
                        FROM {table} WHERE is_translated=1 AND translated_template='' AND name_reviewed=0
                        AND NOT EXISTS (SELECT 1 FROM name_decision_rows d WHERE d.kind=?
                            AND d.row_id={table}.id AND d.current_snapshot IS NOT NULL)
                        AND ({layer_sql}) ORDER BY id""", (kind, *layer_args)):
                    original, text = row['original_text'], row['translated_text']
                    fpath, lbl = row['file_path'] or '', row['label'] or ''
                    rkey = f"{kind}-{row['id']}"
                    source = names.source(original, kind=kind, file_path=fpath, label=lbl, row_key=rkey)
                    if text and names.mentions(original, kind=kind, file_path=fpath, label=lbl, row_key=rkey):
                        rows.append((table, row['id'], fpath, lbl, original, text, source))
                        if TOKEN.fullmatch(source) and is_valid_standalone_translation_hint(text):
                            history[original].add(text)
            # Identity translations are ambiguous. Convert only explicitly selected rows.
            chars = self.get_characters()
            legacy = []
            selected = set(legacy_ids or ())
            proposed = []
            for c in chars:
                name = c['display_name']
                if ((scope.target_language or scope.allow_unlocated)
                        and c['id'] in selected and name.strip() and not c['is_placeholder']
                        and c['cn_name'] == name):
                    legacy.append((c['id'], name, c['variable']))
                    c.update(keep_original=True, cn_name='')
                if (not c['cn_name'] and name in names.keys and len(history[name]) == 1
                        and names.keys[name] == str(c['id'])):
                    value = next(iter(history[name]))
                    if value != name and not names.targets.get(value):
                        proposed.append((value, c['id'], name))
                        c['cn_name'] = value
            # Do not silently reinterpret legacy identity translations as a switch.
            translated_names = {c['display_name'] for c in chars
                                if c['cn_name'] and c['cn_name'] != c['display_name']}
            matcher = NameTemplates(
                chars,
                {
                    n: next(iter(values)) for n, values in history.items()
                    if len(values) == 1 and n in translated_names
                },
                policies=names.policy_modes,
                identity_map=names.identity_map,
                distinct_display_names=names.distinct_display_names,
                ruleset=names.ruleset,
                language_config=getattr(names, 'language_config', None),
                surface_forms=getattr(names, 'surface_forms', None),
            )
            changes = []
            for table, key, fpath, lbl, original, text, source in rows:
                kind = 'dialogue' if table == 'dialogues' else 'ui'
                if names.incomplete(original, source, kind=kind, file_path=fpath, label=lbl, row_key=f'{kind}-{key}'):
                    continue
                target = matcher.bind(source, text)
                if target:
                    changes.append((table, key, original, text, source, target, matcher.render(target)))
            used = {k for change in changes for k in TOKEN.findall(change[5])}
            proposed = [p for p in proposed if str(p[1]) in used]
            signature = hashlib.sha256(json.dumps([changes, proposed, legacy]).encode()).hexdigest()
            if digest:
                if signature != digest:
                    raise ValueError('人名或译文发生变化，请重新预览')
                self._conn.executemany(
                    "UPDATE characters SET keep_original=1, cn_name='' WHERE id=?",
                    [(i,) for i, _, _ in legacy])
                self._conn.executemany('UPDATE characters SET cn_name=? WHERE id=?',
                                       [(v, i) for v, i, _ in proposed])
                for table in TABLES:
                    self._conn.executemany(
                        f'UPDATE {table} SET original_template=?,translated_template=? WHERE id=?',
                        [(s, t, i) for tab, i, _, _, s, t, _ in changes if tab == table])
            return dict(count=len(changes), skipped=len(rows)-len(changes), digest=signature,
                        legacy=[f'{n} ({v})' if v else n for _, n, v in legacy],
                        proposed=[f'{n} → {v}' for v, _, n in proposed],
                        samples=[dict(original=o, before=b, after=a)
                                 for _, _, o, b, _, _, a in changes[:20]])

    @_auto_reconnect
    def check_name_templates(self):
        for table in TABLES:
            for row in self._conn.execute(f"""SELECT id,original_text,original_template,
                translated_template,translated_text FROM {table} WHERE is_translated=1
                AND (translated_template!='' OR instr(translated_text,'@')>0 OR instr(original_text,'@@')>0)"""):
                t = row['translated_template']
                try:
                    if t:
                        validate(row['original_template'], t, allow_detached=True)
                        self.name_templates().render(t)
                    else:
                        validate_result({'original_text': row['original_text']}, row['translated_text'])
                except ValueError as exc:
                    raise ValueError(f"{table} #{row['id']} {exc}") from exc

    @_auto_reconnect
    def approved_names(self, kind, ids):
        table = 'dialogues' if kind == 'dialogue' else 'ui_texts'
        if not ids:
            return {}
        marks = ','.join('?' for _ in ids)
        valid = self.name_templates().names.keys()
        # 部分保存时只使用明确保留的身份，不能让自动匹配重新覆盖普通词决定。
        return {r[0]: r[1] for r in self._conn.execute(
            f"""SELECT t.id,t.original_template FROM {table} t
                LEFT JOIN name_decision_rows d ON d.kind=? AND d.row_id=t.id
                WHERE t.id IN ({marks}) AND (t.name_reviewed!=0 OR
                     (d.current_snapshot IS NOT NULL
                      AND json_extract(d.current_snapshot,'$.original')=t.original_text))""",
            (kind, *ids)) if set(TOKEN.findall(r[1])) <= valid}

    def _review_rows(self, include_pending, keys=None):
        # 全表扫描且不在写事务内时，使用独立只读快照连接（WAL 模式下并发无锁），
        # 全程 0ms 持有 db._lock，彻底消除 /api/session 等快接口被大项目冷扫描阻塞。
        import sqlite3
        from services.tl_layer_isolation import review_layer_scope
        raw_batches = []
        use_ro = False
        db_file = None
        with self._lock:
            if self._conn is None:
                self.connect()
            if (keys is None and self.db_path
                    and str(self.db_path) != ':memory:'
                    and not self._conn.in_transaction
                    and self.db_path.is_file()):
                use_ro = True
                db_file = str(self.db_path)

        def _fetch_from(conn):
            layer_sql, layer_args = review_layer_scope(conn).predicate()
            where = f'WHERE ({layer_sql})'
            if not include_pending:
                where += ' AND is_translated=1'
            cur = conn.cursor()
            cur.row_factory = None
            try:
                for table, kind in zip(TABLES, ('dialogue', 'ui')):
                    speaker = 'character' if kind == 'dialogue' else "''"
                    sql = f"""SELECT id,file_path,line_number,label,{speaker},
                               original_text,translated_text,is_translated,original_template,
                               translated_template,name_reviewed,
                               tl_language,tl_identifier,tl_seq,tl_file FROM {table}"""
                    if keys is None:
                        cur.execute(f'{sql} {where} ORDER BY file_path,line_number,id', layer_args)
                        raw_batches.append((kind, cur.fetchall()))
                    else:
                        ids = [r['id'] for r in keys if r['kind'] == kind]
                        for i in range(0, len(ids), 500):
                            chunk = ids[i:i+500]
                            marks = ','.join('?' for _ in chunk)
                            cur.execute(f'{sql} {where} AND id IN ({marks})', (*layer_args, *chunk))
                            raw_batches.append((kind, cur.fetchall()))
            finally:
                cur.close()

        if use_ro:
            ro_conn = sqlite3.connect(db_file, timeout=5.0)
            try:
                ro_conn.execute('PRAGMA query_only=ON')
                ro_conn.execute('PRAGMA busy_timeout=5000')
                ro_conn.execute('BEGIN')
                _fetch_from(ro_conn)
            finally:
                ro_conn.close()
        else:
            with self._lock:
                if self._conn is None:
                    self.connect()
                conn = self._conn
                if conn.in_transaction:
                    _fetch_from(conn)
                else:
                    conn.execute('BEGIN')
                    try:
                        _fetch_from(conn)
                    finally:
                        conn.rollback()

        rows = []
        append = rows.append
        for kind, batch in raw_batches:
            for t in batch:
                append({
                    'kind': kind,
                    'id': t[0],
                    'file': t[1],
                    'line': t[2],
                    'label': t[3],
                    'speaker': t[4],
                    'original': t[5],
                    'raw': t[6],
                    'is_translated': t[7],
                    'src': t[8],
                    'dst': t[9],
                    'reviewed': t[10],
                    'tl_language': t[11],
                    'tl_identifier': t[12],
                    'tl_seq': t[13],
                    'tl_file': t[14],
                })
        self._attach_name_decisions(rows, keys is None)
        return rows

    def _attach_name_decisions(self, rows, full):
        from services.name_decisions import load
        with self._lock:
            for kind in ('dialogue', 'ui'):
                selected = [r for r in rows if r['kind'] == kind]
                if selected:
                    records = load(self._conn, kind, None if full else [r['id'] for r in selected])
                    for r in selected:
                        if r['id'] in records:
                            r['_decisions'] = records[r['id']]

    @_auto_reconnect
    def name_decision_history(self, kind, row_id):
        from services.name_decisions import history
        return history(self._conn, kind, row_id)

    def _review_stamp(self, pending, deep):
        external = self._conn.execute('PRAGMA data_version').fetchone()[0]
        if external != self._review_external:
            self._review_external = external
            self._templates = None
            self._role_report_cache = None
            self._detected_lang_cache = None
            self._review_epoch += 1
        return (id(self._conn), self._review_epoch, pending, deep)

    def review_index(self, pending, deep, rescan=False, *, progress=None):
        """Cache only the active scope. Single-flight build outside the DB lock."""
        for _ in range(2):
            index = self._build_review_index(pending, deep, rescan, progress)
            if index is not None:
                return index
        raise ValueError('扫描期间项目数据持续变化，请稍后重试')

    def _build_review_index(self, pending, deep, rescan, progress):
        from services.name_review import classify, _suggestions
        # 1) 快速缓存命中（不抢单飞锁）
        with self._lock:
            if self._conn is None:
                self.connect()
            stamp = self._review_stamp(pending, deep)
            if not rescan and self._review_index and self._review_index[0] == stamp:
                return self._review_index[1]

        # 2) 单飞锁：多个并发页面同时触发全量扫描时仅扫描一次，且全程不持 DB 锁。
        # 若调用方已在 DB 锁/事务内（如 apply_reviews），禁止阻塞等待单飞锁，杜绝 AB-BA 死锁。
        build_lock = getattr(self, '_review_build_lock', None)
        holds_db_lock = bool(getattr(self._lock, 'owned_by_current_thread', lambda: False)())
        lock_acquired = False
        if build_lock is not None:
            if holds_db_lock:
                lock_acquired = build_lock.acquire(blocking=False)
            else:
                build_lock.acquire()
                lock_acquired = True
        try:
            with self._lock:
                if self._conn is None:
                    self.connect()
                stamp = self._review_stamp(pending, deep)
                if not rescan and self._review_index and self._review_index[0] == stamp:
                    return self._review_index[1]
                from services.name_snapshot import read_pages, decode_index
                snapshot = read_pages(self._conn) if pending and deep and not rescan else None
            # 大项目的 JSON 解压在锁外进行，避免阻塞会话状态和其他页面查询。
            saved = decode_index(snapshot) if snapshot else None
            with self._lock:
                if self._conn is None:
                    raise ValueError('项目已关闭')
                current = self._review_stamp(pending, deep)
                if saved is not None and stamp == current:
                    self._review_index = stamp, saved, None
                    return saved
                stamp = current
                names = self.name_templates()
                raw_cache = self._conn.execute('SELECT fingerprint,result FROM name_review_cache').fetchall()
                dismissed = {r['norm_word'] for r in self.get_dismissed_discovery_words()}
                policy_rev = int(self.get_name_policy_meta()['revision'])
            cache = {r[0]: r[1] for r in raw_cache}
            rows = self._review_rows(pending)
            suggestions = _suggestions(names, rows)
            result = classify(
                names, rows, cache, deep,
                suggestions=suggestions,
                dismissed_discovery=dismissed,
                policy_revision=policy_rev,
                include_pending=pending,
                progress=progress,
            )
            index = {r['key']: r for r in result}
            with self._lock:
                if self._conn and stamp == self._review_stamp(pending, deep):
                    self._review_index = stamp, index, suggestions
                    return index
            return None
        finally:
            if lock_acquired and build_lock is not None:
                build_lock.release()

    @_auto_reconnect
    def verify_review_rows_unchanged(self, pending_rows: list[tuple[dict, dict]], *,
                                     return_row_keys: bool = False):
        """同一锁内从底表批量核对原文、原始译文、人工状态、绑定、上下文与角色策略是否未变。"""
        if not pending_rows:
            return ({}, 0, set()) if return_row_keys else ({}, 0)
        from services.name_review import _has_translation, _row_policy_signature
        from services.tl_layer_isolation import review_layer_scope
        layer_sql, layer_args = review_layer_scope(self._conn).predicate()
        names = self.name_templates()
        by_kind: dict[str, list[tuple[dict, dict]]] = {'dialogue': [], 'ui': []}
        for r, item in pending_rows:
            by_kind.setdefault(r['kind'], []).append((r, item))

        safe_map: dict[str, dict] = {}
        safe_row_keys: set[str] = set()
        skipped = 0

        for kind, pairs in by_kind.items():
            if not pairs:
                continue
            table = 'dialogues' if kind == 'dialogue' else 'ui_texts'
            speaker_col = 'character' if kind == 'dialogue' else "'' AS character"
            ids = [int(r['id']) for r, _ in pairs]
            from services.name_decisions import load
            from services.name_review import fingerprint
            decisions = load(self._conn, kind, ids)
            cur_rows: dict[int, dict] = {}
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                marks = ','.join('?' for _ in chunk)
                for row in self._conn.execute(
                    f"SELECT id, file_path, line_number, label, {speaker_col}, tl_language, "
                    "tl_identifier, tl_seq, original_text, translated_text, original_template, "
                    f"translated_template, is_translated, name_reviewed FROM {table} "
                    f"WHERE ({layer_sql}) AND id IN ({marks})",
                    (*layer_args, *chunk),
                ).fetchall():
                    cur_rows[int(row['id'])] = dict(row)

            for r, item in pairs:
                cur = cur_rows.get(int(r['id']))
                if r.get('_decision_sig', '') != (
                        fingerprint(decisions[r['id']]) if r['id'] in decisions else ''):
                    skipped += 1
                    continue
                if not cur:
                    skipped += 1
                    continue
                include_pending = r.get('_include_pending', True)
                location = {
                    'file': cur['file_path'],
                    'line': cur['line_number'],
                    'label': cur['label'],
                    'tl_language': cur['tl_language'],
                    'tl_identifier': cur['tl_identifier'],
                    'tl_seq': int(cur['tl_seq'] or 0),
                }
                has_translation = _has_translation({
                    'raw': cur['translated_text'], 'is_translated': cur['is_translated'],
                })
                if (any(field in r and r[field] != value for field, value in location.items())
                        or (not include_pending and cur['is_translated'] != 1)
                        or ('is_translated' in r and has_translation != r['is_translated'])):
                    skipped += 1
                    continue
                if cur['original_text'] != r.get('original', ''):
                    skipped += 1
                    continue
                if (cur['translated_text'] or '') != (r.get('raw') or ''):
                    skipped += 1
                    continue
                if kind == 'dialogue' and (cur['character'] or '') != (r.get('speaker') or ''):
                    skipped += 1
                    continue
                if int(cur['name_reviewed'] or 0) != 0:
                    skipped += 1
                    continue
                if (cur['original_template'] or '') != (r.get('_src_template', cur['original_template'] or '')):
                    skipped += 1
                    continue
                if (cur['translated_template'] or '') != (r.get('_dst_template', cur['translated_template'] or '')):
                    skipped += 1
                    continue
                # 校验角色与策略签名（防止审查等待期间角色改名或策略切换）
                expected_pol_sig = r.get('_policy_sig')
                if expected_pol_sig and _row_policy_signature(r, names) != expected_pol_sig:
                    skipped += 1
                    continue
                # 与 classify 相同：先找审查范围内排序紧邻的行，再比较标签及原始层标记。
                if 'context' in r:
                    actual_ctx = []
                    tr_clause = '' if include_pending else 'AND is_translated=1'
                    line_no = cur['line_number']
                    for op, order in (('<', 'DESC'), ('>', 'ASC')):
                        neighbor = self._conn.execute(
                            f"SELECT label, tl_language, original_text FROM {table} "
                            f"WHERE file_path=? AND ({layer_sql}) {tr_clause} "
                            f"AND (line_number IS NOT NULL, COALESCE(line_number, 0), id) {op} (?, ?, ?) "
                            f"ORDER BY line_number {order}, id {order} LIMIT 1",
                            (cur['file_path'], *layer_args, line_no is not None, line_no or 0, cur['id']),
                        ).fetchone()
                        if (neighbor and neighbor['label'] == cur['label']
                                and neighbor['tl_language'] == cur['tl_language']):
                            actual_ctx.append(neighbor['original_text'])
                    if actual_ctx != list(r.get('context') or []):
                        skipped += 1
                        continue
                cache_key = f"{r['ai_key']}:{r['key']}" if r.get('_scope_cache') else r['ai_key']
                safe_map[cache_key] = item
                safe_row_keys.add(r['key'])
        if return_row_keys:
            return safe_map, skipped, safe_row_keys
        return safe_map, skipped

    def _cache_reviews_conn(self, conn, results):
        conn.executemany("INSERT OR REPLACE INTO name_review_cache VALUES (?,?)",
                         [(key, json.dumps(value, ensure_ascii=False))
                          for key, value in results.items()])
        self._review_epoch += 1

    @_auto_reconnect
    def cache_reviews(self, results):
        with self._transaction() as conn:
            self._cache_reviews_conn(conn, results)

    def cache_verified_reviews(self, pending_rows, guard=None):
        """在同一写事务中检查当前范围和逐行证据，避免其他连接在核验与写回之间提交。"""
        with self.exclusive_transaction() as conn:
            if guard:
                guard()
            results, skipped, keys = self.verify_review_rows_unchanged(
                pending_rows, return_row_keys=True)
            if results:
                if guard:
                    guard()
                conn.executemany('DELETE FROM name_review_cache WHERE fingerprint=?',
                                 [(f"{row['ai_key']}:{row['key']}",) for row, _ in pending_rows
                                  if row['key'] in keys and not row.get('_scope_cache')])
                self._cache_reviews_conn(conn, results)
            return skipped, keys

    def _undo_ignore(self, table, row, names):
        if row['status'] != 'ignored':
            raise ValueError('该条目没有被忽略，请刷新后重试')
        backup = self._conn.execute(
            f'SELECT ignored_binding FROM {table} WHERE id=?', (row['id'],)).fetchone()[0]
        if backup:
            original, raw, src, dst, reviewed = json.loads(backup)
            if (original == row['original'] and raw == row['raw']
                    and set(TOKEN.findall(src)) <= names.names.keys()):
                return src, dst, reviewed
        # Older versions discarded bindings. Never overwrite a newer literal edit.
        kind = 'ui' if table == 'ui_texts' else 'dialogue'
        return names.source(
            row['original'], kind=kind,
            file_path=row.get('file', ''), label=row.get('label', ''),
            row_key=f"{kind}-{row['id']}",
        ), '', 0

    def _snapshot_suggestions(self, names, include_pending):
        from services.name_review import _suggestions
        from services.tl_layer_isolation import review_layer_scope
        # 只有独立译名能提供建议，恢复快照后无需读取整份正文与上下文。
        evidence = []
        layer_sql, layer_args = review_layer_scope(self._conn).predicate()
        for table, kind in zip(TABLES, ('dialogue', 'ui')):
            sql = f"""SELECT original_text,translated_text FROM {table}
                      WHERE translated_text<>'' AND name_reviewed=0 AND translated_template=''
                        AND NOT EXISTS (SELECT 1 FROM name_decision_rows d WHERE d.kind=?
                            AND d.row_id={table}.id AND d.current_snapshot IS NOT NULL)
                        AND ({layer_sql})"""
            if not include_pending:
                sql += ' AND is_translated=1'
            evidence.extend(dict(original=n, raw=t, reviewed=0, dst='')
                            for n, t in self._conn.execute(sql, (kind, *layer_args)))
        return _suggestions(names, evidence)

    def apply_reviews(self, changes, include_pending, deep=False, query=None, digest=''):
        # 冷扫描和快照解压在写事务外进行。期间发生编辑或切换范围时重新预览。
        index = self.review_index(include_pending, deep)
        return self._commit_reviews(index, changes, include_pending, deep, query, digest)

    @_auto_reconnect
    def _commit_reviews(self, rows, changes, include_pending, deep, query, digest):
        from services.name_review import classify, batch_digest, page
        from services.name_decisions import save
        from services.name_positions import prepare
        from services.tl_layer_isolation import assert_review_writable, review_layer_scope
        with self._transaction():
            self._conn.execute('BEGIN IMMEDIATE')
            if (not self._review_index or self._review_index[1] is not rows
                    or self._review_index[0] != self._review_stamp(include_pending, deep)):
                raise ValueError('审查范围已变化，请刷新后重试')
            if query is not None:
                if query.pending != include_pending or query.deep != deep:
                    raise ValueError('批量确认范围不一致')
                selected = page(self, query, batch=True)
                if not selected or batch_digest(selected) != digest:
                    raise ValueError('筛选结果已变化，请刷新后确认')
                changes = selected
            from services.name_snapshot import read_summary, patch_review_pages
            summary = read_summary(self) if include_pending and deep else None
            touched, proposed = [], {}
            names = self.name_templates()
            suggestions = self._review_index[2]
            if suggestions is None:
                suggestions = self._snapshot_suggestions(names, include_pending)
            undo = False
            scope = review_layer_scope(self._conn)
            for change in changes:
                row = rows.get(change['key'])
                if not row or row['fingerprint'] != change['fingerprint']:
                    raise ValueError('原文、译文或人名已变化，请重新扫描')
                table = 'dialogues' if row['kind'] == 'dialogue' else 'ui_texts'
                assert_review_writable(self, row, scope=scope)
                ignore = change.get('ignore', False)
                backup = ''
                reviewed = 1
                if change.get('restore_event'):
                    from services.name_decisions import rollback, load
                    if row['status'] == 'ignored':
                        raise ValueError('请先撤销忽略')
                    rollback(self._conn, row, names, event_id=change['restore_event'])
                    record = load(self._conn, row['kind'], [row['id']]).get(row['id'])
                    if record:
                        # 仅恢复历史快照中的决定，防止新添加的位置被合并回旧模板。
                        restored = record['positions']
                        historical = dict(row, positions=restored)
                        src, dst, reviewed, _ = prepare(
                            historical, dict(positions=restored, partial_save=True), names)
                    else:
                        src, dst, reviewed = names.source(
                            row['original'], kind=row['kind'], file_path=row.get('file', ''),
                            label=row.get('label', ''), row_key=row['key']), '', 0
                    undo = True
                elif change.get('undo_processed'):
                    if ignore or change.get('undo_ignore') or change.get('links') or change.get('proposed'):
                        raise ValueError('撤销处理不能同时修改关联')
                    if row['status'] == 'ignored':
                        src, dst, reviewed = self._undo_ignore(table, row, names)
                    elif row['status'] in ('approved', 'linked', 'partial'):
                        save(self._conn, row, [])
                        src, dst, reviewed = names.source(
                            row['original'], kind=row['kind'],
                            file_path=row.get('file', ''), label=row.get('label', ''),
                            row_key=f"{row['kind']}-{row['id']}",
                        ), '', 0
                    else:
                        raise ValueError('条目不再属于已处理，请刷新后重试')
                    undo = True
                elif change.get('undo_ignore'):
                    if ignore or change.get('links') or change.get('proposed'):
                        raise ValueError('撤销忽略不能同时修改关联')
                    src, dst, reviewed = self._undo_ignore(table, row, names)
                    undo = True
                elif ignore:
                    if row['status'] == 'ignored':
                        raise ValueError('该条目已被忽略')
                    previous = self._conn.execute(
                        f'SELECT original_template,translated_template,name_reviewed FROM {table} WHERE id=?',
                        (row['id'],)).fetchone()
                    backup = json.dumps([row['original'], row['raw'], *previous], ensure_ascii=False)
                    src = dst = ''
                    reviewed = -1
                else:
                    src, dst, reviewed, decisions = prepare(row, change, names)
                    save(self._conn, row, decisions)
                    if change.get('proposed'):
                        if change['proposed'] != row['proposed'] or change['links'] != row['links']:
                            raise ValueError('建议补全的人名已变化，请刷新后确认')
                        proposed.update(row['proposed'])
                self._conn.execute(
                    f'UPDATE {table} SET original_template=?,translated_template=?,name_reviewed=?,'
                    'ignored_binding=? WHERE id=?',
                    (src, dst, reviewed, backup, row['id']))
                touched.append(row)
            # A standalone translation may be the sole evidence for other
            # rows' proposed names. Recompute when it stops being evidence.
            rebuild = bool(proposed) or any(
                r['original'] in names.keys and r['raw'] and
                r['raw'] != names.values[names.keys[r['original']]]
                for r in touched)
            if proposed:
                self._conn.executemany("UPDATE characters SET cn_name=? WHERE id=? AND coalesce(cn_name,'')=''",
                                       [(v,k) for k,v in proposed.items()])
            if not rebuild:
                # Only these bindings changed. Context is based on immutable originals.
                contexts = {r['key']:r['context'] for r in touched}
                raw_rows = self._review_rows(include_pending, touched)
                dismissed = {r['norm_word'] for r in self.get_dismissed_discovery_words()}
                policy_rev = int(self.get_name_policy_meta()['revision'])
                changed = classify(names, raw_rows, {}, deep, contexts, suggestions,
                                   dismissed_discovery=dismissed, policy_revision=policy_rev,
                                   include_pending=include_pending)
                if undo:
                    cache = {}
                    for entry in changed:
                        cached = self._conn.execute(
                            'SELECT fingerprint, result FROM name_review_cache WHERE fingerprint IN (?,?,?) '
                            'ORDER BY fingerprint=? DESC, fingerprint=? DESC LIMIT 1',
                            (f"{entry['ai_key']}:{entry['key']}", entry['ai_key'], entry['fingerprint'],
                             f"{entry['ai_key']}:{entry['key']}", entry['ai_key'])).fetchone()
                        if cached:
                            cache[cached[0]] = cached[1]
                    if cache:
                        changed = classify(names, raw_rows, cache, deep, contexts, suggestions,
                                           dismissed_discovery=dismissed, policy_revision=policy_rev,
                                           include_pending=include_pending)
                updated = rows.copy()
                replacements = {r['key']: r for r in changed}
                for key in contexts.keys() - replacements.keys():
                    updated.pop(key)
                updated.update(replacements)
                patch_review_pages(self._conn, rows, updated, touched, summary)
        if not rebuild:
            self._review_index = self._review_stamp(include_pending, deep), updated, suggestions
        return len(changes)
