"""真实任务、选区、结果持久化和大项目重启回归。"""
import asyncio
import os
from pathlib import Path
import subprocess
import sys
import threading

from live_app import running_project, wait_job
from translator import AITranslator


async def configure(client):
    cfg = dict(name='offline', provider='custom', api_base='http://127.0.0.1:1/v1',
               api_key='fixture-only', model='mock', max_context=8192, max_tokens=2048)
    (await client.post('configs', json=cfg)).raise_for_status()
    (await client.post('configs/offline/activate', json={})).raise_for_status()
    if hasattr(client, 'project'):
        (await client.get(client.project)).raise_for_status()


URL = '/names/translate-all'


def selection(*ids):
    return dict(ids=list(ids), project='sample', expected_identities={
        str(i): dict(display_name=f'Anna{i}', variable=f'a{i}') for i in ids})


async def test_selected_names_retry_only_missing(tmp_path, monkeypatch):
    calls = []

    def model(self, prompt, **kw):
        calls.append(prompt)
        if len(calls) == 2:
            return '**性格特点**：无效格式'
        return '【人名翻译】\n中文名：安娜\n性格特点：沉稳'

    monkeypatch.setattr(AITranslator, 'analyze_text', model)
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        for ids in ([], [1, 1], [False], [0], [2, 999], None):
            res = await client.post(client.project + URL, json=dict(ids=ids, project='sample'))
            assert res.status_code in (400, 409, 422)
        assert (await client.post(client.project + URL, json=dict(ids=[1], project='other'))).status_code == 409
        assert not calls and not state.app_db.list_jobs()
        stale = selection(1)
        stale['expected_identities']['1']['variable'] = 'replaced'
        assert (await client.post(client.project + URL, json=stale)).status_code == 409
        payload = selection(1, 3)
        job = (await client.post(client.project + URL, json=payload)).raise_for_status().json()['job_id']
        failed = await wait_job(client, job, 'failed')
        assert '1 个角色未完成' in failed['error']
        assert len(calls) == 2
        assert set(state.app_db.job_scope(job)['entries']) == {'1', '3'}
        retry = (await client.post(f'jobs/{job}/resume')).raise_for_status().json()['job_id']
        await wait_job(client, retry, 'succeeded')
        assert len(calls) == 3 and 'Anna3' in calls[-1]
        data = (await client.get(client.project + '/names')).json()
        assert {r['id'] for r in data['rows'] if r['name_done'] or r['analyzed']} == {1, 3}
        assert data['translated'] == data['analyzed'] == 2
        assert (await client.post(client.project + URL, json=payload)).json()['job_id'] is None
        assert len(calls) == 3


async def test_manual_edit_and_partial_reply(tmp_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    calls = []

    def model(self, prompt, **kw):
        calls.append(prompt)
        if len(calls) == 1:
            entered.set()
            assert release.wait(8)
            return '【人名翻译】\n中文名：模型名'
        return '性格特点：沉稳'

    monkeypatch.setattr(AITranslator, 'analyze_text', model)
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        job = (await client.post(client.project + URL, json=selection(1))).json()['job_id']
        try:
            assert await asyncio.to_thread(entered.wait, 5)
            await state.db_call(state.db.update_character_cn_name, 'Anna1', '人工名', 'a1')
        finally:
            release.set()
        await wait_job(client, job, 'failed')
        retry = (await client.post(f'jobs/{job}/resume')).json()['job_id']
        await wait_job(client, retry, 'succeeded')
        row = await state.db_call(state.db.get_character_by_name, 'a1')
        assert row['cn_name'] == '人工名' and '沉稳' in row['profile_json']
        assert len(calls) == 2 and '【人名翻译】' not in calls[-1]


def test_overview_concurrent_reads_after_restart(tmp_path):
    # 原故障会卡住整个解释器，必须由父进程限制时间。
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, RT_HOME=str(tmp_path), PYTHONPATH=os.pathsep.join(
        str(root / p) for p in ('.', 'src', 'tests')))
    subprocess.run([sys.executable, '-c',
                    'import asyncio, os; from pathlib import Path; '
                    'from test_names_batch import overview; '
                    'asyncio.run(overview(Path(os.environ["RT_HOME"])))'],
                   cwd=root, env=env, timeout=50, check=True)


async def overview(home):
    from scripts.smoke import seed
    from server.app import create_app
    import httpx
    seed(home)
    for first in (True, False):
        app = create_app(home)
        async with app.router.lifespan_context(app):
            state = app.state.app_state
            info = await state.workspaces.open('sample', False, '')
            db = state.workspaces.sessions[info['sid']].runtime.db
            if first:
                db.update_character_cn_name('Anna1', '安娜', 'a1')
                db.insert_dialogues([dict(file_path='scene.rpy', line_number=i,
                                          character='a1', original_text=f'Hello Anna1 {i}',
                                          translated_text=f'你好安娜 {i}', is_translated=True)
                                     for i in range(45000)])
                continue
            assert db.get_dialogue_count()['translated'] == 45000
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url='http://127.0.0.1/api/') as client:
                tab = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
                client.project = 'sessions/' + tab['sid']
                responses = await asyncio.gather(*(client.get(path) for path in (
                    client.project + '/names/review/count', client.project + '/export/info', 'health')),
                    asyncio.to_thread(db._review_rows, True), asyncio.to_thread(db.get_all_dialogues))
                assert all(r.status_code == 200 for r in responses[:3])
                assert len(responses[3]) == 45130 and len(responses[4]) == 45065
                assert any(row['dst'] for row in responses[3]), '未触发渲染模板读取路径'
                assert (await client.get('health')).json()['ok']


async def test_batch_modes_and_malformed_single(tmp_path, monkeypatch):
    calls = []

    def rename(self, name, **kw):
        calls.append(name)
        return '安娜'

    def analyze(self, prompt, **kw):
        calls.append('analysis')
        return '性格特点：温和' if len(calls) == 2 else 'invalid'

    monkeypatch.setattr(AITranslator, 'translate_name', rename)
    monkeypatch.setattr(AITranslator, 'analyze_text', analyze)
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        for mode in ('name', 'analyze'):
            res = await client.post(client.project + URL, json=dict(selection(2), mode=mode))
            await wait_job(client, res.json()['job_id'], 'succeeded')
            row = await state.db_call(state.db.get_character_by_name, 'a2')
            assert row['cn_name'] == '安娜'
            assert bool(row['profile_json']) == (mode == 'analyze')
        with state.jobs.claim_one('sample', 'names', 2):
            busy = await client.post(client.project + '/names/Anna2/translate', json={'mode': 'analyze', 'variable': 'a2'})
            assert busy.status_code == 409 and busy.json()['error']['code'] == 'JOB_ACTIVE'
        res = await client.post(client.project + '/names/Anna2/translate', json={'mode': 'analyze', 'variable': 'a2'})
        assert res.status_code == 422 and res.json()['error']['code'] == 'INCOMPLETE_NAME'
        assert calls == ['Anna2', 'analysis', 'analysis']
        assert (await state.db_call(state.db.get_profile, 'a2')) == {'性格特点': '温和'}


def test_same_display_names_and_stale_identity(tmp_path):
    from database import ProjectDatabase

    db = ProjectDatabase(str(tmp_path / 'people.db'))
    db.connect()
    try:
        db.insert_characters([dict(display_name='Anna', variable='a', cn_name='人工名'),
                              dict(display_name='Anna', variable='b', cn_name='')])
        item = dict(db.get_characters()[1], resume_action='both')
        assert not db.save_character_result(dict(item, variable='missing'), '错名', {'性格特点': '错'})
        assert not db.save_character_result(dict(item, display_name='other'), '错名', {'性格特点': '错'})
        assert not db.save_character_result(item, '译名', None)
        assert db.save_character_result(dict(item, resume_action='analyze'), '', {'性格特点': '温和'})
        db.close()
        db.connect()
        first, second = db.get_characters()
        assert first['cn_name'] == '人工名' and not first['profile_json']
        assert second['cn_name'] == '译名' and '温和' in second['profile_json']
    finally:
        db.close()


async def test_existing_name_note_is_flagged_without_modifying_it(tmp_path):
    async with running_project(tmp_path) as (client, state):
        for value, flagged in [('安娜（译注：音译）', True), ('安娜（短信）', False)]:
            await state.db_call(state.db.update_character_cn_name, 'Anna1', value, variable='a1')
            data = (await client.get(client.project + '/names')).raise_for_status().json()
            row = next(r for r in data['rows'] if r['variable'] == 'a1')
            assert row['name_note'] is flagged
            assert row['translated'] == value and row['name_done']
            assert (await state.db_call(state.db.get_character_by_name, 'Anna1'))['cn_name'] == value
        assert not state.app_db.list_jobs()
