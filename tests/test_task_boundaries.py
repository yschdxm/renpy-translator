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
