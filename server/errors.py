"""结构化错误：响亮失败

未捕获异常的完整 traceback 只写服务端日志，不进响应——界面直接
展示堆栈对用户无意义（2026-11-30 文案审计 A4）；响应 detail 仅
承载业务性补充说明。ApiError 的 message/detail 语义不变。
"""
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger('renpy_translator.errors')


class ApiError(Exception):
    """业务错误：带 HTTP 状态码与机器可读 code"""

    def __init__(self, status: int, code: str, message: str, detail: str = ''):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.detail = detail


def _payload(code: str, message: str, detail: str = '') -> dict:
    return {'error': {'code': code, 'message': message, 'detail': detail}}


def register_error_handlers(app: FastAPI):
    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError):
        request.state.error_code = exc.code
        if exc.status >= 500:
            request.state.failure = exc.__cause__ or exc
        return JSONResponse(status_code=exc.status,
                            content=_payload(exc.code, exc.message, exc.detail))

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        error_id = getattr(request.state, 'error_id', '')
        if not error_id:
            logger.error('未捕获异常', exc_info=exc)
        return JSONResponse(
            status_code=500, headers={"X-Error-ID": error_id},
            content=_payload(
                'INTERNAL',
                '操作失败，请重试；若问题持续，请查看诊断日志',
                ''),
        )
