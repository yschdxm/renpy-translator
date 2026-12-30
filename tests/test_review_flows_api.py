"""Integration tests for server/api/names.py using real SQLite projects and FastAPI TestClient."""
from __future__ import annotations

from server.jobs.registry import JobRegistry
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
import pytest

from database import ProjectDatabase
from server.api import names as names_api
from server.deps import require_project
from server.errors import ApiError
from services.name_policy import apply_policy_changes, preview_policy_changes
from services.name_readiness import NamePreparationCoordinator
from services.name_snapshot import save_scan


def _build_client(db: ProjectDatabase, tmp_path: Path, *, translator=None, with_prep: bool = False):
    proj_dir = tmp_path / 'proj'
    game_dir = proj_dir / 'game'
    game_dir.mkdir(parents=True, exist_ok=True)
    coord = NamePreparationCoordinator(max_workers=2) if with_prep else None

    async def _run_sync(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    async def _db_call(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    def _create_job(kind, title, params, body, exclusive=False):
        return SimpleNamespace(id=f'job-{kind}', kind=kind, title=title, params=params, body=body)

    state = SimpleNamespace(
        db=db,
        translator=translator,
        translation_service=None,
        current_project='proj',
        project_manager=SimpleNamespace(project_dir=lambda _name: proj_dir),
        name_prep=coord,
        jobs=JobRegistry(None, None),
        logger=SimpleNamespace(info=lambda *a, **k: None, warning=lambda *a, **k: None),
        run_sync=_run_sync,
        db_call=_db_call,
        get_name_service=lambda max_context_tokens=0: SimpleNamespace(
            begin_single=lambda: None,
            translate_and_analyze=AsyncMock(return_value=True),
        ),
        require_model_ready=lambda: None,
    )
    state.jobs.create = _create_job
    if with_prep and coord is not None:
        state.schedule_name_preparation = lambda db_path, **kw: coord.request(
            db_path,
            on_committed=lambda _k, _r: db.invalidate_name_caches(),
            **kw,
        )

    app = FastAPI()

    @app.exception_handler(ApiError)
    async def _handle_api_error(_req, exc: ApiError):
        return JSONResponse(status_code=exc.status, content={'code': exc.code, 'message': exc.message, 'detail': exc.detail})

    app.dependency_overrides[require_project] = lambda: state
    app.include_router(names_api.router)
    client = TestClient(app)
    return client, state, proj_dir, coord


@pytest.fixture
def project_db(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'proj' / 'project.db'))
    db.connect()
    db.set_meta('tl_target_language', 'chinese')
    db.insert_characters([
        dict(variable='a', display_name='Alice', cn_name='安娜'),
        dict(variable='a2', display_name='Alice', cn_name='安娜'),
        dict(variable='b', display_name='Bob', cn_name=''),
        dict(variable='anon', display_name='', cn_name=''),
        dict(variable='ph', display_name='???', cn_name='', is_placeholder=True),
    ])
    db.insert_dialogues([
        dict(file_path='game/script.rpy', line_number=1, label='start', character='a',
             original_text='Alice met Bob in Harbor today.', translated_text='安娜今天在港口见到了鲍勃。', is_translated=True),
        dict(file_path='game/script.rpy', line_number=2, label='start', character='b',
             original_text='Zephyr called Alice yesterday.', translated_text='', is_translated=False),
        dict(file_path='game/chapter2.rpy', line_number=1, label='ch2', character='a',
             original_text='Hello, welcome back Bob!', translated_text='', is_translated=False),
    ])
    db.insert_ui_texts([
        dict(file_path='game/screens.rpy', line_number=1, label='',
             original_text='Start Game', translated_text='开始游戏', is_translated=True),
    ])
    yield db
    db.close()


class TestNamesCrudAndGuards:
    def test_list_names_excludes_placeholders_and_reports_group_state(self, project_db, tmp_path):
        pv = preview_policy_changes(project_db, [{'op': 'set_identity_group', 'member_ids': [1, 2], 'primary_id': 1}])
        apply_policy_changes(project_db, [{'op': 'set_identity_group', 'member_ids': [1, 2], 'primary_id': 1}], pv['digest'])
        client, *_ = _build_client(project_db, tmp_path)
        res = client.get('/current/names')
        assert res.status_code == 200
        body = res.json()
        vars_ = {r['variable'] for r in body['rows']}
        assert 'ph' not in vars_
        by_var = {r['variable']: r for r in body['rows']}
        assert by_var['a']['identity_is_primary'] is True
        assert by_var['a2']['identity_primary_id'] == by_var['a']['id']
        assert by_var['anon']['original'] == ''

    def test_update_name_target_validation_and_group_guards(self, project_db, tmp_path):
        client, *_ = _build_client(project_db, tmp_path)
        chars = {c['variable']: c for c in project_db.get_characters()}
        a1, a2, b, anon = chars['a'], chars['a2'], chars['b'], chars['anon']

        # Missing character by id / var / display_name
        assert client.patch('/current/names/Missing', json={'cn_name': '无'}).json()['code'] == 'CHAR_NOT_FOUND'
        assert client.patch('/current/names/Alice', json={'cn_name': '无', 'character_id': 9999}).json()['code'] == 'CHAR_NOT_FOUND'
        assert client.patch('/current/names/Alice', json={'cn_name': '无', 'variable': 'no_such_var'}).json()['code'] == 'CHAR_NOT_FOUND'

        # Ambiguous display name without id/variable
        assert client.patch('/current/names/Alice', json={'cn_name': '新名'}).status_code == 409
        assert client.patch('/current/names/Alice', json={'cn_name': '新名'}).json()['code'] == 'AMBIGUOUS_CHARACTER_TARGET'

        # Variable passed as display_name for character that has display_name
        assert client.patch('/current/names/b', json={'cn_name': '鲍勃'}).json()['code'] == 'BAD_CHARACTER_TARGET'

        # Mismatched variable / expected_display_name / display_name with character_id
        assert client.patch('/current/names/Alice', json={'cn_name': '新', 'character_id': a1['id'], 'variable': 'b'}).json()['code'] == 'BAD_CHARACTER_TARGET'
        assert client.patch('/current/names/Alice', json={'cn_name': '新', 'character_id': a1['id'], 'expected_display_name': 'Other'}).json()['code'] == 'BAD_CHARACTER_TARGET'
        assert client.patch('/current/names/Wrong', json={'cn_name': '新', 'character_id': a1['id']}).json()['code'] == 'BAD_CHARACTER_TARGET'
        assert client.patch('/current/names/Wrong', json={'cn_name': '新', 'variable': 'b'}).json()['code'] == 'BAD_CHARACTER_TARGET'
        assert client.patch('/current/names/Bob', json={'cn_name': '新', 'variable': 'b', 'expected_display_name': 'Other'}).json()['code'] == 'BAD_CHARACTER_TARGET'
        assert client.patch('/current/names/Bob', json={'cn_name': '新', 'expected_display_name': 'Other'}).json()['code'] == 'BAD_CHARACTER_TARGET'

        # Successful update of unique character and unnamed character by variable
        assert client.patch('/current/names/Bob', json={'cn_name': '鲍勃'}).status_code == 200
        assert client.patch('/current/names/anon', json={'cn_name': '主角', 'variable': 'anon'}).status_code == 200
        refreshed = {c['variable']: c for c in project_db.get_characters()}
        assert refreshed['b']['cn_name'] == '鲍勃'
        assert refreshed['anon']['cn_name'] == '主角'

        # Group Alice1 + Alice2, then test group rename guards and sync
        pv = preview_policy_changes(project_db, [{'op': 'set_identity_group', 'member_ids': [a1['id'], a2['id']], 'primary_id': a1['id']}])
        apply_policy_changes(project_db, [{'op': 'set_identity_group', 'member_ids': [a1['id'], a2['id']], 'primary_id': a1['id']}], pv['digest'])

        r_req = client.patch('/current/names/Alice', json={'cn_name': '爱丽丝', 'character_id': a1['id']})
        assert r_req.status_code == 409 and r_req.json()['code'] == 'GROUP_ACTION_REQUIRED'

        r_nodig = client.patch('/current/names/Alice', json={'cn_name': '爱丽丝', 'character_id': a1['id'], 'group_action': 'sync'})
        assert r_nodig.status_code == 409 and r_nodig.json()['code'] == 'GROUP_DIGEST_REQUIRED'

        r_bad = client.patch('/current/names/Alice', json={'cn_name': '爱丽丝', 'character_id': a1['id'], 'group_action': 'sync', 'group_digest': 'stale'})
        assert r_bad.status_code == 409 and r_bad.json()['code'] == 'GROUP_RENAME_CONFLICT'

        chk = client.post('/current/names/policy/rename-check', json={'character_id': a1['id']}).json()
        r_ok = client.patch('/current/names/Alice', json={
            'cn_name': '爱丽丝',
            'character_id': a1['id'],
            'group_action': 'sync',
            'group_digest': chk['digest'],
        })
        assert r_ok.status_code == 200
        refreshed = {c['variable']: c for c in project_db.get_characters()}
        assert refreshed['a']['cn_name'] == '爱丽丝'
        assert refreshed['a2']['cn_name'] == '爱丽丝'

    def test_keep_original_all_validation_and_group_sync(self, project_db, tmp_path):
        client, *_ = _build_client(project_db, tmp_path)
        chars = {c['variable']: c for c in project_db.get_characters()}
        a1, a2, b = chars['a'], chars['a2'], chars['b']

        # Group action requires single id and digest
        assert client.post('/current/names/keep-original-all', json={'ids': [a1['id'], a2['id']], 'group_action': 'sync'}).json()['code'] == 'BAD_GROUP_ACTION'
        assert client.post('/current/names/keep-original-all', json={'ids': [a1['id']], 'group_action': 'sync'}).json()['code'] == 'GROUP_DIGEST_REQUIRED'
        assert client.post('/current/names/keep-original-all', json={'ids': [a1['id']], 'group_action': 'sync', 'group_digest': 'bad'}).json()['code'] == 'GROUP_RENAME_CONFLICT'

        # Snapshot mismatch / missing char
        assert client.post('/current/names/keep-original-all', json={'ids': [b['id']], 'expected_identities': {}}).json()['code'] == 'BAD_CHARACTER_TARGET'
        assert client.post('/current/names/keep-original-all', json={
            'ids': [9999],
            'expected_identities': {'9999': {'display_name': 'X', 'variable': 'x'}},
        }).json()['code'] == 'CHAR_NOT_FOUND'
        assert client.post('/current/names/keep-original-all', json={
            'ids': [b['id']],
            'expected_identities': {str(b['id']): {'display_name': 'Wrong', 'variable': 'b'}},
        }).json()['code'] == 'BAD_CHARACTER_TARGET'

        # Partial identity group selection blocked
        pv = preview_policy_changes(project_db, [{'op': 'set_identity_group', 'member_ids': [a1['id'], a2['id']], 'primary_id': a1['id']}])
        apply_policy_changes(project_db, [{'op': 'set_identity_group', 'member_ids': [a1['id'], a2['id']], 'primary_id': a1['id']}], pv['digest'])
        r_partial = client.post('/current/names/keep-original-all', json={
            'ids': [a1['id']],
            'expected_identities': {str(a1['id']): {'display_name': 'Alice', 'variable': 'a'}},
        })
        assert r_partial.status_code == 409 and r_partial.json()['code'] == 'GROUP_ACTION_REQUIRED'

        # Valid group keep-original sync
        chk = client.post('/current/names/policy/rename-check', json={'character_id': a1['id']}).json()
        r_gsync = client.post('/current/names/keep-original-all', json={
            'ids': [a1['id']],
            'enabled': True,
            'group_action': 'sync',
            'group_digest': chk['digest'],
        })
        assert r_gsync.status_code == 200 and r_gsync.json()['updated'] == 2

        # Valid bulk keep-original-all without ids updates meta
        r_all = client.post('/current/names/keep-original-all', json={'enabled': True, 'untranslated_only': True})
        assert r_all.status_code == 200
        assert project_db.get_meta('keep_new_names') == '1'

    def test_translate_one_profile_and_bind_history(self, project_db, tmp_path):
        from server.workspace_context import binding

        client, state, proj_dir, _ = _build_client(project_db, tmp_path)
        project_db.set_meta_many({'translation_project_id': 'proj-id', 'workspace_generation': '2'})
        service = state.get_name_service()
        state.get_name_service = lambda **kw: service
        assert client.post('/current/names/Alice/translate', json={'mode': 'invalid'}).json()['code'] == 'BAD_MODE'

        def translate(generation):
            token = binding.set(('proj', 'proj-id', generation))
            try:
                return client.post('/current/names/Alice/translate', json={'mode': 'name', 'variable': 'a'})
            finally:
                binding.reset(token)

        stale = translate(1)
        assert stale.status_code == 409 and stale.json()['code'] == 'SCOPE_CHANGED'
        service.translate_and_analyze.assert_not_awaited()
        res_tr = translate(2)
        assert res_tr.status_code == 200
        service.translate_and_analyze.assert_awaited_once()
        assert res_tr.json()['cn_name'] == '安娜'
        assert client.get('/current/names/Bob/profile').status_code == 404

        project_db.save_profile('Alice', {'gender': 'female'})
        assert client.get('/current/names/Alice/profile').json()['profile'] == {'gender': 'female'}

        # Bind history stale digest -> 409
        r_bh = client.post('/current/names/bind-history', json={'digest': 'stale-digest'})
        assert r_bh.status_code == 409 and r_bh.json()['code'] == 'STALE_PREVIEW'

        # Refresh characters with missing game dir -> 400
        import shutil
        shutil.rmtree(proj_dir / 'game')
        r_nogame = client.post('/current/names/refresh-characters')
        assert r_nogame.status_code == 400 and r_nogame.json()['code'] == 'NO_GAME_DIR'
        (proj_dir / 'game').mkdir(parents=True, exist_ok=True)
        r_ref = client.post('/current/names/refresh-characters')
        assert r_ref.status_code == 200 and r_ref.json()['job_id'] == 'job-names.refresh-characters'


class TestReviewAndDiscoveryApi:
    def test_review_apply_validation_and_history_restore(self, project_db, tmp_path):
        client, *_ = _build_client(project_db, tmp_path)
        # Empty / duplicate / contradictory payloads
        assert client.post('/current/names/review/apply', json={'changes': []}).json()['code'] == 'BAD_SELECTION'
        assert client.post('/current/names/review/apply', json={
            'changes': [{'key': 'dialogue-1', 'fingerprint': 'a'}, {'key': 'dialogue-1', 'fingerprint': 'b'}],
        }).json()['code'] == 'BAD_SELECTION'
        assert client.post('/current/names/review/apply', json={
            'changes': [{'key': 'dialogue-1', 'fingerprint': 'a', 'restore_event': 1, 'ignore': True}],
        }).json()['code'] == 'BAD_SELECTION'
        assert client.post('/current/names/review/apply', json={
            'changes': [{'key': 'dialogue-1', 'fingerprint': 'a', 'ignore': True, 'positions': []}],
        }).json()['code'] == 'BAD_SELECTION'
        assert client.post('/current/names/review/apply', json={
            'pending': True,
            'deep': True,
            'query': {'pending': False, 'deep': True},
        }).json()['code'] == 'BAD_SELECTION'

        # Stale fingerprint -> 409 BAD_BINDING
        r_stale = client.post('/current/names/review/apply', json={
            'changes': [{'key': 'dialogue-1', 'fingerprint': 'bad-fp', 'links': []}],
            'pending': True,
            'deep': True,
        })
        assert r_stale.status_code == 409 and r_stale.json()['code'] == 'BAD_BINDING'

        # Valid apply + history check (provide explicit Bob target since fixture Bob has empty cn_name)
        rows = client.post('/current/names/review/list', json={'pending': True, 'deep': True}).json()
        row1 = next(r for r in rows if r['key'] == 'dialogue-1')
        pos_list = []
        for p in row1['positions']:
            item = dict(p)
            if item['source'] == 'Alice':
                item.update(decision='bind', id=1, target='安娜')
            elif item['source'] == 'Bob':
                item.update(decision='bind', id=3, target='鲍勃')
            pos_list.append(item)
        r_ok = client.post('/current/names/review/apply', json={
            'changes': [{'key': row1['key'], 'fingerprint': row1['fingerprint'], 'positions': pos_list}],
            'pending': True,
            'deep': True,
        })
        assert r_ok.status_code == 200 and r_ok.json()['updated'] == 1
        hist = client.get('/current/names/review/history/dialogue/1').json()
        assert len(hist) == 1

    def test_review_start_guards_and_examples_and_short_names(self, project_db, tmp_path):
        client, state, _proj_dir, _ = _build_client(project_db, tmp_path, translator=None)
        assert client.post('/current/names/review/start', json={'pending': True, 'deep': True}).json()['code'] == 'NO_TRANSLATOR'

        state.translator = MagicMock()
        r_start = client.post('/current/names/review/start', json={'pending': True, 'deep': True})
        assert r_start.status_code == 200 and r_start.json()['job_id'] == 'job-names.review'

        # Examples and short-name diagnostics
        ex = client.post('/current/names/review/examples', json={'keys': ['dialogue-1', 'missing-999'], 'pending': True}).json()
        assert len(ex) == 1 and ex[0]['key'] == 'dialogue-1'
        diag = client.get('/current/names/short-names/diagnostics?pending=true').json()
        assert 'items' in diag

        # Guard blocks when target language changes mid-flight
        guard = names_api._name_review_guard(state, project_db, 0, project_db.get_name_policy_meta()['revision'], 'chinese')
        guard()
        project_db.set_meta('tl_target_language', 'Japanese')
        with pytest.raises(ApiError) as ei:
            guard()
        assert ei.value.code == 'STALE_SCOPE'

    def test_add_name_and_discovery_lifecycle(self, project_db, tmp_path):
        client, *_ = _build_client(project_db, tmp_path)
        assert client.post('/current/names/review/add', json={'name': '   '}).json()['code'] == 'BAD_NAME'
        assert client.post('/current/names/review/add', json={'name': 'Bad[Name]'}).json()['code'] == 'BAD_NAME'
        assert client.post('/current/names/review/add', json={'name': 'Alice'}).json()['code'] == 'DUPLICATE_NAME'
        assert client.post('/current/names/review/add', json={'name': 'Clara'}).status_code == 200

        # Discovery word validations
        assert client.post('/current/names/review/discovery/dismiss', json={'word': '  '}).json()['code'] == 'BAD_WORD'
        assert client.post('/current/names/review/discovery/restore', json={'word': '  '}).json()['code'] == 'BAD_WORD'
        assert client.post('/current/names/review/discovery/to-glossary', json={'word': '@@RTN1@@'}).json()['code'] == 'BAD_WORD'
        assert client.post('/current/names/review/discovery/undo', json={'action_id': 99999}).json()['code'] == 'DISCOVERY_CHANGED'

        # Compact and include_sentences views
        d_compact = client.post('/current/names/review/discovery', json={'pending': True, 'compact': True}).json()
        assert d_compact.get('compact') is True
        d_sent = client.post('/current/names/review/discovery', json={'pending': True, 'include_sentences': True}).json()
        assert isinstance(d_sent['sentences'], dict)

        # Dismiss -> restore round-trip on Zephyr (from fixture dialogue 2)
        r_dis = client.post('/current/names/review/discovery/dismiss', json={'word': 'Zephyr'})
        assert r_dis.status_code == 200
        action_id = r_dis.json()['action']['id']
        r_undo = client.post('/current/names/review/discovery/undo', json={'action_id': action_id})
        assert r_undo.status_code == 200
        r_res = client.post('/current/names/review/discovery/restore', json={'word': 'Zephyr'})
        assert r_res.status_code == 200

    def test_rescan_memory_fallback_and_review_page(self, project_db, tmp_path):
        client, *_ = _build_client(project_db, tmp_path, with_prep=False)
        r_rescan = client.post('/current/names/rescan')
        assert r_rescan.status_code == 202
        assert r_rescan.json()['state'] in ('ready', 'partial')
        page = client.post('/current/names/review/page', json={'pending': True, 'deep': True}).json()
        assert page['readiness']['scanned'] is True
        cnt = client.get('/current/names/review/count').json()
        assert 'language_summary' in cnt


class TestPolicyLanguageAndLayerApi:
    def test_policy_and_ruleset_conflict_guards(self, project_db, tmp_path):
        client, *_ = _build_client(project_db, tmp_path)
        assert 'revision' in client.get('/current/names/policy/report').json()
        assert client.post('/current/names/policy/preview', json={'operations': []}).status_code == 200
        assert client.post('/current/names/policy/apply', json={'operations': [], 'digest': 'bad'}).json()['code'] == 'POLICY_CONFLICT'
        assert client.post('/current/names/policy/undo/preview', json={}).status_code == 200
        assert client.post('/current/names/policy/undo/apply', json={'digest': 'bad'}).json()['code'] == 'POLICY_UNDO_CONFLICT'
        assert client.post('/current/names/ruleset/revert/preview', json={}).status_code == 200
        assert client.post('/current/names/ruleset/revert/apply', json={'digest': 'bad'}).json()['code'] == 'RULESET_REVERT_CONFLICT'

    def test_language_settings_detect_scopes_preview_and_apply(self, project_db, tmp_path):
        client, *_ = _build_client(project_db, tmp_path)
        # Unsaved language detection uses sampling + cache
        s1 = client.get('/current/names/language').json()
        s2 = client.get('/current/names/language').json()
        assert 'supported_languages' in s1 and s2['detected']['project']['language'] == s1['detected']['project']['language']

        # Detect save=False then save=True
        det_ro = client.post('/current/names/language/detect', json={'save': False}).json()
        assert det_ro['changed'] is False
        det_rw = client.post('/current/names/language/detect', json={'save': True}).json()
        assert 'status' in det_rw

        # Saved profile branch of GET /language
        s3 = client.get('/current/names/language').json()
        assert 'summary' in s3['detected']

        # Scope validation
        assert client.get('/current/names/language/scopes?kind=bad').status_code == 422
        assert client.get('/current/names/language/scopes?row_key=bad-1').status_code == 422
        sc_exact = client.get('/current/names/language/scopes?row_key=dialogue-1').json()
        assert len(sc_exact['rows']) == 1 and sc_exact['rows'][0]['row_key'] == 'dialogue-1'
        sc_q = client.get('/current/names/language/scopes?q=Harbor&kind=dialogue').json()
        assert len(sc_q['rows']) == 1
        assert len(sc_q['files']) >= 1 and len(sc_q['scenes']) >= 1

        # Preview + apply project locked, project und, project auto, file lock + clear
        for req_body in (
            {'scope_type': 'project', 'mode': 'locked', 'language': 'en'},
            {'scope_type': 'project', 'mode': 'und', 'language': 'und'},
            {'scope_type': 'project', 'mode': 'auto', 'language': 'en'},
            {'scope_type': 'file', 'scope_key': 'game/script.rpy', 'mode': 'locked', 'language': 'ja'},
            {'scope_type': 'file', 'scope_key': 'game/script.rpy', 'clear': True, 'language': 'und'},
            {'scope_type': 'scene', 'scope_key': 'start', 'mode': 'locked', 'language': 'fr'},
            {'scope_type': 'row', 'scope_key': 'dialogue-1', 'mode': 'locked', 'language': 'de'},
        ):
            pv = client.post('/current/names/language/preview', json=req_body).json()
            assert pv['digest']
            ap = client.post('/current/names/language/apply', json={**req_body, 'digest': pv['digest']})
            assert ap.status_code == 200 and ap.json()['ok'] is True

        # Missing / stale digest rejected
        assert client.post('/current/names/language/apply', json={'scope_type': 'project', 'mode': 'locked', 'language': 'en'}).json()['code'] == 'LANGUAGE_CONFLICT'
        assert client.post('/current/names/language/apply', json={'scope_type': 'project', 'mode': 'locked', 'language': 'en', 'digest': 'stale'}).json()['code'] == 'LANGUAGE_CONFLICT'

    def test_tl_layer_audit_migrate_archive_and_restore(self, project_db, tmp_path):
        client, _state, proj_dir, _ = _build_client(project_db, tmp_path)
        # Create tl dir with case-insensitive fallback (Chinese vs chinese)
        tl_dir = proj_dir / 'game' / 'game' / 'tl' / 'Chinese'
        tl_dir.mkdir(parents=True, exist_ok=True)
        (tl_dir / 'script.rpy').write_text('# TODO: Translation updated\ntranslate Chinese start_1:\n    "Hi"\n    "你好"\n', encoding='utf-8')
        assert client.get('/current/names/layers?include_disk=true').status_code == 200

        assert client.post('/current/names/layers/migrate/preview', json={'source_language': 'Chinese'}).status_code == 200
        assert client.post('/current/names/layers/migrate/apply', json={'source_language': 'Chinese', 'digest': 'bad'}).json()['code'] == 'LAYER_MIGRATION_CONFLICT'

        assert client.post('/current/names/layers/archive/preview', json={}).status_code == 200
        assert client.post('/current/names/layers/archive/apply', json={'digest': 'bad'}).json()['code'] == 'LAYER_ARCHIVE_CONFLICT'

        assert client.post('/current/names/layers/restore/preview', json={'batch_id': 999}).status_code == 200
        assert client.post('/current/names/layers/restore/apply', json={'batch_id': 999, 'digest': 'bad'}).json()['code'] == 'LAYER_RESTORE_CONFLICT'

    def test_rescan_and_review_page_busy_and_stale_guards(self, tmp_path):
        proj_dir = tmp_path / 'busy_proj'
        db = ProjectDatabase(str(proj_dir / 'project.db'))
        db.connect()
        try:
            db.insert_characters([dict(variable='a', display_name='Alice', cn_name='安娜')])
            db.insert_dialogues([dict(file_path='game/s.rpy', line_number=1, label='start',
                                      original_text='Alice waited at the station.')])
            client, state, _pdir, coord = _build_client(db, tmp_path, with_prep=True)
            key = coord.reserve_mutation(db.db_path)
            try:
                r_busy = client.post('/current/names/rescan')
                assert r_busy.status_code == 409 and r_busy.json()['code'] == 'PROJECT_BUSY'
                r_pbusy = client.post('/current/names/review/page', json={'pending': True, 'deep': True, 'rescan': True})
                assert r_pbusy.status_code == 409 and r_pbusy.json()['code'] == 'PROJECT_BUSY'
            finally:
                coord.release_mutation(key)

            # While active task exists, review/start returns 409 NAME_DATA_PREPARING
            state.translator = MagicMock()
            orig_active = coord.get_active
            coord.get_active = lambda _p: {
                'job_id': 'prep-x', 'trigger': 'rescan', 'force_verify': True,
                'subscribers': ['ui'], 'start_generation': 0,
            }
            try:
                r_prep = client.post('/current/names/review/start', json={'pending': True, 'deep': True})
                assert r_prep.status_code == 409 and r_prep.json()['code'] == 'NAME_DATA_PREPARING'
                rd = client.get('/current/names/readiness').json()
                assert rd['preparing'] is True and rd['job_id'] == 'prep-x'
            finally:
                coord.get_active = orig_active
                coord.shutdown()
        finally:
            db.close()

    def test_language_scopes_ui_and_saved_profiles_diff_langs(self, project_db, tmp_path):
        client, *_ = _build_client(project_db, tmp_path)
        project_db.set_source_language_profile('project', '', mode='auto', detected_lang='ja', override_lang='')
        project_db.set_source_language_profile('bucket', 'ui', mode='auto', detected_lang='en', override_lang='')
        project_db.set_source_language_profile('bucket', 'engine_ui', mode='auto', detected_lang='en', override_lang='')
        res = client.get('/current/names/language').json()
        assert '公共界面' in res['detected']['summary']

        sc_ui = client.get('/current/names/language/scopes?kind=ui&q=Start').json()
        assert len(sc_ui['rows']) == 1 and sc_ui['rows'][0]['kind'] == 'ui'
        sc_miss = client.get('/current/names/language/scopes?kind=ui&row_key=dialogue-1').json()
        assert sc_miss['rows'] == []
        sc_none = client.get('/current/names/language/scopes?row_key=ui-999').json()
        assert sc_none['rows'] == []
