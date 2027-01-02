"""内嵌文本仓库：embedded_candidates 表（AI 判断持久化）"""

import json
from collections import defaultdict, Counter
from datetime import datetime
from typing import Optional

from .base import _auto_reconnect


class EmbeddedRepo:
    """embedded_candidates 表"""

    @staticmethod
    def _embedded_key(d: dict) -> tuple:
        return (d.get("rel_file", ""), d.get("line", 0), d.get("raw", ""))

    @_auto_reconnect
    def merge_embedded_candidates(self, candidates: list, full_scan=False, *, progress=None) -> list:
        """把新扫描到的候选合并入库（按 rel_file+line+raw 判重），
        返回合并后的完整待评审列表（含已有 AI 判定与状态）。

        已存在项保留 ai_keep/ai_reason/status 与 id；新项以 pending 插入。
        status='marked' 的历史行匹配到直接跳过不返回——table 路径的
        已标记行源码未动（不写 _()），扫描每次都会重现它们，认不出
        就会当新候选重复插入、带着未决状态重新进入 AI 筛选。
        """
        rows = self._conn.execute(
            "SELECT * FROM embedded_candidates"
        ).fetchall()
        existing = {(r["rel_file"], r["line"], r["raw"]): dict(r) for r in rows}

        # Relocate only one-to-one matches. Repeated literals need a fresh decision.
        by_literal = defaultdict(list)
        for old in existing.values():
            by_literal[(old['rel_file'], old['raw'])].append(old)
        counts = Counter((c.rel_file, c.raw) for c in candidates) if full_scan else {}
        now = datetime.now().isoformat()
        result = []
        positions = defaultdict(set)
        primary = {}
        # 同一行同一字面量共享一条决定。只要一个位置要求原值就禁止整组改写。
        exact = {(c.rel_file, c.line, c.raw) for c in candidates if getattr(c, 'table_only', False)}
        with self._transaction():
            from services.transfer_progress import tracked
            for c in tracked(candidates, progress, '正在合并内嵌文本'):
                key = (c.rel_file, c.line, c.raw)
                table_only = key in exact
                if table_only:
                    c.table_only = True
                row = existing.get(key)
                context = getattr(c, 'context_hash', '')
                lit = (c.rel_file, c.raw)
                if (not row and context and counts.get(lit)==1 and len(by_literal[lit])==1
                        and by_literal[lit][0]['context_hash']==context):
                    row = by_literal[lit][0]
                    self._conn.execute('UPDATE embedded_candidates SET line=? WHERE id=?',
                                       (c.line,row['id']))
                if row:
                    positions[row['id']].add(c.col_start)
                    primary.setdefault(row['id'], c.col_start)
                if row and 'hint' in row and len(positions[row['id']]) == 1:
                    # Same literal can move from a UI label to a dictionary key.
                    moved_context = context and row['context_hash'] != context
                    changed = (row['kind'] != c.kind or row['hint'] != c.hint or moved_context
                               or row['table_only'] != table_only)
                    if moved_context:
                        self._conn.execute("UPDATE embedded_candidates SET context_hash=? WHERE id=?",
                                           (context, row['id']))
                    if changed or row['col_start'] != c.col_start or row['text'] != c.text:
                        self._conn.execute(
                            "UPDATE embedded_candidates SET kind=?,hint=?,confidence=?,"
                            "col_start=?,text=?,updated_at=?,table_only=? WHERE id=?",
                            (c.kind, c.hint, c.confidence, c.col_start, c.text, now, table_only, row['id']))
                    if changed and row['status'] not in ('marked','skipped','selected'):
                        self._conn.execute(
                            "UPDATE embedded_candidates SET ai_keep=-1,ai_reason='',"
                            "ai_danger=0,only_nondisplay=0,ai_evidence='',apply_path='',"
                            "ai_cache_tier='',ai_model_id='',ai_prompt_version='',"
                            "ai_algo_version='',ai_review_stage='',ai_reviewed_at='',"
                            "status='pending' WHERE id=?",
                            (row['id'],))
                        row.update(ai_keep=-1, ai_reason='', ai_danger=0, ai_evidence='',
                                   apply_path='', ai_cache_tier='', ai_model_id='',
                                   ai_prompt_version='', ai_algo_version='',
                                   ai_review_stage='', ai_reviewed_at='', status='pending')
                    if table_only and row['apply_path'] != 'table':
                        self._conn.execute("UPDATE embedded_candidates SET apply_path='table' WHERE id=?",
                                           (row['id'],))
                        row['apply_path'] = 'table'
                if row and row['status'] == 'marked':
                    continue  # 已标记（含 table 路径重现的）：不再返回
                if row:
                    result.append({
                        'id': row['id'], 'candidate': c,
                        'ai_keep': row['ai_keep'], 'ai_reason': row['ai_reason'],
                        'ai_danger': row['ai_danger'], 'status': row['status'],
                        'ai_evidence': row['ai_evidence'] or '',
                        'apply_path': row['apply_path'] or '',
                    })
                else:
                    cur = self._conn.execute(
                        """INSERT INTO embedded_candidates
                           (rel_file, line, col_start, raw, text, kind, hint,
                            confidence, ai_keep, ai_reason, status, updated_at, table_only, apply_path)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, -1, '', 'pending', ?, ?, ?)""",
                        (c.rel_file, c.line, c.col_start, c.raw, c.text,
                         c.kind, c.hint, c.confidence, now, table_only, 'table' if table_only else '')
                    )
                    new = {
                        'id': cur.lastrowid, 'candidate': c,
                        'ai_keep': -1, 'ai_reason': '', 'ai_danger': 0,
                        'status': 'pending', 'ai_evidence': '',
                        'apply_path': 'table' if table_only else '',
                    }
                    if context:
                        self._conn.execute("UPDATE embedded_candidates SET context_hash=? WHERE id=?",
                                           (context, new['id']))
                    result.append(new)
                    positions[new["id"]].add(c.col_start)
                    primary[new["id"]] = c.col_start
                    # 判重字典同步补插：同一行里同一字面量出现多次时
                    # （如 ("Back","Back")），扫描会产出两个同 key 候选，
                    # 不补插会让第二个被当新行重复插入
                    existing[key] = {
                        'id': new['id'], 'rel_file': c.rel_file,
                        'line': c.line, 'raw': c.raw,
                        'ai_keep': -1, 'ai_reason': '', 'ai_danger': 0,
                        'status': 'pending', 'ai_evidence': '',
                        'apply_path': new['apply_path'],
                    }
            if full_scan:
                self._conn.execute("UPDATE embedded_candidates SET present=0 WHERE status!='marked'")
                self._conn.executemany("UPDATE embedded_candidates SET present=1 WHERE id=?",
                                       [(i,) for i in positions])
            # The review has one decision, but every occurrence needs its own export edit.
            self._conn.executemany(
                "UPDATE embedded_candidates SET extra_columns=? WHERE id=? AND extra_columns!=?",
                [(v, rid, v) for rid, cols in positions.items()
                 for v in [json.dumps(sorted(cols - {primary[rid]}))]])
        return result

    @_auto_reconnect
    def update_embedded_ai(self, row_id: int, ai_keep, ai_reason: str,
                           ai_danger: bool = False, ai_evidence: str = '',
                           apply_path: str = '', stage: str = '', only_nondisplay: bool = False,
                           *, cache_tier: str = '', model_id: str = '',
                           prompt_version: str = '', algo_version: str = ''):
        """更新候选的 AI 判定与缓存元数据（ai_keep: 1/0/-1；ai_danger: 非显示风险标记）

        分开保存提取结论（ai_keep）、非显示风险（ai_danger/only_nondisplay）、
        应用方式（apply_path: table/wrap/fstring）及缓存等级/版本信息。
        stage 非空时同事务写 embedded_verdict_log 保留翻转历史与来源。
        """
        if ai_keep not in (None, -1, 0, 1):
            raise ValueError('无效的内嵌文本判定')
        keep_val = -1 if ai_keep is None else int(ai_keep)
        now = datetime.now().isoformat()
        with self._transaction():
            self._conn.execute(
                "UPDATE embedded_candidates SET ai_keep=?, ai_reason=?, "
                "ai_danger=?, ai_evidence=?, apply_path=CASE WHEN table_only THEN 'table' ELSE ? END, only_nondisplay=?, "
                "ai_cache_tier=?, ai_model_id=?, ai_prompt_version=?, "
                "ai_algo_version=?, ai_review_stage=?, ai_reviewed_at=?, updated_at=? "
                "WHERE id=?",
                (keep_val, ai_reason or '', 1 if ai_danger else 0,
                 ai_evidence or '', apply_path or '', int(only_nondisplay),
                 cache_tier or '', model_id or '', prompt_version or '',
                 algo_version or '', stage or '', now, now, row_id)
            )
            if stage:
                self._conn.execute(
                    "INSERT INTO embedded_verdict_log "
                    "(row_id, ai_keep, ai_reason, stage, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (row_id, keep_val, ai_reason or '', stage, now)
                )

    @_auto_reconnect
    def get_embedded_flip_history(self) -> list:
        """历史翻转过的行 id（verdict_log 中出现过不同 ai_keep 判定）"""
        rows = self._conn.execute(
            "SELECT row_id FROM embedded_verdict_log WHERE ai_keep IN (0,1) "
            "GROUP BY row_id HAVING COUNT(DISTINCT ai_keep) > 1"
        ).fetchall()
        return [r['row_id'] for r in rows]

    @_auto_reconnect
    def get_embedded_candidate(self, row_id: int) -> Optional[dict]:
        """按 id 取单条内嵌候选（refine 单句精判用）"""
        row = self._conn.execute(
            "SELECT * FROM embedded_candidates WHERE id=?", (row_id,)
        ).fetchone()
        return dict(row) if row else None

    @_auto_reconnect
    def update_embedded_apply_paths(self, paths: dict):
        """批量补写应用路径 {row_id: apply_path}（人工勾选未决行时）

        只更新 apply_path，不动 AI 判定/理由/审计日志——人工选择不是
        AI 判定。调用方保证只传原本 apply_path 为空的行。
        """
        if not paths:
            return
        now = datetime.now().isoformat()
        with self._transaction():
            self._conn.executemany(
                "UPDATE embedded_candidates SET apply_path=CASE WHEN table_only THEN 'table' ELSE ? END, updated_at=? "
                "WHERE id=?",
                [(p, now, rid) for rid, p in paths.items()])

    @_auto_reconnect
    def set_embedded_status(self, row_ids: list, status: str):
        """批量设置候选状态（pending/skipped/marked）"""
        if not row_ids:
            return
        now = datetime.now().isoformat()
        with self._transaction():
            self._conn.executemany(
                "UPDATE embedded_candidates SET status=?, updated_at=? WHERE id=?",
                [(status, now, rid) for rid in row_ids]
            )

    @_auto_reconnect
    def delete_embedded_stale(self, keep_ids: list):
        """清理已不存在于最新扫描的 pending/skipped 候选（源码已变化）"""
        if keep_ids:
            placeholders = ','.join('?' * len(keep_ids))
            self._conn.execute(
                f"DELETE FROM embedded_candidates WHERE status != 'marked' "
                f"AND id NOT IN ({placeholders})", keep_ids
            )
        self._conn.commit()

    @_auto_reconnect
    def get_marked_embedded(self, apply_path: str = None) -> list:
        """已标记且需在导出副本做源码变换的内嵌候选

        apply_path='table' 的行没有源码变换（条目活在 tl 翻译表里），
        必须排除。apply_path 参数可进一步收窄：
        - 'wrap'：仅 _() 包裹（导出 wrap 应用）
        - 'fstring'：仅 f-string 模板化改写（导出变换）
        - None（默认）：全部非 table（healer 定位/keep-list——wrap 与
          fstring 都是导出副本的源码变换消费方）
        """
        sql = ("SELECT id, rel_file, line, col_start, raw, text, kind, hint "
               "FROM embedded_candidates WHERE status = 'marked' "
               "AND (apply_path IS NULL OR apply_path != 'table')")
        if apply_path:
            sql = ("SELECT id, rel_file, line, col_start, raw, text, kind, hint "
                   "FROM embedded_candidates WHERE status = 'marked' "
                   "AND apply_path = ?")
            rows = self._conn.execute(sql, (apply_path,)).fetchall()
        else:
            rows = self._conn.execute(sql).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def embedded_extra_columns(self, path):
        return {r['id']: json.loads(r['extra_columns']) for r in self._conn.execute(
            "SELECT id,extra_columns FROM embedded_candidates WHERE status='marked' "
            "AND apply_path=? AND extra_columns!='[]'", (path,))}

    @_auto_reconnect
    def get_all_marked_embedded(self) -> list:
        """全部已标记候选（table + wrap 两条路径）

        strings 表与 _() 共用 old/new 存储，wrap 行的译文条目同样
        走 zz 表合成——regen_embedded_table 按全部 marked 行重写。
        """
        rows = self._conn.execute(
            "SELECT id, rel_file, line, col_start, raw, text, kind, hint "
            "FROM embedded_candidates WHERE status = 'marked'"
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def get_table_marked_embedded(self) -> list:
        """已标记且走 strings 表路径的内嵌候选（兼容保留；
        regen 用 get_all_marked_embedded 覆盖 wrap 行）"""
        rows = self._conn.execute(
            "SELECT id, rel_file, line, col_start, raw, text, kind, hint, table_only "
            "FROM embedded_candidates WHERE status = 'marked' "
            "AND apply_path = 'table'"
        ).fetchall()
        return [dict(r) for r in rows]

    @_auto_reconnect
    def update_embedded_position(self, row_id: int, line: int, col_start: int):
        """版本更新重定位后写回新坐标（保持 unwrap/导出校验定位有效）"""
        self._conn.execute(
            "UPDATE embedded_candidates SET line=?, col_start=?, updated_at=? "
            "WHERE id=?",
            (line, col_start, datetime.now().isoformat(), row_id)
        )
        self._conn.commit()


    @_auto_reconnect
    def embedded_review(self, tab='', search='', kind='', page=1, all_rows=False, result_keys=None, selection=False, processed=''):
        # Persisted choices are independent of AI verdicts.
        # ai_keep=0 (建议跳过) always goes to 'drop' (skipping is non-destructive);
        # 'risk' guards positive/undecided items with non-display danger against bulk keep.
        sql = '''SELECT *, CASE
            WHEN status IN ('marked','skipped') THEN 'done'
            WHEN status='selected' THEN 'selected'
            WHEN ai_keep=0 THEN 'drop'
            WHEN ai_danger=1 OR ai_reason LIKE '⚠%' THEN 'risk'
            WHEN ai_keep=1 THEN 'keep'
            ELSE 'check' END AS bucket FROM embedded_candidates WHERE present=1'''
        args = []
        if processed and tab == 'done':
            sql += " AND (status NOT IN ('marked','skipped') OR status=?)"
            args.append(processed)
        if result_keys is not None:
            sql += ' AND id IN (SELECT CAST(value AS INTEGER) FROM json_each(?))'
            args.append(json.dumps(result_keys))
        if kind:
            sql += ' AND kind=?'
            args.append(kind)
        if search.strip():
            sql += ' AND (instr(lower(text),lower(?)) OR instr(lower(rel_file),lower(?)) OR instr(lower(hint),lower(?)))'
            args.extend([search.strip()]*3)
        counts = dict(self._conn.execute(
            f'SELECT bucket,count(*) FROM ({sql}) GROUP BY bucket', args))
        if all_rows and not tab:
            return [dict(r) for r in self._conn.execute(sql + ' ORDER BY id', args)]
        tab = tab or next((t for t in ('keep','check','risk','selected','drop','done')
                           if counts.get(t)), 'keep')
        page = max(1, min(page, (counts.get(tab,0)+29)//30))
        query = f'SELECT * FROM ({sql}) WHERE bucket=? ORDER BY id'
        args.append(tab)
        chosen = []
        if selection:
            chosen = [str(r[0]) for r in self._conn.execute(
                f'SELECT id FROM ({sql}) WHERE bucket=?', args)]
        if not all_rows:
            query += ' LIMIT 30 OFFSET ?'
            args.append((page-1)*30)
        rows = [dict(r) for r in self._conn.execute(query, args)]
        if all_rows:
            return rows
        selected, risk = self._conn.execute('''SELECT count(*),sum(ai_danger)
            FROM embedded_candidates WHERE present=1 AND status='selected' ''').fetchone()
        return dict(rows=rows, chosen=chosen, counts=counts, tab=tab, page=page, selected=selected, risk=risk or 0)


    @_auto_reconnect
    def decide_embedded(self, targets, status):
        rows = targets()
        if any(r['status']=='marked' for r in rows):
            raise ValueError('已提取条目需先撤销提取')
        self.set_embedded_status([r['id'] for r in rows], status)
        return {'updated': len(rows)}


    @_auto_reconnect
    def undo_embedded(self, targets, rebuild, progress=None):
        # Keep the project lock until the single rebuild has succeeded.
        rows = targets()
        if not rows or any(r['status'] not in ('marked','skipped') for r in rows):
            raise ValueError('请选择已处理的条目')
        from services.transfer_progress import tracked
        marked = sum(r['status'] == 'marked' for r in rows)
        with self._transaction():
            self._conn.executemany(
                "UPDATE embedded_candidates SET status='pending',updated_at=? WHERE id=?",
                ((datetime.now().isoformat(), r['id']) for r in tracked(rows, progress, '正在撤销内嵌文本处理')))
            if marked:
                rebuild()
        return {'updated': len(rows), 'marked': marked}
