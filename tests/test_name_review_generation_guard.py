import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from server.api import review, names
from server.errors import ApiError


@pytest.fixture
def session(tmp_path):
    async def run(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    db = ProjectDatabase(str(tmp_path / 'project.db'))
    try:
        db.insert_characters([dict(display_name='May', cn_name='梅')])
        db.insert_dialogues([dict(original_text='May smiled.', translated_text='梅笑了。',
                                  is_translated=True)])
        yield SimpleNamespace(db=db, current_project='sample', db_call=run, run_sync=run,
                              translator=Mock(), jobs=Mock(),
                              name_prep=SimpleNamespace(get_active=lambda _: None))
    finally:
        db.close()


def bump(db):
    with db._transaction() as conn:
        conn.execute('UPDATE name_data_state SET generation=generation+1')


@pytest.mark.parametrize('change', ['switch', 'prepare', 'generation'])
def test_recheck_scope_after_model_build(session, change):
    req = review.Request(domain='names', mode='deep', scope='all')
    req.digest = review.plan(session.db, req, session.translator)[0]['digest']

    def freeze():
        if change == 'switch':
            session.db = None
        elif change == 'prepare':
            session.name_prep.get_active = lambda _: {'job_id': 'active'}
        else:
            bump(session.db)
        return Mock(), {}

    session.build_frozen_translator = freeze
    with pytest.raises(ApiError) as exc:
        asyncio.run(review.ai_review(req, session))
    assert exc.value.code == ('NAME_DATA_PREPARING' if change == 'prepare' else 'STALE_SCOPE')
    session.jobs.create.assert_not_called()


@pytest.mark.parametrize('legacy', [False, True])
def test_generation_changed_while_queued(session, legacy):
    if legacy:
        asyncio.run(names.review_start(names.ReviewIn(pending=True, deep=True), session))
    else:
        req = review.Request(domain='names', mode='deep', scope='all')
        req.digest = review.plan(session.db, req, session.translator)[0]['digest']
        asyncio.run(review.ai_review(req, session))
    body = session.jobs.create.call_args.args[3]
    bump(session.db)
    with pytest.raises(ApiError) as exc:
        asyncio.run(body(Mock()))
    assert exc.value.code == 'STALE_SCOPE'
    session.translator.analyze_text.assert_not_called()


@pytest.mark.parametrize('response', ['[]', '[{"key":"dialogue-1","status":"uncertain"}]'])
def test_generation_changed_in_flight_blocks_retry_and_cache(session, response):
    def answer(*args, **kwargs):
        bump(session.db)
        return response

    session.translator = SimpleNamespace(analyze_text=Mock(side_effect=answer))
    req = review.Request(domain='names', mode='one', scope='selected', keys=['dialogue-1'])
    req.digest = review.plan(session.db, req, session.translator)[0]['digest']
    asyncio.run(review.ai_review(req, session))
    body = session.jobs.create.call_args.args[3]
    with pytest.raises(ApiError) as exc:
        asyncio.run(body(Mock()))
    assert exc.value.code == 'STALE_SCOPE'
    session.translator.analyze_text.assert_called_once()
    assert session.db._conn.execute('SELECT count(*) FROM name_review_cache').fetchone()[0] == 0


def test_verification_and_cache_share_write_transaction(session, monkeypatch):
    db = session.db
    row = db.review_index(True, True)['dialogue-1']
    original = db._cache_reviews_conn

    def fail_after_insert(conn, results):
        assert conn.in_transaction
        original(conn, results)
        raise RuntimeError('cache interrupted')

    monkeypatch.setattr(db, '_cache_reviews_conn', fail_after_insert)
    with pytest.raises(RuntimeError, match='cache interrupted'):
        db.cache_verified_reviews([(row, {'status': 'uncertain'})])
    assert not db._conn.in_transaction
    assert db._conn.execute('SELECT count(*) FROM name_review_cache').fetchone()[0] == 0
