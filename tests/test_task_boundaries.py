from types import SimpleNamespace

import pytest

from server.errors import ApiError


def test_freeze_error_does_not_fall_back_to_live_service(sample_project):
    from server.tasks.texts import _freeze_job_context

    def broken():
        raise ValueError("bad model")

    state = SimpleNamespace(db=sample_project, translator=object(),
                            translation_service=object(), build_frozen_translator=broken)
    with pytest.raises(ApiError) as caught:
        _freeze_job_context(state)
    assert caught.value.code == 'MODEL_FREEZE_FAILED'


def test_scheduler_and_business_rules_do_not_import_routes():
    import ast
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    modules = [root / 'server/scheduler.py', *(root / 'server/tasks').glob('*.py'),
               *(root / 'src/services').rglob('*.py')]
    for module in modules:
        tree = ast.parse(module.read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                names = [node.module or '']
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                continue
            for name in names:
                assert name.split('.')[0] != 'api', module
                assert not name.startswith(('server.api', 'server.jobs')), module


async def test_name_job_keeps_initial_config(sample_project, monkeypatch):
    import asyncio
    from unittest.mock import Mock
    from services.name_translation import NameTranslationService
    from server.tasks.names import start_names_all

    async def call(fn, *args):
        return fn(*args)

    async def translate(service, *, mode, todo):
        assert service.translator is frozen
        assert service.max_context_tokens == 16384
        assert [(r['id'], r['display_name'], r['variable'], r['resume_action'])
                for r in todo] == [(1, 'Anna', 'a', 'analyze')]
        return dict(completed=1, total=1)

    monkeypatch.setattr(NameTranslationService, 'translate_all', translate)
    frozen = object()
    config = SimpleNamespace(max_context=16384, max_tokens=2048)
    rt = SimpleNamespace(db=sample_project, current_project='demo', db_call=call,
                         jobs=Mock(), translator=object(), logger=Mock(),
                         build_frozen_translator=lambda: (frozen, config))
    await start_names_all(rt, 'both')
    rt.translator = object()
    config.max_context = 65536
    job = Mock(cancel_event=asyncio.Event())
    result = await rt.jobs.create.call_args.args[3](job)
    assert result['completed'] == 1
