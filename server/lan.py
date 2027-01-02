"""Optional HTTPS listener sharing the running app, event loop and job registry."""
import asyncio
import base64
import errno
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import secrets
import socket
import tempfile
import time
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, SecretStr
from starlette.datastructures import Headers
from starlette.responses import Response

from local_service import bind_local

from .access import require_local
from .errors import ApiError

router = APIRouter(prefix='/lan', dependencies=[Depends(require_local)], include_in_schema=False)
_NETWORKS = tuple(map(ipaddress.ip_network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')))
_LOCAL = ('/mcp', '/api/lan', '/api/settings/mcp', '/api/settings/data-dir', '/api/shutdown')
_BIND_ERROR = '无法启动 HTTPS，请检查本机 IP、端口占用和证书'


class LanSettings(BaseModel):
    enabled: bool = False
    host: str = ''
    port: int = Field(7862, ge=1024, le=65535)
    password: SecretStr = SecretStr('')


def _private(host):
    try:
        ip = ipaddress.IPv4Address(host)
        return host == '127.0.0.1' or any(ip in subnet for subnet in _NETWORKS)
    except ValueError:
        return False


def _route_address():
    """Ask the OS for its preferred source IP. UDP connect sends no payload."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(('192.0.2.1', 9))  # numeric TEST-NET destination, no DNS or send
            return probe.getsockname()[0]
    except OSError:
        return ''


def _assigned(host):
    """A listener can outlive a DHCP lease. Check the address without opening a server."""
    if not _private(host):
        return False
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind((host, 0))
    except OSError as exc:
        # Only a missing address invalidates the choice. A port error is inconclusive.
        return exc.errno != errno.EADDRNOTAVAIL and getattr(exc, 'winerror', None) != 10049
    return True


def _addresses():
    candidates = [_route_address()]
    try:
        hosts = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        hosts = []
    candidates.extend(addr[0] for *_, addr in hosts)
    return [ip for ip in dict.fromkeys(candidates)
            if ip != '127.0.0.1' and _private(ip) and _assigned(ip)]


def _derive(password, salt):
    return hashlib.scrypt(password, salt=bytes.fromhex(salt), n=2**15, r=8, p=1,
                          maxmem=64 << 20, dklen=32).hex()


def _credentials(password):
    if not 12 <= len(password) <= 256 or not password.strip() or any(ord(c) < 32 for c in password):
        raise ApiError(400, 'LAN_PASSWORD', '请设置 12 至 256 位的访问密码')
    salt = secrets.token_hex(16)
    return dict(salt=salt, digest=_derive(password.encode(), salt))


def _tls(host, directory):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    # Separate from project data and diagnostics. Reuse the certificate across restarts.
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    pem = directory / (host + '.pem')
    now = datetime.now(timezone.utc)
    if pem.exists():
        cert = x509.load_pem_x509_certificate(pem.read_bytes())
        if cert.not_valid_after_utc > now + timedelta(days=1):
            return str(pem), cert.fingerprint(hashes.SHA256()).hex()
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, host)])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.IPv4Address(host))]), False)
            .sign(key, hashes.SHA256()))
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as out:
        out.write(cert.public_bytes(serialization.Encoding.PEM))
        out.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()))
    os.replace(out.name, pem)
    return str(pem), cert.fingerprint(hashes.SHA256()).hex()


class _Gate:
    def __init__(self, app, host, port, credentials):
        self.app = app
        self.address = f"{host}:{port}"
        self.credentials = credentials
        self.cached = None
        self.failed = {}
        self.lock = asyncio.Lock()
        self.active = False

    async def _valid(self, header, peer):
        if not header.startswith('Basic ') or len(header) > 2048:
            return False
        try:
            user, _, password = base64.b64decode(header[6:], validate=True).partition(b':')
        except ValueError:
            return False
        if user != b'rt' or not password:
            return False
        async with self.lock:
            now = time.monotonic()
            timestamp, count = self.failed.get(peer, (now, 0))
            if now - timestamp >= 60:
                timestamp, count = now, 0
            if count >= 6:
                return False
            key = hashlib.sha256(password).digest()
            if self.cached and hmac.compare_digest(key, self.cached):
                return True
            digest = await asyncio.to_thread(_derive, password, self.credentials['salt'])
            if not hmac.compare_digest(digest, self.credentials['digest']):
                self.failed[peer] = timestamp, count + 1
                return False
            self.cached = key
            self.failed.pop(peer, None)
            return True

    async def __call__(self, scope, receive, send):
        headers = Headers(scope=scope)
        peer = scope['client'][0]
        origin = headers.get('origin')
        path = scope['path'].rstrip('/')
        if (not self.active or scope.get('scheme') != 'https'
                or not _private(peer) or headers.get('host') != self.address
                or (origin and origin != 'https://' + self.address)
                or headers.get('sec-fetch-site') in ('cross-site', 'same-site')
                or any(path == p or path.startswith(p + '/') for p in _LOCAL)
                or (path.startswith('/api/configs/') and path.endswith('/key'))):
            response = Response(status_code=403)
        elif not await self._valid(headers.get('authorization', ''), peer):
            response = Response(status_code=401, headers={
                'WWW-Authenticate': 'Basic realm="RenPy Translator", charset="UTF-8"'})
        elif self.active:
            clean = [(k, v) for k, v in scope['headers'] if k.lower() != b'authorization']
            return await self.app(dict(scope, rt_lan=True, headers=clean), receive, send)
        else:
            response = Response(status_code=403)
        await response(scope, receive, send)


class LanService:
    def __init__(self, app):
        self.app = app
        self.db = app.state.app_state.app_db
        self.settings = LanSettings()
        self.secret = {}
        self.listener = None
        self.gate = None
        self.lock = asyncio.Lock()
        self.fingerprint = ''
        self.error = ''
        self.managed = False
        self.hosts = []

    @property
    def actual_port(self) -> int | None:
        """Active HTTPS port, or None while stopped. settings.port remains the preference."""
        return self.listener.config.port if self.listener else None

    async def _public(self, *, refresh=False):
        if refresh:
            self.hosts = await asyncio.to_thread(_addresses)
        info = dict(**self.settings.model_dump(exclude={'password'}), running=bool(self.listener),
                    actual_port=self.actual_port, hosts=self.hosts, managed=self.managed, error=self.error,
                    has_password=bool(self.secret), fingerprint=self.fingerprint)
        host = self.settings.host
        if not host and self.hosts and not self.managed:
            # A suggestion is not a configuration change, even in memory.
            info['host'] = self.hosts[0]
        elif (host and (refresh or not self.listener) and host not in self.hosts
              and not await asyncio.to_thread(_assigned, host)):
            info.update(host_unavailable=True, running=False, actual_port=None, fingerprint='')
            if self.settings.enabled and not info['error']:
                info['error'] = _BIND_ERROR
        return info

    async def start(self) -> None:
        """Load local policy. Bad environment or stale network must not break desktop startup."""
        env = {field: os.environ['RT_LAN_' + field.upper()] for field in LanSettings.model_fields
               if 'RT_LAN_' + field.upper() in os.environ}
        self.managed = bool(env)
        try:
            data = json.loads(self.db.get_setting('lan', '{}'))
            self.secret = data.pop('secret', {})
            opts = LanSettings.model_validate(data | env)
            self.settings = opts.model_copy(update={'password': SecretStr('')})
            if opts.enabled:
                await self._apply(opts, persist=False)
        except Exception:
            self.error = '局域网服务未启动，请检查地址、端口、证书、密码和环境变量'
            logging.getLogger(__name__).warning(self.error)

    async def _listen(self, opts, secret):
        import uvicorn
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            actual_port = bind_local(sock, opts.host, opts.port)
            pem, fingerprint = await asyncio.to_thread(_tls, opts.host, self.app.state.root / '.lan')
            gate = _Gate(self.app, opts.host, actual_port, secret)
            config = uvicorn.Config(gate, host=opts.host, port=actual_port, ssl_certfile=pem,
                                    lifespan='off', proxy_headers=False, ws='none',
                                    timeout_graceful_shutdown=1, log_config=None, access_log=False)
            config.load()
            server = uvicorn.Server(config)
            server.lifespan = config.lifespan_class(config)
            await server.startup(sockets=[sock])
            return server, gate, fingerprint
        except (OSError, ValueError) as exc:
            sock.close()
            raise ApiError(409, 'LAN_BIND', _BIND_ERROR) from exc
        except BaseException:
            sock.close()
            raise

    async def _apply(self, opts, persist):
        values = opts.model_dump(exclude={'password'})
        secret = self.secret
        if password := opts.password.get_secret_value():
            secret = await asyncio.to_thread(_credentials, password)
        if opts.enabled and (not secret or not _private(opts.host)):
            raise ApiError(400, 'LAN_CONFIG', '请选择本机局域网 IPv4 地址并设置访问密码')
        reuse = (self.listener and opts.enabled and self.settings.host == opts.host
                 and opts.port in (self.settings.port, self.actual_port))
        if reuse and not await asyncio.to_thread(_assigned, opts.host):
            raise ApiError(409, 'LAN_BIND', _BIND_ERROR)
        pending = await self._listen(opts, secret) if opts.enabled and not reuse else None
        try:
            if persist:
                self.db.set_setting('lan', json.dumps(dict(**values, secret=secret)))
        except BaseException:
            if pending:
                await pending[0].shutdown()
            raise
        if reuse:
            if self.secret != secret:
                async with self.gate.lock:
                    self.gate.credentials = secret
                    self.gate.cached = None
                    self.gate.failed.clear()
                    for conn in list(self.listener.server_state.connections):
                        conn.shutdown()
                    for task in list(self.listener.server_state.tasks):
                        task.cancel()
        else:
            await self.close()
            if pending:
                self.listener, self.gate, self.fingerprint = pending
                self.gate.active = True
        self.settings = LanSettings(**values)
        self.secret = secret
        self.error = ''
        if pending and self.actual_port != opts.port:
            with suppress(OSError, ValueError):
                print(f'局域网 HTTPS 首选端口 {opts.port} 被占用或保留，已改用端口 {self.actual_port}', flush=True)
        return await self._public()

    async def close(self) -> None:
        """Stop accepting remote traffic and drain this listener only."""
        if self.listener:
            self.gate.active = False
            await self.listener.shutdown()
            self.listener = self.gate = None
            self.fingerprint = ''


@router.get('')
async def read_lan(request: Request) -> dict:
    """Read effective status from the local desktop, never returning credentials."""
    service = request.app.state.lan
    async with service.lock:
        return await service._public(refresh=True)


@router.put('')
async def save_lan(opts: LanSettings, request: Request) -> dict:
    """Configure the HTTPS listener. An empty password retains the existing hash."""
    service = request.app.state.lan
    async with service.lock:
        if service.managed:
            raise ApiError(409, 'LAN_ENV', '局域网配置由 RT_LAN 环境变量管理')
        return await service._apply(opts, persist=True)
