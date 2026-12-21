"""临时项目上的完整 FastAPI 生命周期和真实 SQLite。"""
import asyncio
from contextlib import asynccontextmanager

import httpx

from scripts.smoke import seed
from server.app import create_app


@asynccontextmanager
async def running(tmp_path):
    seed(tmp_path)
    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://127.0.0.1/api/') as client:
            yield client, app.state.app_state


async def wait_job(client, ident, *statuses):
    async with asyncio.timeout(15):
        while True:
            row = (await client.get('jobs/' + ident)).raise_for_status().json()
            if row['status'] in statuses:
                return row
            await asyncio.sleep(.02)


def conflict(response, code):
    assert response.status_code == 409
    assert response.json()['error']['code'] == code
    assert response.headers['x-error-id']
