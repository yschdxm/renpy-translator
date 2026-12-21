import json

from logger import TranslationLogger, begin_trace, end_trace


def test_release_context(tmp_path):
    logger = TranslationLogger(root=tmp_path, production=True)
    path = tmp_path / 'logs/app.log'
    token = begin_trace('first')
    try:
        logger.info('other job', 'task')
    finally:
        end_trace(token)
    token = begin_trace('second')
    try:
        logger.warning('attempt=2 api_key=private-token', 'model')
        assert path.read_text() == ''
        try:
            raise ValueError('private text')
        except ValueError:
            logger.exception('failed Authorization: Bearer fakekey', 'task')
    finally:
        end_trace(token)
    data = path.read_text(encoding='utf-8')
    record = json.loads(data)
    assert record['id'] == 'second' and 'attempt=2' in record['steps'][0]
    assert record['exception'] == 'ValueError' and 'test_release_context' in record['frames'][-1]
    assert all(word not in data for word in ('other job', 'private-token', 'fakekey', 'private text'))
    logger.set_verbose(True)
    logger.debug('diagnostic details')
    assert 'diagnostic details' in path.read_text(encoding='utf-8')
    logger = TranslationLogger(root=tmp_path, production=True)
    assert not logger.status()['verbose']


def test_development_and_move(tmp_path):
    logger = TranslationLogger(root=tmp_path, production=False)
    logger.debug('first')
    logger.relocate(tmp_path / 'new')
    logger.info('second')
    assert 'first' in (tmp_path / 'logs/app.log').read_text()
    assert 'second' in (tmp_path / 'new/logs/app.log').read_text()
