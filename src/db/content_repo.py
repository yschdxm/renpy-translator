"""内容仓库：dialogues 与 ui_texts 两表（对话翻译 / UI 字符串翻译）"""

import json
import sqlite3
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from services.translation_quality import QualitySnapshot

from .base import _auto_reconnect
from .operation_receipts import ManualReceipt
from .text_revisions import TextConflict, ensure_revisions, versioned_select, versions


def _translated_flag(text: str) -> int:
    """空译文视为未翻译：清空译文（或 AI 返回空）时 is_translated 必须回退 0，
    否则「未翻译」筛选与统计会把空行当已译。"""
    return 1 if (text or '').strip() else 0


class QualityInputError(ValueError):
    """修订内容本身无效，用户可以直接继续编辑。"""


class ContentRepo:
    """dialogues + ui_texts 两表的读写（两表结构高度同构）"""

    @_auto_reconnect
    def editable_text(self, content_type: str, item_id: int) -> dict | None:
        """读取已离开当前筛选页的编辑对象及版本。删除后返回空。"""
        return self.editable_texts(content_type, [item_id]).get(item_id)

    @_auto_reconnect
    def editable_texts(self, content_type: str, ids: list[int]) -> dict[int, dict]:
        """一次读取指定页的编辑基线，忽略已删除的 ID。"""
        table = {'dialogue': 'dialogues', 'ui': 'ui_texts'}[content_type]
        ensure_revisions(self._conn)
        rows = self._conn.execute(versioned_select(table) + ' WHERE id IN (SELECT value FROM json_each(?))',
                                  (json.dumps(ids),))
        convert = self._row_to_dialogue_dict if content_type == 'dialogue' else self._row_to_ui_dict
        return {row['id']: convert(row) | versions(content_type, row) for row in rows}

    @_auto_reconnect
    def save_manual_translation(self, content_type: str, item_id: int, translated_text: str, *,
                                expected_revision: int, source_version: str,
                                expected_translation: str, tl_language: str,
                                receipt: ManualReceipt | None = None) -> None:
        """条件更新译文并在同一事务内写可选回执。版本失配或回执失败均回滚。"""
        table = {'dialogue': 'dialogues', 'ui': 'ui_texts'}[content_type]
        with self.exclusive_transaction() as conn:
            ensure_revisions(conn)
            row = conn.execute(versioned_select(table) + ' WHERE id=?', (item_id,)).fetchone()
            if (row is None or row['row_revision'] != expected_revision
                    or row['tl_language'] != tl_language
                    or (row['translated_text'] or '') != expected_translation
                    or versions(content_type, row)['source_version'] != source_version):
                raise TextConflict()
            conn.execute(f'UPDATE {table} SET translated_text=?, is_translated=? WHERE id=?',
                         (translated_text, _translated_flag(translated_text), item_id))
            if receipt is not None:
                receipt(conn)

    @_auto_reconnect
    def quality_snapshot(self, kind: str = '') -> 'QualitySnapshot':
        """同一实例锁内读取检查所需的项目资料，不持锁执行规则。"""
        from services.translation_quality import collect
        return collect(self, kind)

    @_auto_reconnect
    def quality_bindings(self, kind: str, item_id: int | None = None) -> dict[int, tuple]:
        """查询绑定决策。批量读取仅返回有模板或人工决定的已译行。"""
        if kind not in ('ui', 'dialogue'):
            raise ValueError('未知内容类型')
        table = 'dialogues' if kind == 'dialogue' else 'ui_texts'
        condition = 'AND t.id=?' if item_id is not None else ''
        params = (kind, item_id) if item_id is not None else (kind,)
        rows = self._conn.execute(
            f"""SELECT t.id, t.original_template, t.translated_template, t.name_reviewed,
                       t.ignored_binding, d.current_snapshot
                FROM {table} t LEFT JOIN name_decision_rows d ON d.kind=? AND d.row_id=t.id
                WHERE t.is_translated=1 {condition}
                    AND (t.original_template!='' OR t.translated_template!='' OR t.name_reviewed!=0
                         OR t.ignored_binding!='' OR d.current_snapshot IS NOT NULL)""", params)
        return {r[0]: tuple(r)[1:] for r in rows}

    @_auto_reconnect
    def effective_export_entry(self, original: str, layer: str) -> tuple[str, int] | None:
        """只查指定原文在活动层的生效条目。按 iter_translated_pairs 的覆盖顺序倒查。"""
        strict = self._has_multi_layer_evidence_conn(self._conn, layer)
        scope = "tl_language=?" if strict else "(tl_language=? OR COALESCE(tl_language,'')='')"
        for kind, table in (('ui', 'ui_texts'), ('dialogue', 'dialogues')):
            row = self._conn.execute(
                f"SELECT id FROM rendered_{table} WHERE original_text=? AND is_translated=1 "
                f"AND {scope} AND translated_text!='' ORDER BY id DESC LIMIT 1",
                (original, layer)).fetchone()
            if row:
                return kind, row['id']
        return None

    def revise_quality(self, kind: str, item_id: int, revision: str, action: str,
                       translation: str = '', *, reference: str = '', variable: str = '') -> dict | None:
        """同一写事务内复核版本、执行显式修订并返回剩余问题。冲突不写入。"""
        import json
        from services.translation_quality import current, IGNORE_KEY, KINDS
        from services.name_template import validate_result

        allowed = ('save', 'suggest', 'save_reference') if reference else ('save', 'ignore', 'restore', 'suggest')
        if kind not in KINDS or action not in allowed or reference and kind == 'name':
            raise ValueError('未知操作')
        key = f'{kind}:{item_id}'
        # 草稿复核只读。串行化同一连接的读取，无需获取 SQLite 写锁。
        with (self._lock if action == 'suggest' else self.exclusive_transaction()) as conn:
            ignored = json.loads(self.get_meta(IGNORE_KEY) or '{}')
            item = current(self, kind, item_id, ignored, reference=reference, variable=variable)
            if not item or item['revision'] != revision or item['ignored'] != (action == 'restore'):
                raise ValueError('条目已变化，请刷新后重试')
            if action in ('save', 'suggest', 'save_reference'):
                if item.get('grouped'):
                    raise ValueError('同名组请在人名页修改')
                if action == 'suggest':
                    return item
                if not translation.strip():
                    raise QualityInputError('译文为空')
                try:
                    validate_result({'original_text': item['original']}, translation)
                except ValueError as exc:
                    raise QualityInputError(str(exc)) from exc
                if action == 'save_reference':
                    if reference == 'name':
                        cid = item['reference_id']
                        if cid in self.validated_name_policies()['active_identity_map']:
                            raise ValueError('同名组请在人名页修改')
                        conn.execute('UPDATE characters SET cn_name=? WHERE id=?', (translation, cid))
                    else:
                        conn.execute('UPDATE glossary SET cn_term=?, user_confirmed=1 WHERE en_term=?',
                                     (translation, item['original']))
                    return None
                if kind == 'name':
                    conn.execute('UPDATE characters SET cn_name=? WHERE id=?', (translation, item_id))
                else:
                    table = 'dialogues' if kind == 'dialogue' else 'ui_texts'
                    conn.execute(f'UPDATE {table} SET translated_text=?, is_translated=1 WHERE id=?',
                                 (translation, item_id))
            elif action == 'ignore':
                if item['error']:
                    raise ValueError('安全检查错误不能忽略')
                ignored[key] = item['content']
            if action != 'ignore':
                ignored.pop(key, None)
            self._set_meta_conn(conn, IGNORE_KEY, json.dumps(ignored))
            return current(self, kind, item_id, ignored)

    @_auto_reconnect
    def save_translation_if_unchanged(self, content_type: str, item_id: int,
                                      expected: str, translated: str, *,
                                      source='', target='',
                                      expected_source: Optional[str] = None) -> str:
        """模型等待期间人工已改文或人名模板已变化时保留原状态；检查与写入在同一锁/事务中。

        expected_source 区分“已检查为空串（''）”与“调用方未提供快照（None）”：
        模型翻译路径显式传入请求时的有效模板快照（含空串），防止等待期间从无模板变为有模板
        而静默绕过绑定；人工保存/导入/撤销不传 expected_source 不受影响。
        """
        if content_type not in ('dialogue', 'ui'):
            raise ValueError('未知内容类型')
        table = 'dialogues' if content_type == 'dialogue' else 'ui_texts'
        with self._transaction():
            row = self._conn.execute(
                f'SELECT original_text, translated_text, file_path, label FROM rendered_{table} WHERE id=?', (item_id,)).fetchone()
            if row is None:
                return ''
            current = row['translated_text'] or ''
            if current != (expected or ''):
                return current
            if source or expected_source is not None:
                expected_src = source if source else (expected_source or '')
                approved = self.approved_names(content_type, [item_id])
                actual_src = approved.get(
                    item_id,
                    self.name_templates().source(
                        row['original_text'],
                        kind=content_type,
                        file_path=row['file_path'] or '',
                        label=row['label'] or '',
                        row_key=f'{content_type}-{item_id}',
                    ),
                )
                if expected_src != actual_src:
                    raise ValueError('人名匹配已变化，请重试')
            if source:
                from services.name_template import validate
                validate(source, target)
                translated = self.name_templates().render(target)
            self._conn.execute(
                f'UPDATE {table} SET translated_text=?, is_translated=? WHERE id=?',
                (translated, _translated_flag(translated), item_id))
            if source:
                self._conn.execute(
                    f'UPDATE {table} SET original_template=?,translated_template=? WHERE id=?',
                    (source, target, item_id))
            return translated

    @_auto_reconnect
    def replace_translations(self, content_type: str, find: str, replacement: str,
                             filter_mode: str = 'all', search: str = '',
                             character: str = '', expected_digest: str = '') -> dict:
        """字面替换译文：预览摘要确认后单事务应用，防止覆盖预览后的修改。"""
        import hashlib

        if content_type not in ('dialogue', 'ui') or not find:
            raise ValueError('请选择有效类型并填写查找文字')
        table = 'dialogues' if content_type == 'dialogue' else 'ui_texts'
        clauses, params = ['instr(translated_text, ?) > 0'], [find]
        if filter_mode in ('translated', 'untranslated'):
            clauses.append('is_translated=?')
            params.append(int(filter_mode == 'translated'))
        if search:
            clauses.append('(original_text LIKE ? OR translated_text LIKE ?)')
            params.extend([f'%{search}%', f'%{search}%'])
        if character and content_type == 'dialogue':
            clauses.append('character=?')
            params.append(character)
        ensure_revisions(self._conn)
        with self.exclusive_transaction():
            rows = self._conn.execute(
                versioned_select(table) + ' WHERE '
                + ' AND '.join(clauses) + ' ORDER BY id', params).fetchall()
            changes = [dict(id=r['id'], original_text=r['original_text'],
                            before=r['translated_text'],
                            after=r['translated_text'].replace(find, replacement))
                       for r in rows if find != replacement]
            digest = hashlib.sha256(json.dumps(
                [content_type, find, replacement, filter_mode, search, character,
                 [versions(content_type, r)['edit_token'] for r in rows]],
                ensure_ascii=False).encode()).hexdigest()
            if expected_digest:
                if expected_digest != digest:
                    raise ValueError('译文或匹配范围已变化，请重新预览后替换')
                self._conn.executemany(
                    f'UPDATE {table} SET translated_text=?, is_translated=? WHERE id=?',
                    [(c['after'], _translated_flag(c['after']), c['id']) for c in changes])
        return {'count': len(changes), 'occurrences': sum(
                    c['before'].count(find) for c in changes),
                'digest': digest, 'samples': changes[:30]}

    # ========== 对话翻译 ==========

    @staticmethod
    def _save_tl_units_conn(conn, units: list[dict]) -> int:
        """无提交版本：在当前事务内写入 tl_units，检测重复物理键碰撞并中止写入（禁止 INSERT OR REPLACE 静默覆盖）。"""
        seen: dict[str, dict] = {}
        collisions: list[str] = []
        valid_units = [u for u in (units or ()) if u.get('unit_key')]
        for u in valid_units:
            uk = str(u['unit_key'])
            if uk in seen:
                collisions.append(uk)
            else:
                seen[uk] = u
        if collisions:
            sample = '、'.join(collisions[:5])
            raise ValueError(f'检测到 {len(collisions)} 个重复物理单元键碰撞，已中止写入：{sample}')

        conn.execute("DELETE FROM tl_units")
        if not valid_units:
            return 0
        conn.executemany(
            """INSERT INTO tl_units
               (unit_key, legacy_unit_key, tl_file, tl_language, tl_identifier,
                tl_block_type, tl_block_occ, tl_seq,
                source_file, source_line, label, speaker, original_text, translated_text,
                is_translated, row_kind, row_id, is_active_layer, source_fingerprint)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(
                u.get('unit_key', ''),
                u.get('legacy_unit_key', ''),
                u.get('tl_file', ''),
                u.get('tl_language', ''),
                u.get('tl_identifier', ''),
                u.get('tl_block_type', 'dialogue'),
                int(u.get('tl_block_occ', 0) or 0),
                int(u.get('tl_seq', 0) or 0),
                u.get('source_file', ''),
                int(u.get('source_line', 0) or 0),
                u.get('label', ''),
                u.get('speaker', ''),
                u.get('original_text', ''),
                u.get('translated_text', ''),
                1 if u.get('is_translated') else 0,
                u.get('row_kind', 'dialogue'),
                int(u.get('row_id', 0) or 0),
                1 if u.get('is_active_layer', True) else 0,
                u.get('source_fingerprint', ''),
            ) for u in valid_units]
        )
        return len(valid_units)

    @_auto_reconnect
    def save_tl_units(self, units: list[dict]):
        """保存全部解析出的翻译来源单元（含活动层与非目标只读层，碰撞即中止不静默覆盖）。"""
        with self._transaction():
            self._save_tl_units_conn(self._conn, units)

    @_auto_reconnect
    def get_tl_layer_summary(self) -> dict:
        """汇总库内记录的翻译来源层统计（区分大小写，零模型调用）。"""
        # 仅按已有索引的语言列分组，避免给整个 tl_units 建临时排序树。
        rows = self._conn.execute(
            """SELECT tl_language, MAX(is_active_layer) AS active,
                      COUNT(*) AS total, SUM(is_translated) AS translated,
                      SUM(row_kind='ui') AS ui_count,
                      SUM(CASE WHEN row_kind='ui' THEN is_translated ELSE 0 END) AS ui_translated
               FROM tl_units
               GROUP BY tl_language
               ORDER BY tl_language"""
        ).fetchall()
        layers = [
            dict(tl_language=r['tl_language'], is_active_layer=bool(r['active']),
                 dialogue_count=r['total'] - r['ui_count'],
                 dialogue_translated=r['translated'] - r['ui_translated'],
                 ui_count=r['ui_count'], ui_translated=r['ui_translated'],
                 total=r['total'], translated=r['translated'])
            for r in rows
        ]
        return {
            'target_language': self.get_meta('tl_target_language') or 'chinese',
            'has_multiple_layers': len(layers) > 1,
            'layers': layers,
        }

    @staticmethod
    def _link_tl_units_to_rows_conn(conn) -> dict:
        """无提交版本：严格按多候选索引 (key -> list) 关联活动层 tl_units.row_id。

        禁止 setdefault 取首条、禁止弱键回退、禁止空层猜层；双方唯一且说话人/原文一致才回填。
        """
        from collections import defaultdict

        linked = 0
        ambiguous_units: list[str] = []
        unlinked_units: list[str] = []

        for table, kind in (('dialogues', 'dialogue'), ('ui_texts', 'ui')):
            spk_col = 'character' if kind == 'dialogue' else "'' AS character"
            rows = conn.execute(
                f"SELECT id, file_path, {spk_col}, original_text, tl_language, "
                f"tl_identifier, tl_seq, tl_file, tl_block_occ, tl_block_type, tl_unit_key "
                f"FROM {table} ORDER BY id"
            ).fetchall()

            by_unit_key: dict[str, list[dict]] = defaultdict(list)
            by_phys: dict[tuple, list[dict]] = defaultdict(list)
            by_legacy_file: dict[tuple, list[dict]] = defaultdict(list)
            by_legacy_id: dict[tuple, list[dict]] = defaultdict(list)

            for r in rows:
                d = dict(r)
                lang = d['tl_language'] or ''
                tl_id = d['tl_identifier'] or ''
                tl_seq = int(d['tl_seq'] or 0)
                tl_file = d['tl_file'] or ''
                occ = int(d['tl_block_occ'] or 0)
                btype = d['tl_block_type'] or ('strings' if tl_id == 'strings' else 'dialogue')
                uk = d['tl_unit_key'] or ''
                spk = d['character'] or '' if kind == 'dialogue' else ''
                orig = d['original_text'] or ''

                if uk:
                    by_unit_key[uk].append(d)
                if lang and tl_id:
                    by_phys[(lang, tl_file, btype, tl_id, occ, tl_seq, spk, orig)].append(d)
                    if not uk and tl_file:
                        by_legacy_file[(lang, tl_file, tl_id, tl_seq, spk, orig)].append(d)
                    if not uk and not tl_file:
                        by_legacy_id[(lang, tl_id, tl_seq, spk, orig)].append(d)

            units = [
                dict(u) for u in conn.execute(
                    "SELECT unit_key, legacy_unit_key, tl_language, tl_file, tl_block_type, "
                    "tl_identifier, tl_block_occ, tl_seq, speaker, original_text "
                    "FROM tl_units WHERE is_active_layer=1 AND row_kind=? ORDER BY unit_key",
                    (kind,),
                ).fetchall()
            ]
            # 同样统计单元侧在各匹配键上的频次，保证“双方唯一”
            u_cnt_phys: dict[tuple, int] = defaultdict(int)
            u_cnt_legacy_file: dict[tuple, int] = defaultdict(int)
            u_cnt_legacy_id: dict[tuple, int] = defaultdict(int)
            for u in units:
                lang = u['tl_language'] or ''
                tl_file = u['tl_file'] or ''
                btype = u['tl_block_type'] or 'dialogue'
                tl_id = u['tl_identifier'] or ''
                occ = int(u['tl_block_occ'] or 0)
                seq = int(u['tl_seq'] or 0)
                spk = u['speaker'] or '' if kind == 'dialogue' else ''
                orig = u['original_text'] or ''
                if lang and tl_id:
                    u_cnt_phys[(lang, tl_file, btype, tl_id, occ, seq, spk, orig)] += 1
                    if tl_file:
                        u_cnt_legacy_file[(lang, tl_file, tl_id, seq, spk, orig)] += 1
                    u_cnt_legacy_id[(lang, tl_id, seq, spk, orig)] += 1

            pairs = []
            for u in units:
                uk = u['unit_key']
                lang = u['tl_language'] or ''
                tl_file = u['tl_file'] or ''
                btype = u['tl_block_type'] or 'dialogue'
                tl_id = u['tl_identifier'] or ''
                occ = int(u['tl_block_occ'] or 0)
                seq = int(u['tl_seq'] or 0)
                spk = u['speaker'] or '' if kind == 'dialogue' else ''
                orig = u['original_text'] or ''

                matched_row = None
                is_ambig = False

                # Tier 1: 完整物理键精确 1-to-1
                c1 = by_unit_key.get(uk, [])
                if c1:
                    if len(c1) == 1:
                        r0 = c1[0]
                        if (r0['original_text'] or '') == orig and (kind == 'ui' or (r0['character'] or '') == spk):
                            matched_row = r0
                        else:
                            is_ambig = True
                    else:
                        is_ambig = True

                # Tier 2: 物理元组精确 1-to-1
                if matched_row is None and not is_ambig and lang and tl_id:
                    pkey = (lang, tl_file, btype, tl_id, occ, seq, spk, orig)
                    c2 = by_phys.get(pkey, [])
                    if c2:
                        if len(c2) == 1 and u_cnt_phys[pkey] == 1:
                            matched_row = c2[0]
                        else:
                            is_ambig = True

                # Tier 3: 旧版精确单元键（带 tl_file）双方唯一
                if matched_row is None and not is_ambig and lang and tl_id and tl_file:
                    lkey = (lang, tl_file, tl_id, seq, spk, orig)
                    c3 = by_legacy_file.get(lkey, [])
                    if c3:
                        if len(c3) == 1 and u_cnt_legacy_file[lkey] == 1:
                            matched_row = c3[0]
                        else:
                            is_ambig = True

                # Tier 4: 旧版精确单元键（无 tl_file）双方唯一
                if matched_row is None and not is_ambig and lang and tl_id:
                    ikey = (lang, tl_id, seq, spk, orig)
                    c4 = by_legacy_id.get(ikey, [])
                    if c4:
                        if len(c4) == 1 and u_cnt_legacy_id[ikey] == 1:
                            matched_row = c4[0]
                        else:
                            is_ambig = True

                if matched_row is not None:
                    pairs.append((int(matched_row['id']), uk))
                elif is_ambig:
                    ambiguous_units.append(uk)
                else:
                    unlinked_units.append(uk)

            conn.execute(
                "UPDATE tl_units SET row_id=0 WHERE is_active_layer=1 AND row_kind=?",
                (kind,),
            )
            if pairs:
                conn.executemany("UPDATE tl_units SET row_id=? WHERE unit_key=?", pairs)
                linked += len(pairs)

        return {
            'linked': linked,
            'ambiguous_units': ambiguous_units,
            'unlinked_units': unlinked_units,
        }

    @_auto_reconnect
    def link_tl_units_to_rows_detailed(self) -> dict:
        """严格按物理单元多候选索引关联活动层 tl_units.row_id，返回详细匹配与冲突报告。"""
        with self._transaction():
            return self._link_tl_units_to_rows_conn(self._conn)

    @_auto_reconnect
    def link_tl_units_to_rows(self) -> int:
        """把活动层的 tl_units.row_id 关联回 dialogues.id / ui_texts.id（严格双方唯一匹配，禁止弱键回退）。"""
        return int(self.link_tl_units_to_rows_detailed()['linked'])

    def _has_multi_layer_evidence_conn(self, conn, target_lang: str) -> bool:
        """判断库内是否存在多层证据（用于决定是否禁止把空 tl_language 视作目标层）。"""
        for sql, params in (
            ("SELECT 1 FROM tl_units WHERE tl_language != '' AND tl_language != ? LIMIT 1", (target_lang,)),
            ("SELECT 1 FROM dialogues WHERE tl_language != '' AND tl_language != ? LIMIT 1", (target_lang,)),
            ("SELECT 1 FROM ui_texts WHERE tl_language != '' AND tl_language != ? LIMIT 1", (target_lang,)),
            ("SELECT 1 FROM tl_layer_archive WHERE tl_language != '' AND tl_language != ? LIMIT 1", (target_lang,)),
            ("SELECT 1 FROM obsolete_translations WHERE tl_language != '' AND tl_language != ? LIMIT 1", (target_lang,)),
        ):
            if conn.execute(sql, params).fetchone():
                return True
        return False

    @_auto_reconnect
    def has_multi_layer_evidence(self, target_lang: str) -> bool:
        """判断库内是否存在非 target_lang 的多层证据（严格区分大小写）。"""
        return self._has_multi_layer_evidence_conn(self._conn, target_lang)

    def apply_cross_project_import_batch(
        self,
        items: list[dict],
        *,
        target_layer: str,
        allow_empty_layer: Optional[bool] = None,
    ) -> dict[str, int]:
        """跨项目导入单事务原子写回（复用 exclusive_transaction）。

        - 仅写活动层（多层库严格区分大小写匹配 tl_language；纯旧单层库兼容空 tl_language）；
        - 对带 expected_current 的条目，按 rendered_dialogues / rendered_ui_texts
          （与预览同源，兼容姓名模板渲染）及 characters.cn_name 校验未变更，
          防止覆盖并发人工译文；
        - 角色保护 keep_original=0；
        - 写入语句与 update_cn_names_batch / update_dialogues_batch /
          update_ui_texts_batch 一致，正常触发模板绑定与缓存失效触发器；
        - 任一条目校验失败或写入异常，整批回滚。
        """
        table_map = {'dialogue': 'dialogues', 'ui': 'ui_texts'}
        counts: dict[str, int] = {}
        with self.exclusive_transaction() as conn:
            if allow_empty_layer is None:
                allow_empty_layer = not self._has_multi_layer_evidence_conn(conn, target_layer)
            for item in items:
                t = item.get('type')
                if t not in ('dialogue', 'ui', 'names'):
                    raise ValueError('跨项目导入仅支持对话/UI/人名')
                key = item['key']
                translated = item['translated']
                has_expected = 'expected_current' in item
                expected = item.get('expected_current') or ''
                if t == 'names':
                    if has_expected:
                        cur = conn.execute(
                            "UPDATE characters SET cn_name=? "
                            "WHERE id=? AND COALESCE(cn_name, '')=? "
                            "AND COALESCE(keep_original, 0)=0",
                            (translated, key, expected),
                        )
                    else:
                        cur = conn.execute(
                            "UPDATE characters SET cn_name=? "
                            "WHERE id=? AND COALESCE(keep_original, 0)=0",
                            (translated, key),
                        )
                    if cur.rowcount != 1:
                        raise ValueError('预览后角色数据已变化，导入已全部回滚')
                else:
                    table = table_map[t]
                    rendered = f'rendered_{table}'
                    if has_expected:
                        row = conn.execute(
                            f"SELECT tl_language, translated_text FROM {rendered} WHERE id=?",
                            (key,),
                        ).fetchone()
                        if row is None:
                            raise ValueError('预览后目标数据或活动层已变化，导入已全部回滚')
                        row_lang = row['tl_language'] or ''
                        in_layer = row_lang == target_layer or (allow_empty_layer and row_lang == '')
                        if not in_layer or (row['translated_text'] or '') != expected:
                            raise ValueError('预览后目标数据或活动层已变化，导入已全部回滚')
                    layer_sql = (
                        "(tl_language=? OR COALESCE(tl_language, '')='')"
                        if allow_empty_layer else "tl_language=?"
                    )
                    cur = conn.execute(
                        f"UPDATE {table} SET translated_text=?, is_translated=? "
                        f"WHERE id=? AND {layer_sql}",
                        (translated, _translated_flag(translated), key, target_layer),
                    )
                    if cur.rowcount != 1:
                        raise ValueError('预览后目标数据或活动层已变化，导入已全部回滚')
                counts[t] = counts.get(t, 0) + 1
        return counts

    @_auto_reconnect
    def preview_layer_migration(self, source_language: str, target_language: Optional[str] = None) -> dict:
        """预览从非目标层（如 `Chinese`）向活动目标层（如 `chinese`）迁移已有译文的影响，绝不修改数据库。

        严格约束（Batch D / Section 4.2.6）：
        - 仅匹配明确属于活动目标层（tl_language = tgt_lang）的未译、未人工绑定/未审查行；
          空 tl_language 的旧行不猜测为目标层。
        - 所有索引均为 key -> list，多候选或上下文（说话人/原文/文件）不一致时记入 ambiguous_conflicts 并跳过，
          禁止 setdefault 取首条、禁止无单元标识的弱键跨层复制。
        - 摘要覆盖源目标内容、身份、模板、人工状态、策略修订与目标层，预览后修改目标即拒绝提交。
        """
        from collections import defaultdict
        import hashlib
        import json

        src_lang = (source_language or '').strip()
        tgt_lang = (target_language or self.get_meta('tl_target_language') or 'chinese').strip() or 'chinese'
        active = (self.get_meta('tl_target_language') or '').strip() or 'chinese'
        from services.translation_targets import infer_locale
        same_locale = infer_locale(src_lang) and infer_locale(src_lang) == infer_locale(tgt_lang)
        if not same_locale or src_lang == tgt_lang or active != tgt_lang:
            return {
                'source_language': src_lang, 'target_language': tgt_lang,
                'migratable_translated': 0, 'skipped_already_translated': 0,
                'skipped_manual_protected': 0, 'ambiguous_conflicts': 0,
                'unique_in_source_only': 0, 'samples': [], 'conflict_samples': [], 'digest': '',
            }

        src_units = [dict(r) for r in self._conn.execute(
            "SELECT unit_key, row_kind, tl_file, tl_block_type, tl_identifier, tl_block_occ, tl_seq, "
            "speaker, original_text, translated_text, is_translated, source_file, source_line "
            "FROM tl_units WHERE tl_language=? ORDER BY unit_key",
            (src_lang,),
        ).fetchall()]

        # 严格只取显式属于 tgt_lang 的目标行（严禁 COALESCE(tl_language,'') IN ('', ?) 猜层）
        tgt_dlg_by_phys: dict[tuple, list[dict]] = defaultdict(list)
        for r in self._conn.execute(
            "SELECT id, character, original_text, translated_text, is_translated, "
            "original_template, translated_template, name_reviewed, ignored_binding, tl_unit_key, "
            "tl_file, tl_block_type, tl_identifier, tl_block_occ, tl_seq "
            "FROM dialogues WHERE tl_language=? ORDER BY id",
            (tgt_lang,),
        ).fetchall():
            d = dict(r)
            tl_id = d['tl_identifier'] or ''
            if tl_id:
                occ = int(d['tl_block_occ'] or 0)
                seq = int(d['tl_seq'] or 0)
                tl_file = d['tl_file'] or ''
                spk = d['character'] or ''
                orig = d['original_text'] or ''
                if tl_file:
                    tgt_dlg_by_phys[(tl_file, tl_id, occ, seq, spk, orig)].append(d)

        tgt_ui_by_phys: dict[tuple, list[dict]] = defaultdict(list)
        tgt_ui_by_file_orig: dict[tuple, list[dict]] = defaultdict(list)
        for r in self._conn.execute(
            "SELECT id, file_path, line_number, original_text, translated_text, is_translated, "
            "original_template, translated_template, name_reviewed, ignored_binding, tl_unit_key, "
            "tl_file, tl_block_type, tl_identifier, tl_block_occ, tl_seq "
            "FROM ui_texts WHERE tl_language=? ORDER BY id",
            (tgt_lang,),
        ).fetchall():
            d = dict(r)
            tl_file = d['tl_file'] or ''
            tl_id = d['tl_identifier'] or ''
            occ = int(d['tl_block_occ'] or 0)
            seq = int(d['tl_seq'] or 0)
            orig = d['original_text'] or ''
            if tl_id and tl_id != 'strings':
                if tl_file:
                    tgt_ui_by_phys[(tl_file, tl_id, occ, seq, orig)].append(d)
            elif tl_file and tl_id == 'strings':
                tgt_ui_by_file_orig[(tl_file, occ, seq, orig)].append(d)

        # 统计源单元在各逻辑键上的出现频次，确保源侧同样唯一
        src_dlg_phys_cnt: dict[tuple, int] = defaultdict(int)
        src_ui_phys_cnt: dict[tuple, int] = defaultdict(int)
        src_ui_file_cnt: dict[tuple, int] = defaultdict(int)
        for u in src_units:
            kind = u['row_kind'] or 'dialogue'
            tl_file = u['tl_file'] or ''
            tl_id = u['tl_identifier'] or ''
            occ = int(u['tl_block_occ'] or 0)
            seq = int(u['tl_seq'] or 0)
            spk = u['speaker'] or ''
            orig = u['original_text'] or ''
            if kind == 'dialogue' and tl_id:
                if tl_file:
                    src_dlg_phys_cnt[(tl_file, tl_id, occ, seq, spk, orig)] += 1
            elif kind == 'ui':
                if tl_id and tl_id != 'strings' and tl_file:
                    src_ui_phys_cnt[(tl_file, tl_id, occ, seq, orig)] += 1
                elif tl_file and tl_id == 'strings':
                    src_ui_file_cnt[(tl_file, occ, seq, orig)] += 1

        migratable = []
        skipped_already = 0
        skipped_manual = 0
        unique_only = 0
        ambiguous_conflicts: list[dict] = []
        claimed_targets: set[tuple[str, int]] = set()

        for u in src_units:
            kind = u['row_kind'] or 'dialogue'
            tl_file = u['tl_file'] or ''
            tl_id = u['tl_identifier'] or ''
            occ = int(u['tl_block_occ'] or 0)
            seq = int(u['tl_seq'] or 0)
            spk = u['speaker'] or ''
            orig = u['original_text'] or ''

            cands: list[dict] = []
            src_multi = False
            if kind == 'dialogue':
                if tl_id:
                    pkey = (tl_file, tl_id, occ, seq, spk, orig)
                    if tl_file and pkey in tgt_dlg_by_phys:
                        cands = tgt_dlg_by_phys[pkey]
                        src_multi = src_dlg_phys_cnt[pkey] > 1
            else:
                if tl_id and tl_id != 'strings' and tl_file:
                    upkey = (tl_file, tl_id, occ, seq, orig)
                    cands = tgt_ui_by_phys.get(upkey, [])
                    src_multi = src_ui_phys_cnt[upkey] > 1
                elif tl_file and tl_id == 'strings':
                    ufkey = (tl_file, occ, seq, orig)
                    cands = tgt_ui_by_file_orig.get(ufkey, [])
                    src_multi = src_ui_file_cnt[ufkey] > 1

            if not cands:
                unique_only += 1
                continue
            if len(cands) > 1 or src_multi:
                ambiguous_conflicts.append({
                    'kind': kind,
                    'unit_key': u['unit_key'],
                    'original': orig[:120],
                    'reason': '源或目标层存在多个候选匹配，已跳过避免错写',
                })
                continue

            target = cands[0]
            t_pair = (kind, int(target['id']))
            if t_pair in claimed_targets:
                ambiguous_conflicts.append({
                    'kind': kind,
                    'unit_key': u['unit_key'],
                    'original': orig[:120],
                    'reason': '多个源单元指向同一目标行，已跳过避免冲突',
                })
                continue

            if not u.get('is_translated') or not (u.get('translated_text') or '').strip():
                continue
            if target.get('is_translated') or target.get('translated_text'):
                skipped_already += 1
                continue
            if target.get('name_reviewed') or target.get('translated_template') or target.get('ignored_binding'):
                skipped_manual += 1
                continue

            claimed_targets.add(t_pair)
            migratable.append({
                'kind': kind,
                'target_id': int(target['id']),
                'source_unit_key': u['unit_key'],
                'unit_identity': (tl_file, tl_id, occ, seq, spk, u['tl_block_type'],
                                  u['source_file'], u['source_line'], target['tl_unit_key'],
                                  target['tl_block_type']),
                'original': orig,
                'translated': u['translated_text'],
                'tl_identifier': tl_id,
                'target_original_template': target.get('original_template') or '',
                'target_translated_template': target.get('translated_template') or '',
                'target_name_reviewed': int(target.get('name_reviewed') or 0),
                'target_is_translated': int(bool(target.get('is_translated'))),
                'target_translated_text': target.get('translated_text') or '',
            })

        policy_rev = 0
        try:
            row_pm = self._conn.execute("SELECT revision FROM name_policy_meta WHERE id=1").fetchone()
            if row_pm:
                policy_rev = int(row_pm[0] or 0)
        except sqlite3.OperationalError:
            policy_rev = 0

        digest = hashlib.sha256(json.dumps({
            'project_id': self.get_meta('translation_project_id'),
            'generation': self.get_meta('workspace_generation'),
            'src': src_lang,
            'tgt': tgt_lang,
            'policy_rev': policy_rev,
            'count': len(migratable),
            'skipped_already': skipped_already,
            'skipped_manual': skipped_manual,
            'ambiguous': len(ambiguous_conflicts),
            'plan': [
                (
                    m['kind'], m['target_id'], m['source_unit_key'], m['unit_identity'],
                    m['original'], m['translated'],
                    m['target_original_template'], m['target_translated_template'],
                    m['target_name_reviewed'], m['target_is_translated'],
                    m['target_translated_text'],
                )
                for m in migratable
            ],
        }, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()

        return {
            'source_language': src_lang,
            'target_language': tgt_lang,
            'migratable_translated': len(migratable),
            'skipped_already_translated': skipped_already,
            'skipped_manual_protected': skipped_manual,
            'ambiguous_conflicts': len(ambiguous_conflicts),
            'unique_in_source_only': unique_only,
            'samples': [
                {'kind': m['kind'], 'target_id': m['target_id'],
                 'original': m['original'][:120], 'translated': m['translated'][:120]}
                for m in migratable[:15]
            ],
            'conflict_samples': ambiguous_conflicts[:15],
            'digest': digest,
            '_plan': migratable,
        }

    @_auto_reconnect
    def apply_layer_migration(self, source_language: str, digest: str,
                              target_language: Optional[str] = None) -> dict:
        """在校验摘要后，把非目标层的已译文本安全迁入活动目标层未译条目（不覆盖已有译文或人工绑定）。"""
        if not digest:
            raise ValueError('缺少迁移预览摘要，请先预览后再确认迁移')
        with self.exclusive_transaction() as conn:
            pv = self.preview_layer_migration(source_language, target_language)
            if pv['digest'] != digest:
                raise ValueError('来源层或目标行状态已变化，请重新预览后再执行迁移')
            plan = pv.get('_plan') or []
            migrated = 0
            for m in plan:
                table = 'dialogues' if m['kind'] == 'dialogue' else 'ui_texts'
                cur = conn.execute(
                    f"UPDATE {table} SET translated_text=?, is_translated=1 "
                    "WHERE id=? AND tl_language=? AND original_text=? "
                    "AND is_translated=0 AND COALESCE(translated_text, '')='' "
                    "AND COALESCE(translated_template, '')='' AND name_reviewed=0",
                    (m['translated'], m['target_id'], pv['target_language'], m['original']),
                )
                if cur.rowcount != 1:
                    raise ValueError(f'{table} #{m["target_id"]} 状态已变化，已中止整批迁移')
                migrated += cur.rowcount
            return {
                'source_language': pv['source_language'],
                'target_language': pv['target_language'],
                'migrated': migrated,
                'skipped_already_translated': pv['skipped_already_translated'],
                'skipped_manual_protected': pv['skipped_manual_protected'],
                'ambiguous_conflicts': pv['ambiguous_conflicts'],
                'unique_in_source_only': pv['unique_in_source_only'],
            }

    @_auto_reconnect
    def insert_dialogues(self, items: list[dict]):
        """批量插入对话"""
        with self._transaction():
            self._conn.executemany(
                """INSERT INTO dialogues
                   (file_path, line_number, label, character, original_text,
                    translated_text, is_translated, tl_language, tl_identifier, tl_seq, tl_file,
                    tl_block_occ, tl_block_type, tl_unit_key)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [(
                    d.get("file_path", ""),
                    d.get("line_number", 0),
                    d.get("label", ""),
                    d.get("character", ""),
                    d.get("original_text", ""),
                    d.get("translated_text", ""),
                    1 if d.get("is_translated") else 0,
                    d.get("tl_language", ""),
                    d.get("tl_identifier", ""),
                    int(d.get("tl_seq", 0) or 0),
                    d.get("tl_file", ""),
                    int(d.get("tl_block_occ", 0) or 0),
                    d.get("tl_block_type", ""),
                    d.get("tl_unit_key", ""),
                ) for d in items]
            )

    @_auto_reconnect
    def update_dialogue(self, item_id: int, translated_text: str):
        """翻译单条对话后保存（空译文=清空，is_translated 回退 0）"""
        self._conn.execute(
            "UPDATE dialogues SET translated_text=?, is_translated=? WHERE id=?",
            (translated_text, _translated_flag(translated_text), item_id)
        )
        self._conn.commit()

    @_auto_reconnect
    def update_dialogues_batch(self, updates: list[tuple[int, str]]):
        """批量更新对话翻译（空译文=清空，is_translated 回退 0）"""
        with self._transaction():
            self._conn.executemany(
                "UPDATE dialogues SET translated_text=?, is_translated=? WHERE id=?",
                [(text, _translated_flag(text), id_) for id_, text in updates]
            )

    @staticmethod
    def _dialogue_where(filter_mode: str, character: str,
                        search: str) -> tuple[str, list]:
        """对话筛选 WHERE 组装（分页与导出全量共用）"""
        where_clauses = []
        params = []
        if filter_mode == 'untranslated':
            where_clauses.append("is_translated=0")
        elif filter_mode == 'translated':
            where_clauses.append("is_translated=1")
        if character:
            where_clauses.append("character=?")
            params.append(character)
        if search:
            where_clauses.append("(original_text LIKE ? OR translated_text LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])
        where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
        return where_sql, params

    @_auto_reconnect
    def get_dialogues_page(self, page: int = 0, page_size: int = 50,
                           filter_mode: str = 'all',
                           character: str = '',
                           search: str = '',
                           sort_by: str = '',
                           sort_order: str = 'asc') -> tuple[list[dict], int]:
        """分页查询对话（可选排序：sort_by 白名单外保持默认按 id）"""
        where_sql, params = self._dialogue_where(filter_mode, character, search)

        count_row = self._conn.execute(
            f"SELECT COUNT(*) as cnt FROM rendered_dialogues{where_sql}", params
        ).fetchone()
        total = count_row["cnt"]

        # ORDER BY 只拼白名单列名，防注入；空值/非法值回落默认 id 排序
        sort_col = sort_by if sort_by in {'id', 'character', 'original_text',
                                          'is_translated'} else 'id'
        order = 'DESC' if sort_order.lower() == 'desc' else 'ASC'

        offset = page * page_size
        ensure_revisions(self._conn)
        rows = self._conn.execute(
            versioned_select('dialogues') + f"{where_sql} ORDER BY {sort_col} {order}, id LIMIT ? OFFSET ?",
            params + [page_size, offset]
        ).fetchall()

        items = [self._row_to_dialogue_dict(row) | versions('dialogue', row) for row in rows]
        return items, total

    @_auto_reconnect
    def get_untranslated_dialogues(self, limit: int = None) -> list[dict]:
        """获取未翻译的对话（按剧情书写顺序：文件 + 行号）"""
        sql = "SELECT * FROM rendered_dialogues WHERE is_translated=0 ORDER BY file_path, line_number, id"
        if limit:
            sql += f" LIMIT {limit}"
        rows = self._conn.execute(sql).fetchall()
        return [self._row_to_dialogue_dict(row) for row in rows]

    @_auto_reconnect
    def get_dialogue(self, item_id: int) -> Optional[dict]:
        """获取单条对话"""
        row = self._conn.execute(
            "SELECT * FROM rendered_dialogues WHERE id=?", (item_id,)
        ).fetchone()
        return self._row_to_dialogue_dict(row) if row else None

    @_auto_reconnect
    def get_dialogue_context(self, item_id: int, content_type: str,
                              count: int = 5) -> tuple[list[dict], list[dict]]:
        """获取同文件、同场景的邻近参考文本（前后各最多 count 条）

        - dialogue：优先限定同 file_path + 同 label（避免跨文件/无关场景混入）；
          无 label 时限定同 file_path 且无 label，按 line_number, id 排序。
        - ui：限定同 file_path（无 file_path 时按 id 兜底），与出处提示 context_hint 独立。
        - count <= 0 时直接返回空。
        """
        if not count or count <= 0:
            return ([], [])

        table = 'dialogues' if content_type == 'dialogue' else 'ui_texts'

        current = self._conn.execute(
            f"SELECT label, file_path, line_number FROM rendered_{table} WHERE id=?",
            (item_id,)
        ).fetchone()

        if not current:
            return ([], [])

        label = current['label'] or ''
        file_path = current['file_path'] or ''
        line_number = current['line_number'] or 0

        # ui_texts 表没有 character 列
        char_col = "character" if content_type == "dialogue" else "'' as character"

        if content_type == 'dialogue' and label:
            scope_sql = "label=?"
            scope_params: tuple = (label,)
            if file_path:
                scope_sql = "file_path=? AND label=?"
                scope_params = (file_path, label)
            before_rows = self._conn.execute(
                f"""SELECT original_text, translated_text, {char_col}
                    FROM rendered_{table}
                    WHERE {scope_sql} AND (line_number < ? OR (line_number = ? AND id < ?))
                    ORDER BY line_number DESC, id DESC LIMIT ?""",
                (*scope_params, line_number, line_number, item_id, count)
            ).fetchall()

            after_rows = self._conn.execute(
                f"""SELECT original_text, translated_text, {char_col}
                    FROM rendered_{table}
                    WHERE {scope_sql} AND (line_number > ? OR (line_number = ? AND id > ?))
                    ORDER BY line_number ASC, id ASC LIMIT ?""",
                (*scope_params, line_number, line_number, item_id, count)
            ).fetchall()
        elif file_path:
            # UI 文本或无 label 对话：严格限定同文件，防止跨文件无关内容混入
            scope_sql = "file_path=?"
            scope_params = (file_path,)
            if content_type == 'dialogue':
                scope_sql = "file_path=? AND (label IS NULL OR label='')"
            before_rows = self._conn.execute(
                f"""SELECT original_text, translated_text, {char_col}
                    FROM rendered_{table}
                    WHERE {scope_sql} AND (line_number < ? OR (line_number = ? AND id < ?))
                    ORDER BY line_number DESC, id DESC LIMIT ?""",
                (*scope_params, line_number, line_number, item_id, count)
            ).fetchall()

            after_rows = self._conn.execute(
                f"""SELECT original_text, translated_text, {char_col}
                    FROM rendered_{table}
                    WHERE {scope_sql} AND (line_number > ? OR (line_number = ? AND id > ?))
                    ORDER BY line_number ASC, id ASC LIMIT ?""",
                (*scope_params, line_number, line_number, item_id, count)
            ).fetchall()
        else:
            before_rows = self._conn.execute(
                f"""SELECT original_text, translated_text, {char_col}
                    FROM rendered_{table}
                    WHERE id < ? ORDER BY id DESC LIMIT ?""",
                (item_id, count)
            ).fetchall()

            after_rows = self._conn.execute(
                f"""SELECT original_text, translated_text, {char_col}
                    FROM rendered_{table}
                    WHERE id > ? ORDER BY id ASC LIMIT ?""",
                (item_id, count)
            ).fetchall()

        def _rows_to_list(rows):
            return [
                {
                    'original_text': r['original_text'],
                    'translated_text': r['translated_text'] or '',
                    'character': r['character'] or '',
                }
                for r in rows
            ]

        return (_rows_to_list(list(reversed(before_rows))), _rows_to_list(after_rows))

    @_auto_reconnect
    def get_dialogue_count(self) -> dict:
        row = self._conn.execute(
            "SELECT COUNT(*) as total, SUM(is_translated) as translated FROM rendered_dialogues"
        ).fetchone()
        total = row["total"] or 0
        translated = row["translated"] or 0
        return {"total": total, "translated": translated, "untranslated": total - translated}

    @_auto_reconnect
    def get_dialogue_characters(self) -> list[str]:
        """获取所有出现的角色（去重）"""
        rows = self._conn.execute(
            "SELECT DISTINCT character FROM rendered_dialogues WHERE character != '' ORDER BY character"
        ).fetchall()
        return [r["character"] for r in rows]

    @staticmethod
    def _row_to_dialogue_dict(row: sqlite3.Row) -> dict:
        keys = row.keys()
        out = {
            "id": row["id"],
            "file_path": row["file_path"],
            "line_number": row["line_number"],
            "label": row["label"],
            "character": row["character"],
            "original_text": row["original_text"],
            "translated_text": row["translated_text"],
            "is_translated": bool(row["is_translated"]),
        }
        if "tl_language" in keys:
            out["tl_language"] = row["tl_language"]
            out["tl_identifier"] = row["tl_identifier"]
            out["tl_seq"] = row["tl_seq"]
            out["tl_file"] = row["tl_file"]
        if "tl_block_occ" in keys:
            out["tl_block_occ"] = row["tl_block_occ"]
            out["tl_block_type"] = row["tl_block_type"]
            out["tl_unit_key"] = row["tl_unit_key"]
        return out

    @_auto_reconnect
    def get_all_dialogues(self) -> list[dict]:
        """全量对话（剧情书写顺序：文件 + 行号）。版本更新快照用"""
        rows = self._conn.execute(
            "SELECT * FROM rendered_dialogues ORDER BY file_path, line_number, id"
        ).fetchall()
        return [self._row_to_dialogue_dict(row) for row in rows]

    @_auto_reconnect
    def get_dialogues_filtered(self, filter_mode: str = 'all',
                               character: str = '',
                               search: str = '') -> list[dict]:
        """按筛选条件取全量对话（剧情书写顺序），翻译文本导出用"""
        where_sql, params = self._dialogue_where(filter_mode, character, search)
        rows = self._conn.execute(
            f"SELECT * FROM rendered_dialogues{where_sql} "
            "ORDER BY file_path, line_number, id", params).fetchall()
        return [self._row_to_dialogue_dict(row) for row in rows]

    @_auto_reconnect
    def replace_dialogues(self, items: list[dict]) -> list[int]:
        """单事务清空并重建对话表，返回与 items 对齐的新 id 列表"""
        with self._transaction() as conn:
            return self._replace_dialogues_conn(conn, items)

    def _replace_dialogues_conn(self, conn, items, progress=None):
        from services.transfer_progress import tracked

        ids = []
        conn.execute("DELETE FROM dialogues")
        # 仅写入循环计量，后续审查历史重映射需要再次遍历原列表。
        for d in tracked(items, progress, '正在写入新版对话'):
            cur = conn.execute(
                """INSERT INTO dialogues
                   (file_path, line_number, label, character, original_text,
                    translated_text, is_translated, tl_language, tl_identifier, tl_seq, tl_file,
                    tl_block_occ, tl_block_type, tl_unit_key)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    d.get("file_path", ""),
                    d.get("line_number", 0),
                    d.get("label", ""),
                    d.get("character", ""),
                    d.get("original_text", ""),
                    d.get("translated_text", ""),
                    1 if d.get("is_translated") else 0,
                    d.get("tl_language", ""),
                    d.get("tl_identifier", ""),
                    int(d.get("tl_seq", 0) or 0),
                    d.get("tl_file", ""),
                    int(d.get("tl_block_occ", 0) or 0),
                    d.get("tl_block_type", ""),
                    d.get("tl_unit_key", ""),
                )
            )
            self._restore_binding('dialogues', cur.lastrowid, d)
            ids.append(cur.lastrowid)
        self._remap_decisions('dialogue', items, ids)
        return ids

    # ========== UI 字符串翻译 ==========

    @_auto_reconnect
    def insert_ui_texts(self, items: list[dict]):
        """批量插入 UI 字符串"""
        with self._transaction():
            self._conn.executemany(
                """INSERT INTO ui_texts
                   (file_path, line_number, label, original_text, translated_text, is_translated,
                    tl_language, tl_identifier, tl_seq, tl_file,
                    tl_block_occ, tl_block_type, tl_unit_key)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [(
                    d.get("file_path", ""),
                    d.get("line_number", 0),
                    d.get("label", ""),
                    d.get("original_text", ""),
                    d.get("translated_text", ""),
                    1 if d.get("is_translated") else 0,
                    d.get("tl_language", ""),
                    d.get("tl_identifier", ""),
                    int(d.get("tl_seq", 0) or 0),
                    d.get("tl_file", ""),
                    int(d.get("tl_block_occ", 0) or 0),
                    d.get("tl_block_type", ""),
                    d.get("tl_unit_key", ""),
                ) for d in items]
            )

    @_auto_reconnect
    def insert_ui_texts_new_only(self, items: list[dict]) -> int:
        """只插入库中同层不存在的 UI 字符串（按 (tl_language, original_text) 判重），完整保留全部 tl_* 定位列。

        与 insert_ui_texts 的区别：预过滤已有项（避免重复建行），且写入 context_hint 与全部 tl_* 列。
        用于内嵌文本提取后的合并入库；非目标层（如 Chinese）的已有条目不会阻断目标层（chinese）入库。
        """
        if not items:
            return 0
        target_lang = (self.get_meta('tl_target_language') or 'chinese').strip() or 'chinese'
        strict_layer = self._has_multi_layer_evidence_conn(self._conn, target_lang)
        existing_by_lang = {
            ((r[0] or ''), r[1])
            for r in self._conn.execute("SELECT tl_language, original_text FROM rendered_ui_texts").fetchall()
        }
        new_items = []
        seen_new: set[tuple[str, str]] = set()
        for d in items:
            orig = d.get("original_text", "")
            if not orig:
                continue
            lang = d.get("tl_language", "") or ""
            # 同层已存在跳过；单层旧库允许空层与目标层视为同一原文集合防重复
            if (lang, orig) in existing_by_lang or (lang, orig) in seen_new:
                continue
            if not strict_layer and (('', orig) in existing_by_lang or (target_lang, orig) in existing_by_lang):
                continue
            seen_new.add((lang, orig))
            new_items.append(d)
        if not new_items:
            return 0
        with self._transaction():
            self._conn.executemany(
                """INSERT INTO ui_texts
                   (file_path, line_number, label, original_text, translated_text,
                    is_translated, context_hint,
                    tl_language, tl_identifier, tl_seq, tl_file,
                    tl_block_occ, tl_block_type, tl_unit_key)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [(
                    d.get("file_path", ""),
                    d.get("line_number", 0),
                    d.get("label", ""),
                    d.get("original_text", ""),
                    d.get("translated_text", ""),
                    1 if d.get("is_translated") else 0,
                    d.get("context_hint", ""),
                    d.get("tl_language", ""),
                    d.get("tl_identifier", ""),
                    int(d.get("tl_seq", 0) or 0),
                    d.get("tl_file", ""),
                    int(d.get("tl_block_occ", 0) or 0),
                    d.get("tl_block_type", ""),
                    d.get("tl_unit_key", ""),
                ) for d in new_items]
            )
        return len(new_items)

    def _find_unique_by_original_conn(self, table: str, original_text: str,
                                      tl_language: Optional[str] = None, *,
                                      strict_layer: bool = False) -> Optional[dict]:
        """在活动目标层按原文查行（导出自愈用）：多层库不纳空层，同层多条异译时返回 None 避免错改首条。"""
        target_lang = (tl_language or self.get_meta('tl_target_language') or 'chinese').strip() or 'chinese'
        strict_layer = strict_layer or self._has_multi_layer_evidence_conn(self._conn, target_lang)
        if strict_layer:
            rows = self._conn.execute(
                f"SELECT id, original_text, translated_text, tl_language, tl_identifier, tl_seq "
                f"FROM rendered_{table} WHERE original_text = ? AND tl_language = ? ORDER BY id",
                (original_text, target_lang),
            ).fetchall()
        else:
            rows = self._conn.execute(
                f"SELECT id, original_text, translated_text, tl_language, tl_identifier, tl_seq "
                f"FROM rendered_{table} "
                "WHERE original_text = ? AND (COALESCE(tl_language, '') = '' OR tl_language = ?) "
                "ORDER BY CASE WHEN tl_language = ? THEN 0 ELSE 1 END, id",
                (original_text, target_lang, target_lang),
            ).fetchall()
        if not rows:
            return None
        distinct_trans = {r['translated_text'] for r in rows if (r['translated_text'] or '').strip()}
        if len(distinct_trans) > 1:
            return None
        return dict(rows[0])

    @_auto_reconnect
    def find_dialogue_by_original(self, original_text: str,
                                  tl_language: Optional[str] = None, *,
                                  strict_layer: bool = False) -> Optional[dict]:
        """只读定位对话行。strict_layer=True 时即使库内无多层证据也排除空层。"""
        return self._find_unique_by_original_conn(
            'dialogues', original_text, tl_language, strict_layer=strict_layer)

    @_auto_reconnect
    def find_ui_text_by_original(self, original_text: str,
                                 tl_language: Optional[str] = None, *,
                                 strict_layer: bool = False) -> Optional[dict]:
        """只读定位 UI 字符串。strict_layer=True 时即使库内无多层证据也排除空层。"""
        return self._find_unique_by_original_conn(
            'ui_texts', original_text, tl_language, strict_layer=strict_layer)

    @_auto_reconnect
    def update_ui_text(self, item_id: int, translated_text: str):
        self._conn.execute(
            "UPDATE ui_texts SET translated_text=?, is_translated=? WHERE id=?",
            (translated_text, _translated_flag(translated_text), item_id)
        )
        self._conn.commit()

    @_auto_reconnect
    def update_ui_texts_batch(self, updates: list[tuple[int, str]]):
        with self._transaction():
            self._conn.executemany(
                "UPDATE ui_texts SET translated_text=?, is_translated=? WHERE id=?",
                [(text, _translated_flag(text), id_) for id_, text in updates]
            )

    @staticmethod
    def _ui_where(filter_mode: str, search: str) -> tuple[str, list]:
        """UI 字符串筛选 WHERE 组装（分页与导出全量共用）"""
        where_clauses = []
        params = []
        if filter_mode == 'untranslated':
            where_clauses.append("is_translated=0")
        elif filter_mode == 'translated':
            where_clauses.append("is_translated=1")
        if search:
            where_clauses.append("(original_text LIKE ? OR translated_text LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])
        where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
        return where_sql, params

    @_auto_reconnect
    def get_ui_texts_page(self, page: int = 0, page_size: int = 50,
                          filter_mode: str = 'all',
                          search: str = '',
                          sort_by: str = '',
                          sort_order: str = 'asc') -> tuple[list[dict], int]:
        where_sql, params = self._ui_where(filter_mode, search)

        count_row = self._conn.execute(
            f"SELECT COUNT(*) as cnt FROM rendered_ui_texts{where_sql}", params
        ).fetchone()
        total = count_row["cnt"]

        # ORDER BY 只拼白名单列名，防注入；空值/非法值回落默认 id 排序
        sort_col = sort_by if sort_by in {'id', 'original_text',
                                          'is_translated'} else 'id'
        order = 'DESC' if sort_order.lower() == 'desc' else 'ASC'

        offset = page * page_size
        ensure_revisions(self._conn)
        rows = self._conn.execute(
            versioned_select('ui_texts') + f"{where_sql} ORDER BY {sort_col} {order}, id LIMIT ? OFFSET ?",
            params + [page_size, offset]
        ).fetchall()

        items = [self._row_to_ui_dict(row) | versions('ui', row) for row in rows]
        return items, total

    @_auto_reconnect
    def get_untranslated_ui_texts(self, limit: int = None) -> list[dict]:
        """获取未翻译的 UI 字符串（按文件 + 行号顺序，同文件字符串相邻成批）"""
        sql = "SELECT * FROM rendered_ui_texts WHERE is_translated=0 ORDER BY file_path, line_number, id"
        if limit:
            sql += f" LIMIT {limit}"
        rows = self._conn.execute(sql).fetchall()
        return [self._row_to_ui_dict(row) for row in rows]

    @_auto_reconnect
    def update_ui_hints(self, hints: dict, progress=None) -> int:
        """批量写回 UI 字符串的出处上下文（按原文匹配），返回命中条数"""
        matched = 0
        with self._transaction():
            from services.transfer_progress import tracked
            for original, hint in tracked(hints.items(), progress, '正在匹配界面文本出处'):
                cur = self._conn.execute(
                    "UPDATE ui_texts SET context_hint=? WHERE original_text=?",
                    (hint, original)
                )
                matched += cur.rowcount
        return matched

    @_auto_reconnect
    def get_ui_text(self, item_id: int) -> Optional[dict]:
        row = self._conn.execute(
            "SELECT * FROM rendered_ui_texts WHERE id=?", (item_id,)
        ).fetchone()
        return self._row_to_ui_dict(row) if row else None

    @_auto_reconnect
    def get_ui_text_count(self) -> dict:
        row = self._conn.execute(
            "SELECT COUNT(*) as total, SUM(is_translated) as translated FROM rendered_ui_texts"
        ).fetchone()
        total = row["total"] or 0
        translated = row["translated"] or 0
        return {"total": total, "translated": translated, "untranslated": total - translated}

    @staticmethod
    def _row_to_ui_dict(row: sqlite3.Row) -> dict:
        keys = row.keys()
        out = {
            "id": row["id"],
            "file_path": row["file_path"],
            "line_number": row["line_number"],
            "label": row["label"],
            "original_text": row["original_text"],
            "translated_text": row["translated_text"],
            "is_translated": bool(row["is_translated"]),
            "context_hint": row["context_hint"] if "context_hint" in keys else "",
        }
        if "tl_language" in keys:
            out["tl_language"] = row["tl_language"]
            out["tl_identifier"] = row["tl_identifier"]
            out["tl_seq"] = row["tl_seq"]
            out["tl_file"] = row["tl_file"]
        if "tl_block_occ" in keys:
            out["tl_block_occ"] = row["tl_block_occ"]
            out["tl_block_type"] = row["tl_block_type"]
            out["tl_unit_key"] = row["tl_unit_key"]
        return out

    @_auto_reconnect
    def get_all_ui_texts(self) -> list[dict]:
        """全量 UI 字符串（文件 + 行号序）。版本更新快照用"""
        rows = self._conn.execute(
            "SELECT * FROM rendered_ui_texts ORDER BY file_path, line_number, id"
        ).fetchall()
        return [self._row_to_ui_dict(row) for row in rows]

    @_auto_reconnect
    def get_ui_texts_filtered(self, filter_mode: str = 'all',
                              search: str = '') -> list[dict]:
        """按筛选条件取全量 UI 字符串（文件 + 行号序），翻译文本导出用"""
        where_sql, params = self._ui_where(filter_mode, search)
        rows = self._conn.execute(
            f"SELECT * FROM rendered_ui_texts{where_sql} "
            "ORDER BY file_path, line_number, id", params).fetchall()
        return [self._row_to_ui_dict(row) for row in rows]

    @_auto_reconnect
    def get_selected_texts(self, content_type: str, ids: list[int]) -> list[dict]:
        """只读所选 ID，按原文顺序返回现存条目。空列表不匹配任何行。"""
        import json

        if content_type == 'dialogue':
            view, convert = 'rendered_dialogues', self._row_to_dialogue_dict
        elif content_type == 'ui':
            view, convert = 'rendered_ui_texts', self._row_to_ui_dict
        else:
            raise ValueError('未知内容类型')
        rows = self._conn.execute(
            f"SELECT * FROM {view} WHERE id IN (SELECT value FROM json_each(?)) "
            "ORDER BY file_path, line_number, id", (json.dumps(ids),))
        return [convert(row) for row in rows]

    @_auto_reconnect
    def get_ids_filtered(self, content_type: str, filter_mode: str = 'all',
                         search: str = '', character: str = '') -> list:
        """按筛选条件取全量 id（多选「全选筛选结果」用，只取 id 很轻）"""
        if content_type == 'dialogue':
            where_sql, params = self._dialogue_where(filter_mode, character, search)
            table = 'dialogues'
        else:
            where_sql, params = self._ui_where(filter_mode, search)
            table = 'ui_texts'
        rows = self._conn.execute(
            f"SELECT id FROM rendered_{table}{where_sql} ORDER BY id", params).fetchall()
        return [r['id'] for r in rows]

    @_auto_reconnect
    def text_selection(self, content_type: str, filter_mode: str, search: str, character: str) -> dict:
        """一次读取全选范围及对应版本，不向客户端发送未显示行的正文。"""
        if content_type == 'dialogue':
            where_sql, params = self._dialogue_where(filter_mode, character, search)
            table = 'dialogues'
        else:
            where_sql, params = self._ui_where(filter_mode, search)
            table = 'ui_texts'
        ensure_revisions(self._conn)
        rows = self._conn.execute(versioned_select(table) + where_sql + ' ORDER BY id', params)
        tokens = {r['id']: versions(content_type, r)['edit_token'] for r in rows}
        return {'ids': list(tokens), 'versions': tokens}

    @_auto_reconnect
    def clear_translations(self, content_type: str, ids: list,
                           expected: dict[int, str] | None = None) -> int:
        """批量清空译文（is_translated 回退 0），返回实际清空条数"""
        if content_type not in ('dialogue', 'ui'):
            raise ValueError('未知内容类型')
        if not ids:
            return 0
        table = 'dialogues' if content_type == 'dialogue' else 'ui_texts'
        scope = " WHERE id IN (SELECT value FROM json_each(?))"
        params = (json.dumps(ids),)
        with self.exclusive_transaction() as conn:
            if expected is not None:
                ensure_revisions(conn)
                rows = conn.execute(versioned_select(table) + scope, params)
                current = {r['id']: versions(content_type, r)['edit_token'] for r in rows}
                if current != expected or set(ids) != current.keys():
                    raise TextConflict()
            cur = self._conn.execute(
                f"UPDATE {table} SET translated_text='', is_translated=0" + scope, params)
            return cur.rowcount

    @_auto_reconnect
    def replace_ui_texts(self, items: list[dict]) -> list[int]:
        """单事务清空并重建 UI 字符串表，返回与 items 对齐的新 id 列表"""
        with self._transaction() as conn:
            return self._replace_ui_texts_conn(conn, items)

    def _replace_ui_texts_conn(self, conn, items, progress=None):
        from services.transfer_progress import tracked

        ids = []
        conn.execute("DELETE FROM ui_texts")
        # 仅写入循环计量，后续审查历史重映射需要再次遍历原列表。
        for d in tracked(items, progress, '正在写入新版界面文本'):
            cur = conn.execute(
                """INSERT INTO ui_texts
                   (file_path, line_number, label, original_text,
                    translated_text, is_translated, context_hint,
                    tl_language, tl_identifier, tl_seq, tl_file,
                    tl_block_occ, tl_block_type, tl_unit_key)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    d.get("file_path", ""),
                    d.get("line_number", 0),
                    d.get("label", ""),
                    d.get("original_text", ""),
                    d.get("translated_text", ""),
                    1 if d.get("is_translated") else 0,
                    d.get("context_hint", ""),
                    d.get("tl_language", ""),
                    d.get("tl_identifier", ""),
                    int(d.get("tl_seq", 0) or 0),
                    d.get("tl_file", ""),
                    int(d.get("tl_block_occ", 0) or 0),
                    d.get("tl_block_type", ""),
                    d.get("tl_unit_key", ""),
                )
            )
            self._restore_binding('ui_texts', cur.lastrowid, d)
            ids.append(cur.lastrowid)
        self._remap_decisions('ui', items, ids)
        return ids

    # ========== 全量查询（绕分页的专用读取） ==========

    @_auto_reconnect
    def iter_translated_pairs(self, target_language: Optional[str] = None, *,
                              strict_layer: bool = False) -> list[tuple[str, str]]:
        """已翻译条目的 (原文, 译文) 对（对话 + UI，各按 id 序，严格限定活动目标层）。

        导出构建翻译字典与覆盖冲突检查共用：非目标层（如 `Chinese`）译文绝不流入活动层；
        若库内存在多层证据或 strict_layer=True，未定位空层也不静默视作目标层。
        """
        target_lang = (target_language or self.get_meta('tl_target_language') or 'chinese').strip() or 'chinese'
        strict_layer = strict_layer or self._has_multi_layer_evidence_conn(self._conn, target_lang)
        pairs = []
        for table in ('dialogues', 'ui_texts'):
            if strict_layer:
                rows = self._conn.execute(
                    f"SELECT original_text, translated_text FROM rendered_{table} "
                    "WHERE is_translated=1 AND translated_text != '' AND tl_language = ? ORDER BY id",
                    (target_lang,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    f"SELECT original_text, translated_text FROM rendered_{table} "
                    "WHERE is_translated=1 AND translated_text != '' "
                    "AND (COALESCE(tl_language, '') = '' OR tl_language = ?) ORDER BY id",
                    (target_lang,),
                ).fetchall()
            pairs.extend(
                (r["original_text"], r["translated_text"]) for r in rows)
        return pairs

    @_auto_reconnect
    def get_dialogue_original_texts(self) -> list[str]:
        """按原文统计项目词频，不加载译文、不渲染人名模板，空库返回空列表。"""
        return [row[0] for row in self._conn.execute('SELECT original_text FROM dialogues')]

    @_auto_reconnect
    def get_dialogues_by_character(self, variable: str) -> list[dict]:
        """某角色（speaker 变量名）的全部台词（人名翻译加载台词用，
        绕开分页拿全量）"""
        rows = self._conn.execute(
            "SELECT * FROM rendered_dialogues WHERE character=? ORDER BY id",
            (variable,)
        ).fetchall()
        return [self._row_to_dialogue_dict(row) for row in rows]

    @_auto_reconnect
    def sample_dialogue_texts(self, limit: int = 30000) -> str:
        """抽样对话文本用于风格分析（原 server 层 _sample_dialogue_text
        的自定义 SQL 下沉到本层，锁纪律由 @_auto_reconnect 保证）。

        每个 label 取前 3 句 + 随机 50 句，总量限 limit 字符。
        返回 "角色: 台词" 逐行拼接的文本；无对话返回空串。
        """
        import random
        rows = self._conn.execute(
            "SELECT label, character, original_text FROM rendered_dialogues "
            "WHERE length(original_text) > 5 ORDER BY file_path, line_number"
        ).fetchall()
        if not rows:
            return ""

        # 每个 label 前 3 句
        samples, seen_labels = [], set()
        for r in rows:
            label = r['label'] or ''
            if label not in seen_labels:
                seen_labels.add(label)
                label_rows = [x for x in rows if (x['label'] or '') == label][:3]
                samples.extend(label_rows)

        # 随机补 50 句
        pool = [r for r in rows if r not in samples]
        if pool:
            samples.extend(random.sample(pool, min(50, len(pool))))

        # 拼装，限 limit 字符
        lines, total = [], 0
        for r in samples:
            char = r['character'] or '旁白'
            line = f"{char}: {r['original_text']}"
            if total + len(line) > limit:
                break
            lines.append(line)
            total += len(line)
        return "\n".join(lines)
