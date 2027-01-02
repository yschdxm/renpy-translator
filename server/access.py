"""Local administration is confined to the loopback listener and same origin."""
from fastapi import Request

from .errors import ApiError


def require_local(request: Request) -> None:
    """Reject LAN, forwarded and cross-origin requests to local-only features."""
    origin = request.headers.get('origin')
    if (request.scope.get('rt_lan') or not request.client
            or request.client.host not in ('127.0.0.1', '::1')
            or request.url.hostname not in ('127.0.0.1', 'localhost', '::1')
            or (origin and origin != str(request.base_url).rstrip('/'))
            or request.headers.get('sec-fetch-site') == 'cross-site'):
        raise ApiError(403, 'LOCAL_ONLY', '请在服务所在电脑上操作')
