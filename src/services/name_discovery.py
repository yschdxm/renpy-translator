"""疑似新名的处理记录与撤销。所有权和目标状态均由服务端校验。"""
from datetime import datetime, timezone
import json
import sqlite3
from contextlib import contextmanager
from services.name_matching.unicode_text import safe_casefold


def discovery_keys(conn: sqlite3.Connection, word: str) -> set[str]:
    """在调用方事务内只读查找等价的历史原键。旧库可能同时有多种组合形式，不能合并操作归属。"""
    norm = safe_casefold(word)
    if norm.isascii():
        # ASCII 姓名没有组合重音，沿用两张表的唯一索引。
        found = conn.execute('SELECT 1 FROM name_discovery_actions WHERE norm_word=? UNION ALL '
                             'SELECT 1 FROM name_discovery_dismissed WHERE norm_word=?', (norm, norm))
        return {norm} if found.fetchone() else set()
    keys = conn.execute('SELECT norm_word FROM name_discovery_actions UNION ALL '
                        'SELECT norm_word FROM name_discovery_dismissed')
    return {key for (key,) in keys if safe_casefold(key) == norm}


def history(db):
    with db._lock:
        return [dict(r) for r in db._conn.execute(
            "SELECT id,norm_word,word,kind,updated_at,snapshot<>'' AS created "
            "FROM name_discovery_actions ORDER BY id DESC")]


def processed_names(db, request):
    """名称处理属于项目，文本范围不影响记录。文本专用筛选条件不匹配名称。"""
    if (request.kind or request.confidence or request.reason_code or request.source_lang
            or request.action_scope or request.tl_language or request.result_keys is not None
            or request.status not in ('', 'discovery')):
        return []
    with db._lock:
        legacy = db.get_dismissed_discovery_words()
        records = history(db)
    seen = {r['norm_word'] for r in records}
    records.extend(r for r in legacy if r['norm_word'] not in seen)
    q = safe_casefold(request.search.strip())
    return [r for r in records if q in safe_casefold(r['norm_word'])]


def process(db, word, kind):
    now = datetime.now(timezone.utc).isoformat()
    norm = safe_casefold(word)
    snapshot = None
    candidate = False
    with _transaction(db, norm if kind != "add" else None) as conn:
        keys = discovery_keys(conn, word)
        old = None
        if len(keys) == 1:
            old = conn.execute("SELECT id,norm_word,word,kind,updated_at,snapshot<>'' AS created "
                               "FROM name_discovery_actions WHERE norm_word=?", tuple(keys)).fetchone()
        if keys and (not old or old['kind'] != kind):
            raise ValueError('此名称已经处理，请先在“疑似新名”的“已处理”中撤销')
        if kind == 'add':
            if old or any(safe_casefold(name or '') == norm
                          for (name,) in conn.execute('SELECT display_name FROM characters')):
                raise ValueError('同名角色已存在')
            cid = conn.execute("INSERT INTO characters(display_name,aliases,keep_original) VALUES (?,'[]',?)",
                               (word, int(db.get_meta('keep_new_names') == '1'))).lastrowid
            snapshot = dict(conn.execute('SELECT * FROM characters WHERE id=?', (cid,)).fetchone())
        elif kind == 'to-glossary':
            existing = next((r for r in conn.execute('SELECT en_term,source,cn_term FROM glossary')
                             if safe_casefold(r['en_term']) == norm), None)
            if existing is not None:
                candidate = existing['source'] == 'discovery' and not (existing['cn_term'] or '').strip()
            elif not old:
                # 用户已删除的候选不能因重试重新创建，更不能替换原操作的快照。
                candidate = True
                conn.execute("INSERT INTO glossary(en_term,cn_term,term_type,source,created_at,user_confirmed) "
                             "VALUES (?, '', 'other', 'discovery', ?, 0)", (word, now))
                snapshot = dict(conn.execute('SELECT * FROM glossary WHERE en_term=?', (word,)).fetchone())
        if old:
            return dict(ok=True, created=False, candidate=candidate, action=dict(old))
        if kind != 'add':
            conn.execute('INSERT INTO name_discovery_dismissed(norm_word,word,updated_at) '
                         'VALUES (?,?,?)', (norm, word, now))
        aid = conn.execute('INSERT INTO name_discovery_actions(norm_word,word,kind,updated_at,snapshot) '
                           'VALUES (?,?,?,?,?)', (norm, word, kind, now, json.dumps(snapshot) if snapshot else '')).lastrowid
        return dict(ok=True, created=bool(snapshot), candidate=candidate,
                    action=dict(id=aid, norm_word=norm, word=word, kind=kind, updated_at=now, created=bool(snapshot)))


def _remove_role(conn, snapshot):
    cid = snapshot['id']
    row = conn.execute('SELECT * FROM characters WHERE id=?', (cid,)).fetchone()
    if not row:
        return
    if dict(row) != snapshot:
        raise ValueError('角色资料已修改。请先在人名表中核对并恢复原资料，再撤销加入角色')
    for table in ('name_mention_policy', 'name_identity_member', 'name_surface_forms', 'character_name_sources'):
        if conn.execute(f'SELECT 1 FROM {table} WHERE character_id=? LIMIT 1', (cid,)).fetchone():
            raise ValueError('该角色已有策略、姓名写法或来源记录，无法自动删除')
    token = f'@@RTN{cid}@@'
    if conn.execute("""SELECT 1 FROM name_decision_rows d, json_each(d.current_snapshot, '$.positions') p
                    WHERE json_extract(p.value, '$.id')=? LIMIT 1""", (cid,)).fetchone():
        raise ValueError('已有文本使用该角色。请先撤销相关位置决定')
    if conn.execute("SELECT 1 FROM tl_layer_archive WHERE instr(row_json,?) OR instr(refs_json,?) LIMIT 1",
                    (token, token)).fetchone():
        raise ValueError('已归档的翻译层仍引用该角色，无法自动删除')
    for table in ('dialogues', 'ui_texts'):
        if conn.execute(f"""SELECT 1 FROM {table} WHERE instr(translated_template,?)
                            OR instr(ignored_binding,?) OR ((name_reviewed<>0 OR translated_template<>'') AND instr(original_template,?))
                            LIMIT 1""", (token, token, token)).fetchone():
            raise ValueError('已有文本使用该角色。请先在“已处理”中撤销相关关联或忽略')
    conn.execute('DELETE FROM characters WHERE id=?', (cid,))
    # 重扫生成的自动模板可以重建。保留人工确认、历史译文和其他角色的标记。
    for table, kind in (('dialogues', 'dialogue'), ('ui_texts', 'ui')):
        conn.execute(f"""UPDATE {table} SET original_template=name_source_ctx_row(
                         original_text,?,file_path,label,id) WHERE instr(original_template,?)""", (kind, token))


def undo(db, action_id):
    with _transaction(db, action_id) as conn:
        action = conn.execute('SELECT * FROM name_discovery_actions WHERE id=?', (action_id,)).fetchone()
        if not action:
            raise ValueError('此记录已变更，请刷新列表')
        snapshot = json.loads(action['snapshot']) if action['snapshot'] else None
        kept = False
        if action['kind'] == 'add':
            _remove_role(conn, snapshot)
        else:
            if snapshot:
                term = conn.execute('SELECT * FROM glossary WHERE en_term=?', (action['word'],)).fetchone()
                if term and dict(term) == snapshot:
                    conn.execute('DELETE FROM glossary WHERE en_term=?', (action['word'],))
                kept = bool(term and dict(term) != snapshot)
            if not conn.execute('DELETE FROM name_discovery_dismissed WHERE norm_word=? AND updated_at=?',
                                (action['norm_word'], action['updated_at'])).rowcount:
                raise ValueError('此名称的忽略状态已改变，请刷新列表')
        conn.execute('DELETE FROM name_discovery_actions WHERE id=?', (action_id,))
        return dict(ok=True, kept=kept)


def restore(db, word):
    """旧版只恢复提示的入口，不删除术语或角色。"""
    with _transaction(db, safe_casefold(word)) as conn:
        keys = discovery_keys(conn, word)
        # 若旧库已有重复操作，只恢复指定原键，其他记录仍可按各自的 ID 撤销。
        norm = next(iter(keys)) if len(keys) == 1 else word.casefold()
        if not conn.execute('DELETE FROM name_discovery_dismissed WHERE norm_word=?', (norm,)).rowcount:
            return False
        conn.execute("DELETE FROM name_discovery_actions WHERE norm_word=? AND kind!='add'", (norm,))
        return True


@contextmanager
def _transaction(db, target):
    """忽略状态只影响含该词的行。角色变更会影响全局匹配，交给常规失效逻辑。"""
    from services.name_snapshot import read_summary, patch_review_pages
    from services.name_review import classify

    with db._lock:
        with db.exclusive_transaction() as conn:
            if isinstance(target, int):
                row = conn.execute("SELECT norm_word FROM name_discovery_actions WHERE id=? AND kind!='add'",
                                   (target,)).fetchone()
                target = row[0] if row else None
            current = db._review_index
            if not target or not current or current[0] != db._review_stamp(True, True):
                yield conn
                return
            summary = read_summary(db)
            _, index, suggestions = current
            yield conn
            # 恢复时原发现列表里已经没有该词，必须从原文筛选。
            target = safe_casefold(target)
            touched = [r for r in index.values() if target in safe_casefold(r['original'])]
            if len(touched) > 512:
                return
            names = db.name_templates()
            if suggestions is None:
                suggestions = db._snapshot_suggestions(names, True)
            dismissed = {r['norm_word'] for r in db.get_dismissed_discovery_words()}
            cache = dict(conn.execute('SELECT fingerprint,result FROM name_review_cache'))
            changed = classify(names, db._review_rows(True, touched), cache, True,
                               {r['key']: r['context'] for r in touched}, suggestions,
                               dismissed_discovery=dismissed, policy_revision=db.get_name_policy_meta()['revision'])
            updated = index.copy()
            updated.update((r['key'], r) for r in changed)
            patch_review_pages(conn, index, updated, touched, summary)
            stamp = db._review_stamp(True, True)
        db._review_index = stamp, updated, suggestions
