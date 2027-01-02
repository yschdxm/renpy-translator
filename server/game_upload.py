"""Stage game multipart files on the job volume, without a second full-file copy."""
import tempfile
from pathlib import Path

from fastapi.routing import APIRoute
from python_multipart.exceptions import MultipartParseError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from .errors import ApiError


class StagedFile(UploadFile):
    """Only server-created temporary files can be transferred to a job by rename."""

    async def transfer(self, dest: Path):
        await self.close()
        Path(self.file.name).rename(dest)


async def _buffered(stream):
    """Batch tiny ASGI messages to limit thread-pool dispatches and disk writes."""
    data = bytearray()
    async for part in stream:
        if not data and len(part) >= 1 << 20:
            yield part
            continue
        data.extend(part)
        if len(data) >= 1 << 20:
            yield bytes(data)
            data.clear()
    if data:
        yield bytes(data)


class _GameParser(MultiPartParser):
    def __init__(self, request, folder):
        super().__init__(request.headers, _buffered(request.stream()))
        self.folder = folder
        self.handles = []
        self.complete = False

    def on_headers_finished(self):
        # Keep Starlette's field decoding, file/field limits and part validation.
        super().on_headers_finished()
        upload = self._current_part.file
        if upload is None:
            return
        upload.file.close()  # still an empty in-memory spool
        handle = (self.folder / str(len(self.handles))).open('xb+')
        self.handles.append(handle)
        self._current_part.file = StagedFile(handle, size=0, filename=upload.filename,
                                             headers=upload.headers)

    def on_end(self):
        self.complete = True
        super().on_end()


class GameUploadRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def receive_game(request):
            media = request.headers.get('content-type', '').partition(';')[0].strip().lower()
            if media != 'multipart/form-data':
                return await handler(request)
            root = request.app.state.app_state.temp_dir / 'uploads'
            root.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='incoming-', dir=root) as tmp:
                parser = _GameParser(request, Path(tmp))
                try:
                    try:
                        # Fill Starlette's form cache before FastAPI validates File/Form.
                        request._form = await parser.parse()
                    except (MultiPartException, MultipartParseError) as exc:
                        raise ApiError(400, 'BAD_UPLOAD', '上传表单格式无效') from exc
                    if not parser.complete:
                        raise ApiError(400, 'BAD_UPLOAD', '文件上传不完整，请重试')
                    return await handler(request)
                finally:
                    # Includes validation failures, client disconnects and unused parts.
                    for handle in parser.handles:
                        handle.close()

        return receive_game
