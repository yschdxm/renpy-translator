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
from server.lan import _route_address


@pytest.fixture(autouse=True)
def loopback_only(monkeypatch):
    monkeypatch.setattr(socket, 'gethostname', lambda: '127.0.0.1')
    monkeypatch.setattr('server.lan._route_address', lambda: '')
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


async def test_lan_address_suggestion_follows_network_before_apply(tmp_path, monkeypatch):
    from server import lan

    async with running(tmp_path) as (client, state):
        current = ['192.168.22.15']
        monkeypatch.setattr(lan, '_addresses', lambda: current.copy())
        assert (await client.get('lan')).json()['host'] == current[0]
        current[:] = ['192.168.10.3']
        fresh = (await client.get('lan')).json()
        assert fresh['host'] == current[0] and not fresh['running']
        current.clear()
        assert not (await client.get('lan')).json()['host']
        assert not state.app_db.get_setting('lan')


def test_route_probe_uses_udp_without_sending_and_handles_offline(monkeypatch):
    class Probe:
        offline = False

        def connect(self, address):
            if self.offline:
                raise OSError(errno.ENETUNREACH, 'offline')
            self.local = '192.168.22.15'

        def getsockname(self):
            return self.local, 0

        def close(self):
            pass

    def probe(family, kind):
        assert (family, kind) == (socket.AF_INET, socket.SOCK_DGRAM)
        return closing(Probe())

    monkeypatch.setattr(socket, 'socket', probe)
    assert _route_address() == '192.168.22.15'
    Probe.offline = True
    assert _route_address() == ''


def test_lan_address_discovery_uses_local_route_and_skips_stale_dns(monkeypatch):
    from server import lan

    monkeypatch.setattr(lan, '_route_address', lambda: '192.168.22.15')
    monkeypatch.setattr(lan, '_assigned', lambda ip: ip != '10.0.0.3')
    # Hostname can point at loopback, a previous lease or a virtual adapter.
    names = ['127.0.0.1', '10.0.0.3', '10.0.0.8', '10.0.0.8', '203.0.113.1']
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *a: [((ip, 0),) for ip in names])
    assert lan._addresses() == ['192.168.22.15', '10.0.0.8']
    names.clear()
    assert lan._addresses() == ['192.168.22.15']
    monkeypatch.setattr(lan, '_route_address', lambda: '203.0.113.1')
    assert not lan._addresses()


async def test_lan_workspace_private_host_over_loopback_tls(tmp_path, monkeypatch):
    from server import lan

    host = '192.168.22.15'
    bind = lan.bind_local

    def loopback(sock, address, port):
        assert address == host
        return bind(sock, '127.0.0.1', port)

    monkeypatch.setattr(lan, 'bind_local', loopback)
    spec = dict(enabled=True, host=host, port=free_port(), password='test-only-long')
    async with running(tmp_path) as (local, state):
        info = (await local.put('lan', json=spec)).raise_for_status().json()
        address = f"{host}:{info['actual_port']}"
        headers = {'Host': address, 'Origin': 'https://' + address, 'Sec-Fetch-Site': 'same-origin'}
        url = f"https://127.0.0.1:{info['actual_port']}/api/"
        auth = ('rt', spec['password'])
        async with (httpx.AsyncClient(base_url=url, verify=False, trust_env=False,
                                      headers=headers, auth=auth) as remote,
                    httpx.AsyncClient(base_url=url, verify=False, trust_env=False,
                                      headers=headers) as other):
            assert (await other.get('bootstrap')).status_code == 401
            bootstrap = (await remote.get('bootstrap')).raise_for_status().json()
            assert bootstrap['remote'] and not bootstrap['local_picker']
            for changed in [{'Origin': 'http://' + address}, {'Sec-Fetch-Site': 'same-site'},
                            {'Host': 'localhost'}, {'Sec-Fetch-Site': 'cross-site'}]:
                assert (await remote.post('sessions', headers=changed,
                                          json={'name': 'sample'})).status_code == 403
            assert not state.workspaces.sessions
            body = {'name': 'sample'}
            desktop = (await local.post('sessions', json=body)).raise_for_status()
            assert 'Secure' not in desktop.headers['set-cookie']
            opened = (await remote.post('sessions', json=body)).raise_for_status()
            path = 'sessions/' + opened.json()['sid']
            cookie = opened.headers['set-cookie']
            assert all(attr in cookie for attr in ('Secure', 'HttpOnly', 'SameSite=strict', 'Path=/api/' + path))
            assert (await remote.get(path)).raise_for_status().json()['remote']
            assert (await remote.get(path + '/texts/ui')).raise_for_status().json()['rows']
            assert (await remote.post(path + '/renew')).json()['project_id'] == desktop.json()['project_id']
            assert (await remote.post(path + '/drafts/read', json={})).status_code == 403
            for target in ('lan', 'settings/mcp', 'configs/name/key', 'quota/policies', 'shutdown'):
                assert (await remote.get(target)).status_code == 403
            conflict(await other.get(path, auth=auth), 'STALE_SESSION')
            conflict(await local.get(path, headers={'Cookie': cookie.split(';')[0]}), 'STALE_SESSION')
            desktop_cookie = desktop.headers['set-cookie'].split(';')[0]
            conflict(await remote.get('sessions/' + desktop.json()['sid'],
                                      headers={'Cookie': desktop_cookie}), 'STALE_SESSION')
            ticket = (await remote.post(path + '/transfer')).raise_for_status().json()
            claim = {'token': ticket['token']}
            assert (await local.post('transfers/claim', json=claim)).status_code == 409
            moved = (await remote.post('transfers/claim', json=claim)).raise_for_status()
            assert all('Secure' in c for c in moved.headers.get_list('set-cookie'))
            conflict(await remote.get(path), 'STALE_SESSION')
            target = 'sessions/' + moved.json()['sid']
            (await remote.get(target)).raise_for_status()
            closed = (await remote.delete(target)).raise_for_status()
            assert 'Secure' in closed.headers['set-cookie']
            assert not any(c.name == 'rt-tab' for c in remote.cookies.jar)
            (await local.get('sessions/' + desktop.json()['sid'])).raise_for_status()


async def test_lan_lost_interface_cannot_report_success_on_reapply(tmp_path, monkeypatch):
    from server import lan

    async with running(tmp_path) as (client, state):
        spec = dict(enabled=True, host='127.0.0.1', port=free_port(), password='test-only-long')
        (await client.put('lan', json=spec)).raise_for_status()
        saved = state.app_db.get_setting('lan')
        monkeypatch.setattr(lan, '_assigned', lambda ip: False)
        monkeypatch.setattr(lan, '_addresses', lambda: ['192.168.10.3'])
        stale = (await client.get('lan')).raise_for_status().json()
        assert not stale['running'] and stale['error'] and stale['actual_port'] is None
        assert stale['host'] == spec['host']
        conflict(await client.put('lan', json=spec | {'password': ''}), 'LAN_BIND')
        assert state.app_db.get_setting('lan') == saved
        monkeypatch.setattr(lan, '_assigned', lambda ip: True)
        assert (await client.get('lan')).json()['running']
        monkeypatch.setattr(lan, '_assigned', lambda ip: False)
        stopped = (await client.put('lan', json=spec | dict(enabled=False, password=''))).raise_for_status()
        assert stopped.json()['host_unavailable'] and not stopped.json()['enabled']


async def test_disabled_lan_stale_ip_reselect_preserves_secret(tmp_path, monkeypatch):
    from server import lan

    old, new = '192.168.22.15', '192.168.10.3'
    password = 'fixture-reselect'
    async with running(tmp_path) as (client, state):
        spec = dict(enabled=False, host=old, port=free_port(), password=password)
        (await client.put('lan', json=spec)).raise_for_status()
        persisted = state.app_db.get_setting('lan')
        bind = socket.socket.bind

        def changed_network(sock, address):
            if address[0] == old:
                error = OSError(10049, 'address unavailable')
                error.winerror = 10049
                raise error
            assert address[0] in (new, '127.0.0.1')
            return bind(sock, ('127.0.0.1', address[1]))

        monkeypatch.setattr(socket.socket, 'bind', changed_network)
        monkeypatch.setattr(lan, '_route_address', lambda: new)
        conflict(await client.put('lan', json=spec | dict(enabled=True, password='')), 'LAN_BIND')
        status = (await client.get('lan')).raise_for_status().json()
        assert status['host_unavailable'] and status['host'] == old
        assert status['hosts'] == [new] and status['has_password']
        assert not status['enabled'] and not status['running'] and status['actual_port'] is None
        assert state.app_db.get_setting('lan') == persisted
        updated = dict(enabled=True, host=new, port=spec['port'], password='')
        info = (await client.put('lan', json=updated)).raise_for_status().json()
        assert info['running'] and info['host'] == new and not info.get('host_unavailable')
        assert json.loads(state.app_db.get_setting('lan'))['secret'] == json.loads(persisted)['secret']
        async with httpx.AsyncClient(verify=False, trust_env=False) as remote:
            port = info['actual_port']
            session = await remote.get(f'https://127.0.0.1:{port}/api/bootstrap',
                                       headers={'Host': f'{new}:{port}'}, auth=('rt', password))
            assert session.raise_for_status().json()['remote']


async def test_lan_gate_rejects_cleartext_before_authentication():
    from server import lan

    gate = lan._Gate(None, '192.168.22.15', 7862, {})
    gate.active = True
    transport = httpx.ASGITransport(app=gate, client=('192.168.22.20', 43210))
    async with httpx.AsyncClient(transport=transport, base_url='http://192.168.22.15:7862') as client:
        denied = await client.get('/api/bootstrap')
        assert denied.status_code == 403 and 'www-authenticate' not in denied.headers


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
