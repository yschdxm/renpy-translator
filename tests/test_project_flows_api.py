"""P0 真实流程测试：项目 API（建项/zip/导入/更新/复核/重命名/删除/项目包与安全边界）。"""
from upload_client import post_upload
import io
import json
import time
import zipfile
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from server.app import create_app


def _make_game_dir(root: Path, *, script: str = 'label start:\n    "Hello"\n',
                   tl_files: dict[str, str] | None = None) -> Path:
    gdir = root / 'game'
    gdir.mkdir(parents=True, exist_ok=True)
    (gdir / 'script.rpy').write_text(script, encoding='utf-8')
    (root / 'renpy').mkdir(exist_ok=True)
    (root / 'renpy' / '__init__.py').write_text('version_tuple = (8, 3, 0, 0)\n', encoding='utf-8')
    for rel, content in (tl_files or {}).items():
        p = gdir / 'tl' / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
    return root


def _make_zip_bytes(files: dict[str, str | bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _wait_job(client: TestClient, state, job_id: str, *,
              allow_waiting: bool = False, timeout: float = 10.0) -> dict:
    """等待后台任务到达终态（allow_waiting=True 时也可停在 waiting_input）。"""
    targets = ('succeeded', 'failed', 'cancelled', 'interrupted')
    if allow_waiting:
        targets += ('waiting_input',)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = state.app_db.get_job(job_id)
        if job and job['status'] in targets:
            return job
        time.sleep(0.02)
    raise AssertionError(f'任务超时未完成: {job_id}')


def _answer_job(client: TestClient, state, job_id: str, answer: dict) -> None:
    # 任务写入 waiting_input 后还要发布问题。和界面一样，先经服务读取问题，
    # 避免测试线程在事件循环尚未完成发布时直接读取内存句柄。
    snapshot = client.get(f'/api/jobs/{job_id}').raise_for_status().json()
    assert snapshot['status'] == 'waiting_input'
    qid = snapshot['question']['question_id']
    handle = state.jobs.get(job_id)
    assert qid and handle is not None and handle._question_id == qid
    r = client.post(f'/api/jobs/{job_id}/answer',
                    json={'question_id': qid, 'answer': answer})
    assert r.status_code == 200, r.text


def _install_fake_sdk(monkeypatch, sdk_dir: Path, tl_script: str):
    sdk_dir.mkdir(parents=True, exist_ok=True)

    class FakeSDKManager:
        def __init__(self, sdk_path=''):
            self.sdk_path = sdk_path

        def generate_translations(self, game_dir, language, cancel_event=None):
            tl = Path(game_dir) / 'game' / 'tl' / language
            tl.mkdir(parents=True, exist_ok=True)
            (tl / 'script.rpy').write_text(tl_script, encoding='utf-8')
            return {'success': True, 'message': 'ok', 'output': ''}

    monkeypatch.setattr('sdk_manager.SDKManager', FakeSDKManager, raising=True)


def _setup_sdk_getter(state, sdk_dir: Path, monkeypatch):
    monkeypatch.setattr(state, 'resolve_sdk_path', lambda gd=None: str(sdk_dir))

    async def _fake_ensure(st, game_dir, job, action='创建', progress=None):
        return str(sdk_dir)

    monkeypatch.setattr('server.sdk_download.ensure_sdk', _fake_ensure)


@pytest.fixture
def api_env(tmp_path, monkeypatch):
    root = tmp_path / 'rt_root'
    root.mkdir()
    app = create_app(root=root)
    with TestClient(app) as client:
        state = app.state.app_state
        # 更新后的后台任务与建项内置的真实本地扫描分开测试
        monkeypatch.setattr('server.api.embedded.schedule_local_scan', lambda *a, **k: None)
        yield client, state, tmp_path


def test_api_create_validation_and_duplicate_name(api_env):
    client, state, tmp_path = api_env
    # 空名称、缺目录
    assert client.post('/api/projects/create', json={'name': '   ', 'game_dir': 'x'}).status_code == 400
    assert client.post('/api/projects/create', json={'name': 'demo', 'game_dir': ''}).status_code == 400
    assert post_upload(client, '/api/projects/create-zip',
                       data={'name': '   '},
                       files={'file': ('g.zip', b'PK', 'application/zip')}).status_code == 400

    db = state.project_manager.create_project('exists', '')
    db.close()
    assert client.post('/api/projects/create', json={'name': 'exists', 'game_dir': str(tmp_path)}).status_code == 409
    assert post_upload(client, '/api/projects/create-zip',
                       data={'name': 'exists'},
                       files={'file': ('g.zip', b'PK', 'application/zip')}).status_code == 409


def test_api_create_dir_official_chinese_confirm_and_list_meta(api_env, monkeypatch):
    """建项（目录）遇到官中等待确认 → 选 keep → 完成并验证列表/meta/数据库。"""
    client, state, tmp_path = api_env
    sdk_dir = tmp_path / 'sdk'
    _install_fake_sdk(
        monkeypatch, sdk_dir,
        'translate chinese start_1:\n    # "Hello"\n    "你好"\n',
    )
    _setup_sdk_getter(state, sdk_dir, monkeypatch)

    game = _make_game_dir(
        tmp_path / 'src_game',
        tl_files={'schinese/script.rpy': 'translate chinese start_1:\n    "你好"\n'},
    )
    resp = client.post('/api/projects/create',
                       json={'name': 'alpha', 'game_dir': str(game), 'backup': False})
    assert resp.status_code == 200
    job_id = resp.json()['job_id']

    job = _wait_job(client, state, job_id, allow_waiting=True)
    assert job['status'] == 'waiting_input'
    _answer_job(client, state, job_id, {'action': 'keep'})

    job = _wait_job(client, state, job_id)
    assert job['status'] == 'succeeded', job

    # 列表与 meta
    lst = client.get('/api/projects').json()
    assert len(lst) == 1 and lst[0]['name'] == 'alpha'
    meta = client.get('/api/projects/alpha/meta').json()
    assert meta['name'] == 'alpha'
    assert job['result']['project_id'] == meta['project_id'] == lst[0]['project_id']
    assert job['result']['generation'] == meta['generation'] == lst[0]['generation']
    assert client.get('/api/projects/missing/meta').status_code == 404


@pytest.mark.parametrize('answer', [{'action': 'keep'}, {'action': 'cancel'}, {'action': 'delete'}, {'ok': True}])
def test_other_layers_wait_for_consent_and_never_delete(api_env, monkeypatch, answer):
    client, state, tmp_path = api_env
    sdk = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk, 'translate chinese s_1:\n    # "Hello"\n    ""\n')
    _setup_sdk_getter(state, sdk, monkeypatch)
    other = 'translate Chinese strings:\n    old "A"\n    new "other"\n'
    src = _make_game_dir(tmp_path / 'orig', tl_files={'chinese/other.rpy': other})
    job_id = client.post('/api/projects/create', json={
        'name': 'mix', 'game_dir': str(src), 'backup': False,
    }).raise_for_status().json()['job_id']
    assert _wait_job(client, state, job_id, allow_waiting=True)['status'] == 'waiting_input'
    question = client.get('/api/jobs/' + job_id).raise_for_status().json()['question']
    assert question['payload']['other_layers'] == ['Chinese']
    assert question['payload']['has_target'] is False
    assert '不会导入本项目' in question['payload']['body']
    assert 'Chinese' in question['payload']['body']
    assert question['payload']['target_layer'] == 'chinese'
    _answer_job(client, state, job_id, answer)
    job = _wait_job(client, state, job_id)
    assert (src / 'game/tl/chinese/other.rpy').read_text(encoding='utf-8') == other
    assert job['id'] in {r['id'] for r in client.get('/api/jobs').json()}
    if answer.get('action') != 'keep':
        assert job['status'] == 'cancelled'
        assert not state.project_manager.project_exists('mix')
        return
    assert job['status'] == 'succeeded', job
    work = state.project_manager.project_dir('mix') / 'game'
    assert (work / 'game/tl/chinese/other.rpy').read_text(encoding='utf-8') == other
    db = state.project_manager.open_project('mix')
    try:
        assert {d['tl_language'] for d in db.get_all_dialogues()} == {'chinese'}
        assert ('Chinese', 0) in [tuple(r) for r in db._conn.execute(
            'SELECT tl_language, is_active_layer FROM tl_units')]
    finally:
        db.close()
    sid = client.post('/api/sessions', json={'name': 'mix'}).raise_for_status().json()['sid']
    records = client.get(f'/api/sessions/{sid}/jobs').raise_for_status().json()
    assert any(r['id'] == job_id and r['status'] == 'succeeded' for r in records)


@pytest.mark.parametrize(('folder', 'action'), [
    ('chinese', 'keep'), ('schinese', 'keep'), ('chinese', 'delete'),
    ('schinese', 'delete'), ('chinese', 'cancel'),
])
def test_import_schinese_or_retranslate(api_env, monkeypatch, folder, action):
    client, state, tmp_path = api_env
    sdk = tmp_path / 'sdk'
    # 同名目录与标识的新项目沿用游戏原名，重译则生成项目默认模板。
    language = folder if action == 'keep' else 'chinese'
    _install_fake_sdk(monkeypatch, sdk, f'translate {language} s_1:\n    # "Hello"\n    ""\n')
    _setup_sdk_getter(state, sdk, monkeypatch)
    original = ('\ufeff# translate schinese strings:\r\n'
                'translate schinese strings:\r\n    old "Play"\r\n    new "开始"\r\n'
                'translate schinese intro_1:\r\n    # "Welcome"\r\n    "欢迎 schinese"\r\n').encode()
    file = f'{folder}/existing.rpy'
    src = _make_game_dir(tmp_path / 'orig', tl_files={file: '', 'tchinese/other.rpy': '# untouched'})
    (src / 'game/tl' / file).write_bytes(original)
    job_id = client.post('/api/projects/create', json={
        'name': 'simple', 'game_dir': str(src), 'backup': False, 'target_locale': 'zh-Hans',
    }).raise_for_status().json()['job_id']
    assert _wait_job(client, state, job_id, allow_waiting=True)['status'] == 'waiting_input'
    payload = client.get('/api/jobs/' + job_id).json()['question']['payload']
    assert payload['keep_label'] == '导入已有译文'
    assert payload['translation_choice'] == 'create' and 'other_layers' not in payload
    _answer_job(client, state, job_id, {'action': action})
    job = _wait_job(client, state, job_id)
    assert (src / 'game/tl' / file).read_bytes() == original
    if action == 'cancel':
        assert job['status'] == 'cancelled' and not state.project_manager.project_exists('simple')
        return
    assert job['status'] == 'succeeded', job
    tl = state.project_manager.project_dir('simple') / 'game/game/tl'
    assert (tl / 'tchinese/other.rpy').read_text() == '# untouched'
    work = tl / language / 'existing.rpy'
    if action == 'keep':
        assert work.read_bytes() == original.replace(b'\ntranslate schinese ', f'\ntranslate {language} '.encode())
    else:
        assert not work.exists() and not (tl / 'schinese').exists()
    db = state.project_manager.open_project('simple')
    try:
        imported = action == 'keep'
        assert [tuple(r) for r in db._conn.execute('SELECT original_text, translated_text, tl_language FROM ui_texts')] == (
            [('Play', '开始', language)] if imported else [])
        assert {r['original_text']: r['translated_text'] for r in db.get_all_dialogues()} == (
            {'Hello': '', 'Welcome': '欢迎 schinese'} if imported else {'Hello': ''})
    finally:
        db.close()


@pytest.mark.parametrize('action', ['keep', 'delete'])
def test_schinese_update_keeps_human_edits(api_env, monkeypatch, action):
    client, state, tmp_path = api_env
    sdk = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk, 'translate chinese s_1:\n    # "Hello"\n    ""\n')
    _setup_sdk_getter(state, sdk, monkeypatch)
    jid = client.post('/api/projects/create', json={
        'name': 'updated', 'game_dir': str(_make_game_dir(tmp_path / 'v1')), 'backup': False,
    }).raise_for_status().json()['job_id']
    assert _wait_job(client, state, jid)['status'] == 'succeeded'
    db = state.project_manager.open_project('updated')
    db.update_dialogue(db.get_all_dialogues()[0]['id'], '人工译文')
    db.close()
    v2 = _make_game_dir(tmp_path / 'v2', tl_files={
        'chinese/existing.rpy': 'translate schinese strings:\n    old "Greeting"\n    new "问候"\n',
    })
    jid = client.post('/api/projects/updated/update', json={
        'game_dir': str(v2), 'backup': False,
    }).raise_for_status().json()['job_id']
    assert _wait_job(client, state, jid, allow_waiting=True)['status'] == 'waiting_input'
    payload = client.get('/api/jobs/' + jid).json()['question']['payload']
    assert payload['translation_choice'] == 'update'
    _answer_job(client, state, jid, {'action': action})
    job = _wait_job(client, state, jid)
    assert job['status'] == 'succeeded', job
    db = state.project_manager.open_project('updated')
    try:
        assert db.get_all_dialogues()[0]['translated_text'] == '人工译文'
        assert [r[0] for r in db._conn.execute('SELECT translated_text FROM ui_texts')] == (
            ['问候'] if action == 'keep' else [])
    finally:
        db.close()


def test_schinese_shared_entries_do_not_duplicate_or_displace_target(api_env, monkeypatch):
    client, state, tmp_path = api_env
    sdk = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk, 'translate chinese s_1:\n    # "Hello"\n    ""\n')
    _setup_sdk_getter(state, sdk, monkeypatch)
    original = ('\ufefftranslate schinese intro_1:\n    # "Welcome"\n    "旧版"\n'
                'translate schinese strings:\n    old "Play"\n    new "游玩"\n'
                '    old "Quit"\n    new "退出"\n    old "Next"\n    new "下一步"\n'
                'translate tchinese strings:\n    old "Play"\n    new "遊玩"\n')
    src = _make_game_dir(tmp_path / 'v2', tl_files={
        'chinese/existing.rpy': original,
        'chinese/current.rpy': ('translate chinese intro_1:\n    # "Welcome"\n    "欢迎"\n'
                                'translate chinese strings:\n    old "Play"\n    new "开始"\n'
                                '    old "Next"\n    new ""\n'),
    })
    compiled = src / 'game/tl/chinese/existing.rpyc'
    compiled.write_bytes(b'old')
    jid = client.post('/api/projects/create', json={
        'name': 'coexist', 'game_dir': str(src), 'backup': False,
    }).raise_for_status().json()['job_id']
    assert _wait_job(client, state, jid, allow_waiting=True)['status'] == 'waiting_input'
    payload = client.get('/api/jobs/' + jid).json()['question']['payload']
    assert payload['other_layers'] == ['tchinese'] and payload['has_target']
    _answer_job(client, state, jid, {'action': 'keep'})
    job = _wait_job(client, state, jid)
    assert job['status'] == 'succeeded', job
    assert compiled.read_bytes() == b'old'
    tl = state.project_manager.project_dir('coexist') / 'game/game/tl/chinese'
    assert not (tl / 'existing.rpyc').exists() and not (tl / 'existing.rpyc.orig').exists()
    assert 'translate tchinese strings:' in (tl / 'existing.rpy').read_text(encoding='utf8')
    db = state.project_manager.open_project('coexist')
    try:
        assert [r['translated_text'] for r in db.get_all_dialogues() if r['original_text'] == 'Welcome'] == ['欢迎']
        assert sorted(r[0] for r in db._conn.execute('SELECT translated_text FROM ui_texts')) == sorted(
            ['开始', '退出', '下一步'])
        assert {tuple(r) for r in db._conn.execute(
            'SELECT translated_text, tl_language FROM tl_units WHERE is_active_layer=0')} >= {
                ('游玩', 'schinese'), ('旧版', 'schinese'), ('遊玩', 'tchinese')}
    finally:
        db.close()


def test_mixed_layer_update_cancel_restores_and_keep_preserves_case(api_env, monkeypatch):
    client, state, tmp_path = api_env
    sdk = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk, 'translate chinese s_1:\n    # "Hello"\n    ""\n')
    _setup_sdk_getter(state, sdk, monkeypatch)
    src = _make_game_dir(tmp_path / 'v1')
    jid = client.post('/api/projects/create', json={
        'name': 'mixed', 'game_dir': str(src), 'backup': False,
    }).raise_for_status().json()['job_id']
    assert _wait_job(client, state, jid)['status'] == 'succeeded'
    db = state.project_manager.open_project('mixed')
    db.update_dialogue(db.get_all_dialogues()[0]['id'], 'human')
    db.close()
    text = ('translate Chinese strings:\n    old "Greeting"\n    new "Other"\n\n'
            'translate chinese strings:\n    old "Greeting"\n    new "Target"\n')
    v2 = _make_game_dir(tmp_path / 'v2', tl_files={'chs/lang.rpy': text})
    for action in ('cancel', 'keep'):
        jid = client.post('/api/projects/mixed/update', json={
            'game_dir': str(v2), 'backup': False,
        }).raise_for_status().json()['job_id']
        assert _wait_job(client, state, jid, allow_waiting=True)['status'] == 'waiting_input'
        question = client.get('/api/jobs/' + jid).raise_for_status().json()['question']
        assert question['payload']['other_layers'] == ['Chinese']
        assert question['payload']['has_target'] is True
        assert '部分译文' in question['payload']['body']
        _answer_job(client, state, jid, {'action': action})
        job = _wait_job(client, state, jid)
        assert job['status'] == ('cancelled' if action == 'cancel' else 'succeeded'), job
        db = state.project_manager.open_project('mixed')
        try:
            assert db.get_all_dialogues()[0]['translated_text'] == 'human'
            if action == 'keep':
                assert [r[0] for r in db._conn.execute(
                    "SELECT translated_text FROM ui_texts WHERE original_text='Greeting'")] == ['Target']
        finally:
            db.close()
    assert (v2 / 'game/tl/chs/lang.rpy').read_text(encoding='utf8') == text
    work = state.project_manager.project_dir('mixed') / 'game'
    assert (work / 'game/tl/chinese/lang.rpy').read_text(encoding='utf8') == text


def test_api_create_zip_and_missing_dir_cleanup(api_env, monkeypatch):
    """zip 建项成功且 game_dir 置空；不存在目录建项失败并清理半成品。"""
    client, state, tmp_path = api_env
    sdk_dir = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk_dir, 'translate chinese s_1:\n    "Hi"\n')
    _setup_sdk_getter(state, sdk_dir, monkeypatch)

    zbytes = _make_zip_bytes({
        'Game/game/script.rpy': 'label s:\n    "Hi"\n',
        'Game/renpy/__init__.py': 'version_tuple = (8, 3, 0, 0)\n',
    })
    resp = post_upload(client,
        '/api/projects/create-zip',
        data={'name': 'fromzip', 'backup': 'false'},
        files={'file': ('Game.zip', zbytes, 'application/zip')},
    )
    assert resp.status_code == 200
    job = _wait_job(client, state, resp.json()['job_id'])
    assert job['status'] == 'succeeded', job
    db = state.project_manager.open_project('fromzip')
    assert db.get_meta('game_dir') == ''
    db.close()

    # 不存在目录 -> failed，不残留项目
    bad = client.post('/api/projects/create',
                      json={'name': 'ghost', 'game_dir': str(tmp_path / 'nope'), 'backup': False})
    job_bad = _wait_job(client, state, bad.json()['job_id'])
    assert job_bad['status'] == 'failed'
    assert not state.project_manager.project_exists('ghost')


def test_api_create_official_chinese_cancel_cleans_project(api_env, monkeypatch):
    """官中确认选 cancel（或旧布尔 False）后任务取消且删除半成品项目目录。"""
    client, state, tmp_path = api_env
    sdk_dir = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk_dir, 'translate chinese s_1:\n    "Hi"\n')
    _setup_sdk_getter(state, sdk_dir, monkeypatch)

    game = _make_game_dir(
        tmp_path / 'cancel_game',
        tl_files={'zh/script.rpy': 'translate chinese s_1:\n    "嗨"\n'},
    )
    resp = client.post('/api/projects/create',
                       json={'name': 'cancelme', 'game_dir': str(game), 'backup': False})
    job_id = resp.json()['job_id']
    assert _wait_job(client, state, job_id, allow_waiting=True)['status'] == 'waiting_input'
    _answer_job(client, state, job_id, {'ok': False})
    assert _wait_job(client, state, job_id)['status'] == 'cancelled'
    assert not state.project_manager.project_exists('cancelme')


def test_api_update_dir_zip_busy_guard_and_review_actions(api_env, monkeypatch):
    """更新校验（不存在/忙碌/缺目录）、目录与 zip 更新、update-report 与复核 apply/dismiss。"""
    client, state, tmp_path = api_env
    sdk_dir = tmp_path / 'sdk'
    _install_fake_sdk(
        monkeypatch, sdk_dir,
        'translate chinese s_1:\n    # "Hello"\n    ""\n',
    )
    _setup_sdk_getter(state, sdk_dir, monkeypatch)

    # 先创建项目并设为当前项目
    v1 = _make_game_dir(tmp_path / 'v1', script='label s:\n    "Hello"\n')
    r = client.post('/api/projects/create',
                    json={'name': 'upd', 'game_dir': str(v1), 'backup': False})
    assert _wait_job(client, state, r.json()['job_id'])['status'] == 'succeeded'


    # 404/400 前置校验
    assert client.post('/api/projects/missing/update', json={'game_dir': str(v1)}).status_code == 404
    assert client.post('/api/projects/upd/update', json={'game_dir': ''}).status_code == 400
    assert client.get('/api/projects/missing/update-report').status_code == 404
    assert client.post('/api/projects/missing/update-review/1', json={'action': 'apply'}).status_code == 404
    assert client.post('/api/projects/upd/update-review/1', json={'action': 'bad'}).status_code == 400

    # 活动任务占用 -> 409 PROJECT_BUSY
    with monkeypatch.context() as mp:
        mp.setattr(state.app_db, 'list_jobs',
                   lambda active_only=False: [{'kind': 'translate', 'label': '翻译中'}] if active_only else [])
        busy = client.post('/api/projects/upd/update', json={'game_dir': str(v1)})
        assert busy.status_code == 409
        assert busy.json()['error']['code'] == 'PROJECT_BUSY'

    # 写入一条旧译文后走目录更新（含备份归档）
    db = state.project_manager.open_project('upd')
    for d in db.get_all_dialogues():
        db.update_dialogue(d['id'], '你好')
    db.close()

    tab = client.post('/api/sessions', json={'name': 'upd'}).raise_for_status().json()
    blocked = client.post('/api/projects/upd/update', json={'game_dir': str(v1)})
    assert blocked.status_code == 409 and blocked.json()['error']['code'] == 'PROJECT_BUSY'
    client.delete('/api/sessions/' + tab['sid']).raise_for_status()

    v2 = _make_game_dir(
        tmp_path / 'v2',
        script='label s:\n    "Hello"\n    "New"\n',
        tl_files={'chinese/s.rpy': 'translate chinese s_1:\n    "你好"\n'},
    )
    _install_fake_sdk(
        monkeypatch, sdk_dir,
        'translate chinese s_1:\n    # "Hello"\n    ""\n\n'
        'translate chinese s_2:\n    # "New"\n    ""\n',
    )
    r_upd = client.post('/api/projects/upd/update',
                        json={'game_dir': str(v2), 'backup': False})
    assert r_upd.status_code == 200
    job_id = r_upd.json()['job_id']
    assert _wait_job(client, state, job_id, allow_waiting=True)['status'] == 'waiting_input'
    _answer_job(client, state, job_id, {'action': 'keep'})
    assert _wait_job(client, state, job_id)['status'] == 'succeeded'
    updated = client.post('/api/sessions', json={'name': 'upd'}).raise_for_status().json()
    assert updated['project_id'] == tab['project_id'] and updated['generation'] > tab['generation']
    client.delete('/api/sessions/' + updated['sid']).raise_for_status()

    # zip 更新（无官中）
    zbytes = _make_zip_bytes({
        'G/game/script.rpy': 'label s:\n    "Hello"\n    "New"\n',
        'G/renpy/__init__.py': 'version_tuple = (8, 3, 0, 0)\n',
    })
    r_uz = post_upload(client,
        '/api/projects/upd/update-zip',
        data={'backup': 'false'},
        files={'file': ('v2.zip', zbytes, 'application/zip')},
    )
    assert r_uz.status_code == 200
    assert _wait_job(client, state, r_uz.json()['job_id'])['status'] == 'succeeded'

    # update-report + update-review apply / dismiss / not_found
    db = state.project_manager.open_project('upd')
    dlgs = db.get_all_dialogues()
    db.insert_ui_texts([{'file_path': 'ui.rpy', 'label': '', 'line_number': 1, 'original_text': 'Play'}])
    uis = db.get_all_ui_texts()
    db.save_update_review([
        {'target_kind': 'dialogue', 'target_id': dlgs[0]['id'],
         'new_original': 'Hello', 'old_original': 'Hello!', 'old_translation': '应用译文',
         'ratio': 0.9, 'status': 'pending'},
        {'target_kind': 'ui', 'target_id': uis[0]['id'],
         'new_original': 'Play', 'old_original': 'Play!', 'old_translation': '游玩',
         'ratio': 0.9, 'status': 'pending'},
    ])
    db.close()

    rep = client.get('/api/projects/upd/update-report').json()
    assert rep['report']['success'] is True
    assert len(rep['review']) == 2
    tokens = {r['id']: r['review_token'] for r in rep['review']}
    id_dlg = next(r['id'] for r in rep['review'] if r['target_kind'] == 'dialogue')
    id_ui = next(r['id'] for r in rep['review'] if r['target_kind'] == 'ui')

    assert client.post(f'/api/projects/upd/update-review/9999', json={'action': 'dismiss'}).status_code == 404
    assert client.post(f'/api/projects/upd/update-review/{id_dlg}', json={'action': 'apply', 'review_token': tokens[id_dlg]}).status_code == 200
    assert client.post(f'/api/projects/upd/update-review/{id_ui}', json={'action': 'dismiss', 'review_token': tokens[id_ui]}).status_code == 200

    db = state.project_manager.open_project('upd')
    assert db.get_all_dialogues()[0]['translated_text'] == '应用译文'
    statuses = {r['id']: r['status'] for r in db.get_update_review()}
    assert statuses[id_dlg] == 'applied'
    assert statuses[id_ui] == 'dismissed'
    db.close()


def test_review_cannot_write_after_update_snapshot(api_env, monkeypatch):
    client, state, tmp_path = api_env
    sdk = tmp_path / 'sdk'
    _setup_sdk_getter(state, sdk, monkeypatch)
    _install_fake_sdk(monkeypatch, sdk, 'translate chinese s_1:\n    # "Hello"\n    ""\n')
    game = _make_game_dir(tmp_path / 'next', tl_files={'chinese/s.rpy': 'translate chinese s_1:\n    "你好"\n'})
    db = state.project_manager.create_project('reviewing', '')
    try:
        db.insert_dialogues([{'original_text': 'Hello'}])
        target = db.get_all_dialogues()[0]['id']
        db.save_update_review([dict(target_kind='dialogue', target_id=target, new_original='Hello',
                                    old_original='Hello!', old_translation='已复核', ratio=0.9)])
        token = db.update_review_preview()[0]['review_token']
        path = f"/api/projects/reviewing/update-review/{db.get_update_review()[0]['id']}"
    finally:
        db.close()
    result = client.post('/api/projects/reviewing/update', json={'game_dir': str(game), 'backup': False})
    job = result.json()['job_id']
    assert _wait_job(client, state, job, allow_waiting=True)['status'] == 'waiting_input'
    response = client.post(path, json={'action': 'apply', 'review_token': token})
    _answer_job(client, state, job, {'action': 'cancel'})
    assert _wait_job(client, state, job)['status'] == 'cancelled'
    db = state.project_manager.open_project('reviewing')
    try:
        assert not db.get_all_dialogues()[0]['translated_text']
        assert db.get_update_review()[0]['status'] == 'pending'
        assert response.status_code == 409
        assert client.post(path, json={'action': 'apply', 'review_token': token}).status_code == 200
        assert db.get_all_dialogues()[0]['translated_text'] == '已复核'
    finally:
        db.close()


def test_report_counts_reviews_migrated_from_previous_version(api_env):
    client, state, _ = api_env
    db = state.project_manager.create_project('older', '')
    try:
        db.set_meta('last_update_report', json.dumps({'obsolete': 0, 'carried': 2}))
        db.save_obsolete([dict(kind='ui', original_text='Menu', translated_text='菜单')])
    finally:
        db.close()
    result = client.get('/api/projects/older/update-report').json()
    assert result['report'] == {'obsolete': 1, 'carried': 2}
    assert len(result['obsolete']) == 1


@pytest.mark.parametrize('kind', ['dialogue', 'ui'])
def test_update_review_cannot_overwrite_later_manual_edits(api_env, kind):
    client, state, _ = api_env
    db = state.project_manager.create_project('reviewed', '')
    try:
        insert, read, update = ((db.insert_dialogues, db.get_all_dialogues, db.update_dialogue)
                                if kind == 'dialogue' else
                                (db.insert_ui_texts, db.get_all_ui_texts, db.update_ui_text))
        insert([{'original_text': 'New line'}])
        target = read()[0]['id']
        db.save_update_review([dict(target_kind=kind, target_id=target, new_original='New line',
                                    old_original='Old line', old_translation='建议', ratio=0.9)])
        review = db.update_review_preview()[0]
        path = f"/api/projects/reviewed/update-review/{review['id']}"
        update(target, '人工校对')
        response = client.post(path, json={'action': 'apply', 'review_token': review['review_token']})
        assert response.status_code == 409
        assert response.json()['error']['code'] == 'STALE_PREVIEW'
        assert read()[0]['translated_text'] == '人工校对'
        assert db.get_update_review()[0]['status'] == 'pending'
        fresh = db.update_review_preview()[0]
        assert client.post(path, json={'action': 'dismiss', 'review_token': fresh['review_token']}).status_code == 200
        assert client.post(path, json={'action': 'apply'}).status_code == 409
        assert read()[0]['translated_text'] == '人工校对'
    finally:
        db.close()


def test_api_import_rename_delete_and_packages(api_env, monkeypatch):
    """导入项目包（自动去后缀与损坏报错）、重命名/冲突、删除项目及项目包迁移/下载/穿越防护/reveal。"""
    client, state, tmp_path = api_env

    # 创建项目并导出为合法项目包 zip 供 import 验证
    db = state.project_manager.create_project('srcp', '')
    db.insert_dialogues([{'file_path': 'a.rpy', 'label': 's', 'line_number': 1, 'original_text': 'Hi'}])
    db.close()
    src_dir = state.project_manager.project_dir('srcp')
    pkg_buf = io.BytesIO()
    with zipfile.ZipFile(pkg_buf, 'w') as zf:
        for f in src_dir.rglob('*'):
            if f.is_file():
                zf.write(f, f.relative_to(src_dir).as_posix())

    imp = post_upload(client,
        '/api/projects/import',
        data={'name': 'MyGame-project'},
        files={'file': ('MyGame-project.zip', pkg_buf.getvalue(), 'application/zip')},
    )
    assert imp.status_code == 200
    assert _wait_job(client, state, imp.json()['job_id'])['status'] == 'succeeded'
    assert state.project_manager.project_exists('MyGame')

    # 导入空包（缺 project.db）-> 失败
    bad_imp = post_upload(client,
        '/api/projects/import',
        data={'name': 'badimp'},
        files={'file': ('bad.zip', _make_zip_bytes({'readme.txt': 'nope'}), 'application/zip')},
    )
    assert _wait_job(client, state, bad_imp.json()['job_id'])['status'] == 'failed'

    # 重命名：冲突 409、成功重命名当前项目
    assert client.patch('/api/projects/MyGame', json={'new_name': 'srcp'}).status_code == 409
    assert client.patch('/api/projects/MyGame', json={'new_name': '   '}).status_code == 400
    tab = client.post('/api/sessions', json={'name': 'MyGame'}).raise_for_status().json()
    blocked = client.patch('/api/projects/MyGame', json={'new_name': 'Renamed'})
    assert blocked.status_code == 409 and blocked.json()['error']['code'] == 'PROJECT_BUSY'
    client.delete('/api/sessions/' + tab['sid']).raise_for_status()
    ren = client.patch('/api/projects/MyGame', json={'new_name': 'Renamed'})
    assert ren.status_code == 200 and ren.json()['name'] == 'Renamed'
    renamed = client.post('/api/sessions', json={'name': 'Renamed'}).raise_for_status().json()
    assert renamed['project_id'] == tab['project_id']
    client.delete('/api/sessions/' + renamed['sid']).raise_for_status()
    assert state.project_manager.project_exists('Renamed')

    # 旧版平铺项目包自动迁移 + 列表/下载/穿越防护/reveal
    flat_exports = Path(state.root) / 'exports'
    flat_exports.mkdir(parents=True, exist_ok=True)
    (flat_exports / 'Renamed.zip').write_bytes(b'PK-proj')
    (flat_exports / 'Renamed-translated.zip').write_bytes(b'PK-tr')

    pkgs = client.get('/api/projects/Renamed/packages').json()
    names = {p['file'] for p in pkgs}
    assert names == {'Renamed-project.zip', 'Renamed-translated.zip'}
    dl = client.get('/api/projects/Renamed/packages/Renamed-project.zip')
    assert dl.status_code == 200 and dl.content == b'PK-proj'
    assert client.get('/api/projects/Renamed/packages/missing.zip').status_code == 404
    assert client.get('/api/projects/Renamed/packages/..%2Fsecret.zip').status_code == 404

    mock_popen = Mock()
    monkeypatch.setattr('subprocess.Popen', mock_popen)
    assert client.post('/api/projects/Renamed/packages/reveal').status_code == 200
    assert client.post('/api/projects/Renamed/packages/reveal?file=Renamed-project.zip').status_code == 200
    assert client.post('/api/projects/Renamed/packages/reveal?file=missing.zip').status_code == 404
    assert mock_popen.call_count == 2

    # 删除项目：404 & 删除当前项目
    assert client.delete('/api/projects/nope').status_code == 404
    del_resp = client.delete('/api/projects/Renamed')
    assert del_resp.status_code == 200
    assert _wait_job(client, state, del_resp.json()['job_id'])['status'] == 'succeeded'
    assert not state.project_manager.project_exists('Renamed')


def test_api_create_with_backup_and_reveal_cross_platform(api_env, monkeypatch):
    """覆盖原包归档备份/backup_id 还原建项，以及 macOS/Linux reveal 分支。"""
    client, state, tmp_path = api_env
    sdk_dir = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk_dir, 'translate chinese s_1:\n    "Hi"\n')
    _setup_sdk_getter(state, sdk_dir, monkeypatch)

    game = _make_game_dir(tmp_path / 'bak_game')
    # backup=True 触发 originals.archive
    monkeypatch.setattr('server.originals.archive', lambda *a, **k: 'bak-key-1')
    linked = []
    monkeypatch.setattr('server.originals.link', lambda db, key: linked.append(key))
    r1 = client.post('/api/projects/create',
                     json={'name': 'backed', 'game_dir': str(game), 'backup': True})
    assert _wait_job(client, state, r1.json()['job_id'])['status'] == 'succeeded'
    assert linked == ['bak-key-1']

    # backup_id 触发 originals.verify 并清空 game_dir
    def _fake_verify(st, key, job, dest):
        assert key == 'bak-key-1'
        return str(_make_game_dir(dest))
    monkeypatch.setattr('server.originals.verify', _fake_verify)
    r2 = client.post('/api/projects/create',
                     json={'name': 'restored', 'backup_id': 'bak-key-1'})
    assert _wait_job(client, state, r2.json()['job_id'])['status'] == 'succeeded'
    db = state.project_manager.open_project('restored')
    assert db.get_meta('game_dir') == ''
    db.close()

    # macOS / Linux reveal 分支
    pkg_dir = Path(state.root) / 'exports' / 'restored'
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / 'restored-project.zip').write_bytes(b'PK')
    calls = []
    monkeypatch.setattr('subprocess.Popen', lambda args: calls.append(args))
    monkeypatch.setattr('sys.platform', 'darwin')
    assert client.post('/api/projects/restored/packages/reveal?file=restored-project.zip').status_code == 200
    assert client.post('/api/projects/restored/packages/reveal').status_code == 200
    monkeypatch.setattr('sys.platform', 'linux')
    assert client.post('/api/projects/restored/packages/reveal').status_code == 200
    assert calls[0][0] == 'open' and '-R' in calls[0]
    assert calls[1][0] == 'open'
    assert calls[2][0] == 'xdg-open'


@pytest.mark.parametrize('platform', ['pc', 'mac', 'android'])
def test_uploaded_nested_distribution_and_conflicting_update(api_env, monkeypatch, platform):
    client, state, tmp_path = api_env
    sdk = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk, 'translate chinese s_1:\n    "Hi"\n')
    _setup_sdk_getter(state, sdk, monkeypatch)
    script = 'label s:\n    "Hi"\n'
    if platform == 'android':
        package = _make_zip_bytes({
            'folder/base.apk': _make_zip_bytes({
                'AndroidManifest.xml': '<manifest package="test.demo" versionCode="1"/>',
                'assets/x-game/x-script.rpy': script,
            }),
        })
    else:
        root = 'Title.app/Contents/Resources/autorun' if platform == 'mac' else 'Title'
        files = {root + '/game/script.rpy': script, 'bonus/readme.txt': 'notes'}
        if platform == 'mac':
            files['Title.app/Contents/Info.plist'] = b'info'
        package = _make_zip_bytes(files)
    outer = _make_zip_bytes({'files/distribution.zip': package, 'release/notes.txt': ''})
    response = post_upload(client, '/api/projects/create-zip', data={'name': 'wrapped', 'backup': 'false'},
                           files={'file': ('source.zip', outer, 'application/zip')})
    assert response.status_code == 200
    job = _wait_job(client, state, response.json()['job_id'])
    assert job['status'] == 'succeeded', job
    project = state.project_manager.project_dir('wrapped')
    source = project / 'game/game/script.rpy'
    assert source.read_text('utf8') == script
    if platform == 'mac':
        assert (project / 'app-shell/Contents/Info.plist').read_bytes() == b'info'
    db = state.project_manager.open_project('wrapped')
    try:
        assert db.get_meta('source_platform') == platform
        db.set_meta('style_guide', '人工设定')
    finally:
        db.close()
    ambiguous = _make_zip_bytes({'one/game/story.rpy': '', 'two/game/story.rpy': ''})
    response = post_upload(client, '/api/projects/wrapped/update-zip', data={'backup': 'false'},
                           files={'file': ('multi.zip', ambiguous, 'application/zip')})
    assert response.status_code == 200
    assert _wait_job(client, state, response.json()['job_id'])['status'] == 'failed'
    assert source.read_text('utf8') == script
    db = state.project_manager.open_project('wrapped')
    try:
        assert db.get_meta('style_guide') == '人工设定'
        assert db.get_meta('source_platform') == platform
    finally:
        db.close()


def test_return_to_pc_restores_missing_units_after_android_and_mac(api_env, monkeypatch):
    """切换包、重开库后恢复原场景和菜单，保留中间版本的人工修改。"""
    client, state, tmp_path = api_env
    sdk = tmp_path / 'sdk'
    _setup_sdk_getter(state, sdk, monkeypatch)
    common = 'translate chinese shared:\n    # "Home"\n    ""\n\n'
    desktop = (common + 'translate chinese desktop:\n    # "Harbor"\n    ""\n\n'
               'translate chinese strings:\n    old "Window size"\n    new ""\n')
    pc = ('demo.zip', _make_zip_bytes({'Demo/game/script.rpy': 'label start:\n    "Home"\n'}))
    android = ('demo.apk', _make_zip_bytes({
        'AndroidManifest.xml': '<manifest package="test.demo" versionCode="1"/>',
        'assets/x-game/x-script.rpy': 'label start:\n    "Home"\n',
    }))
    mac = ('mac.zip', _make_zip_bytes({
        'Demo.app/Contents/Resources/autorun/game/script.rpy': 'label start:\n    "Home"\n',
        'Demo.app/Contents/Info.plist': b'info',
    }))

    def upload(package, template, create=False):
        _install_fake_sdk(monkeypatch, sdk, template)
        path = 'create-zip' if create else 'roundtrip/update-zip'
        res = post_upload(client, '/api/projects/' + path, data={'name': 'roundtrip', 'backup': 'false'},
                          files={'file': package})
        job = _wait_job(client, state, res.json()['job_id'])
        assert job['status'] == 'succeeded', job
        return client.get('/api/projects/roundtrip/update-report').json()

    upload(pc, desktop, create=True)
    db = state.project_manager.open_project('roundtrip')
    try:
        for row in db.get_all_dialogues():
            db.update_dialogue(row['id'], {'Home': '家', 'Harbor': '港口'}[row['original_text']])
        db.update_ui_text(db.get_all_ui_texts()[0]['id'], '窗口大小')
    finally:
        db.close()

    missing = upload(android, common)
    assert {r['translated_text'] for r in missing['obsolete']} == {'港口', '窗口大小'}
    db = state.project_manager.open_project('roundtrip')
    try:
        assert db.get_meta('source_platform') == 'android'
        db.update_dialogue(db.get_all_dialogues()[0]['id'], '后来校对')
    finally:
        db.close()
    repeated = upload(mac, common)
    assert repeated['obsolete'] == missing['obsolete']
    assert repeated['report']['obsolete'] == 2
    back = upload(pc, desktop)
    assert back['obsolete'] == []
    assert back['report']['carried'] == 3 and back['report']['new'] == 0
    db = state.project_manager.open_project('roundtrip')
    try:
        assert db.get_meta('source_platform') == 'pc'
        assert {r['original_text']: r['translated_text'] for r in db.get_all_dialogues()} == {
            'Home': '后来校对', 'Harbor': '港口'}
        assert db.get_all_ui_texts()[0]['translated_text'] == '窗口大小'
    finally:
        db.close()


@pytest.mark.parametrize('wrapped', [True, False])
def test_android_script_in_separate_rpa(api_env, monkeypatch, wrapped):
    import pickle
    import zlib
    client, state, tmp_path = api_env
    sdk = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk, 'translate chinese s_1:\n    "Hello"\n')
    _setup_sdk_getter(state, sdk, monkeypatch)
    script = b'label s:\n    "Hello"\n'
    head = b'RPA-2.0 %016x\n'
    start = len(head % 0)

    def make_pack(name, data):
        index = {name: [(start, len(data), b'')]}
        return (head % (start + len(data))) + data + zlib.compress(pickle.dumps(index))

    rpa = make_pack('script.rpy', script)
    images = make_pack('images/scene.png', b'image')
    apk = _make_zip_bytes({'AndroidManifest.xml': '<manifest package="test.demo" versionCode="1"/>'})
    if wrapped:
        outer = _make_zip_bytes({'app.apk': apk, 'folder/game/scripts.rpa': rpa,
                                 'folder/game/images.rpa': images})
        files = {'file': ('release.zip', outer, 'application/zip')}
    else:
        files = [('file', ('scripts.rpa', rpa, 'application/octet-stream')),
                 ('companions', ('app.apk', apk, 'application/zip')),
                 ('companions', ('images.rpa', images, 'application/octet-stream'))]
    result = post_upload(client, '/api/projects/create-zip', data={'name': 'rpa', 'backup': 'false'}, files=files)
    assert result.status_code == 200
    job = _wait_job(client, state, result.json()['job_id'])
    assert job['status'] == 'succeeded', job
    content = state.project_manager.project_dir('rpa') / 'game/game'
    assert (content / 'script.rpy').read_bytes() == script
    # 已展开的脚本包会被原有冲突清理移除，纯资源包必须保持原样。
    assert not (content / 'scripts.rpa').exists()
    assert (content / 'images.rpa').read_bytes() == images
    db = state.project_manager.open_project('rpa')
    try:
        assert db.get_meta('source_platform') == 'android'
    finally:
        db.close()


def test_game_upload_one_disk_write_and_cleanup(api_env, monkeypatch):
    from server.api import projects
    from types import SimpleNamespace

    client, state, _ = api_env
    paths = []
    copies = []
    old = projects._save_upload

    async def record(file, dest):
        copies.append(file.size)
        await old(file, dest)

    def create(kind, label, payload, body):
        paths.extend(p for p in (state.temp_dir / 'uploads').rglob('*') if p.is_file())
        return SimpleNamespace(id='test')

    monkeypatch.setattr(projects, '_save_upload', record)
    monkeypatch.setattr(state.jobs, 'create', create)
    form = [('file', ('main.apk', b'a' * 2097152)), ('companions', ('part.rpa', b'b' * 512))]
    response = post_upload(client, '/api/projects/create-zip', data={'name': 'single'}, files=form)
    assert response.status_code == 200
    assert {p.name: p.stat().st_size for p in paths} == {'main.apk': 2097152, 'part.rpa': 512}
    assert not copies

    for data, files in [({'name': '   '}, form), ({'name': 'test'}, form + [form[-1]]),
                        ({'name': 'test'}, [('file', ('../escape.zip', b'bad'))])]:
        result = post_upload(client, '/api/projects/create-zip', data=data, files=files)
        assert result.status_code == 400
        assert set((state.temp_dir / 'uploads').rglob('*')) == {*paths, paths[0].parent}


def test_short_upload_rejected_without_partial_job(api_env, monkeypatch):
    import upload_client
    client, state, _ = api_env
    create = Mock()
    monkeypatch.setattr(state.jobs, 'create', create)
    headers = {'Content-Type': 'multipart/form-data; boundary=probe'}
    prefix = (b'--probe\r\nContent-Disposition: form-data; name="name"\r\n\r\ndemo\r\n'
              b'--probe\r\nContent-Disposition: form-data; name="file"; filename="a.zip"\r\n\r\n')
    for body in [prefix + b'x' * (1 << 20), b'--wrong-boundary\r\n']:
        client.get('/api/operations').raise_for_status()
        plan = upload_client.manifest('/api/projects/create-zip', {'name': 'demo'},
                                      {'file': ('a.zip', b'x' * (1 << 20))})
        headers.update(upload_client.headers(plan, client.post('/api/operations', json=plan)))
        response = client.post('/api/projects/create-zip', headers=headers, content=body)
        assert response.status_code == 400
        assert response.json()['error']['code'] == 'BAD_UPLOAD'
        assert not list((state.temp_dir / 'uploads').iterdir())
    create.assert_not_called()


async def test_disconnect_releases_upload_handle(tmp_path):
    from fastapi import FastAPI
    from starlette.requests import ClientDisconnect
    from types import SimpleNamespace
    from server.api.projects import router

    app = FastAPI()
    app.state.app_state = SimpleNamespace(temp_dir=tmp_path)
    app.include_router(router)
    prefix = b'--probe\r\nContent-Disposition: form-data; name="file"; filename="a.zip"\r\n\r\n'
    messages = iter([{'type': 'http.request', 'body': prefix + b'x' * (1 << 20), 'more_body': True},
                     {'type': 'http.disconnect'}])

    async def receive():
        return next(messages)

    async def send(message):
        pass

    scope = {'type': 'http', 'method': 'POST', 'path': '/projects/create-zip', 'query_string': b'',
             'headers': [(b'content-type', b'multipart/form-data; boundary=probe')]}
    with pytest.raises(ClientDisconnect):
        await app(scope, receive, send)
    assert not list((tmp_path / 'uploads').iterdir())


def test_create_waits_for_local_reviews(api_env, monkeypatch):
    import threading
    from services import name_snapshot

    client, state, tmp_path = api_env
    _install_fake_sdk(monkeypatch, tmp_path / 'sdk',
                      'translate chinese s_1:\n    # "Hi Alice"\n    ""\n')
    _setup_sdk_getter(state, tmp_path / 'sdk', monkeypatch)
    game = _make_game_dir(tmp_path / 'source', script=(
        'define alice = Character("Alice")\nscreen demo():\n    text "Hello there"\n'
        'label s:\n    "Hi Alice"\n'))
    entered, release = threading.Event(), threading.Event()
    original = name_snapshot.save_scan

    def wait_for_names(db, **kwargs):
        assert db.get_embedded_candidate(1)
        entered.set()
        assert release.wait(8)
        return original(db, **kwargs)

    monkeypatch.setattr(name_snapshot, 'save_scan', wait_for_names)
    scheduler = Mock()
    monkeypatch.setattr('server.api.embedded.schedule_local_scan', scheduler)
    job_id = client.post('/api/projects/create', json={
        'name': 'local', 'game_dir': str(game), 'backup': False}).json()['job_id']
    try:
        assert entered.wait(6)
        current = state.app_db.get_job(job_id)
        assert current['status'] == 'running' and current['progress'] < 1
        assert '人名' in current['stage']
    finally:
        release.set()
    job = _wait_job(client, state, job_id)
    assert job['status'] == 'succeeded', job
    events = [e['data'] for e in state.app_db.get_events(job_id) if e['kind'] == 'progress']
    assert any('内嵌' in e['text'] for e in events)
    assert any('匹配人名' in e['text'] for e in events)
    assert events[-1]['value'] == 1 and all(e['value'] < 1 for e in events[:-1])
    scheduler.assert_not_called()
    sid = client.post('/api/sessions', json={'name': 'local'}).raise_for_status().json()['sid']
    db = state.workspaces.sessions[sid].runtime.db
    summary = name_snapshot.read_summary(db)
    assert summary['scanned'] and not summary['stale']
    assert db.get_name_data_state()['generation'] > 0
    page = client.post(f'/api/sessions/{sid}/names/review/page', json={})
    assert page.status_code == 200
    assert not page.json()['readiness']['preparing']
    assert [j['kind'] for j in state.app_db.list_jobs()] == ['project.create']


@pytest.mark.parametrize('cancel', [True, False])
def test_create_aborts_during_review(api_env, monkeypatch, cancel):
    client, state, tmp_path = api_env
    _install_fake_sdk(monkeypatch, tmp_path / 'sdk', 'translate chinese s_1:\n    "Hi"\n')
    _setup_sdk_getter(state, tmp_path / 'sdk', monkeypatch)

    def abort(db, **kwargs):
        if cancel:
            kwargs['cancel'].set()
            raise InterruptedError()
        raise RuntimeError('review failed')

    monkeypatch.setattr('services.name_snapshot.save_scan', abort)
    files = {'file': ('demo.zip', _make_zip_bytes({'game/script.rpy': 'label s:\n    "Hi"\n'}))}
    job_id = post_upload(client, '/api/projects/create-zip', data={
        'name': 'abort', 'backup': 'false'}, files=files).json()['job_id']
    job = _wait_job(client, state, job_id)
    assert job['status'] == ('cancelled' if cancel else 'failed'), job
    assert not state.project_manager.project_dir('abort').exists()
    assert not list((state.temp_dir / 'uploads').iterdir())


def test_local_packages_direct_read_and_backup_scope(tmp_path, monkeypatch):
    app = create_app(root=tmp_path / 'home')
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 53000)) as client:
        state = app.state.app_state
        _install_fake_sdk(monkeypatch, tmp_path / 'sdk', 'translate chinese s_1:\n    "Hi"\n')
        _setup_sdk_getter(state, tmp_path / 'sdk', monkeypatch)
        package = tmp_path / 'demo.apk'
        part = tmp_path / 'images.rpa'
        other = tmp_path / 'private.txt'
        other.write_text('unrelated')
        package.write_bytes(_make_zip_bytes({
            'AndroidManifest.xml': '<manifest package="org.example" versionCode="1"/>',
            'assets/x-game/x-script.rpy': 'label s:\n    "Hi"\n',
        }))
        part.write_bytes(b'images')
        data = dict(name='direct', game_files=[str(package), str(part)], backup=True)
        result = client.post('/api/projects/create', json=data)
        assert result.status_code == 200, result.text
        job = _wait_job(client, state, result.json()['job_id'])
        assert job['status'] == 'succeeded', job
        assert 'embedded.auto' not in [j['kind'] for j in state.app_db.list_jobs()]
        saved, = list((state.root / 'backups').rglob('*.zip'))
        with zipfile.ZipFile(saved) as archive:
            assert sorted(archive.namelist()) == ['android-originals/demo.apk', 'android-originals/images.rpa']
        zip_path = tmp_path / 'new.zip'
        zip_path.write_bytes(_make_zip_bytes({'game/script.rpy': 'label start:\n    "Hi"\n'}))
        result = client.post('/api/projects/direct/update', json=dict(game_dir=str(zip_path), backup=False))
        assert result.status_code == 200
        job = _wait_job(client, state, result.json()['job_id'])
        assert job['status'] == 'succeeded', job
        assert zip_path.exists() and package.exists() and part.exists() and other.exists()
        assert not list((state.temp_dir / 'uploads').rglob('*'))
        for invalid in [dict(game_dir=str(tmp_path)), dict(backup_id='abc'),
                        dict(game_files=[str(other)]), dict(game_files=['missing.zip']),
                        dict(game_files=[str(part)] * 2)]:
            assert client.post('/api/projects/create', json=data | {'name':'bad'} | invalid).status_code == 400
        assert client.post('/api/projects/create', json=data | {'name':'bad'},
                           headers={'Origin':'https://other.invalid'}).status_code == 403


def test_direct_project_zip_retained_on_success_and_failure(tmp_path):
    app = create_app(root=tmp_path / 'home')
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 54000)) as client:
        state = app.state.app_state
        pm = state.project_manager
        pm.create_project('original', '').close()
        pack = tmp_path / 'pack.zip'
        src = pm.project_dir('original')
        for title, content, status in [
            ('copy', _make_zip_bytes({p.relative_to(src).as_posix():p.read_bytes()
                                      for p in src.rglob('*') if p.is_file()}), 'succeeded'),
            ('invalid', b'broken', 'failed'),
        ]:
            pack.write_bytes(content)
            data = {'local_file':str(pack),'name':title}
            result = post_upload(client, '/api/projects/import', data=data)
            assert result.status_code == 200
            assert _wait_job(client, state, result.json()['job_id'])['status'] == status
            assert pack.read_bytes() == content
            assert not list((state.temp_dir / 'uploads').rglob('*'))
        assert pm.project_exists('copy')
        assert post_upload(client, '/api/projects/import', data=data, files={'file':('other.zip',b'x')}).status_code == 400
        assert post_upload(client, '/api/projects/import', data={'local_file':'missing.zip'}).status_code == 400


def test_local_package_picker_is_same_origin_only(tmp_path, monkeypatch):
    app = create_app(root=tmp_path / 'home')
    with TestClient(app, base_url='http://localhost', client=('127.0.0.1', 53000)) as client:
        url = '/api/projects/pick-files'
        headers = {'Origin': 'http://localhost', 'Sec-Fetch-Site': 'same-origin'}
        assert client.post(url, json={}).status_code == 403
        assert client.post(url, json={}, headers={**headers, 'Origin': 'http://other'}).status_code == 403
        from server import local_picker
        picker = Mock(side_effect=[['C:/demo.apk', 'C:/assets.rpa'], [], None])
        monkeypatch.setattr(local_picker, 'choose', picker)
        monkeypatch.setattr(local_picker, 'available', lambda: True)
        assert client.get('/api/bootstrap').json()['local_picker']
        assert client.post(url, headers=headers, json={}).json()['paths'] == ['C:/demo.apk', 'C:/assets.rpa']
        picker.assert_called_once_with(False)
        assert client.post(url, headers=headers, json={'project': True}).json()['paths'] == []
        picker.assert_called_with(True)
        assert client.post(url, headers=headers, json={}).json()['paths'] is None


def test_create_from_backup_then_open_export_info(api_env, monkeypatch):
    from server import originals
    from types import SimpleNamespace

    client, state, tmp_path = api_env
    sdk_dir = tmp_path / 'sdk'
    _install_fake_sdk(monkeypatch, sdk_dir, 'translate chinese s_1:\n    # "Hi"\n    ""\n')
    _setup_sdk_getter(state, sdk_dir, monkeypatch)
    game = _make_game_dir(tmp_path / 'source')
    (game / 'game' / 'data.bin').write_bytes(b'x' * (3 << 20))
    job = SimpleNamespace(emit_progress=lambda *_: None, check_cancelled=lambda: None)
    key = originals.archive(state, game, 'source', '', job)
    created = client.post('/api/projects/create', json={'name': 'restored', 'backup_id': key})
    job_id = created.raise_for_status().json()['job_id']
    assert _wait_job(client, state, job_id)['status'] == 'succeeded'
    stages = [e['data']['text'] for e in state.app_db.get_events(job_id) if e['kind'] == 'progress']
    assert any('校验' in t and 'MiB' in t for t in stages)
    assert any('解压' in t and 'MiB' in t for t in stages)
    assert not list(state.temp_dir.glob('restore-*'))
    sid = client.post('/api/sessions', json={'name': 'restored'}).raise_for_status().json()['sid']
    info = client.get(f'/api/sessions/{sid}/export/info').raise_for_status().json()
    assert info['layer_summary']['target_language'] == 'chinese'
    assert client.get('/api/health').json()['ok']
