"""Exercise the actual TLS listener only on loopback."""
from upload_client import async_upload
import errno
import json
import socket
import ssl
from contextlib import closing, contextmanager

import httpx
import pytest

from live_app import conflict, running
from server.app import create_app


@pytest.fixture(autouse=True)
def loopback_only(monkeypatch):
    monkeypatch.setattr(socket, 'gethostname', lambda: '127.0.0.1')
    for name in ('ENABLED', 'HOST', 'PORT', 'PASSWORD'):
        monkeypatch.delenv('RT_LAN_' + name, raising=False)


def free_port():
    with closing(socket.socket()) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@contextmanager
def occupied_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        sock.listen()
        yield sock.getsockname()[1]


async def test_lan_settings_and_listener(tmp_path):
    async with running(tmp_path) as (client, state):
        info = (await client.get('lan')).json()
        assert not info['enabled'] and not info['running']
        assert info['actual_port'] is None
        port = free_port()
        spec = dict(enabled=True, host='127.0.0.1', port=port, password='test-only-long')
        for bad in [dict(host='0.0.0.0'), dict(host='8.8.8.8'), dict(port=0), dict(password='short')]:
            assert (await client.put('lan', json=spec | bad)).status_code in (400, 422)
        assert (await client.put('lan', json=spec, headers={'Origin':'https://other.invalid'})).status_code == 403
        response = (await client.put('lan', json=spec)).raise_for_status()
        assert response.json()['running'] and response.json()['fingerprint']
        assert response.json()['actual_port'] == port
        assert spec['password'] not in response.text + state.app_db.get_setting('lan')
        auth = ('rt', spec['password'])
        async with httpx.AsyncClient(base_url=f'https://127.0.0.1:{port}', verify=False, trust_env=False,
                                     limits=httpx.Limits(max_keepalive_connections=0)) as remote:
            for path in ['/', '/api/bootstrap', '/api/events', '/assets/a.js']:
                assert (await remote.get(path)).status_code == 401
            assert (await remote.get('/api/bootstrap', auth=('rt','wrong'))).status_code == 401
            session = (await remote.get('/api/bootstrap', auth=auth)).json()
            assert session['remote'] and not session['local_picker']
            assert (await remote.post('/api/projects/pick-files', json={}, auth=auth,
                                      headers={'Sec-Fetch-Site': 'same-origin'})).status_code == 403
            for path in ['/api/lan','/api/shutdown','/mcp/','/api/configs/x/key']:
                assert (await remote.get(path, auth=auth)).status_code == 403
            assert (await remote.get('/api/bootstrap', auth=auth, headers={'Origin':'https://other.invalid'})).status_code == 403
            assert (await remote.post('/api/projects/create', auth=auth,
                                      json=dict(name='remote', game_files=['tmp.zip']))).status_code == 403
            assert (await async_upload(remote, '/api/projects/create-zip', auth=auth, data={'name':' '},
                                      files={'file': ('demo.zip', b'test')})).status_code == 400
            (await client.put('lan', json=spec | dict(password='test-only-new'))).raise_for_status()
            assert (await remote.get('/api/bootstrap', auth=auth)).status_code == 401
            assert (await remote.get('/api/bootstrap', auth=('rt','test-only-new'))).status_code == 200
            (await client.put('lan', json=dict(enabled=False, port=port, host='127.0.0.1'))).raise_for_status()
            with pytest.raises(httpx.ConnectError):
                await remote.get('/')
        stopped = (await client.get('lan')).json()
        assert not stopped['running'] and stopped['actual_port'] is None
        assert (await client.get('bootstrap')).status_code == 200
        assert (await client.put('lan', json=spec | dict(password=''))).json()['running']


async def test_occupied_port_on_change_and_restart(tmp_path, capsys):
    host = '127.0.0.1'
    password = 'test-only-long'
    with occupied_port() as preferred:
        async with running(tmp_path) as (client, state):
            spec = dict(enabled=True, host=host, port=free_port(), password=password)
            first = (await client.put('lan', json=spec)).raise_for_status().json()
            change = spec | dict(port=preferred, password='')
            capsys.readouterr()
            info = (await client.put('lan', json=change)).raise_for_status().json()
            actual = info['actual_port']
            assert info['running'] and info['port'] == preferred
            assert actual not in (None, preferred, spec['port'])
            assert info['fingerprint'] == first['fingerprint']
            assert (await client.get('lan')).json()['actual_port'] == actual
            changes = (await client.get('health')).json()['port_changes']
            assert changes['lan'] == dict(host=host, port=preferred, actual_port=actual)
            saved = json.loads(state.app_db.get_setting('lan'))
            assert saved['port'] == preferred and 'actual_port' not in saved
            notice = capsys.readouterr().out
            assert str(preferred) in notice and str(actual) in notice
            assert password not in notice and saved['secret']['digest'] not in notice

            url = f'https://{host}:{actual}'
            auth = ('rt', password)
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            tls.load_verify_locations(cafile=tmp_path / '.lan' / f'{host}.pem')
            async with httpx.AsyncClient(base_url=url, verify=tls, trust_env=False) as remote:
                with pytest.raises(httpx.ConnectError):
                    await remote.get(f"https://{host}:{spec['port']}/")
                path = '/api/bootstrap'
                assert (await remote.get(path)).status_code == 401
                assert (await remote.get(path, auth=auth, headers={'Origin': url})).json()['remote']
                assert 'port_changes' not in (await remote.get('/api/health', auth=auth)).raise_for_status().json()
                for headers in [{'Host': f'{host}:{preferred}'}, {'Origin': f'https://{host}:{preferred}'}]:
                    assert (await remote.get(path, auth=auth, headers=headers)).status_code == 403
                changed = change | dict(password='test-only-new')
                assert (await client.put('lan', json=changed)).json()['actual_port'] == actual
                assert '已改用端口' not in capsys.readouterr().out
            async with httpx.AsyncClient(base_url=url, verify=tls, trust_env=False) as remote:
                assert (await remote.get(path, auth=auth)).status_code == 401
                assert (await remote.get(path, auth=('rt', changed['password']))).status_code == 200

        capsys.readouterr()
        app = create_app(tmp_path)
        async with app.router.lifespan_context(app):
            lan = app.state.lan
            assert lan.settings.port == preferred and lan.settings.host == host
            assert lan.actual_port and lan.actual_port != preferred
            notice = capsys.readouterr().out
            assert str(preferred) in notice and str(lan.actual_port) in notice
            assert changed['password'] not in notice
        assert lan.actual_port is None

    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        assert app.state.lan.actual_port == preferred


async def test_closed_console_and_selecting_active_port(tmp_path, monkeypatch):
    from server import lan

    def closed(*args, **kwargs):
        raise BrokenPipeError()

    monkeypatch.setattr(lan, 'print', closed, raising=False)
    async with running(tmp_path) as (client, state):
        with occupied_port() as preferred:
            spec = dict(enabled=True, host='127.0.0.1', port=preferred, password='test-only-long')
            info = (await client.put('lan', json=spec)).raise_for_status().json()
            actual = info['actual_port']
            assert actual and actual != spec['port']
            update = spec | dict(port=actual, password='')
            result = (await client.put('lan', json=update)).raise_for_status().json()
            assert result['actual_port'] == result['port'] == actual
            assert json.loads(state.app_db.get_setting('lan'))['port'] == actual
            assert 'lan' not in (await client.get('health')).json().get('port_changes', {})


async def test_failed_change_keeps_listener(tmp_path, monkeypatch, capsys):
    host = '127.0.0.1'
    spec = dict(enabled=True, host=host, port=free_port(), password='test-only-long')
    async with running(tmp_path) as (client, state):
        first = (await client.put('lan', json=spec)).raise_for_status().json()
        saved = state.app_db.get_setting('lan')
        change = spec | dict(port=free_port(), password='')
        capsys.readouterr()

        def unavailable(sock, address):
            assert address == ('192.168.1.2', change['port'])
            raise OSError(errno.EADDRNOTAVAIL, 'unavailable address')

        with monkeypatch.context() as patch:
            patch.setattr(socket.socket, 'bind', unavailable)
            conflict(await client.put('lan', json=change | dict(host='192.168.1.2')), 'LAN_BIND')

        def fail_save(key, value):
            assert key == 'lan'
            raise OSError('disk full')

        with occupied_port() as preferred, monkeypatch.context() as patch:
            patch.setattr(state.app_db, 'set_setting', fail_save)
            with pytest.raises(OSError, match='disk full'):
                await client.put('lan', json=change | dict(port=preferred))

        (tmp_path / '.lan' / f'{host}.pem').write_bytes(b'invalid certificate')
        conflict(await client.put('lan', json=change), 'LAN_BIND')
        with closing(socket.socket()) as probe:
            probe.bind((host, change['port']))
        assert '已改用端口' not in capsys.readouterr().out
        assert state.app_db.get_setting('lan') == saved
        info = (await client.get('lan')).json()
        assert info['actual_port'] == info['port'] == spec['port']
        assert info['fingerprint'] == first['fingerprint']
        async with httpx.AsyncClient(verify=False, trust_env=False) as remote:
            url = f"https://{host}:{spec['port']}/api/bootstrap"
            assert (await remote.get(url, auth=('rt', spec['password']))).status_code == 200


async def test_environment(tmp_path, monkeypatch):
    preferred = 7862
    bind = socket.socket.bind

    def reserved(sock, address):
        if address == ('127.0.0.1', preferred):
            raise PermissionError(errno.EACCES, 'reserved')
        return bind(sock, address)

    monkeypatch.setattr(socket.socket, 'bind', reserved)
    for key, value in dict(ENABLED='1', HOST='127.0.0.1', PORT=str(preferred),
                           PASSWORD='env-test-only').items():
        monkeypatch.setenv('RT_LAN_' + key, value)
    async with running(tmp_path) as (client, state):
        info = (await client.get('lan')).json()
        assert info['running'] and info['managed']
        assert info['port'] == preferred and info['actual_port'] not in (None, preferred)
        assert 'env-test-only' not in str(info)
        assert not state.app_db.get_setting('lan')
        assert (await client.put('lan', json=dict(enabled=False))).status_code == 409
    monkeypatch.setenv('RT_LAN_PORT','bad')
    async with running(tmp_path / 'bad-port') as (client, _):
        info = (await client.get('lan')).json()
        assert not info['running'] and info['error']
        assert info['actual_port'] is None
        assert (await client.get('bootstrap')).status_code == 200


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
            assert (await remote.get('/api/bootstrap', auth=auth)).status_code == 401
            now = lan.time.monotonic()
            with monkeypatch.context() as patch:
                from types import SimpleNamespace
                patch.setattr(lan, 'time', SimpleNamespace(monotonic=lambda: now + 61))
                assert (await remote.get('/api/bootstrap', auth=auth)).status_code == 200
        assert (await client.put('lan', json=request | dict(host='invalid'))).status_code == 400
        assert (await client.get('lan')).json()['running']
        with monkeypatch.context() as patch:
            patch.setattr(lan.socket, 'getaddrinfo', lambda *args: fail_save('lan', ''))
            assert lan._addresses() == []
