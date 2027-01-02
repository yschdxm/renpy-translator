import sqlite3

import pytest

from live_app import running_project


async def test_clear_names_with_revision_project_group_and_job_guards(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        with db._conn as conn:
            conn.execute("""UPDATE characters SET cn_name='manual', profile_json='{"actor":"test"}'
                            WHERE id IN (1,2,3)""")
            conn.execute("UPDATE characters SET keep_original=1 WHERE id=1")

        async def targets():
            data = (await client.get(client.project + '/names')).raise_for_status().json()
            return [dict(id=r['id'], revision=r['revision']) for r in data['rows'][:3]]

        async def clear(rows, field='translation', project='sample'):
            return await client.post(client.project + '/names/clear', json=dict(
                targets=rows, field=field, project=project))

        missing = await client.post(client.project + '/names/unknown-role/translate', json={'mode': 'name'})
        assert missing.status_code == 409
        rows = await targets()
        assert (await clear([])).status_code == 422
        assert (await clear(rows * 2)).status_code == 422
        assert (await clear(rows, 'all')).status_code == 422
        assert (await clear(rows, project='Other')).status_code == 409
        assert (await clear([rows[0], dict(rows[1], revision='stale')])).status_code == 409
        with state.jobs.claim_one('sample', 'names', 2):
            assert (await clear(rows)).status_code == 409
        assert await targets() == rows
        monkeypatch.setattr(db, 'validated_name_policies', lambda: {'active_groups': {1: [1, 2]}})
        assert (await clear(rows[:1])).json()['error']['code'] == 'GROUP_ACTION_REQUIRED'
        assert (await clear(rows[:2])).json()['updated'] == 2
        first, second, third = db.get_characters()[:3]
        assert not first['cn_name'] and first['keep_original'] and first['profile_json']
        assert not second['cn_name'] and third['cn_name'] == 'manual'
        assert (await clear(rows, 'analysis')).status_code == 409
        rows = await targets()
        assert (await clear(rows[:1], 'analysis')).json()['updated'] == 1
        assert (await clear(rows[1:], 'analysis')).json()['updated'] == 2
        assert all(not row['profile_json'] for row in db.get_characters()[:3])
        assert db.get_characters()[2]['cn_name'] == 'manual'
        assert (await clear((await targets())[2:])).json()['updated'] == 1


async def test_clear_character_write_failure_rolls_back(tmp_path):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        with db._conn as conn:
            conn.execute("UPDATE characters SET cn_name='manual' WHERE id IN (1,2)")
            conn.execute("""CREATE TRIGGER fail_clear BEFORE UPDATE OF cn_name ON characters
                            WHEN OLD.id=2 BEGIN SELECT RAISE(ABORT, 'stop'); END""")
        rows = (await client.get(client.project + '/names')).json()['rows'][:2]
        with pytest.raises(sqlite3.IntegrityError, match='stop'):
            db.clear_character_fields({r['id']: r['revision'] for r in rows}, 'translation')
        assert [r['cn_name'] for r in db.get_characters()[:2]] == ['manual', 'manual']
