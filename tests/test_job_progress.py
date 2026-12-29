"""任务进度事件：阶段切换与完成进度不得被节流吞掉"""
import asyncio
import pytest

from server.appdb import AppDatabase
from server.jobs.registry import Job, JobCancelled, JobRegistry


@pytest.fixture
def job_db(tmp_path):
    db = AppDatabase(tmp_path / 'app.db')
    try:
        yield db
    finally:
        db.close()


def _fail_write(db, monkeypatch, target):
    """只破坏指定写入，保留真实 SQLite 上的其他事件与任务状态。"""
    add, update = db.add_event, db.update_job
    failures = []

    def fail_if_selected(name):
        if name == target:
            failures.append(name)
            raise OSError('synthetic-private-detail')

    def add_event(job_id, kind, data):
        fail_if_selected(kind)
        return add(job_id, kind, data)

    def update_job(job_id, **fields):
        if 'status' in fields:
            fail_if_selected(fields['status'])
        elif 'progress' in fields:
            fail_if_selected('progress_snapshot')
        elif 'stage' in fields:
            fail_if_selected('stage_snapshot')
        return update(job_id, **fields)

    monkeypatch.setattr(db, 'add_event', add_event)
    monkeypatch.setattr(db, 'update_job', update_job)
    return failures


@pytest.mark.parametrize('target', ['progress', 'stage', 'progress_snapshot', 'stage_snapshot'])
async def test_progress_write_failure_preserves_result(job_db, monkeypatch, target, caplog):
    failures = _fail_write(job_db, monkeypatch, target)
    saved = []

    async def body(job):
        saved.append(job.id)
        job.emit_stage('校验结果')
        if target == 'stage':
            assert job_db.get_job(job.id)['stage'] == '校验结果'
        job.emit_progress(1, '校验完成')
        if target == 'progress':
            assert job_db.get_job(job.id)['progress'] == 1
        return {'saved': 1}

    job = JobRegistry(job_db, None).create('example', '校验', {}, body)
    async with asyncio.timeout(2):
        while not job.done:
            await asyncio.sleep(0)
    assert failures == [target] and saved == [job.id]
    row = job_db.get_job(job.id)
    assert row['status'] == 'succeeded' and row['result'] == {'saved': 1}
    assert row['progress'] == 1 and row['stage'] == '校验完成'
    events = job_db.get_events(job.id)
    assert [e['kind'] for e in events if e['kind'] != 'log'] == [
        kind for kind in ('stage', 'progress', 'status') if kind != target]
    logs = [e['data']['text'] for e in events if e['kind'] == 'log']
    assert '校验结果' in logs and '校验完成' in logs
    assert 'synthetic-private-detail' not in caplog.text


@pytest.mark.parametrize('target', ['stopping', 'stage', 'stage_snapshot', 'answered'])
async def test_cancel_wakes_question_despite_notification_failure(job_db, monkeypatch, target):
    failures = _fail_write(job_db, monkeypatch, target)
    ident = job_db.create_job('example', '等待', {})
    job = Job(JobRegistry(job_db, None), ident, 'example', '等待')
    waiting = asyncio.create_task(job.ask('confirm', {}))
    await asyncio.sleep(0)
    qid = job_db.get_job(ident)['question']['question_id']
    try:
        job.cancel()
        job.cancel()
        assert not job.try_answer(qid, {'ok': True})
        with pytest.raises(JobCancelled):
            await asyncio.wait_for(waiting, 2)
        assert failures == [target]
        assert job_db.get_job(ident)['question'] is None
    finally:
        if not waiting.done():
            waiting.cancel()
            await asyncio.gather(waiting, return_exceptions=True)


async def test_answered_notification_failure_keeps_confirmation(job_db, monkeypatch):
    failures = _fail_write(job_db, monkeypatch, 'answered')
    registry = JobRegistry(job_db, None)
    writes = []

    async def body(job):
        answer = await job.ask('confirm', {})
        writes.append(answer['choice'])
        return {'saved': 1}

    job = registry.create('example', '确认', {}, body)
    async with asyncio.timeout(2):
        while not job._answer_future:
            await asyncio.sleep(0)
        qid = job_db.get_job(job.id)['question']['question_id']
        assert registry.answer(job.id, qid, {'choice': 'yes'})
        while not job.done:
            await asyncio.sleep(0)
    assert failures == ['answered'] and writes == ['yes']
    row = job_db.get_job(job.id)
    assert row['status'] == 'succeeded' and row['question'] is None
    assert not registry.answer(job.id, qid, {'choice': 'yes'})


@pytest.mark.parametrize('target', ['waiting_input', 'question', 'status'])
async def test_required_writes_still_raise(job_db, monkeypatch, target):
    failures = _fail_write(job_db, monkeypatch, target)
    ident = job_db.create_job('example', '确认', {})
    job = Job(JobRegistry(job_db, None), ident, 'example', '确认')
    with pytest.raises(OSError, match='synthetic-private-detail'):
        if target == 'status':
            job._emit('status', {'status': 'succeeded'})
        else:
            await asyncio.wait_for(job.ask('confirm', {}), 2)
    assert failures == [target]
    assert job._answer_future is None
    assert job_db.get_job(ident)['question'] is None
    assert not any(e['kind'] == 'answered' for e in job_db.get_events(ident))


async def test_terminal_update_failure_is_not_a_progress_warning(job_db, monkeypatch):
    failures = _fail_write(job_db, monkeypatch, 'succeeded')
    registry = JobRegistry(job_db, None)
    job = registry.create('example', '校验', {}, lambda job: asyncio.sleep(0, {'saved': 1}))
    async with asyncio.timeout(2):
        while not job.done:
            await asyncio.sleep(0)
    assert failures == ['succeeded']
    assert job_db.get_job(job.id)['status'] == 'failed'
    events = job_db.get_events(job.id)
    assert [e['data']['status'] for e in events if e['kind'] == 'status'] == ['failed']


async def test_cancel_during_question_publication_does_not_leave_waiter(job_db, monkeypatch):
    ident = job_db.create_job('example', '确认', {})
    job = Job(JobRegistry(job_db, None), ident, 'example', '确认')
    add = job_db.add_event

    def cancel_on_question(job_id, kind, data):
        seq = add(job_id, kind, data)
        if kind == 'question':
            job.cancel()
        return seq

    monkeypatch.setattr(job_db, 'add_event', cancel_on_question)
    with pytest.raises(JobCancelled):
        await asyncio.wait_for(job.ask('confirm', {}), 1)
    assert job_db.get_job(ident)['question'] is None


async def test_stopping_notification_failure_allows_force_stop(job_db, monkeypatch):
    failures = _fail_write(job_db, monkeypatch, 'stopping')
    kind = 'texts.translate-all.dialogue'
    ident = job_db.create_job(kind, '翻译', {})
    job = Job(JobRegistry(job_db, None), ident, kind, '翻译')
    job.cancel()
    assert job.cancel_event.is_set() and not job.abort_event.is_set()
    job.cancel(immediate=True)
    job.cancel(immediate=True)
    assert job.abort_event.is_set()
    assert failures == ['stopping', 'stopping']
    assert '中止当前请求' in job_db.get_job(ident)['stage']


@pytest.mark.parametrize(('result', 'text'), [
    ({'budget_reached': True, 'failed': 0}, '预算'),
    ({'restored': 3, 'conflicts': 2}, '2 项冲突'),
    ({'translated': 1, 'total': 4, 'stashed': 0}, '3 项未完成'),
])
async def test_success_with_incomplete_scope_ends_with_warning(tmp_path, result, text):
    db = AppDatabase(tmp_path / 'app.db')
    registry = JobRegistry(db, None)
    try:
        handle = registry.create('names.review', '检查', {}, lambda job: asyncio.sleep(0, result))
        while not handle.done:
            await asyncio.sleep(0)
        rows = db.get_events(handle.id)
        assert rows[-1]['data']['status'] == 'succeeded'
        assert rows[-2]['kind'] == 'log' and rows[-2]['data']['category'] == 'partial'
        assert text in rows[-2]['data']['text']
    finally:
        db.close()


def test_counters_keep_phase_and_fraction_for_decimal_sizes():
    from server.jobs.task_log import Milestones, entry
    steps = Milestones()
    assert steps.update(.10, '正在下载... (1.1/100.0 MB)', 1) == 'stage'
    assert steps.update(.12, '正在下载... (1.2/100.0 MB)', 2) == ''
    assert steps.update(.15, '正在下载... (2.3/100.0 MB)', 3) == 'stage'
    assert steps.update(.16, '正在下载... (2.4/100.0 MB)', 13) == 'stage'
    assert entry('stage', '  正在下载...   (2/10 MB)\n')['text'] == '正在下载… (2/10 MB)'
    assert entry('detail', '自动重试第 2 批，成功 1/2')['category'] == 'batch'


def test_task_log_distinguishes_manual_skips_from_failures_and_keeps_short_batches():
    from server.jobs.task_log import outcome, Milestones
    event = dict(status='succeeded', result={'translated': 1, 'total': 2, 'stashed': 0})
    info = outcome(event, 'texts.translate-all.dialogue')
    assert info['category'] == 'status' and '跳过 1 条' in info['text']
    count = outcome(event, 'names.refresh-characters')
    assert count['category'] == 'status' and count['text'] == '已提取 2 个角色'
    for state, text in (('partial', '部分就绪'), ('deferred', '已延后')):
        entry = outcome(dict(status='succeeded', result={'state': state}), 'names.prepare')
        assert entry['category'] == 'partial' and text in entry['text']
    steps = Milestones()
    for i in range(1, 3):
        assert steps.update(.1, f'精审·双跑（第 {i}/10 批完成）', 1) == 'batch'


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
