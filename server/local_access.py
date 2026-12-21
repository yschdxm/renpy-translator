from fastapi import Request

from .errors import ApiError


def local_only(request: Request):
    if request.headers.get('sec-fetch-site') == 'cross-site' or (
            request.headers.get('origin') and
            request.headers['origin'] != str(request.base_url).rstrip('/')):
        raise ApiError(403, 'LOCAL_ONLY', '仅允许本地诊断页面访问')
