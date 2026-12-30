"""项目恢复的故障边界。只在临时项目内移动真实文件、注入 SQLite 事务失败。"""
from contextlib import closing
from io import BytesIO
import os
from pathlib import Path
import sqlite3

import pytest
from starlette.datastructures import UploadFile

from db.snapshot import open_readonly_sqlite
from live_app import conflict, running, wait_job
from server.api import projects
from server.appdb import AppDatabase
from server.errors import ApiError
from server.jobs.registry import JobRecoveryRequired
from server.project_catalog import read_identity
from server.project_delete import recover_project_deletions
from server.project_publication import UpdatePublication
from tests.test_layer_generation import make_project, opened, preview
from tests.test_project_publication import _job, _setup
from upload_client import async_upload


def _style(path):
    with closing(open_readonly_sqlite(path)) as db:
        return db.execute("SELECT value FROM project_meta WHERE key='style_guide'").fetchone()[0]


def _stage(pm, app):
    op = UpdatePublication(pm.catalog, 'demo', _job(app))
    staged = op.prepare()
    with closing(staged.open_project('demo')) as db:
        db.set_meta_many({'workspace_generation': '2', 'style_guide': '新版'})
    (op.new / 'game').mkdir()
    (op.new / 'game/new').touch()
    return op


def test_restart_during_rollback_after_original_database_returned(tmp_path, monkeypatch):
    """原库已回原位但游戏目录还未还原。再次启动仍必须撤销旧代次。"""
    pm, app, live = _setup(tmp_path)
    with closing(app):
        identity, _ = pm.catalog.check('demo')
        op = _stage(pm, app)
        op.begin_commit({})
        op.switch()
        rename = Path.rename

        def interrupt(path, dest):
            if path == live / 'game':
                raise OSError('模拟游戏目录被占用')
            return rename(path, dest)

        with monkeypatch.context() as patch:
            patch.setattr(Path, 'rename', interrupt)
            with pytest.raises(OSError, match='占用'):
                op.finish()
        assert _style(live / 'project.db') == '人工保留'
        assert _style(op.new / 'project.db') == '新版'
        assert (live / 'game/new').exists() and (op.old / 'game/old').exists()
        with pytest.raises(ApiError):
            pm.open_project('demo')
    with closing(AppDatabase(tmp_path / 'data/app.db')) as reopened:
        for _ in range(2):
            recover_project_deletions(reopened, pm)
            reopened.mark_interrupted()
            assert pm.catalog.check('demo') == (identity, 3)
            assert _style(live / 'project.db') == '人工保留'
            assert (live / 'game/old').exists() and not (live / 'game/new').exists()
            assert (live / 'custom').exists() and not op.root.exists()
            assert reopened.get_job(op.job.id)['status'] == 'interrupted'


def test_foreign_directory_at_rollback_keeps_all_copies_until_conflict_resolved(tmp_path):
    pm, app, live = _setup(tmp_path)
    with closing(app):
        pm.create_project('other', '').close()
        op = _stage(pm, app)
        op.begin_commit({})
        op.switch()
        (live / 'game').rename(tmp_path / 'displaced')
        (live / 'game').mkdir()
        (live / 'game/manual').touch()
        recover_project_deletions(app, pm)
        with pytest.raises(ApiError):
            pm.open_project('demo')
        assert pm.catalog.check('other')[1] == 1
        assert (live / 'game/manual').exists() and (op.old / 'game/old').exists()
        assert _style(live / 'project.db') == '人工保留'
        assert _style(op.new / 'project.db') == '新版'
        (live / 'game').rename(tmp_path / 'preserved')
        (tmp_path / 'displaced').rename(live / 'game')
        recover_project_deletions(app, pm)
        assert pm.catalog.check('demo')[1] == 3
        assert (live / 'game/old').exists() and (tmp_path / 'preserved/manual').exists()


def test_backup_collision_retries_without_overwriting_or_repeating_success(tmp_path):
    pm, app, live = _setup(tmp_path)
    with closing(app):
        op = _stage(pm, app)
        op.begin_commit({'success': True})
        op.switch()
        op.confirm()
        folder = live / 'backups'
        folder.mkdir()
        dest = folder / f'project-{op.job.id}.db'
        dest.write_bytes(b'foreign')
        manual = folder / 'project-manual.db'
        manual.write_bytes(b'manual')
        os.utime(manual, (100, 100))
        previous = [folder / f'project-2011010{i}-000000.db' for i in range(1, 4)]
        for i, file in enumerate(previous):
            file.write_bytes(b'previous')
            os.utime(file, (200 + i, 200 + i))
        op.finish()
        assert dest.read_bytes() == b'foreign'
        assert _style(op.root / 'backup.db') == '人工保留'
        assert _style(live / 'project.db') == '新版'
        dest.rename(tmp_path / 'preserved')
    with closing(AppDatabase(tmp_path / 'data/app.db')) as reopened:
        for _ in range(2):
            recover_project_deletions(reopened, pm)
            assert reopened.get_job(op.job.id)['status'] == 'succeeded'
            assert len([e for e in reopened.get_events(op.job.id) if e['kind'] == 'status']) == 1
            assert not op.root.exists() and _style(dest) == '人工保留'
            assert manual.read_bytes() == b'manual' and not previous[0].exists()
            assert all(file.read_bytes() == b'previous' for file in previous[1:])
            assert (tmp_path / 'preserved').read_bytes() == b'foreign'
            assert pm.catalog.check('demo')[1] == 2


def test_replaced_staging_directory_is_never_cleaned_by_cancelled_job(tmp_path):
    pm, app, live = _setup(tmp_path)
    with closing(app):
        op = _stage(pm, app)
        assert op.cancel()
        op.root.rename(tmp_path / 'retained')
        op.root.mkdir()
        (op.root / 'foreign').touch()
        with pytest.raises(JobRecoveryRequired, match='暂存目录'):
            op.finish()
        recover_project_deletions(app, pm)
        assert (op.root / 'foreign').exists()
        assert _style(tmp_path / 'retained/backup.db') == '人工保留'
        op.root.rename(tmp_path / 'unrelated')
        (tmp_path / 'retained').rename(op.root)
        recover_project_deletions(app, pm)
        assert app.get_job(op.job.id)['status'] == 'cancelled'
        assert not op.root.exists() and (tmp_path / 'unrelated/foreign').exists()
        assert pm.catalog.check('demo')[1] == 1 and _style(live / 'project.db') == '人工保留'


@pytest.mark.parametrize('fault', ['backup', 'staged', 'replaced'])
def test_wrong_database_never_replaces_live_project(tmp_path, monkeypatch, fault):
    from server import project_publication

    pm, app, live = _setup(tmp_path)
    with closing(app):
        before = pm.catalog.check('demo')
        with closing(pm.create_project('other', '')) as other:
            other.set_meta('style_guide', '其他项目')
        if fault == 'backup':
            clone = project_publication.clone_sqlite_readonly

            def wrong_source(source, dest, progress):
                return clone(pm.project_dir('other') / source.name, dest, progress)

            monkeypatch.setattr(project_publication, 'clone_sqlite_readonly', wrong_source)
            op = UpdatePublication(pm.catalog, 'demo', _job(app))
            with pytest.raises(JobRecoveryRequired, match='备份校验'):
                op.prepare()
        else:
            op = _stage(pm, app)
            if fault == 'staged':
                with closing(sqlite3.connect(op.new / 'project.db')) as db, db:
                    db.execute("UPDATE project_meta SET value='wrong' WHERE key='translation_project_id'")
                with pytest.raises(JobRecoveryRequired, match='身份'):
                    op.begin_commit({})
            else:
                op.begin_commit({})
                # 文件内容完全相同，替换文件的身份不同。在游戏目录已切换后拒绝替库。
                original = op.new / 'project.db'
                original.rename(tmp_path / 'retained.db')
                original.write_bytes((tmp_path / 'retained.db').read_bytes())
                with pytest.raises(JobRecoveryRequired, match='文件已变化'):
                    op.switch()
                assert (live / 'game/new').exists() and not (op.old / 'project.db').exists()
        op.finish()
        assert pm.catalog.check('demo') == before
        assert _style(live / 'project.db') == '人工保留'
        assert (live / 'game/old').exists() and not (live / 'game/new').exists()
        assert not (live / 'backups').exists() and not op.root.exists()
        assert _style(pm.project_dir('other') / 'project.db') == '其他项目'


@pytest.mark.parametrize('phase', ['begin', 'confirm'])
def test_catalog_rejects_update_transition_without_false_commit(tmp_path, phase):
    """第二个写入没有命中时，发布记录和项目状态不能各自提交一半。"""
    pm, app, live = _setup(tmp_path)
    with closing(app):
        op = _stage(pm, app)
        if phase == 'confirm':
            op.begin_commit({})
            op.switch()
        with app._conn as db:
            db.execute('''CREATE TEMP TRIGGER reject_transition BEFORE UPDATE ON projects
                          BEGIN SELECT RAISE(IGNORE); END''')
        with pytest.raises(JobRecoveryRequired):
            if phase == 'begin':
                op.begin_commit({})
            else:
                op.confirm()
        assert op.job.committed_result is None
        assert op._row()['phase'] == ('preparing' if phase == 'begin' else 'publishing')
        app._conn.execute('DROP TRIGGER reject_transition')
        recover_project_deletions(app, pm)
        app.mark_interrupted()
        assert app.get_job(op.job.id)['status'] == 'interrupted'
        assert _style(live / 'project.db') == '人工保留'
        assert pm.catalog.check('demo')[1] == (1 if phase == 'begin' else 3)


def test_conflicting_rename_stays_unavailable_and_never_transfers_schedule(tmp_path):
    pm, app, live = _setup(tmp_path)
    with closing(app):
        pair = pm.catalog.check('demo')
        tid = app.add_scheduled_task(dict(name='任务', project='demo', kind='ui.hints-rebuild',
                                          schedule_type='delay', schedule={'minutes': 20}))
        pm.create_project('occupied', '').close()
        with pytest.raises(ApiError):
            pm.catalog.rename('demo', 'occupied', pause=False)
        assert pm.catalog.check('demo') == pair
        # 新目录属于其他人，应用索引尚未见过它。
        target = pm.project_dir('conflict')
        target.mkdir()
        (target / 'manual').touch()
        with pytest.raises(ApiError):
            pm.catalog.rename('demo', 'conflict', pause=False)
        recover_project_deletions(app, pm)
        assert not pm.catalog.schedule_matches(app.get_scheduled_task(tid))
        assert (target / 'manual').exists() and _style(live / 'project.db') == '人工保留'
        assert pm.catalog.check('occupied')[1] == 1
        target.rename(tmp_path / 'preserved')
        recover_project_deletions(app, pm)
        task = app.get_scheduled_task(tid)
        assert task['project'] == 'demo' and not task['enabled']
        assert pm.catalog.check('demo') == pair and pm.catalog.schedule_matches(task)
        assert (tmp_path / 'preserved/manual').exists()


def test_corrupt_or_duplicated_identity_does_not_get_reissued_on_scan(tmp_path):
    from db.snapshot import clone_sqlite_readonly

    pm, app, live = _setup(tmp_path)
    with closing(app):
        expected = pm.catalog.check('demo')
        clone_sqlite_readonly(live / 'project.db', pm.project_dir('copy') / 'project.db')
        with pytest.raises(ApiError) as duplicate:
            pm.open_project('copy')
        assert duplicate.value.code == 'DUPLICATE_PROJECT'
        pm.project_dir('copy').rename(tmp_path / 'kept')
        pm.create_project('good', '').close()
        for value in ('invalid', '-1', str(2 ** 63)):
            with closing(sqlite3.connect(live / 'project.db')) as conn, conn:
                conn.execute("UPDATE project_meta SET value=? WHERE key='workspace_generation'", (value,))
            recover_project_deletions(app, pm)
            with pytest.raises(ApiError) as exc:
                pm.open_project('demo')
            assert exc.value.code == 'SCOPE_CHANGED'
            assert pm.catalog.check('good')[1] == 1
            with closing(open_readonly_sqlite(live / 'project.db')) as conn:
                meta = dict(conn.execute('SELECT key,value FROM project_meta'))
            assert meta['workspace_generation'] == value and meta['translation_project_id'] == expected[0]
            assert meta['style_guide'] == '人工保留'
        assert read_identity(tmp_path / 'kept/project.db') == expected


def test_layer_receipt_mismatch_or_failed_catalog_write_preserves_reservation(tmp_path):
    pm, app, _ = _setup(tmp_path)
    with closing(app):
        identity, generation = pm.catalog.check('demo')
        with pytest.raises(ApiError):
            pm.catalog.begin_layer_change('demo', identity, generation + 1)
        change = pm.catalog.begin_layer_change('demo', identity, generation)
        with pytest.raises(ApiError):
            pm.catalog.finish_layer_change('demo', (identity, generation, 'old-receipt'))
        with app._conn as conn:
            conn.execute('''CREATE TEMP TRIGGER reject_layer BEFORE UPDATE ON projects
                            BEGIN SELECT RAISE(IGNORE); END''')
        with pytest.raises(ApiError):
            pm.catalog.finish_layer_change('demo', change)
        assert app._conn.execute('SELECT receipt FROM project_layer_changes').fetchone()[0] == change[2]
        with pytest.raises(ApiError):
            pm.open_project('demo')
        app._conn.execute('DROP TRIGGER reject_layer')
        recover_project_deletions(app, pm)
        assert pm.catalog.check('demo') == (identity, generation)
        assert not app._conn.execute('SELECT 1 FROM project_layer_changes').fetchone()


async def test_archive_without_persistent_receipt_cannot_report_success(tmp_path, monkeypatch):
    from services import tl_layer_isolation

    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        make_project(pm)
        path, tab = await opened(client)
        digest = await preview(client, path, 'archive')
        monkeypatch.setattr(tl_layer_isolation, 'apply_layer_archive', lambda *a, **kw: {'batch_id': 123})
        conflict(await client.post(path + '/names/layers/archive/apply', json={'digest': digest}),
                 'SCOPE_CHANGED')
        assert pm.catalog.check('layers') == (tab['project_id'], tab['generation'])
        assert await preview(client, path, 'archive') == digest
        assert state.workspaces.sessions[tab['sid']].runtime.db.get_dialogue(2)


async def test_failed_upload_job_registration_only_cleans_owned_files(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        uploads = projects._uploads_dir(state)
        neighbor = uploads / 'unrelated.zip'
        neighbor.write_bytes(b'other')
        local = tmp_path / 'local.zip'
        local.write_bytes(b'local')
        before = state.project_manager.catalog.check('sample')
        attempts = []

        def reject(kind, *args, **kw):
            attempts.append(kind)
            raise ApiError(409, 'PROJECT_BUSY', '模拟登记冲突')

        monkeypatch.setattr(state.jobs, 'create', reject)
        package = {'file': ('input.zip', b'content', 'application/zip')}
        for path, data, files in (
            ('create-zip', {'name': 'fresh'}, package),
            ('sample/update-zip', {}, package),
            ('import', {'name': 'fresh'}, package),
            ('import', {'local_file': str(local)}, ()),
        ):
            reply = await async_upload(client, 'projects/' + path, data=data, files=files)
            conflict(reply, 'PROJECT_BUSY')
            assert list(uploads.iterdir()) == [neighbor] and neighbor.read_bytes() == b'other'
            assert local.read_bytes() == b'local'
        assert attempts == ['project.create', 'project.update', 'project.import', 'project.import']
        assert not state.app_db.list_jobs() and not state.project_manager.project_exists('fresh')
        assert state.project_manager.catalog.check('sample') == before


async def test_partial_and_unsafe_companion_uploads_remove_only_the_new_folder(tmp_path):
    from types import SimpleNamespace

    state = SimpleNamespace(temp_dir=tmp_path)
    folder = projects._uploads_dir(state)
    keep = folder / 'keep.zip'
    keep.write_bytes(b'preserve')

    class Interrupted(BytesIO):
        def read(self, size=-1):
            if self.tell():
                raise OSError('模拟中断')
            return super().read(2)

    for filename in ('../keep.zip', 'game.zip'):
        files = [UploadFile(BytesIO(b'game'), filename='game.zip'),
                 UploadFile(BytesIO(b'other'), filename=filename)]
        with pytest.raises(ApiError) as exc:
            await projects._game_upload(state, files)
        assert exc.value.code == 'BAD_NAME'
        assert list(folder.iterdir()) == [keep] and keep.read_bytes() == b'preserve'
    partial = UploadFile(Interrupted(b'partial'), filename='test.zip')
    with pytest.raises(OSError, match='中断'):
        await projects.import_project(None, file=partial, local_file='', name='test', state=state)
    assert partial.file.tell() == 2
    assert list(folder.iterdir()) == [keep] and keep.read_bytes() == b'preserve'


async def test_export_and_import_publication_failure_preserve_source_and_disable_orphan_plan(
        tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        with closing(pm.create_project('source', '')) as db:
            db.set_meta('style_guide', '人工保留')
        identity, generation = pm.catalog.check('source')
        root = 'projects/' + identity
        for suffix in ('/update-report', '/export-zip'):
            action = client.get if suffix == '/update-report' else client.post
            conflict(await action(root + suffix, params={'generation': generation + 1}), 'SCOPE_CHANGED')
        assert not state.app_db.list_jobs()
        response = await client.post(root + '/export-zip', params={'generation': generation})
        exported = await wait_job(client, response.raise_for_status().json()['job_id'], 'succeeded', 'failed')
        assert exported['status'] == 'succeeded'
        package = Path(exported['result']['path'])
        original = package.read_bytes()
        plan = state.app_db.add_scheduled_task(dict(name='旧计划', project='copy', kind='ui.hints-rebuild',
                                                    schedule_type='delay', schedule={'minutes': 30}))
        attempts = []

        def fail_before_publish(publication, result, staged):
            attempts.append(read_identity(staged / 'project.db'))
            assert _style(staged / 'project.db') == '人工保留'
            raise OSError('模拟发布失败')

        with monkeypatch.context() as patch:
            patch.setattr(projects.NewProject, 'commit', fail_before_publish)
            response = await async_upload(client, 'projects/import',
                                          data={'name': 'copy', 'local_file': str(package)})
            job = await wait_job(client, response.raise_for_status().json()['job_id'], 'failed', 'succeeded')
            assert job['status'] == 'failed'
        assert len(attempts) == 1 and attempts[0][0] != identity
        assert not pm.project_dir('copy').exists()
        assert not state.app_db._conn.execute('SELECT 1 FROM project_additions').fetchone()
        task = state.app_db.get_scheduled_task(plan)
        assert not task['enabled'] and not task['project']
        assert package.read_bytes() == original and pm.catalog.check('source') == (identity, generation)
        assert _style(pm.project_dir('source') / 'project.db') == '人工保留'
        response = await async_upload(client, 'projects/import',
                                      data={'name': 'copy', 'local_file': str(package)})
        job = await wait_job(client, response.raise_for_status().json()['job_id'], 'failed', 'succeeded')
        assert job['status'] == 'succeeded'
        assert pm.catalog.check('copy')[0] not in (identity, attempts[0][0])
        assert _style(pm.project_dir('copy') / 'project.db') == '人工保留'
        assert not pm.catalog.schedule_matches(state.app_db.get_scheduled_task(plan))


async def test_ambiguous_project_id_and_active_tab_refuse_management_writes(tmp_path):
    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        pm.create_project('demo', '').close()
        first, pair = pm.catalog.check('demo')
        path, _ = await opened(client, 'demo')
        url = 'projects/' + first
        conflict(await client.patch(url, params={'generation': pair}, json={'new_name': 'bad'}),
                 'PROJECT_BUSY')
        (await client.delete(path)).raise_for_status()
        # 目录名本身碰巧等于另一项目的 UUID，不能猜测请求目标。
        pm.create_project(first, '').close()
        second = pm.catalog.check(first)
        conflict(await client.delete(url, params={'generation': pair}), 'SCOPE_CHANGED')
        assert pm.catalog.check('demo') == (first, pair) and pm.catalog.check(first) == second
        assert not pm.project_exists('bad') and not state.app_db.list_jobs()


async def test_committed_layer_loses_catalog_ack_revokes_tabs_and_recovers_once(tmp_path):
    from services.tl_layer_isolation import list_archive_batches

    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        make_project(pm)
        path, tab = await opened(client)
        peer, _ = await opened(client)
        other, _ = await opened(client, 'sample')
        digest = await preview(client, path, 'archive')
        # 项目库已提交，应用库更新未命中。不能恢复旧会话，也不能丢失待核对回执。
        with state.app_db._lock, state.app_db._conn as conn:
            conn.execute("""CREATE TEMP TRIGGER lose_ack BEFORE UPDATE ON projects
                            WHEN OLD.status='layer_change' AND NEW.status='active'
                            BEGIN SELECT RAISE(IGNORE); END""")
        conflict(await client.post(path + '/names/layers/archive/apply', json={'digest': digest}),
                 'SCOPE_CHANGED')
        for stale in (path, peer):
            conflict(await client.post(stale + '/renew'), 'STALE_SESSION')
        (await client.post(other + '/renew')).raise_for_status()
        with pytest.raises(ApiError):
            pm.open_project('layers')
        expected = (tab['project_id'], tab['generation'] + 1)
        assert read_identity(pm.project_dir('layers') / 'project.db') == expected
        with state.app_db._lock:
            assert state.app_db._conn.execute('SELECT count(*) FROM project_layer_changes').fetchone()[0] == 1
    with closing(AppDatabase(tmp_path / 'data/app.db')) as app:
        for _ in range(2):
            recover_project_deletions(app, pm)
            assert pm.catalog.check('layers') == expected
            with closing(pm.open_project('layers')) as db:
                assert db.get_dialogue(1) and not db.get_dialogue(2)
                assert len(list_archive_batches(db)) == 1
            assert not app._conn.execute('SELECT 1 FROM project_layer_changes').fetchone()


def test_wal_reader_blocks_publish_without_discarding_new_manual_write(tmp_path):
    pm, app, live = _setup(tmp_path)
    with closing(app):
        pair = pm.catalog.check('demo')
        op = _stage(pm, app)
        db_path = op.new / 'project.db'
        with closing(sqlite3.connect(db_path)) as writer, closing(open_readonly_sqlite(db_path)) as reader:
            reader.execute('BEGIN')
            assert reader.execute("SELECT value FROM project_meta WHERE key='style_guide'").fetchone()[0] == '新版'
            with writer:
                writer.execute("UPDATE project_meta SET value='新修改' WHERE key='style_guide'")
            with pytest.raises(JobRecoveryRequired, match='仍在使用'):
                op.begin_commit({})
            assert _style(db_path) == '新修改'
            assert op._row()['phase'] == 'preparing'
            assert _style(live / 'project.db') == '人工保留' and pm.catalog.check('demo') == pair
        op.begin_commit({})
        op.switch()
        op.confirm()
        op.finish()
        assert _style(live / 'project.db') == '新修改'
        assert _style(live / 'backups' / f'project-{op.job.id}.db') == '人工保留'


def test_pending_backup_never_attaches_to_same_name_replacement(tmp_path):
    pm, app, live = _setup(tmp_path)
    with closing(app):
        op = _stage(pm, app)
        op.begin_commit({})
        op.switch()
        op.confirm()
        original = pm.catalog.check('demo')
        live.rename(tmp_path / 'retained')
        pm.catalog.retire('demo')
        with closing(pm.create_project('demo', '')) as replacement:
            replacement.set_meta('style_guide', '另一个项目')
        current = pm.catalog.check('demo')
        assert current[0] != original[0] and current[1] > original[1]
        for _ in range(2):
            recover_project_deletions(app, pm)
            assert not (live / 'backups').exists()
            assert _style(live / 'project.db') == '另一个项目'
            assert _style(op.root / 'backup.db') == '人工保留'
            assert _style(tmp_path / 'retained/project.db') == '新版'
            result = app.get_job(op.job.id)['result']
            assert (result['project_id'], result['generation']) == original


async def test_legacy_disk_project_is_registered_before_rejecting_stale_update(tmp_path):
    from project_manager import ProjectManager

    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        with closing(ProjectManager().create_project('legacy', '')) as db:
            db.set_meta_many({'translation_project_id': '', 'workspace_generation': '', 'style_guide': '保留'})
        route = 'projects/legacy/update'
        source = {'game_dir': str(tmp_path / 'missing'), 'backup': False}
        conflict(await client.post(route, params={'project_id': 'old', 'generation': 1}, json=source),
                 'SCOPE_CHANGED')
        identity, generation = pm.catalog.check('legacy')
        assert identity and identity != 'old' and generation == 1 and not state.app_db.list_jobs()
        job = state.app_db.create_job('project.update', '其他项目', {}, project='sample')
        try:
            reply = await client.post(route, params={'project_id': identity, 'generation': 1}, json=source)
            result = await wait_job(client, reply.raise_for_status().json()['job_id'], 'failed', 'succeeded')
            assert result['status'] == 'failed'
            assert state.app_db.get_job(job)['status'] == 'running'
        finally:
            state.app_db.update_job(job, status='cancelled')
        assert pm.catalog.check('legacy') == (identity, generation)
        assert _style(pm.project_dir('legacy') / 'project.db') == '保留'
        assert not (pm.project_dir('legacy') / 'backups').exists()
