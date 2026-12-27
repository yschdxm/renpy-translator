"""Exercise the actual TLS listener only on loopback."""
import socket
from contextlib import closing

import httpx
import pytest

from live_app import running


def free_port():
    with closing(socket.socket()) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


async def test_lan_settings_and_listener(tmp_path):
    async with running(tmp_path) as (client, state):
        info = (await client.get('lan')).json()
        assert not info['enabled'] and not info['running']
        port = free_port()
        spec = dict(enabled=True, host='127.0.0.1', port=port, password='test-only-long')
        for bad in [dict(host='0.0.0.0'), dict(host='8.8.8.8'), dict(port=0), dict(password='short')]:
            assert (await client.put('lan', json=spec | bad)).status_code in (400, 422)
        assert (await client.put('lan', json=spec, headers={'Origin':'https://other.invalid'})).status_code == 403
        response = (await client.put('lan', json=spec)).raise_for_status()
        assert response.json()['running'] and response.json()['fingerprint']
        assert spec['password'] not in response.text + state.app_db.get_setting('lan')
        auth = ('rt', spec['password'])
        async with httpx.AsyncClient(base_url=f'https://127.0.0.1:{port}', verify=False, trust_env=False,
                                     limits=httpx.Limits(max_keepalive_connections=0)) as remote:
            for path in ['/', '/api/session', '/api/events', '/assets/a.js']:
                assert (await remote.get(path)).status_code == 401
            assert (await remote.get('/api/session', auth=('rt','wrong'))).status_code == 401
            session = (await remote.get('/api/session', auth=auth)).json()
            assert session['remote'] and not session['local_picker']
            assert (await remote.post('/api/projects/pick-files', json={}, auth=auth,
                                      headers={'Sec-Fetch-Site': 'same-origin'})).status_code == 403
            for path in ['/api/lan','/api/shutdown','/mcp/','/api/configs/x/key']:
                assert (await remote.get(path, auth=auth)).status_code == 403
            assert (await remote.get('/api/session', auth=auth, headers={'Origin':'https://other.invalid'})).status_code == 403
            assert (await remote.post('/api/projects/create', auth=auth,
                                      json=dict(name='remote', game_files=['tmp.zip']))).status_code == 403
            assert (await remote.post('/api/projects/create-zip', auth=auth, data={'name':' '},
                                      files={'file': ('demo.zip', b'test')})).status_code == 400
            with closing(socket.socket()) as occupied:
                occupied.bind(('127.0.0.1', 0))
                occupied.listen()
                bad = await client.put('lan', json=spec | dict(port=occupied.getsockname()[1]))
                assert bad.status_code == 409
                assert (await remote.get('/api/session', auth=auth)).status_code == 200
            (await client.put('lan', json=spec | dict(password='test-only-new'))).raise_for_status()
            assert (await remote.get('/api/session', auth=auth)).status_code == 401
            assert (await remote.get('/api/session', auth=('rt','test-only-new'))).status_code == 200
            (await client.put('lan', json=dict(enabled=False, port=port, host='127.0.0.1'))).raise_for_status()
            with pytest.raises(httpx.ConnectError):
                await remote.get('/')
        assert not (await client.get('lan')).json()['running']
        assert (await client.get('session')).status_code == 200
        assert (await client.put('lan', json=spec | dict(password=''))).json()['running']


async def test_environment(tmp_path, monkeypatch):
    for key, value in dict(ENABLED='1', HOST='127.0.0.1', PORT=str(free_port()),
                           PASSWORD='env-test-only').items():
        monkeypatch.setenv('RT_LAN_' + key, value)
    async with running(tmp_path) as (client, state):
        info = (await client.get('lan')).json()
        assert info['running'] and info['managed']
        assert 'env-test-only' not in str(info)
        assert not state.app_db.get_setting('lan')
        assert (await client.put('lan', json=dict(enabled=False))).status_code == 409
    monkeypatch.setenv('RT_LAN_PORT','bad')
    async with running(tmp_path / 'bad-port') as (client, _):
        info = (await client.get('lan')).json()
        assert not info['running'] and info['error']
        assert (await client.get('session')).status_code == 200


async def test_login_limits_and_failed_persistence(tmp_path, monkeypatch):
    from server import lan

    async with running(tmp_path) as (client, state):
        port = free_port()
        request = dict(host='127.0.0.1', port=port, enabled=True, password='fixture-for-login')
        original = state.app_db.set_setting

        def fail_save(k, v):
            if k == 'lan':
                raise OSError('disk full')
            original(k, v)

        with monkeypatch.context() as patch:
            patch.setattr(state.app_db, 'set_setting', fail_save)
            with pytest.raises(OSError):
                await client.put('lan', json=request)
        assert not (await client.get('lan')).json()['running']
        assert not (await client.get('lan')).json()['has_password']
        (await client.put('lan', json=request)).raise_for_status()
        (await client.put('lan', json=request | dict(password=''))).raise_for_status()
        async with httpx.AsyncClient(base_url=f'https://127.0.0.1:{port}', verify=False, trust_env=False) as remote:
            assert (await remote.get('/', headers={'Authorization': 'Basic $$$'})).status_code == 401
            assert (await remote.get('/', auth=('other','test'))).status_code == 401
            for _ in range(6):
                assert (await remote.get('/', auth=('rt','bad'))).status_code == 401
            auth = ('rt', request['password'])
            assert (await remote.get('/api/session', auth=auth)).status_code == 401
            now = lan.time.monotonic()
            with monkeypatch.context() as patch:
                from types import SimpleNamespace
                patch.setattr(lan, 'time', SimpleNamespace(monotonic=lambda: now + 61))
                assert (await remote.get('/api/session', auth=auth)).status_code == 200
        assert (await client.put('lan', json=request | dict(host='invalid'))).status_code == 400
        assert (await client.get('lan')).json()['running']
        with monkeypatch.context() as patch:
            patch.setattr(lan.socket, 'getaddrinfo', lambda *args: fail_save('lan', ''))
            assert lan._addresses() == []
