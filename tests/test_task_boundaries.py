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
