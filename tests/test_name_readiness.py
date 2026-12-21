"""人名数据统一准备服务与并发协调器全矩阵回归测试（M01–M10）。

使用最小合成剧本与历史 v2 表结构夹具，零模型调用，绝不依赖私人游戏资源。
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import threading
import time

import pytest

from database import ProjectDatabase
from services.name_policy import (
    apply_policy_changes,
    apply_policy_undo,
    apply_ruleset_revert,
    build_role_report,
    preview_policy_changes,
    preview_policy_undo,
    preview_ruleset_revert,
)
from services.name_readiness import (
    NamePreparationCoordinator,
    check_name_readiness_fast,
    ensure_name_data,
)
from services.name_review import classify, group


def _create_legacy_v2_db(
    db_path: Path,
    *,
    ruleset: str = 'v2',
    revision: int = 1,
    include_history_rows: list[tuple] | None = None,
    with_spanish_corpus: bool = True,
) -> Path:
    """构造一个真实的历史 v2 项目库（无新三表、无 ruleset_origin 列、ruleset=v2）。"""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(f"""
            CREATE TABLE project_meta (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE name_review_cache (fingerprint TEXT PRIMARY KEY, result TEXT NOT NULL);
            CREATE TABLE name_mention_policy (
                character_id INTEGER PRIMARY KEY,
                mode TEXT NOT NULL DEFAULT 'auto',
                identity_snapshot TEXT NOT NULL DEFAULT '{{}}',
                updated_at TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE name_identity_member (
                character_id INTEGER PRIMARY KEY,
                primary_id INTEGER NOT NULL,
                identity_snapshot TEXT NOT NULL DEFAULT '{{}}',
                updated_at TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE name_identity_distinct (
                display_name TEXT PRIMARY KEY,
                member_signature TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE name_policy_meta (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                revision INTEGER NOT NULL DEFAULT 1,
                ruleset TEXT NOT NULL DEFAULT 'v2',
                updated_at TEXT NOT NULL DEFAULT ''
            );
            INSERT INTO name_policy_meta (id, revision, ruleset, updated_at)
            VALUES (1, {int(revision)}, '{ruleset}', '2026-01-01T00:00:00+00:00');
            CREATE TABLE name_policy_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                revision INTEGER NOT NULL,
                action TEXT NOT NULL DEFAULT '',
                summary TEXT NOT NULL DEFAULT '',
                before_snapshot TEXT NOT NULL DEFAULT '{{}}',
                after_snapshot TEXT NOT NULL DEFAULT '{{}}',
                char_snapshot TEXT NOT NULL DEFAULT '{{}}',
                created_at TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE name_discovery_dismissed (
                norm_word TEXT PRIMARY KEY,
                word TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE dialogues (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_path TEXT NOT NULL DEFAULT '',
                line_number INTEGER DEFAULT 0,
                label TEXT DEFAULT '',
                character TEXT DEFAULT '',
                original_text TEXT NOT NULL,
                translated_text TEXT DEFAULT '',
                is_translated INTEGER DEFAULT 0,
                original_template TEXT DEFAULT '',
                translated_template TEXT DEFAULT '',
                name_reviewed INTEGER NOT NULL DEFAULT 0,
                ignored_binding TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE ui_texts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_path TEXT NOT NULL DEFAULT '',
                line_number INTEGER DEFAULT 0,
                label TEXT DEFAULT '',
                original_text TEXT NOT NULL,
                translated_text TEXT DEFAULT '',
                is_translated INTEGER DEFAULT 0,
                context_hint TEXT DEFAULT '',
                original_template TEXT DEFAULT '',
                translated_template TEXT DEFAULT '',
                name_reviewed INTEGER NOT NULL DEFAULT 0,
                ignored_binding TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE characters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                variable TEXT DEFAULT '',
                display_name TEXT NOT NULL,
                cn_name TEXT DEFAULT '',
                lines_count INTEGER DEFAULT 0,
                profile_json TEXT DEFAULT '',
                is_placeholder INTEGER DEFAULT 0,
                created_at TEXT DEFAULT '',
                is_dynamic INTEGER DEFAULT 0,
                aliases TEXT DEFAULT '[]',
                keep_original INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE glossary (
                en_term TEXT PRIMARY KEY,
                cn_term TEXT DEFAULT '',
                term_type TEXT DEFAULT 'other',
                source TEXT DEFAULT '',
                created_at TEXT DEFAULT '',
                user_confirmed INTEGER NOT NULL DEFAULT 0
            );
        """)
        conn.executemany(
            "INSERT INTO characters (id, variable, display_name, cn_name, is_dynamic, aliases, keep_original, profile_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (1, 'jk', 'Jack', '杰克', 0, '[]', 0, '{"role":"hero"}'),
                (2, 'hm', 'Hombre', '男人', 0, '[]', 0, ''),
                (3, 'er', 'Erik', '埃里克', 1, '[]', 0, ''),
                (4, 'erg', 'Erik', '埃里克', 1, '[]', 0, ''),
                (5, 'kp', 'Keeper', '', 0, '[]', 1, ''),
            ],
        )
        if with_spanish_corpus:
            es_lines = [
                ('script.rpy', 10, 'intro', 'jk', '¡Hola! ¿Cómo estás hoy? La calle está muy tranquila por aquí.', '', 0, '', '', 0),
                ('script.rpy', 11, 'intro', 'jk', 'Hombre, pero si es Jack. ¡Qué alegría verte por aquí!', '', 0, '', '', 0),
                ('script.rpy', 12, 'intro', 'er', 'Erik siempre nos ayuda cuando tenemos problemas en la ciudad.', '', 0, '', '', 0),
                ('script.rpy', 13, 'intro', 'jk', '¿Por qué no vamos todos juntos para hablar con nuestra familia?', '', 0, '', '', 0),
                ('script.rpy', 14, 'intro', 'jk', 'Porque tengo muchas ganas de volver a la casa también.', '', 0, '', '', 0),
                ('script.rpy', 15, 'intro', 'jk', 'Jack llegó ayer.', '@@RTN1@@昨天到了。', 1, '@@RTN1@@ llegó ayer.', '@@RTN1@@昨天到了。', 1),
                ('script.rpy', 16, 'intro', 'jk', 'Hombre en el bosque.', '森林里的男人。', 1, '', '', -1),
            ]
            conn.executemany(
                "INSERT INTO dialogues (file_path, line_number, label, character, original_text, translated_text, is_translated, original_template, translated_template, name_reviewed) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                es_lines,
            )
            conn.execute(
                "INSERT INTO glossary (en_term, cn_term, term_type, source, user_confirmed) VALUES (?, ?, ?, ?, ?)",
                ('Solaria', '索拉利亚', 'place', 'manual', 1),
            )
        if include_history_rows:
            conn.executemany(
                "INSERT INTO name_policy_history (revision, action, summary, before_snapshot, after_snapshot, char_snapshot, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                include_history_rows,
            )
        conn.commit()
    finally:
        conn.close()
    return db_path


def _write_spanish_game_scripts(game_dir: Path, *, player_input: bool = False):
    scripts = game_dir / 'game'
    scripts.mkdir(parents=True, exist_ok=True)
    extra = '    $ Erik_name = renpy.input("Name?")\n' if player_input else ''
    (scripts / 'chars.rpy').write_text(
        'default Erik_name = "???"\n'
        'define jk = Character("Jack")\n'
        'define hm = Character("Hombre")\n'
        'define er = Character("Erik_name", dynamic=True)\n'
        'define erg = Character("Erik_name", dynamic=True)\n'
        'label reveal:\n'
        '    $ Erik_name = "Erik"\n'
        + extra,
        encoding='utf-8',
    )


def test_m01_legacy_v2_auto_upgrade_and_dynamic_backfill(tmp_path):
    """M01：历史 v2 无三张来源表，经 ensure_name_data 自动升级 v3、识别西语并补齐 Erik_name 动态来源。"""
    proj_dir = tmp_path / 'proj_m01'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    res = ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game')
    assert res['state'] == 'ready'
    assert res['generation'] == 1
    assert res['ruleset'] == 'v3'
    assert res['ruleset_origin'] == 'default'
    assert res['auto_upgraded'] is True
    assert set(res['changed_components']) >= {'characters', 'language', 'ruleset'}

    db = ProjectDatabase(str(db_path))
    try:
        meta = db.get_name_policy_meta()
        assert meta['ruleset'] == 'v3'
        assert meta['ruleset_origin'] == 'default'
        # 系统升级写入独立规则事件表，不污染 name_policy_history
        events = db.get_name_ruleset_events()
        assert len(events) == 1
        assert events[0]['trigger'] == 'auto_upgrade'
        assert events[0]['before_ruleset'] == 'v2'
        assert events[0]['after_ruleset'] == 'v3'
        assert db.get_name_policy_history() == []

        # 语言已保存为西语，动态来源已补齐且 Erik 归入 shared_dynamic_name_ref
        cfg = db.build_language_config()
        assert cfg.project_language == 'es'
        sources = db.get_character_name_sources()
        assert sources['er']['name_source_var'] == 'Erik_name'
        assert sources['erg']['name_source_var'] == 'Erik_name'
        assert sources['er']['player_input_state'] == 'false'

        names = db.name_templates()
        an_jack = names.analyze('Hombre, pero si es Jack.')
        assert an_jack['source_template'] == 'Hombre, pero si es @@RTN1@@.'
        an_erik = names.analyze('Erik siempre nos ayuda.')
        assert an_erik['unresolved_spans'][0]['reason_code'] == 'shared_dynamic_name_ref'
    finally:
        db.close()


def test_m02_empty_new_tables_rescan_and_idempotency(tmp_path):
    """M02：新表已建但为空，直接强制重扫自动补齐；再次重扫不改 generation、revision 与历史。"""
    proj_dir = tmp_path / 'proj_m02'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    # 先 connect 一次让新表建出来但保持空
    db = ProjectDatabase(str(db_path))
    db.connect()
    assert db.get_source_language_profiles() == []
    assert db.get_character_name_sources() == {}
    db.close()

    res1 = ensure_name_data(db_path, 'rescan', game_work_dir=proj_dir / 'game', force_verify=True)
    assert res1['state'] == 'ready'
    assert res1['generation'] == 1

    db = ProjectDatabase(str(db_path))
    try:
        rev_before = db.get_name_policy_meta()['revision']
        ev_before = len(db.get_name_ruleset_events())
    finally:
        db.close()

    # 再次强制重扫：无任何文件/数据变化 → generation、revision、事件数均不变
    res2 = ensure_name_data(db_path, 'rescan', game_work_dir=proj_dir / 'game', force_verify=True)
    assert res2['generation'] == res1['generation'] == 1
    assert res2['changed_components'] == []
    assert res2['template_diffs_applied'] == 0

    db = ProjectDatabase(str(db_path))
    try:
        assert db.get_name_policy_meta()['revision'] == rev_before
        assert len(db.get_name_ruleset_events()) == ev_before
    finally:
        db.close()


def test_m03_explicit_v2_legacy_locked_lang_und_and_legacy_unknown_preserved(tmp_path):
    """M03：显式 v2、legacy、锁定语言、手动 und、缺失历史痕迹全部严格保留。"""
    # 1) 历史中明确切过 ruleset → v2：自动推断为 user 并保留 v2
    p1 = tmp_path / 'explicit_v2'
    hist = [(
        2, 'apply', '切换规则版本为 v2',
        json.dumps({'ruleset': 'v3', 'policies': [], 'identities': [], 'distinct': [], 'surface_forms': []}),
        json.dumps({'ruleset': 'v2', 'policies': [], 'identities': [], 'distinct': [], 'surface_forms': []}),
        '{}', '2026-01-02T00:00:00+00:00',
    )]
    db1_path = _create_legacy_v2_db(p1 / 'project.db', ruleset='v2', revision=2, include_history_rows=hist)
    _write_spanish_game_scripts(p1 / 'game')
    res1 = ensure_name_data(db1_path, 'open', game_work_dir=p1 / 'game')
    assert res1['ruleset'] == 'v2'
    assert res1['ruleset_origin'] == 'user'
    assert res1['auto_upgraded'] is False

    # 2) legacy 规则：永远保留并标为 user
    p2 = tmp_path / 'explicit_legacy'
    db2_path = _create_legacy_v2_db(p2 / 'project.db', ruleset='legacy', revision=1)
    _write_spanish_game_scripts(p2 / 'game')
    res2 = ensure_name_data(db2_path, 'open', game_work_dir=p2 / 'game')
    assert res2['ruleset'] == 'legacy'
    assert res2['ruleset_origin'] == 'user'

    # 3) 历史缺失但 revision > 1：记 legacy_unknown，保留 v2 并提供差异提示
    p3 = tmp_path / 'unknown_hist'
    db3_path = _create_legacy_v2_db(p3 / 'project.db', ruleset='v2', revision=5, include_history_rows=None)
    _write_spanish_game_scripts(p3 / 'game')
    res3 = ensure_name_data(db3_path, 'open', game_work_dir=p3 / 'game')
    assert res3['ruleset'] == 'v2'
    assert res3['ruleset_origin'] == 'legacy_unknown'
    assert any(i['code'] == 'ruleset_legacy_unknown' for i in res3['issues'])

    # 4) 手动 und 与文件覆盖在强制重扫后完整保留，检测建议独立保存在 detected_lang
    p4 = tmp_path / 'locked_und'
    db4_path = _create_legacy_v2_db(p4 / 'project.db', ruleset='v3', revision=1)
    _write_spanish_game_scripts(p4 / 'game')
    db4 = ProjectDatabase(str(db4_path))
    db4.set_source_language_profile('project', '', mode='und', detected_lang='und', override_lang='')
    db4.set_source_language_profile('file', 'script.rpy', mode='locked', detected_lang='fr', override_lang='fr')
    db4.close()

    ensure_name_data(db4_path, 'rescan', game_work_dir=p4 / 'game', force_verify=True)
    db4 = ProjectDatabase(str(db4_path))
    try:
        cfg4 = db4.build_language_config()
        assert cfg4.mode == 'und'
        assert cfg4.project_language == 'und'
        assert cfg4.file_overrides.get('script.rpy') == 'fr'
        profs = {(p['scope_type'], p['scope_key']): p for p in db4.get_source_language_profiles()}
        # 检测建议仍写入 detected_lang='es'，但不覆盖用户 mode='und'
        assert profs[('project', '')]['detected_lang'] == 'es'
        assert profs[('project', '')]['mode'] == 'und'
    finally:
        db4.close()


@pytest.mark.parametrize('revision,summary,origin,expected', [
    (2, '切换规则版本为 v2', 'user', 'v2'),
    (4, '设置角色策略', 'legacy_unknown', 'v2'),
    (2, '设置角色策略', 'default', 'v3'),
])
def test_upgrade_requires_complete_history_and_no_explicit_choice(tmp_path, revision, summary, origin, expected):
    snapshot = json.dumps({'ruleset': 'v2'})
    history = [(revision, 'apply', summary, snapshot, snapshot, '{}', '2026-01-02')]
    path = _create_legacy_v2_db(tmp_path / 'project.db', revision=revision, include_history_rows=history)
    result = ensure_name_data(path, 'open')
    assert (result['ruleset_origin'], result['ruleset']) == (origin, expected)


def test_m04_empty_project_missing_source_and_recovery(tmp_path):
    """M04：合法零角色/空项目不反复重建；缺源码保留旧证据并标 partial；恢复源码后自动补齐。"""
    # 1) 合法空项目
    empty_dir = tmp_path / 'empty_proj'
    (empty_dir / 'game' / 'game').mkdir(parents=True)
    db_empty = ProjectDatabase(str(empty_dir / 'project.db'))
    db_empty.connect()
    db_empty.close()

    r1 = ensure_name_data(empty_dir / 'project.db', 'create', game_work_dir=empty_dir / 'game')
    assert r1['generation'] == 1
    assert any(i['code'] == 'language_no_corpus' for i in r1['issues'])
    r2 = ensure_name_data(empty_dir / 'project.db', 'open', game_work_dir=empty_dir / 'game')
    assert r2['generation'] == 1
    assert r2['stats'].get('fast_path') is True

    # 2) 先准备完，再移走源码目录 → 标 partial 但绝不删除已有 character_name_sources；恢复后回到 ready
    p_rec = tmp_path / 'recover_proj'
    db_path = _create_legacy_v2_db(p_rec / 'project.db')
    _write_spanish_game_scripts(p_rec / 'game')
    ensure_name_data(db_path, 'open', game_work_dir=p_rec / 'game')

    backup_game = tmp_path / 'backup_game'
    shutil.move(str(p_rec / 'game'), str(backup_game))
    res_missing = ensure_name_data(db_path, 'rescan', game_work_dir=p_rec / 'game', force_verify=True)
    assert res_missing['state'] == 'partial'
    assert any(i['code'] == 'source_dir_missing' for i in res_missing['issues'])
    db_chk = ProjectDatabase(str(db_path))
    try:
        assert 'er' in db_chk.get_character_name_sources()
    finally:
        db_chk.close()

    shutil.move(str(backup_game), str(p_rec / 'game'))
    res_ok = ensure_name_data(db_path, 'open', game_work_dir=p_rec / 'game')
    assert res_ok['state'] == 'ready'


def test_empty_script_tree_retains_sources_until_recovery(tmp_path):
    path = _create_legacy_v2_db(tmp_path / 'project.db')
    game = tmp_path / 'game'
    _write_spanish_game_scripts(game)
    ensure_name_data(path, 'open', game_work_dir=game)
    script = game / 'game' / 'chars.rpy'
    script.rename(script.with_suffix('.bak'))
    result = ensure_name_data(path, 'rescan', force_verify=True, game_work_dir=game)
    assert result['state'] == 'partial'
    db = ProjectDatabase(str(path))
    try:
        source = db.get_character_name_sources()['er']
        assert source['name_source_var'] == 'Erik_name'
        assert source['parse_completeness'] == 'partial'
        assert check_name_readiness_fast(db, game_work_dir=game)['needs_prepare']
        script.with_suffix('.bak').rename(script)
        assert ensure_name_data(db, 'open', game_work_dir=game)['state'] == 'ready'
        assert db.get_character_name_sources()['er']['parse_completeness'] == 'complete'
    finally:
        db.close()


def test_source_replaced_before_commit_recalculates(tmp_path):
    path = _create_legacy_v2_db(tmp_path / 'project.db')
    game = tmp_path / 'game'
    _write_spanish_game_scripts(game)
    def replace_source():
        if not getattr(replace_source, 'done', False):
            replace_source.done = True
            _write_spanish_game_scripts(game, player_input=True)
    result = ensure_name_data(path, 'open', game_work_dir=game, inject_before_commit=replace_source)
    assert result['generation'] == 1
    db = ProjectDatabase(str(path))
    try:
        assert db.get_character_name_sources()['er']['has_player_input']
    finally:
        db.close()


def test_m06_m07_protected_fields_zero_diff_and_crash_rollback(tmp_path):
    """M06 & M07：受保护字段前后逐行摘要差异为零；提交前异常整批回滚无半写，下次打开自动恢复。"""
    proj_dir = tmp_path / 'proj_m07'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    def _protected_digest(path: Path) -> str:
        c = sqlite3.connect(str(path))
        try:
            dlgs = c.execute(
                "SELECT id, original_text, translated_text, is_translated, original_template, translated_template, name_reviewed "
                "FROM dialogues WHERE translated_template != '' OR name_reviewed != 0 ORDER BY id"
            ).fetchall()
            chars = c.execute(
                "SELECT id, variable, display_name, cn_name, keep_original, profile_json FROM characters ORDER BY id"
            ).fetchall()
            gloss = c.execute(
                "SELECT en_term, cn_term, term_type, source, user_confirmed FROM glossary ORDER BY en_term"
            ).fetchall()
            return hashlib.sha256(json.dumps([dlgs, chars, gloss], ensure_ascii=False).encode()).hexdigest()
        finally:
            c.close()

    before_sig = _protected_digest(db_path)

    # M06：提交前注入故障（模拟磁盘满/崩溃），验证无半写且规则仍为原 v2
    def _boom():
        raise OSError('simulated disk full')

    with pytest.raises(OSError, match='disk full'):
        ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game', inject_before_commit=_boom)

    db_after_fail = ProjectDatabase(str(db_path))
    try:
        assert db_after_fail.get_name_policy_meta()['ruleset'] == 'v2'
        assert db_after_fail.get_name_data_state()['status'] == 'failed'
        assert db_after_fail.get_name_data_state()['generation'] == 0
    finally:
        db_after_fail.close()

    # 下次打开自动恢复成功
    res = ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game')
    assert res['state'] == 'ready'
    assert res['generation'] == 1
    assert _protected_digest(db_path) == before_sig


def test_m08_auto_upgrade_ruleset_revert_and_role_undo_isolated(tmp_path):
    """M08：自动升级后编辑角色 → 回退规则并锁定 → 撤销角色编辑；两类操作互不覆盖，下次打开不再重升。"""
    proj_dir = tmp_path / 'proj_m08'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    # 1) 自动升级 v2 → v3
    res = ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game')
    assert res['ruleset'] == 'v3'
    assert res['auto_upgraded'] is True

    db = ProjectDatabase(str(db_path))
    try:
        # 2) 用户编辑角色策略（Hombre → speaker_only）
        ops = [{'op': 'set_policy', 'character_id': 2, 'mode': 'speaker_only'}]
        pv = preview_policy_changes(db, ops)
        apply_policy_changes(db, ops, pv['digest'])
        assert db.name_templates().policy_modes.get('2') == 'speaker_only'

        # 3) 用户回退规则版本（v3 → v2 并锁定为 user）
        rpv = preview_ruleset_revert(db)
        assert rpv['can_apply'] is True
        assert rpv['after_ruleset'] == 'v2'
        apply_ruleset_revert(db, rpv['event_id'], rpv['digest'])
        meta = db.get_name_policy_meta()
        assert meta['ruleset'] == 'v2'
        assert meta['ruleset_origin'] == 'user'
        # 角色策略未被规则回退覆盖！
        assert db.name_templates().policy_modes.get('2') == 'speaker_only'

        # 4) 用户撤销角色策略编辑 → Hombre 回到 auto，但锁定的 v2 规则绝不被改回 v3！
        upv = preview_policy_undo(db)
        assert upv['can_apply'] is True
        apply_policy_undo(db, upv['history_id'], upv['digest'])
        assert db.name_templates().policy_modes.get('2') is None
        assert db.get_name_policy_meta()['ruleset'] == 'v2'
        assert db.get_name_policy_meta()['ruleset_origin'] == 'user'

        # 5) 历史混合快照测试：旧记录同时含 ruleset 变更与角色变更，普通撤销只撤销角色部分
        db._conn.execute(
            "INSERT INTO name_policy_history (revision, action, summary, before_snapshot, after_snapshot, char_snapshot, created_at) "
            "VALUES (?, 'apply', '旧混合变更', ?, ?, '{}', '2026-01-03T00:00:00+00:00')",
            (
                99,
                json.dumps({'ruleset': 'legacy', 'policies': [{'character_id': 1, 'mode': 'proper', 'identity_snapshot': '{}', 'updated_at': ''}], 'identities': [], 'distinct': [], 'surface_forms': []}),
                json.dumps({'ruleset': 'v3', 'policies': [], 'identities': [], 'distinct': [], 'surface_forms': []}),
            ),
        )
        db._conn.commit()
        upv_mix = preview_policy_undo(db)
        assert upv_mix['can_apply'] is True
        apply_policy_undo(db, upv_mix['history_id'], upv_mix['digest'])
        assert db.name_templates().policy_modes.get('1') == 'proper'
        assert db.get_name_policy_meta()['ruleset'] == 'v2'
    finally:
        db.close()

    # 6) 下次打开项目，已锁定的 v2 绝不会被再次自动升级
    res_again = ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game')
    assert res_again['ruleset'] == 'v2'
    assert res_again['ruleset_origin'] == 'user'
    assert res_again['auto_upgraded'] is False


def test_m05_m09_coordinator_coalescing_upgrade_multi_project_and_handle_release(tmp_path):
    """M05 & M09：两项目并行互不拒绝、同项目复用任务与强度升级、排空后可移动项目目录（释放 Windows 句柄）。"""
    p1 = tmp_path / 'proj_a'
    p2 = tmp_path / 'proj_b'
    db1 = _create_legacy_v2_db(p1 / 'project.db')
    db2 = _create_legacy_v2_db(p2 / 'project.db')
    _write_spanish_game_scripts(p1 / 'game')
    _write_spanish_game_scripts(p2 / 'game')

    coord = NamePreparationCoordinator(max_workers=2)
    try:
        t1 = coord.request(db1, game_work_dir=p1 / 'game', trigger='open', force_verify=False, subscriber='ui')
        t2 = coord.request(db2, game_work_dir=p2 / 'game', trigger='open', force_verify=False, subscriber='ui')
        # 不同项目独立任务，互不拒绝
        assert t1['job_id'] != t2['job_id']
        assert t1['reused'] is False
        assert t2['reused'] is False

        # 同项目同时请求强制核验：若仍在运行则复用并升级，否则新开一轮；最终都以 ready 结束
        t1_b = coord.request(db1, game_work_dir=p1 / 'game', trigger='rescan', force_verify=True, subscriber='sched:1')
        res1 = t1['future'].result(timeout=15)
        res1_b = t1_b['future'].result(timeout=15)
        res2 = t2['future'].result(timeout=15)
        assert res1['state'] == 'ready'
        assert res1_b['state'] == 'ready'
        assert res2['state'] == 'ready'

        # 排空后移动整个项目目录（验证 Windows 下无残留 SQLite 句柄）
        assert coord.drain_project(db1, timeout=10) is True
        moved = tmp_path / 'proj_a_moved'
        p1.rename(moved)
        assert (moved / 'project.db').is_file()
    finally:
        coord.shutdown()


def test_m10_external_commit_retry_and_zero_template_updates_on_noop(tmp_path):
    """M10：外部连接提交导致快照冲突时自动重算不丢新编辑；无变化重扫零模板写入。"""
    proj_dir = tmp_path / 'proj_m10'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    injected = {'done': False}

    def _concurrent_external_edit():
        if injected['done']:
            return
        injected['done'] = True
        ext = ProjectDatabase(str(db_path))
        ext.connect()
        try:
            # 外部连接修改了某条对话原文并提交
            ext._conn.execute(
                "UPDATE dialogues SET original_text=? WHERE id=2",
                ('Hombre, pero si es Jack otra vez.',),
            )
            ext._conn.commit()
        finally:
            ext.close()

    res = ensure_name_data(
        db_path, 'open', game_work_dir=proj_dir / 'game',
        inject_before_commit=_concurrent_external_edit,
    )
    assert injected['done'] is True
    assert res['state'] == 'ready'
    assert res['generation'] == 1

    # 确认外部编辑未被旧快照覆盖，且新原文得到了正确模板
    db = ProjectDatabase(str(db_path))
    db.connect()
    try:
        row2 = db._conn.execute(
            "SELECT original_text, original_template FROM dialogues WHERE id=2"
        ).fetchone()
        assert row2['original_text'] == 'Hombre, pero si es Jack otra vez.'
        assert row2['original_template'] == 'Hombre, pero si es @@RTN1@@ otra vez.'
    finally:
        db.close()

    # 无变化重扫：零模板写入、generation 不变
    res_noop = ensure_name_data(db_path, 'rescan', game_work_dir=proj_dir / 'game', force_verify=True)
    assert res_noop['template_diffs_applied'] == 0
    assert res_noop['generation'] == 1


def test_m02_open_rescan_open_idempotent_and_same_size_same_mtime_detected(tmp_path):
    """回归 #1：open -> rescan -> open 严格幂等；同大小同 mtime 替换源码在 force_verify=True 下必须检出。"""
    import os
    proj_dir = tmp_path / 'proj_stat_content'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    r_open1 = ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game', force_verify=False)
    assert r_open1['generation'] == 1
    r_rescan = ensure_name_data(db_path, 'rescan', game_work_dir=proj_dir / 'game', force_verify=True)
    assert r_rescan['generation'] == 1
    assert r_rescan['changed_components'] == []

    # 关键：rescan 之后再次 open 必须快速命中，不再误判 stale
    db_chk = ProjectDatabase(str(db_path))
    try:
        chk = check_name_readiness_fast(db_chk, game_work_dir=proj_dir / 'game')
    finally:
        db_chk.close()
    assert chk['needs_prepare'] is False
    r_open2 = ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game', force_verify=False)
    assert r_open2['generation'] == 1
    assert r_open2['stats'].get('fast_path') is True

    # 同大小同 mtime 替换 chars.rpy 内容（"Erik" -> "Eric"，长度完全一致）
    chars_file = proj_dir / 'game' / 'game' / 'chars.rpy'
    orig_stat = chars_file.stat()
    orig_text = chars_file.read_text(encoding='utf-8')
    replaced = orig_text.replace('Erik', 'Eric')
    assert len(replaced.encode('utf-8')) == len(orig_text.encode('utf-8'))
    chars_file.write_text(replaced, encoding='utf-8')
    os.utime(chars_file, ns=(orig_stat.st_atime_ns, orig_stat.st_mtime_ns))

    # 轻检依赖 stat_digest 保持快速，而强制重扫 (force_verify=True) 校验 content_digest 必须检出内容变化
    r_force = ensure_name_data(db_path, 'rescan', game_work_dir=proj_dir / 'game', force_verify=True)
    assert 'characters' in r_force['changed_components']
    assert r_force['generation'] == 2


def test_m06_m10_template_diff_conflict_retry_and_deferred_preserves_generation(tmp_path, monkeypatch):
    """回归 #2：_apply_template_diffs_conn 写冲突时在循环内重试一次；持续冲突返回旧代且不退化为 0。"""
    from db.template_repo import TemplateRepo

    proj_dir = tmp_path / 'proj_diff_retry'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    # 1) 首次 _apply_template_diffs_conn 抛行冲突，重试后成功
    orig_apply = TemplateRepo._apply_template_diffs_conn
    calls = {'n': 0}

    def _flaky_apply(conn, diffs):
        calls['n'] += 1
        if calls['n'] == 1:
            raise ValueError('dialogues #2 原文或人工绑定状态已变化，中止模板差异写入')
        return orig_apply(conn, diffs)

    monkeypatch.setattr(TemplateRepo, '_apply_template_diffs_conn', staticmethod(_flaky_apply))
    res = ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game')
    assert calls['n'] == 2
    assert res['state'] == 'ready'
    assert res['generation'] == 1

    # 2) 已达 generation=1 后，若持续冲突导致 2 次均失败，则安全延后且返回原 generation=1（非 0）
    def _always_conflict(conn, diffs):
        raise ValueError('dialogues #2 原文或人工绑定状态已变化，中止模板差异写入')

    # 改写一条模板使本次 force_verify 产生 diff
    db = ProjectDatabase(str(db_path))
    db.connect()
    db._conn.execute("UPDATE dialogues SET original_template='' WHERE id=2")
    db._conn.commit()
    db.close()

    monkeypatch.setattr(TemplateRepo, '_apply_template_diffs_conn', staticmethod(_always_conflict))
    res_def = ensure_name_data(db_path, 'rescan', game_work_dir=proj_dir / 'game', force_verify=True)
    assert res_def['state'] == 'deferred'
    assert res_def['generation'] == 1


def test_m04_unreadable_file_marks_partial_and_preserves_existing(tmp_path, monkeypatch):
    """回归 M04：单文件读取失败标为 parse_completeness=partial 与 status=partial。"""
    proj_dir = tmp_path / 'proj_partial_file'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    orig_read_text = Path.read_text

    def _broken_read_text(self, *args, **kwargs):
        if self.name == 'chars.rpy':
            raise PermissionError('simulated unreadable rpy')
        return orig_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'read_text', _broken_read_text)
    res = ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game')
    assert res['state'] == 'partial'
    assert any(i['code'] == 'source_file_unreadable' for i in res['issues'])
    assert res['coverage']['characters']['parse_completeness'] == 'partial'


def test_m08_undo_rejects_older_history_after_subsequent_role_edit(tmp_path):
    """回归 #4：后续已有其他角色策略编辑时，撤销较早历史记录必须被拒绝，不能静默抹除后续编辑。"""
    proj_dir = tmp_path / 'proj_undo_guard'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')
    ensure_name_data(db_path, 'open', game_work_dir=proj_dir / 'game')

    db = ProjectDatabase(str(db_path))
    try:
        # 第 1 次角色策略修改：角色 2 -> speaker_only
        op1 = [{'op': 'set_policy', 'character_id': 2, 'mode': 'speaker_only'}]
        pv1 = preview_policy_changes(db, op1)
        apply_policy_changes(db, op1, pv1['digest'])
        hist_after_1 = db.get_name_policy_history(limit=10)
        first_id = hist_after_1[0]['id']

        # 第 2 次角色策略修改：角色 1 -> proper
        op2 = [{'op': 'set_policy', 'character_id': 1, 'mode': 'proper'}]
        pv2 = preview_policy_changes(db, op2)
        apply_policy_changes(db, op2, pv2['digest'])

        # 尝试直接撤销较早的第 1 条记录 → 必须拒绝
        pv_old = preview_policy_undo(db, first_id)
        assert pv_old['can_apply'] is False
        assert any('后续已发生其他角色策略修改' in c for c in pv_old['conflicts'])

        # 而最新的第 2 条记录可以正常撤销，并保留第 1 条修改
        latest_id = db.get_name_policy_history(limit=10)[0]['id']
        pv_latest = preview_policy_undo(db, latest_id)
        assert pv_latest['can_apply'] is True
        apply_policy_undo(db, latest_id, pv_latest['digest'])
        assert db.name_templates().policy_modes.get('1') is None
        assert db.name_templates().policy_modes.get('2') == 'speaker_only'
    finally:
        db.close()


def test_m05_m09_deterministic_barrier_upgrade_and_shared_subscribers(tmp_path, monkeypatch):
    """回归 M05/M09：确定性屏障验证轻检运行中升级为 force_verify 复用同任务，以及 ui/sched 共享订阅释放行为。"""
    import threading
    import services.name_readiness as nr

    proj_dir = tmp_path / 'proj_barrier'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    entered = threading.Event()
    release = threading.Event()
    seen_force_flags: list[bool] = []
    orig_ensure = nr.ensure_name_data

    def _gated_ensure(p, trigger, **kwargs):
        seen_force_flags.append(bool(kwargs.get('force_verify')))
        if len(seen_force_flags) == 1:
            entered.set()
            release.wait(timeout=10)
        return orig_ensure(p, trigger, **kwargs)

    monkeypatch.setattr(nr, 'ensure_name_data', _gated_ensure)

    coord = NamePreparationCoordinator(max_workers=2)
    try:
        # 1) 启动轻检任务 (ui 订阅)
        t1 = coord.request(db_path, game_work_dir=proj_dir / 'game', trigger='open', force_verify=False, subscriber='ui')
        assert entered.wait(timeout=5)

        # 2) 在轻检仍在运行时，定时任务以 force_verify=True 订阅同项目 → 必须复用并升级强度
        t2 = coord.request(db_path, game_work_dir=proj_dir / 'game', trigger='rescan', force_verify=True, subscriber='sched:7')
        assert t2['reused'] is True
        assert t2['job_id'] == t1['job_id']
        assert coord.get_active(db_path)['force_verify'] is True

        # 3) 释放 ui 订阅后，因 sched:7 仍订阅，任务不得取消
        coord.release_subscriber(db_path, 'ui')
        active = coord.get_active(db_path)
        assert active is not None
        assert 'sched:7' in active['subscribers']
        assert 'ui' not in active['subscribers']

        # 放行第一轮：因期间升级为 force_verify，会补跑一次强制核验后完成
        release.set()
        res = t2['future'].result(timeout=15)
        assert res['state'] == 'ready'
        assert seen_force_flags == [False, True]
    finally:
        release.set()
        coord.shutdown()
