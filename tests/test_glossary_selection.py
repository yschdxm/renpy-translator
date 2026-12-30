"""跨页术语操作只接受当前项目的未变更快照。"""
import sqlite3

import pytest

from live_app import running_project


async def test_glossary_selection_scope_and_atomic_actions(tmp_path):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        path = client.project + '/glossary'
        for term in ['Ax/a', 'Ax:b', 'Ax c', 'Ax d']:
            db.add_glossary_term(term, '人工' + term, 'ui', 'manual', True, 'ja')
        db.add_glossary_term('AxOther', '另一个', 'other', 'ai')
        params = dict(search='Ax', source='manual')
        listing = (await client.get(path, params=params | dict(size=2))).raise_for_status().json()
        assert listing['total'] == 4 and listing['project'] == 'sample'
        filtered = (await client.get(path + '/selection', params=params)).raise_for_status().json()
        ids = filtered['ids']
        assert len(ids) == len(set(ids)) == 4
        assert ids[:2] == [r['id'] for r in listing['rows']]
        selected = dict(project='sample', ids=[ids[0], ids[-1]], action='clear')
        async def submit(**changes):
            return await client.post(path + '/batch', json=selected | changes)
        for invalid in [dict(ids=[]), dict(ids=[ids[0]] * 2), dict(action='translate'), dict(ids=[2])]:
            assert (await submit(**invalid)).status_code == 422
        assert (await submit(project='elsewhere')).status_code == 409
        assert (await submit(ids=[ids[0], 'missing'])).status_code == 409
        before = db.get_glossary_term('Ax c')
        assert before['cn_term'] == '人工Ax c'
        assert (await submit()).raise_for_status().json() == {'affected': 2}
        assert db.get_glossary_term('Ax c') == dict(before, cn_term='')
        assert db.get_glossary_term('Ax:b')['cn_term'] == ''
        assert db.get_glossary_term('Ax/a')['cn_term'] == '人工Ax/a'
        assert db.get_glossary_term('AxOther')['cn_term'] == '另一个'
        assert (await submit(action='delete')).status_code == 409
        # 选择后有人改了最后一条，前一条也不得删除。
        updated = (await client.get(path + '/selection', params=params)).json()['ids']
        db.add_glossary_term('Ax:b', '新译文')
        assert (await submit(ids=updated, action='delete')).status_code == 409
        assert db.get_glossary_term('Ax c') and db.get_glossary_term('Ax:b')['cn_term'] == '新译文'
        assert (await submit(ids=updated[:3], action='delete')).json() == {'affected': 3}
        assert not db.get_glossary_term('Ax c') and not db.get_glossary_term('Ax/a')
        assert db.get_glossary_term('Ax:b')['cn_term'] == '新译文'
        assert (await submit(ids=updated[:3])).status_code == 409


async def test_glossary_candidate_selection_and_rollback(tmp_path):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        for term, target in [('Batch1', ''), ('Batch2', ''), ('Batch3', '已译')]:
            db.add_glossary_term(term, target, 'other', 'discovery')
        ids = (await client.get(client.project + '/glossary/selection?source=candidate&search=batch')).json()['ids']
        assert len(ids) == 2
        db._conn.execute("""CREATE TRIGGER stop_batch BEFORE DELETE ON glossary
            WHEN OLD.en_term='Batch2' BEGIN SELECT RAISE(ABORT, 'stop'); END""")
        with pytest.raises(sqlite3.IntegrityError, match='stop'):
            db.apply_glossary_selection(ids, 'delete')
        assert db.get_glossary_term('Batch1') and db.get_glossary_term('Batch2')
        assert not db._conn.in_transaction


async def test_translation_only_patch_preserves_extraction_origin(tmp_path):
    async with running_project(tmp_path) as (client, state):
        state.db.add_glossary_term('Avalon', '阿瓦隆', 'ui', 'ai', False, 'en')
        path = client.project + '/glossary/Avalon'
        (await client.patch(path, json={'cn_term': '阿瓦龙'})).raise_for_status()
        term = state.db.get_glossary_term('Avalon')
        assert (term['term_type'], term['source'], term['source_lang']) == ('ui', 'ai', 'en')
        assert term['user_confirmed'] and term['cn_term'] == '阿瓦龙'
        (await client.patch(path, json={'cn_term': '阿瓦龙', 'term_type': 'dialogue'})).raise_for_status()
        assert state.db.get_glossary_term('Avalon')['term_type'] == 'dialogue'
