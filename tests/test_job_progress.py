"""任务进度事件：阶段切换与完成进度不得被节流吞掉"""
import asyncio
import pytest

from server.appdb import AppDatabase
from server.jobs.registry import Job, JobRegistry


async def test_log_failure_does_not_change_task_result(tmp_path, monkeypatch):
    db = AppDatabase(tmp_path / 'app.db')
    registry = JobRegistry(db, None)
    emit = db.add_event
    calls = []

    def fail_log(job_id, kind, data):
        if kind == 'log':
            raise OSError('temporary')
        return emit(job_id, kind, data)

    async def body(job):
        calls.append(job.id)
        job.emit_progress(.5, '正在保存')
        return {'saved': 1}

    monkeypatch.setattr(db, 'add_event', fail_log)
    try:
        job = registry.create('example', '测试', {}, body)
        while not job.done:
            await asyncio.sleep(0)
        assert calls == [job.id]
        assert db.get_job(job.id)['result'] == {'saved': 1}
        assert [e['kind'] for e in db.get_events(job.id)] == ['progress', 'status']
    finally:
        db.close()


async def test_task_log_keeps_phases_without_file_spam_or_late_writes(tmp_path):
    db = AppDatabase(tmp_path / 'app.db')
    registry = JobRegistry(db, None)

    async def body(job):
        job.emit_stage('准备')
        job.emit_stage('准备')
        for i in range(1000):
            job.emit_progress(i / 10000, f'正在复制... ({i}/1000)')
        job.emit_progress(.1, '正在校验')
        job.emit_log('提醒：跳过一项\nsecret=fixture')
        return {'stashed': 1}

    try:
        job = registry.create('example', '测试', {}, body)
        while not job.done:
            await asyncio.sleep(0)
        job.emit_log('迟到')
        events = db.get_events(job.id)
        assert events[-1]['kind'] == 'status'
        logs = [e['data'] for e in events if e['kind'] == 'log']
        assert logs[0]['category'] == 'start'
        assert logs[-1]['category'] == 'partial'
        assert all(len(row['time']) == 8 and '\n' not in row['text'] for row in logs)
        assert 'fixture' not in str(logs)
        assert [row['text'] for row in logs].count('准备') == 1
        assert any(row['text'] == '正在校验' for row in logs)
        assert 1 <= sum('正在复制' in row['text'] for row in logs) <= 4
    finally:
        db.close()


def test_completion_progress_survives_throttle(tmp_path):
    """打包末尾已接近 100% 时，完成文本仍须送达前端。

    若完成事件被节流，任务虽已进入 succeeded，对话框仍停留在最后一条
    「正在打包...」阶段文本。
    """
    db = AppDatabase(tmp_path / 'app.db')
    job_id = db.create_job('export.game', '导出游戏', {})

    async def emit():
        job = Job(JobRegistry(db, None), job_id, 'export.game', '导出游戏')
        job.emit_progress(0.999, '正在打包... (3620/3691)')
        job.emit_progress(1.0, '导出完成（编译校验通过）')

    asyncio.run(emit())
    events = [e for e in db.get_events(job_id) if e['kind'] == 'progress']
    db.close()
    assert [(e['data']['value'], e['data']['text']) for e in events] == [
        (0.999, '正在打包... (3620/3691)'),
        (1.0, '导出完成（编译校验通过）'),
    ]


def test_high_frequency_file_progress_is_throttled(tmp_path):
    """逐文件计数文本每次都变，也不得绕过时间窗口与进度阈值节流。"""
    db = AppDatabase(tmp_path / 'app.db')
    job_id = db.create_job('export.game', '导出游戏', {})

    async def emit():
        job = Job(JobRegistry(db, None), job_id, 'export.game', '导出游戏')
        for i in range(1, 101):
            job.emit_progress(0.1 + i * 0.00001, f'正在复制文件... ({i}/100)')

    asyncio.run(emit())
    events = [e for e in db.get_events(job_id) if e['kind'] == 'progress']
    db.close()

    assert len(events) < 5


@pytest.mark.parametrize('status', ['succeeded', 'failed', 'cancelled'])
def test_terminal_progress_persisted_and_streamed(tmp_path, status):
    db = AppDatabase(tmp_path / 'app.db')
    registry = JobRegistry(db, None)

    async def body(job):
        job.emit_progress(.2, '正在整理结果')
        job.emit_progress(.5, '正在整理结果')
        if status == 'failed':
            raise ValueError('failed')
        if status == 'cancelled':
            job.cancel()

    async def run():
        job = registry.create('names.prepare', '扫描', {}, body)
        while not job.done:
            await asyncio.sleep(.001)
        job.emit_progress(.8, '迟到的进度')
        return job.id

    try:
        job_id = asyncio.run(run())
        expected = 1 if status == 'succeeded' else .5
        events = db.get_events(job_id)
        assert events[-1]['kind'] == 'status'
        for data in [events[-1]['data'], db.get_job(job_id)]:
            assert data['status'] == status
            assert data['progress'] == expected
            assert data['stage'] == ''
    finally:
        db.close()


def test_real_name_job_progress_after_halfway(tmp_path):
    from services.name_readiness import NamePreparationCoordinator
    from tests.test_name_readiness import _create_legacy_v2_db, _write_spanish_game_scripts
    path = _create_legacy_v2_db(tmp_path / 'project.db')
    _write_spanish_game_scripts(tmp_path / 'game')
    db = AppDatabase(tmp_path / 'app.db')
    registry = JobRegistry(db, None)
    coord = NamePreparationCoordinator()

    async def run():
        task = coord.request(path, jobs=registry, trigger='rescan', force_verify=True)
        await asyncio.wait_for(asyncio.wrap_future(task['future']), timeout=15)
        for _ in range(100):
            if db.get_job(task['job_id'])['status'] == 'succeeded':
                break
            await asyncio.sleep(.01)
        return task['job_id']

    try:
        events = db.get_events(asyncio.run(run()))
        updates = [e['data'] for e in events if e['kind'] == 'progress']
        values = [e['value'] for e in updates]
        assert values == sorted(values)
        assert any(.5 < n < 1 for n in values)
        assert any('匹配人名' in u['text'] and '/' in u['text'] for u in updates)
        assert values[-1] == 1
        assert events[-1]['data']['stage'] == '人名关联扫描完成'
    finally:
        coord.shutdown()
        db.close()
