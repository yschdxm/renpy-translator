"""恢复只允许原项目、原版本未完成条目。"""

import pytest

from server.appdb import AppDatabase
from server.errors import ApiError
from server.jobs.scope import capture, remaining, name_actions


def test_restart_scope(sample_project, tmp_path):
    db = sample_project
    rows = db.get_dialogues_filtered('all', 'a', '')
    scope = capture(db, 'demo', 'dialogue', rows)
    app = AppDatabase(tmp_path / 'app.db')
    jid = app.create_job('texts.translate-all.dialogue', '角色', {'_scope': scope})
    app.close()
    app = AppDatabase(tmp_path / 'app.db')
    app.mark_interrupted()
    assert app.get_job(jid)['payload'] == {'resume_version': 1}
    assert '_scope' not in app.list_jobs()[0]['payload']
    scope = app.job_scope(jid)
    app.close()
    for i in range(1, 84):
        db.update_dialogue(i, '已译')
    db.insert_dialogues([dict(original_text='New!', character='a', line_number=201)])
    assert [r['id'] for r in remaining(db, 'demo', scope)] == list(range(84, 101))
    db._conn.execute("UPDATE dialogues SET original_text='changed' WHERE id=84")
    db._conn.commit()
    assert len(remaining(db, 'demo', scope)) == 16
    with pytest.raises(ApiError):
        remaining(db, 'another', scope)
    db.set_meta('tl_target_language', 'spanish')
    with pytest.raises(ApiError):
        remaining(db, 'demo', scope)


def test_missing_scope_and_manual_ui(sample_project):
    db = sample_project
    with pytest.raises(ApiError):
        remaining(db, 'demo', None)
    scope = capture(db, 'demo', 'ui', [db.get_ui_text(1)])
    db.update_ui_text(1, '手译')
    assert remaining(db, 'demo', scope) == []


def test_character_subtasks(sample_project):
    db = sample_project
    db.insert_characters([dict(variable='b', display_name='Ben')])
    scope = capture(db, 'demo', 'names', db.get_characters(), 'both')
    db.update_character_cn_name('Ben', '本')
    db.insert_characters([dict(variable='c', display_name='Chris')])
    todo = remaining(db, 'demo', scope)
    assert {c['display_name'] for c in todo} == {'Anna', 'Ben'}
    assert all(name_actions(c, 'both') == 'analyze' for c in todo)


async def test_resume_endpoint_preserves_original_subset(tmp_path, sample_project):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from server.api.jobs import resume_job

    async def call(fn, *args):
        return fn(*args)

    db = sample_project
    app = AppDatabase(tmp_path / 'app.db')
    try:
        db.set_meta_many({'translation_project_id': 'demo-id', 'workspace_generation': '1'})
        scope = capture(db, 'demo', 'dialogue', db.get_dialogues_filtered('all', 'a', ''))
        jid = app.create_job('texts.translate-all.dialogue', '角色', {'_scope': scope},
                             project='demo', project_id='demo-id', generation=1)
        app.record_completed(jid, range(1, 81))
        app.mark_interrupted()
        for i in (81, 82, 83):
            db.update_dialogue(i, '手译')
        jobs = Mock()
        jobs.create.return_value.id = 'retry'
        state = SimpleNamespace(db=db, current_project='demo', app_db=app,
                                jobs=jobs, db_call=call, run_sync=call, translation_service=Mock())
        assert await resume_job(jid, state) == {'job_id': 'retry'}
        assert set(map(int, jobs.create.call_args.args[2]['_scope']['entries'])) == set(range(84, 101))
        app.update_job(jid, status='succeeded')
        with pytest.raises(ApiError):
            await resume_job(jid, state)
        assert app.job_scope(jid) is None
    finally:
        app.close()


def test_stash_write_failure_preserves_original(sample_project):
    import sqlite3
    db = sample_project
    rows = db.get_dialogues_filtered()[:3]
    bid = db.add_failed_batch('dialogue', rows, '旧原因')
    db._conn.execute("""CREATE TRIGGER simulate_failure BEFORE INSERT ON failed_batches
        BEGIN SELECT RAISE(ABORT, '磁盘写入失败'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        db.replace_failures('dialogue', [bid], [(rows[2:], '旧原因'), (rows[1:2], '新原因')])
    assert [it['id'] for it in db.get_failed_batch(bid)['items']] == [1, 2, 3]
    db._conn.execute('DROP TRIGGER simulate_failure')
    db.replace_failures('dialogue', [bid], [(rows[2:], '旧原因'), (rows[1:2], '新原因')])
    assert [(r['items'][0]['id'], r['error']) for r in db.list_failed_batches()] == [
        (3, '旧原因'), (2, '新原因')]


async def test_overlap_released_after_job(tmp_path):
    import asyncio
    from server.jobs.registry import JobRegistry
    from server.jobs.events import EventBus
    db = AppDatabase(tmp_path / 'jobs.db')
    registry = JobRegistry(db, EventBus())
    gate = asyncio.Event()

    async def run(job):
        await gate.wait()
        return {}

    payload = {'_claim': ('demo', 'dialogue', [1, 2])}
    job = registry.create('texts.translate-all.dialogue', 'a', payload, run)
    try:
        with pytest.raises(ApiError, match='条目'):
            with registry.claim_one('demo', 'dialogue', 1):
                pytest.fail('重复发送')
        for kind in ('texts.translate-page.dialogue', 'texts.failed-retry.dialogue'):
            with pytest.raises(ApiError, match='条目'):
                registry.create(kind, 'b', {'_claim': ('demo', 'dialogue', [2, 3])}, run)
        gate.set()
        await asyncio.sleep(0)
        assert job.done
        with registry.claim_one('demo', 'dialogue', 1):
            with pytest.raises(ApiError, match='条目'):
                registry.create('texts.translate-page.dialogue', 'b', payload, run)
        again = registry.create('texts.translate-page.dialogue', 'b', payload, run)
        await asyncio.sleep(0)
        assert again.done
    finally:
        gate.set()
        await asyncio.sleep(0)
        db.close()


def test_resume_requires_same_prompt_language_and_content(sample_project):
    import prompt_store as ps
    db = sample_project
    with ps.using_language('en'):
        scope = capture(db, 'demo', 'ui', [db.get_ui_text(1)])
    with ps.using_language('ja'), pytest.raises(ApiError, match='提示词'):
        remaining(db, 'demo', scope)
    db.set_meta('prompt_overrides', '{"en:ui.user":"Custom [[text]]"}')
    with ps.using_language('en'), pytest.raises(ApiError, match='提示词'):
        remaining(db, 'demo', scope)
