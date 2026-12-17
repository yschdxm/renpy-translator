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
        self._templates = None
        self._review_index = None
        self._review_epoch = 0
        self._review_external = conn.execute('PRAGMA data_version').fetchone()[0]

        def mark_changed():
            self._review_epoch += 1

        conn.create_function('review_changed', 0, mark_changed)

        def invalidate():
            mark_changed()
            self._templates = None

        conn.create_function('invalidate_names', 0, invalidate)
        conn.create_function('name_source', 1, lambda t: self.name_templates().source(t))
        conn.create_function('name_source_kind', 2, lambda t, k: self.name_templates().source(t, kind=k))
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
        for op in ('INSERT', 'DELETE', 'UPDATE OF display_name, cn_name, keep_original, aliases, is_placeholder, is_dynamic'):
            conn.execute(f"""CREATE TEMP TRIGGER names_{op.split()[0]} AFTER {op} ON characters
                             BEGIN SELECT invalidate_names(); END""")
        for ptable in ('name_mention_policy', 'name_identity_member',
                       'name_identity_distinct', 'name_policy_meta',
                       'name_discovery_dismissed'):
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
                       CASE WHEN translated_template != '' THEN name_render(translated_template,translated_text)
                            ELSE translated_text END AS translated_text
                FROM {table}""")
            # Covers manual saves, bulk imports, replace, clear and game updates.
            kind = 'dialogue' if table == 'dialogues' else 'ui'
            for op in ('INSERT', 'UPDATE OF original_text, translated_text'):
                source = f"name_source_kind(new.original_text, '{kind}')"
                bind = 'name_bind(original_template,new.translated_text)'
                if op.startswith('UPDATE'):
                    linked = "(old.translated_template!='' OR old.name_reviewed!=0) AND old.original_text=new.original_text"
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

    @_auto_reconnect
    def get_name_policy_meta(self) -> dict:
        row = self._conn.execute(
            'SELECT revision, ruleset, updated_at FROM name_policy_meta WHERE id=1'
        ).fetchone()
        if not row:
            return {'revision': 1, 'ruleset': 'v2', 'updated_at': ''}
        return dict(row)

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
    def dismiss_discovery_word(self, word: str) -> bool:
        from datetime import datetime, timezone
        clean = (word or '').strip()
        if not clean:
            return False
        now = datetime.now(timezone.utc).isoformat(timespec='seconds')
        with self._transaction():
            self._conn.execute(
                'INSERT OR REPLACE INTO name_discovery_dismissed (norm_word, word, updated_at) '
                'VALUES (?, ?, ?)',
                (clean.casefold(), clean, now),
            )
        return True

    @_auto_reconnect
    def restore_discovery_word(self, word: str) -> bool:
        clean = (word or '').strip()
        if not clean:
            return False
        with self._transaction():
            cur = self._conn.execute(
                'DELETE FROM name_discovery_dismissed WHERE norm_word=?',
                (clean.casefold(),),
            )
            return cur.rowcount > 0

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
        if self._templates is None:
            chars = self.get_characters()
            val = self.validated_name_policies()
            meta = self.get_name_policy_meta()
            self._templates = NameTemplates(
                chars,
                policies=val['active_policies'],
                identity_map=val['active_identity_map'],
                distinct_display_names=val['active_distinct_names'],
                ruleset=meta['ruleset'],
            )
        return self._templates

    @_auto_reconnect
    def refresh_name_sources(self):
        with self._transaction():
            for table, kind in zip(TABLES, ('dialogue', 'ui')):
                self._conn.execute(
                    f"UPDATE {table} SET original_template=name_source_kind(original_text, ?) "
                    "WHERE translated_template='' AND name_reviewed=0",
                    (kind,),
                )

    @_auto_reconnect
    def snapshot_templates(self, table, items):
        """Private update snapshot. Only exact original matches may carry bindings."""
        if table not in TABLES:
            raise ValueError(table)
        saved = {r['id']: tuple(r)[1:] for r in self._conn.execute(
            f"""SELECT id,translated_text,original_template,translated_template,name_reviewed,ignored_binding
                FROM {table} WHERE translated_template!='' OR name_reviewed!=0""")}
        for item in items:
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

    @_auto_reconnect
    def bind_history(self, digest='', legacy_ids=None):
        """Preview first. Never replace literal translations or existing bindings."""
        with self._transaction():
            names = self.name_templates()
            history = defaultdict(set)
            rows = []
            for table, kind in zip(TABLES, ('dialogue', 'ui')):
                for row in self._conn.execute(f"""SELECT id,original_text,translated_text
                        FROM {table} WHERE is_translated=1 AND translated_template='' AND name_reviewed=0
                        ORDER BY id"""):
                    original, text = row['original_text'], row['translated_text']
                    source = names.source(original, kind=kind)
                    if text and names.mentions(original, kind=kind):
                        rows.append((table, row['id'], original, text, source))
                        if (TOKEN.fullmatch(source) and len(text) <= 32
                                and all('\u3400' <= ch <= '\u9fff' or ch == '·' for ch in text)):
                            history[original].add(text)
            # Identity translations are ambiguous. Convert only explicitly selected rows.
            chars = self.get_characters()
            legacy = []
            selected = set(legacy_ids or ())
            proposed = []
            for c in chars:
                name = c['display_name']
                if (c['id'] in selected and name.strip() and not c['is_placeholder']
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
            )
            changes = []
            for table, key, original, text, source in rows:
                kind = 'dialogue' if table == 'dialogues' else 'ui'
                if names.incomplete(original, source, kind=kind):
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
        return {r[0]: r[1] for r in self._conn.execute(
            f"SELECT id,original_template FROM {table} WHERE name_reviewed!=0 AND id IN ({marks})", ids) if set(TOKEN.findall(r[1])) <= valid}

    def _review_rows(self, include_pending, keys=None):
        rows = []
        for table, kind in zip(TABLES, ('dialogue', 'ui')):
            speaker = 'character' if kind == 'dialogue' else "''"
            sql = f"""SELECT '{kind}' kind,id,file_path file,line_number line,label,{speaker} speaker,
                       original_text original,translated_text raw,is_translated,original_template src,
                       translated_template dst,name_reviewed reviewed FROM {table}"""
            if keys is None:
                where = '' if include_pending else 'WHERE is_translated=1'
                rows.extend(dict(r) for r in self._conn.execute(
                    f'{sql} {where} ORDER BY file_path,line_number,id'))
            else:
                ids = [r['id'] for r in keys if r['kind'] == kind]
                for i in range(0, len(ids), 500):
                    chunk = ids[i:i+500]
                    marks = ','.join('?' for _ in chunk)
                    rows.extend(dict(r) for r in self._conn.execute(
                        f'{sql} WHERE id IN ({marks})', chunk))
        return rows

    def _review_stamp(self, pending, deep):
        external = self._conn.execute('PRAGMA data_version').fetchone()[0]
        if external != self._review_external:
            self._review_external = external
            self._templates = None
            self._review_epoch += 1
        return (id(self._conn), self._review_epoch, pending, deep)

    def review_index(self, pending, deep, rescan=False):
        """Cache only the active scope. Do the expensive text matching outside the DB lock."""
        from services.name_review import classify, _suggestions
        with self._lock:
            if self._conn is None:
                self.connect()
            stamp = self._review_stamp(pending, deep)
            if not rescan and self._review_index and self._review_index[0] == stamp:
                return self._review_index[1]
            names = self.name_templates()
            rows = self._review_rows(pending)
            cache = dict(self._conn.execute('SELECT fingerprint,result FROM name_review_cache'))
            dismissed = {r['norm_word'] for r in self.get_dismissed_discovery_words()}
            policy_rev = int(self.get_name_policy_meta()['revision'])
        suggestions = _suggestions(names, rows)
        result = classify(
            names, rows, cache, deep,
            suggestions=suggestions,
            dismissed_discovery=dismissed,
            policy_revision=policy_rev,
            include_pending=pending,
        )
        index = {r['key']: r for r in result}
        with self._lock:
            if self._conn and stamp == self._review_stamp(pending, deep):
                self._review_index = stamp, index, suggestions
        return index

    @_auto_reconnect
    def verify_review_rows_unchanged(self, pending_rows: list[tuple[dict, dict]], *,
                                     return_row_keys: bool = False):
        """同一锁内从底表批量核对原文、原始译文、人工状态、绑定、上下文与角色策略是否未变。"""
        if not pending_rows:
            return ({}, 0, set()) if return_row_keys else ({}, 0)
        from services.name_review import _row_policy_signature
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
            cur_rows: dict[int, dict] = {}
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                marks = ','.join('?' for _ in chunk)
                for row in self._conn.execute(
                    f"SELECT id, file_path, line_number, label, {speaker_col}, "
                    "original_text, translated_text, original_template, translated_template, "
                    f"name_reviewed FROM {table} WHERE id IN ({marks})",
                    chunk,
                ).fetchall():
                    cur_rows[int(row['id'])] = dict(row)

            for r, item in pairs:
                cur = cur_rows.get(int(r['id']))
                if not cur:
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
                # P2-1：从底表按与 classify() 完全一致的邻近关系校验上下文指纹
                # 先在同文件内取物理紧邻的前后各 1 行（按 line_number, id），再核对是否同 label
                if 'context' in r:
                    f_path = cur['file_path'] or ''
                    lbl = cur['label']
                    line_no = int(cur['line_number'] or 0)
                    row_id = int(cur['id'])
                    tr_clause = '' if r.get('_include_pending', True) else 'AND is_translated=1 '
                    prev_row = self._conn.execute(
                        f"SELECT label, original_text FROM {table} "
                        f"WHERE file_path=? {tr_clause}"
                        "AND (line_number < ? OR (line_number = ? AND id < ?)) "
                        "ORDER BY line_number DESC, id DESC LIMIT 1",
                        (f_path, line_no, line_no, row_id),
                    ).fetchone()
                    next_row = self._conn.execute(
                        f"SELECT label, original_text FROM {table} "
                        f"WHERE file_path=? {tr_clause}"
                        "AND (line_number > ? OR (line_number = ? AND id > ?)) "
                        "ORDER BY line_number ASC, id ASC LIMIT 1",
                        (f_path, line_no, line_no, row_id),
                    ).fetchone()
                    actual_ctx = []
                    if prev_row and prev_row['label'] == lbl:
                        actual_ctx.append(prev_row['original_text'])
                    if next_row and next_row['label'] == lbl:
                        actual_ctx.append(next_row['original_text'])
                    if actual_ctx != list(r.get('context') or []):
                        skipped += 1
                        continue
                safe_map[r['ai_key']] = item
                safe_row_keys.add(r['key'])
        if return_row_keys:
            return safe_map, skipped, safe_row_keys
        return safe_map, skipped

    @_auto_reconnect
    def cache_reviews(self, results):
        with self._transaction():
            self._conn.executemany("INSERT OR REPLACE INTO name_review_cache VALUES (?,?)",
                                   [(key, json.dumps(value, ensure_ascii=False))
                                    for key, value in results.items()])
        self._review_epoch += 1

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
        return names.source(row['original'], kind=kind), '', 0

    @_auto_reconnect
    def apply_reviews(self, changes, include_pending, deep=False, query=None, digest=''):
        from services.name_review import build_templates, classify, batch_digest, page
        with self._transaction():
            self._conn.execute('BEGIN IMMEDIATE')
            if query is not None:
                selected = page(self, query, batch=True)
                if not selected or batch_digest(selected) != digest:
                    raise ValueError('筛选结果已变化，请刷新后确认')
                changes = selected
            rows = self.review_index(include_pending, deep)
            touched, proposed = [], {}
            names = self.name_templates()
            suggestions = self._review_index[2]
            undo = False
            for change in changes:
                row = rows.get(change['key'])
                if not row or row['fingerprint'] != change['fingerprint']:
                    raise ValueError('原文、译文或人名已变化，请重新扫描')
                table = 'dialogues' if row['kind'] == 'dialogue' else 'ui_texts'
                ignore = change.get('ignore', False)
                backup = ''
                reviewed = 1
                if change.get('undo_processed'):
                    if ignore or change.get('undo_ignore') or change.get('links') or change.get('proposed'):
                        raise ValueError('撤销处理不能同时修改关联')
                    if row['status'] == 'ignored':
                        src, dst, reviewed = self._undo_ignore(table, row, names)
                    elif row['status'] in ('approved', 'linked'):
                        src, dst, reviewed = names.source(row['original'], kind=row['kind']), '', 0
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
                    src, dst = build_templates(row, change['links'], names)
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
                            'SELECT result FROM name_review_cache WHERE fingerprint IN (?,?) ORDER BY fingerprint=? DESC LIMIT 1',
                            (entry['ai_key'],entry['fingerprint'],entry['ai_key'])).fetchone()
                        if cached:
                            cache[entry['fingerprint']] = cached[0]
                    if cache:
                        changed = classify(names, raw_rows, cache, deep, contexts, suggestions,
                                           dismissed_discovery=dismissed, policy_revision=policy_rev,
                                           include_pending=include_pending)
                updated = rows.copy()
                replacements = {r['key']: r for r in changed}
                for key in contexts.keys() - replacements.keys():
                    updated.pop(key)
                updated.update(replacements)
        if not rebuild:
            self._review_index = self._review_stamp(include_pending, deep), updated, suggestions
        return len(changes)
