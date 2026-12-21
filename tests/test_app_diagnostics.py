import json

from logger import TranslationLogger, begin_trace, end_trace


def test_release_context(tmp_path):
    logger = TranslationLogger(root=tmp_path, production=True)
    path = tmp_path / 'logs/app.log'
    token = begin_trace('first')
    try:
        logger.info('other job', 'task')
    finally:
        end_trace(token)
    token = begin_trace('second')
    try:
        logger.warning('attempt=2 api_key=private-token', 'model')
        assert path.read_text() == ''
        try:
            raise ValueError('private text')
        except ValueError:
            logger.exception('failed Authorization: Bearer fakekey', 'task')
    finally:
        end_trace(token)
    data = path.read_text(encoding='utf-8')
    record = json.loads(data)
    assert record['id'] == 'second' and 'attempt=2' in record['steps'][0]
    assert record['exception'] == 'ValueError' and 'test_release_context' in record['frames'][-1]
    assert all(word not in data for word in ('other job', 'private-token', 'fakekey', 'private text'))
    logger.set_verbose(True)
    logger.debug('diagnostic details')
    assert 'diagnostic details' in path.read_text(encoding='utf-8')
    logger = TranslationLogger(root=tmp_path, production=True)
    assert not logger.status()['verbose']


def test_development_and_move(tmp_path):
    logger = TranslationLogger(root=tmp_path, production=False)
    logger.debug('first')
    logger.relocate(tmp_path / 'new')
    logger.info('second')
    assert 'first' in (tmp_path / 'logs/app.log').read_text()
    assert 'second' in (tmp_path / 'new/logs/app.log').read_text()


async def test_failure_correlated(tmp_path):
    import asyncio
    import httpx
    from types import SimpleNamespace
    from server.app import create_app
    from server.appdb import AppDatabase
    from server.jobs.registry import JobRegistry
    from server.jobs.events import EventBus
    logger = TranslationLogger(root=tmp_path, production=True)
    app = create_app(tmp_path)
    app.state.app_state = SimpleNamespace(logger=logger)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url='http://localhost') as client:
        response = await client.post('/api/logs/client', json={
            'id': '123456789abc', 'type': 'TypeError', 'source': 'vue'})
        assert response.status_code == 200
        response = await client.post('/api/logs/client', json={})
        assert response.status_code == 422
        assert response.headers['X-Error-ID']
        error_id = response.headers['X-Error-ID']
        lines = (tmp_path / 'logs/app.log').read_text(encoding='utf-8').splitlines()
        assert any(row['id'] == error_id and 'HTTP 422' in row['event'] for row in map(json.loads, lines))
    db = AppDatabase(tmp_path / 'jobs.db')
    jobs = JobRegistry(db, EventBus())

    async def fail(job):
        raise ValueError('api_key=fake-secret')
    job = jobs.create('test', 'demo', {}, fail)
    await asyncio.sleep(0)
    assert job.id in db.get_job(job.id)['error']
    db.close()
    data = (tmp_path / 'logs/app.log').read_text(encoding='utf-8')
    assert job.id in data and '123456789abc' in data and 'fake-secret' not in data


def test_report_is_allowlisted(tmp_path):
    import io
    import zipfile
    from server.api.logs import build_report
    logger = TranslationLogger(root=tmp_path, production=True)
    token = begin_trace('abc123')
    try:
        logger.info('user name and game content')
        logger.error('api_key=fake-secret map text')
    finally:
        end_trace(token)
    with zipfile.ZipFile(io.BytesIO(build_report(logger))) as z:
        assert z.namelist() == ['diagnostics.json']
        data = z.read('diagnostics.json').decode()
    assert 'abc123' in data
    for marker in ('fake-secret', 'game content', 'map text', str(tmp_path)):
        assert marker not in data
