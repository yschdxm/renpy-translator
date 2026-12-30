"""人工译文请求必须绑定所见内容，包含旧项目副本升级和进程外写入。"""
import sqlite3
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from database import ProjectDatabase
from live_app import running
from server.api.texts import router
from server.deps import require_project
from server.errors import register_error_handlers
from server.jobs.registry import JobRegistry


@pytest.fixture
def editor(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'project.db'))
    db.connect()
    for insert in (db.insert_ui_texts, db.insert_dialogues):
        insert([dict(original_text=f'line {i}', translated_text='旧译', is_translated=True,
                     tl_language='chinese') for i in (1, 2)])
    db.close()
    db.connect()

    async def db_call(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    state = SimpleNamespace(db=db, db_call=db_call, current_project='demo',
                            jobs=JobRegistry(None, None), workspace_id='window')
    app = FastAPI()
    app.dependency_overrides[require_project] = lambda: state
    app.include_router(router, prefix='/api')
    register_error_handlers(app)
    try:
        with TestClient(app) as client:
            yield client, state
    finally:
        db.close()


def edit(row, text='新译'):
    return dict(translated_text=text, expected_revision=row['row_revision'],
                source_version=row['source_version'], expected_translation=row['translated_text'],
                tl_language=row['tl_language'])


async def test_live_manual_patch_requires_version_and_detects_aba(tmp_path):
    async with running(tmp_path) as (client, _):
        tab = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        url = f"sessions/{tab['sid']}/texts/ui"
        row = (await client.get(url)).raise_for_status().json()['rows'][0]
        path = f"{url}/{row['id']}"
        assert (await client.patch(path, json={'translated_text': '过期'})).status_code == 428
        (await client.patch(path, json=edit(row))).raise_for_status()
        changed = (await client.get(url)).raise_for_status().json()['rows'][0]
        (await client.patch(path, json=edit(changed, row['translated_text']))).raise_for_status()
        rejected = await client.patch(path, json=edit(row, '迟到'))
        assert rejected.status_code == 409 and rejected.json()['error']['code'] == 'TEXT_CONFLICT'
        assert (await client.get(url)).json()['rows'][0]['translated_text'] == row['translated_text']


@pytest.mark.parametrize('kind', ['ui', 'dialogue'])
def test_versioned_save_and_clear(editor, kind):
    client, state = editor
    url = '/api/current/texts/' + kind
    path = url + '/1'
    assert client.patch(path, json={'translated_text': '未绑定'}).status_code == 428
    row, other = client.get(url).json()['rows']
    for key, wrong in [('expected_revision', 100), ('expected_translation', '别的译文'),
                       ('source_version', other['source_version']), ('tl_language', '')]:
        assert client.patch(path, json={**edit(row), key: wrong}).status_code == 409
    assert client.patch(path, json=edit(row)).status_code == 200
    assert client.patch(path, json=edit(row, '')).status_code == 409
    state.db.close()
    new, untouched = client.get(url).json()['rows']
    assert new['translated_text'] == '新译' and new['row_revision'] > row['row_revision']
    assert untouched == other
    assert client.patch(path, json=edit(new, '')).status_code == 200
    assert not client.get(url).json()['rows'][0]['is_translated']
    assert client.patch(url + '/999', json=edit(row)).status_code == 409
    state.workspace_id = ''
    assert client.patch(path, json=edit(row)).status_code == 409
    assert client.patch(path, json={'translated_text': '兼容'}).status_code == 200
    assert client.get(url).json()['rows'][0]['translated_text'] == '兼容'


@pytest.mark.parametrize('column', ['original_text', 'translated_text', 'tl_language'])
def test_external_aba_reopen_and_replace(editor, column):
    client, state = editor
    url = '/api/current/texts/ui'
    row = client.get(url).json()['rows'][0]
    preview = state.db.replace_translations('ui', '旧', '新')
    state.db.close()
    with sqlite3.connect(state.db.db_path) as writer:
        for value in ('changed', row[column]):
            writer.execute(f'UPDATE ui_texts SET {column}=? WHERE id=1', (value,))
    writer.close()
    with pytest.raises(ValueError, match='重新预览'):
        state.db.replace_translations('ui', '旧', '新', expected_digest=preview['digest'])
    assert client.patch(url + '/1', json=edit(row)).status_code == 409
    current = client.get(url).json()['rows'][0]
    assert current['row_revision'] > row['row_revision']
    assert current['translated_text'] == '旧译'
    state.db.set_meta('tl_target_language', 'english')
    assert client.patch(url + '/1', json=edit(current)).status_code == 409


def test_clear_selected_is_atomic_and_revision_rolls_back(editor):
    client, state = editor
    url = '/api/current/texts/dialogue'
    rows = client.get(url).json()['rows']
    selection = client.get(url + '/ids').json()
    assert client.post(url + '/clear', json={'ids': selection['ids']}).status_code == 428
    with pytest.raises(RuntimeError), state.db.exclusive_transaction() as conn:
        conn.execute("UPDATE dialogues SET translated_text='bad'")
        raise RuntimeError('rollback')
    state.db.close()
    assert client.get(url).json()['rows'] == rows
    state.db.update_dialogues_batch([(2, '新译'), (2, '旧译')])
    assert client.post(url + '/clear', json=selection).status_code == 409
    assert [r['translated_text'] for r in state.db.get_all_dialogues()] == ['旧译', '旧译']
    fresh = client.get(url + '/ids').json()
    assert client.post(url + '/clear', json=fresh).json() == {'cleared': 2}
    state.db.close()
    assert all(not r['is_translated'] for r in state.db.get_all_dialogues())


def test_deleted_and_reused_id_or_generation_cannot_accept_old_draft(editor):
    client, state = editor
    url = '/api/current/texts/ui'
    row = client.get(url, params={'item_id': 1}).json()['rows'][0]
    with state.db.exclusive_transaction() as conn:
        conn.execute('DELETE FROM ui_texts WHERE id=1')
    assert client.get(url + '?item_id=1').json() == {'rows': [], 'total': 0}
    with state.db.exclusive_transaction() as conn:
        conn.execute("""INSERT INTO ui_texts (id, original_text, translated_text, tl_language)
                        VALUES (1, 'line 1', '旧译', 'chinese')""")
    assert client.patch(url + '/1', json=edit(row)).status_code == 409
    current = client.get(url + '?item_id=1').json()['rows'][0]
    assert current['row_revision'] > row['row_revision']
    state.db.set_meta('workspace_generation', '2')
    assert client.patch(url + '/1', json=edit(current)).status_code == 409
    assert state.db.get_ui_text(1)['translated_text'] == '旧译'


def test_partial_or_forged_versions_do_not_fall_back(editor):
    client, state = editor
    url = '/api/current/texts/ui'
    state.workspace_id = ''
    body = {'translated_text': '无版本', 'expected_translation': '旧译'}
    assert client.patch(url + '/1', json=body).status_code == 428
    selection = client.get(url + '/ids?search=line').json()
    selection['ids'].append(99)
    assert client.post(url + '/clear', json=selection).status_code == 409
    selection['ids'] = [1]
    assert client.post(url + '/clear', json=selection).status_code == 409
    assert all(r['translated_text'] == '旧译' for r in state.db.get_all_ui_texts())


@pytest.mark.parametrize('kind', ['ui', 'dialogue'])
def test_failed_candidates_bound_to_original_and_seen_revision(editor, kind):
    client, state = editor
    url = '/api/current/texts/' + kind
    state.db.clear_translations(kind, [1, 2])
    state.db.add_failed_batch(kind, [
        dict(id=1, original_text='line 1', rejected='候选'),
        dict(id=2, original_text='different', rejected='过期候选'),
    ])
    first, changed = client.get(url + '/failed-batches').json()['items']
    assert changed['original_text'] == 'line 2' and not changed['rejected']
    assert client.patch(url + '/1', json=edit(first, '采用')).status_code == 200
    state.db.clear_translations(kind, [1])
    assert client.patch(url + '/1', json=edit(first, '迟到')).status_code == 409
    assert client.get(url + '?item_id=1').json()['rows'][0]['translated_text'] == ''


async def test_restored_list_drafts_reject_stale_edits(tmp_path):
    async with running(tmp_path) as (client, _):
        tab = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        base = f"sessions/{tab['sid']}/"
        glossary = base + 'glossary'
        term = dict(en_term='TestTerm', cn_term='原词', create_only=True)
        (await client.post(glossary, json=term)).raise_for_status()
        row = (await client.get(glossary + '?search=TestTerm')).json()['rows'][0]
        update = dict(cn_term='已修改', expected_id=row['id'])
        (await client.patch(glossary + '/TestTerm', json=update)).raise_for_status()
        update['cn_term'] = '旧草稿'
        assert (await client.patch(glossary + '/TestTerm', json=update)).status_code == 409
        assert (await client.post(glossary, json=term)).status_code == 409
        assert (await client.get(glossary + '?search=TestTerm')).json()['rows'][0]['cn_term'] == '已修改'
        names = base + 'names'
        row = (await client.get(names)).json()['rows'][0]
        path = names + '/' + row['original']
        update = dict(character_id=row['id'], variable=row['variable'], cn_name='新译名',
                      expected_display_name=row['original'], expected_revision=row['revision'])
        (await client.patch(path, json=update)).raise_for_status()
        update['cn_name'] = '旧草稿'
        assert (await client.patch(path, json=update)).status_code == 409
        assert (await client.get(names)).json()['rows'][0]['translated'] == '新译名'
