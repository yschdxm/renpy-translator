"""ensure_sdk：按游戏引擎版本精确取用或下载 SDK，失败退回同大版本并告警"""
import asyncio
import threading
from types import SimpleNamespace

import pytest

import sdk_manager
from server.jobs import JobCancelled
from server.sdk_download import ScopedJob, ensure_sdk

_NOT_EXACT = '未使用与游戏引擎完全一致的 SDK'


class FakeLogger:
    def __init__(self):
        self.warnings = []

    def warning(self, msg, **kwargs):
        self.warnings.append(msg)

    def info(self, msg, **kwargs):
        pass


class FakeJob:
    def __init__(self):
        self.cancel_event = threading.Event()
        self.logs = []
        self.progress = []

    def emit_log(self, msg):
        self.logs.append(msg)

    def emit_progress(self, value, text=''):
        self.progress.append((value, text))

    def check_cancelled(self):
        pass


class FakeState:
    def __init__(self):
        self.logger = FakeLogger()
        self.sdk_manager = SimpleNamespace()
        self.installed = []
        self.version = ((8, 2, 3), True)
        self.fail_downloads = {}

    async def run_sync(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)


@pytest.fixture
def env(monkeypatch):
    state = FakeState()
    calls = []

    monkeypatch.setattr(sdk_manager, 'find_installed_sdks', lambda: list(state.installed))
    monkeypatch.setattr(sdk_manager, 'detect_engine_version_info', lambda base: state.version)

    def fake_make(state_, version, **kwargs):
        calls.append(version)

        async def body(job):
            if version in state.fail_downloads:
                raise state.fail_downloads[version]
            await asyncio.sleep(0.01)
            path = f'/sdks/renpy-{version}-sdk'
            state.installed.append(
                (tuple(int(x) for x in version.split('.')), path))
            return {'sdk_path': path}

        return body

    monkeypatch.setattr('server.sdk_download.make_download_body', fake_make)
    return SimpleNamespace(state=state, calls=calls)


def test_uses_exact_when_installed(env):
    env.state.installed = [((8, 2, 3), '/sdks/renpy-8.2.3-sdk'),
                           ((8, 5, 3), '/sdks/renpy-8.5.3-sdk')]
    job = FakeJob()

    path = asyncio.run(ensure_sdk(env.state, '/game', job))

    assert path == '/sdks/renpy-8.2.3-sdk'
    assert env.calls == []
    assert not any(_NOT_EXACT in msg for msg in job.logs)


def test_downloads_exact_when_missing(env):
    env.state.installed = [((8, 5, 3), '/sdks/renpy-8.5.3-sdk')]
    job = FakeJob()

    path = asyncio.run(ensure_sdk(env.state, '/game', job))

    assert env.calls == ['8.2.3']
    assert path == '/sdks/renpy-8.2.3-sdk'
    assert not any(_NOT_EXACT in msg for msg in job.logs)


def test_falls_back_to_same_major_after_download_failure(env):
    env.state.installed = [((8, 5, 3), '/sdks/renpy-8.5.3-sdk')]
    env.state.fail_downloads['8.2.3'] = RuntimeError('404')
    job = FakeJob()

    path = asyncio.run(ensure_sdk(env.state, '/game', job))

    assert path == '/sdks/renpy-8.5.3-sdk'
    assert env.calls == ['8.2.3']
    assert any(_NOT_EXACT in msg for msg in job.logs)
    assert any(_NOT_EXACT in msg for msg in env.state.logger.warnings)
    # 告警要说清后果：保留的源码由游戏引擎自己编译，旧引擎下的语法差异校验发现不了
    assert any('旧引擎' in msg for msg in job.logs)
    assert not any('游戏自带字节码' in msg for msg in job.logs)


def test_downloads_major_default_when_no_same_major(env):
    env.state.installed = [((7, 4, 11), '/sdks/renpy-7.4.11-sdk')]
    env.state.version = ((8, 1, 0), True)
    env.state.fail_downloads['8.1.0'] = RuntimeError('offline')
    job = FakeJob()

    path = asyncio.run(ensure_sdk(env.state, '/game', job))

    assert env.calls == ['8.1.0', sdk_manager.DEFAULT_SDK_8]
    assert path == f'/sdks/renpy-{sdk_manager.DEFAULT_SDK_8}-sdk'
    assert any(_NOT_EXACT in msg for msg in job.logs)
    assert any(f'实际 {sdk_manager.DEFAULT_SDK_8}' in msg for msg in job.logs)
    assert not any('8...5...3' in msg for msg in job.logs)


def test_raises_when_nothing_obtainable(env):
    env.state.installed = []
    env.state.fail_downloads['8.2.3'] = RuntimeError('offline')
    env.state.fail_downloads[sdk_manager.DEFAULT_SDK_8] = RuntimeError('offline')

    with pytest.raises(RuntimeError, match='SDK'):
        asyncio.run(ensure_sdk(env.state, '/game', FakeJob()))


def test_cancel_propagates(env):
    env.state.installed = [((8, 5, 3), '/sdks/renpy-8.5.3-sdk')]
    env.state.fail_downloads['8.2.3'] = JobCancelled()

    with pytest.raises(JobCancelled):
        asyncio.run(ensure_sdk(env.state, '/game', FakeJob()))

    assert env.calls == ['8.2.3']


def test_scoped_job_maps_progress():
    job = FakeJob()
    seen = []
    scoped = ScopedJob(job, progress=lambda value, text: seen.append((value, text)))

    scoped.emit_progress(1.0, 'x')
    scoped.emit_log('hello')

    assert seen == [(1.0, 'x')]
    assert job.progress == []
    assert job.logs == ['hello']
    assert scoped.cancel_event is job.cancel_event


def test_concurrent_same_version_downloads_once(env):
    env.state.installed = []

    async def main():
        return await asyncio.gather(
            ensure_sdk(env.state, '/game', FakeJob()),
            ensure_sdk(env.state, '/game', FakeJob()))

    paths = asyncio.run(main())

    assert env.calls == ['8.2.3']
    assert paths == ['/sdks/renpy-8.2.3-sdk', '/sdks/renpy-8.2.3-sdk']
