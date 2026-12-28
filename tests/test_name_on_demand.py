"""人名审查的触发时机及跨会话复用。"""
import asyncio
import pytest
from database import ProjectDatabase
from server.api import names
from services import name_readiness, name_review
from services.name_snapshot import save_scan
from tests.test_name_readiness import _create_legacy_v2_db, _write_spanish_game_scripts
from tests.test_name_rescan_e2e import _make_state


def test_single_edit_only_writes_affected_snapshot_page(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'project.db'))
    try:
        db.insert_dialogues([dict(file_path='demo.rpy', line_number=i, original_text=f'Line {i}')
                             for i in range(600)])
        save_scan(db)
        assert db._conn.execute('SELECT COUNT(*) FROM name_scan_pages').fetchone()[0] == 2
        db._conn.executescript('''
            CREATE TEMP TABLE writes(seq INTEGER);
            CREATE TEMP TRIGGER edited AFTER UPDATE ON name_scan_pages
            BEGIN INSERT INTO writes VALUES (NEW.seq); END;
        ''')
        db.update_dialogue(1, '第一行')
        save_scan(db)
        assert [r[0] for r in db._conn.execute('SELECT seq FROM writes')] == [0]
    finally:
        db.close()


def test_summary_is_read_only_and_review_survives_restart(tmp_path, monkeypatch):
    path = _create_legacy_v2_db(tmp_path / 'project.db')
    _write_spanish_game_scripts(tmp_path / 'game')
    db = ProjectDatabase(str(path))
    coord = name_readiness.NamePreparationCoordinator()
    state = _make_state(db, coord, tmp_path)
    req = names.ReviewPageIn(pending=True, deep=True, tab='check')

    def forbidden(*args, **kwargs):
        pytest.fail('不得触发扫描')

    async def run():
        with monkeypatch.context() as m:
            m.setattr(db, 'review_index', forbidden)
            m.setattr(name_readiness, '_scan_source_inventory', forbidden)
            assert not (await names.review_count(state))['scanned']
            assert not db.get_source_language_profiles()
        first = await names.review_page(req, state)
        assert first['preparing'] and first['job_id'] and not first['rows']
        await coord.wait_project_async(path)
        saved = await names.review_count(state)
        assert saved['scanned'] and saved['project_language'] == 'es'
        assert saved['count'] == saved['occurrence_check']
        assert saved['role_check'] > 0
        assert saved['generation'] == 1
        db.close()
        with monkeypatch.context() as m:
            m.setattr(name_review, 'classify', forbidden)
            m.setattr(name_readiness, 'ensure_name_data', forbidden)
            m.setattr(db, '_review_rows', forbidden)
            page = await names.review_page(req, state)
            assert not page['preparing']
            assert page['total'] == saved['count']
            assert page['role_issues'] == saved['role_issues']
            assert page['discovery_words'] == saved['discovery_words']
            db.update_dialogue(1, '新译文')
            assert (await names.review_count(state))['stale']
        with monkeypatch.context() as m:
            m.setattr(name_readiness, 'ensure_name_data', forbidden)
            assert not (await names.review_page(req, state))['stale']
            assert not (await names.review_count(state))['stale']

    try:
        asyncio.run(run())
    finally:
        coord.shutdown()
        db.close()


def test_prepared_project_without_saved_list_reuses_sources(tmp_path, monkeypatch):
    path = _create_legacy_v2_db(tmp_path / 'project.db')
    _write_spanish_game_scripts(tmp_path / 'game')
    name_readiness.ensure_name_data(path, 'open')
    db = ProjectDatabase(str(path))
    coord = name_readiness.NamePreparationCoordinator()
    state = _make_state(db, coord, tmp_path)

    def forbidden(*args, **kwargs):
        raise AssertionError('已有来源时禁止自动读取游戏文件')

    async def run():
        monkeypatch.setattr(name_readiness, '_scan_source_inventory', forbidden)
        page = await names.review_page(names.ReviewPageIn(pending=True, deep=True), state)
        assert page['preparing']
        await coord.wait_project_async(path)
        assert (await names.review_count(state))['scanned']
        before = db._conn.total_changes
        save_scan(db, force=True)
        assert db._conn.total_changes == before

    try:
        asyncio.run(run())
    finally:
        coord.shutdown()
        db.close()


def test_background_refresh_rebuilds_outdated_analysis_once(tmp_path):
    path = _create_legacy_v2_db(tmp_path / 'project.db')
    _write_spanish_game_scripts(tmp_path / 'game')
    name_readiness.ensure_name_data(path, 'open')
    db = ProjectDatabase(str(path))
    coord = name_readiness.NamePreparationCoordinator()
    state = _make_state(db, coord, tmp_path)
    req = names.ReviewPageIn(pending=True, deep=True, tab='check', background_refresh=True)

    async def run():
        save_scan(db)
        with db.exclusive_transaction() as conn:
            conn.execute("UPDATE name_data_component SET version='old' WHERE component='analysis'")
            conn.execute("UPDATE name_scan_summary SET version='old'")
        assert (await names.review_page(req, state))['preparing']
        await coord.wait_project_async(path)
        info = name_readiness.check_name_readiness_fast(db)
        assert 'analysis_component_stale' not in info['reasons']
        assert not (await names.review_page(req, state))['preparing']
        assert db.get_name_data_state()['generation'] == info['generation']

    try:
        asyncio.run(run())
    finally:
        coord.shutdown()
        db.close()

@pytest.mark.parametrize('kind', ['add', 'dismiss', 'to-glossary'])
def test_discovery_undo_after_reopen(tmp_path, kind):
    from services.name_discovery import history, process, undo
    from services.name_snapshot import read_summary
    db = ProjectDatabase(str(tmp_path / 'actions.db'))
    try:
        db.insert_dialogues([dict(original_text='Alice met John Smith.')])
        db.insert_characters([dict(display_name='Alice')])
        assert save_scan(db)['discovery_words'] == 1
        result = process(db, 'John Smith', kind)
        if kind != 'add':
            assert read_summary(db)['discovery_words'] == 0
            assert not read_summary(db)['stale']
        else:
            db.refresh_name_sources()
            save_scan(db)
        db.close()
        db.review_index(True, True)
        assert history(db)[0]['id'] == result['action']['id']
        undo(db, result['action']['id'])
        assert not db.get_dismissed_discovery_words() and not history(db)
        assert 'John Smith' not in db.get_glossary()
        assert [c['display_name'] for c in db.get_characters()] == ['Alice']
        assert save_scan(db)['discovery_words'] == 1
        with pytest.raises(ValueError):
            undo(db, result['action']['id'])
    finally:
        db.close()


def test_discovery_undo_protects_later_edits(tmp_path):
    from services.name_discovery import process, undo, history
    db = ProjectDatabase(str(tmp_path / 'actions.db'))
    try:
        term = process(db, 'Alpha', 'to-glossary')['action']
        db.add_glossary_term('Alpha', '甲', source='discovery', user_confirmed=True)
        assert undo(db, term['id'])['kept']
        existing = process(db, 'alpha', 'to-glossary')['action']
        undo(db, existing['id'])
        assert db.get_glossary()['Alpha'] == '甲'
        role = process(db, 'Alice', 'add')['action']
        with db.exclusive_transaction() as conn:
            conn.execute("UPDATE characters SET cn_name='爱丽丝'")
        with pytest.raises(ValueError, match='角色资料'):
            undo(db, role['id'])
        assert history(db)[0]['id'] == role['id']
    finally:
        db.close()


def test_review_action_updates_snapshot_without_full_scan(tmp_path):
    from services.name_snapshot import read_summary
    db = ProjectDatabase(str(tmp_path / 'quick.db'))
    try:
        db.insert_characters([dict(display_name='Alice')])
        db.insert_dialogues([dict(original_text='Hello Alice.')])
        save_scan(db)
        db.close()
        for action in ('ignore', 'undo_processed'):
            row = next(iter(db.review_index(True, True).values()))
            db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'], **{action: True})], True, True)
            summary = read_summary(db)
            assert not summary['stale']
            db.close()
            restored = next(iter(db.review_index(True, True).values()))
            assert (restored['status'] == 'ignored') == (action == 'ignore')
            assert summary == save_scan(db, force=True)
    finally:
        db.close()

def test_cannot_delete_discovered_character_after_confirmation(tmp_path):
    from services.name_discovery import process, undo, history
    db = ProjectDatabase(str(tmp_path / 'used.db'))
    try:
        action = process(db, 'Alice', 'add')['action']
        db.insert_dialogues([dict(original_text='Hello Alice.')])
        row = next(iter(db.review_index(True, True).values()))
        db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'], links=row['links'])], True, True)
        with pytest.raises(ValueError, match='已有文本'):
            undo(db, action['id'])
        assert history(db) and db.get_characters()
    finally:
        db.close()


def test_partial_scope_does_not_rebuild_full_snapshot(tmp_path, monkeypatch):
    from services import name_snapshot
    db = ProjectDatabase(str(tmp_path / 'partial.db'))
    coord = name_readiness.NamePreparationCoordinator()
    try:
        db.insert_dialogues([dict(original_text='Hello Alice.')])
        save_scan(db)
        db.update_dialogue(1, '你好。')
        state = _make_state(db, coord, tmp_path)
        monkeypatch.setattr(name_snapshot, 'save_scan', lambda *a, **k: pytest.fail('只读取已译文本'))
        result = asyncio.run(names.review_page(names.ReviewPageIn(pending=False, deep=True), state))
        assert result['stale'] and result['total'] == 1
    finally:
        coord.shutdown()
        db.close()


def test_unified_done_history_page_and_undo(tmp_path):
    from services.name_discovery import process
    db = ProjectDatabase(str(tmp_path / 'mixed.db'))
    coord = name_readiness.NamePreparationCoordinator()
    try:
        state = _make_state(db, coord, tmp_path)
        db.insert_dialogues([dict(original_text='Hello Alice.')])
        row = next(iter(db.review_index(True, True).values()))
        db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'], ignore=True)], True, True)
        process(db, 'First', 'dismiss')
        action = process(db, 'Second', 'to-glossary')['action']
        db.dismiss_discovery_word('Legacy')
        save_scan(db)
        db.close()

        def page(**kwargs):
            req = names.ReviewPageIn(tab='done', pending=True, deep=True, size=2, **kwargs)
            return asyncio.run(names.review_page(req, state))

        first = page(selection=True)
        assert first['counts']['done'] == first['total'] == 4
        assert first['selectable_total'] == 1
        assert [r['key'] for r in first['chosen']] == [row['key']]
        assert [r['original'] for r in first['rows']] == ['Second', 'First']
        assert [r['original'] for r in page(page=2)['rows']] == ['Legacy', 'Hello Alice.']
        assert page(search='SECOND')['total'] == 1
        assert page(kind='dialogue')['total'] == 1
        assert page(status='discovery')['total'] == 3
        asyncio.run(names.undo_discovery(names.DiscoveryUndoIn(action_id=action['id']), state))
        assert page()['total'] == 3 and page(search='second')['total'] == 0
        assert page(page=2)['rows'][0]['status'] == 'ignored'
    finally:
        coord.shutdown()
        db.close()

def test_stale_first_open_background_reuses_fresh_index(tmp_path, monkeypatch):
    from server.state import AppState
    from services import name_snapshot, name_policy
    db = ProjectDatabase(str(tmp_path / 'project.db'))
    db.insert_dialogues([dict(original_text='Hello Alice')])
    db.insert_characters([dict(display_name='Alice', cn_name='艾丽斯')])
    save_scan(db)
    db.update_dialogue(1, '你好艾丽斯')
    coord = name_readiness.NamePreparationCoordinator()
    state = _make_state(db, coord, tmp_path)
    state._adopt_name_index = lambda key, source: AppState._adopt_name_index(state, key, source)
    state._notify_name_data_committed = lambda key, res: db.invalidate_name_caches()
    state.schedule_name_preparation = lambda path, **kw: AppState.schedule_name_preparation(state, path, **kw)

    def unexpected(*args, **kwargs):
        pytest.fail('已有数据无需重读源码、解压或重新分类')

    async def run():
        req = names.ReviewPageIn(pending=True, deep=True, background_refresh=True)
        monkeypatch.setattr(name_readiness, 'ensure_name_data', unexpected)
        response = await names.review_page(req, state)
        assert response['preparing'] and response['job_id']
        await coord.wait_project_async(db.db_path)
        assert not name_snapshot.read_summary(db)['stale']
        monkeypatch.setattr(name_snapshot, 'read_pages', unexpected)
        monkeypatch.setattr(name_policy, '_build_role_report_uncached', unexpected)
        response = await names.review_page(req, state)
        assert not response['preparing']
        assert db.review_index(True, True)['dialogue-1']['raw'] == '你好艾丽斯'
        assert name_policy.build_role_report(db)['roles']
    try:
        asyncio.run(run())
    finally:
        coord.shutdown()
        db.close()


def test_handoff_rejects_changes_after_scan(tmp_path):
    from server.state import AppState
    from types import SimpleNamespace
    path = tmp_path / 'project.db'
    db = ProjectDatabase(str(path))
    worker = ProjectDatabase(str(path))
    try:
        db.insert_dialogues([dict(original_text='Hello')])
        save_scan(worker)
        db.update_dialogue(1, '编辑后')
        AppState._adopt_name_index(SimpleNamespace(db=db), name_readiness.normalize_project_key(path), worker)
        assert db.review_index(True, True)['dialogue-1']['raw'] == '编辑后'
    finally:
        worker.close()
        db.close()
