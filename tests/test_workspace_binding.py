"""Project defaults and explicit binding use distinct identities, even on name reuse."""
import json

import pytest

from config_manager import ConfigManager
from live_app import running_project, conflict
from server.errors import ApiError


def test_v2_model_identity_is_stable_until_recreated(tmp_path):
    manager = ConfigManager(str(tmp_path))
    manager.config_file.write_text(json.dumps({'version': 2, 'active': 'old',
                                               'models': [{'name': 'old'}]}))
    first = manager.get_active_config()
    assert manager.get_config_by_id(first.config_id).name == 'old'
    assert manager.update_config('old', first)
    ident = first.config_id
    assert manager.delete_config('old')
    assert manager.add_config(first)
    assert first.config_id != ident and not manager.get_config_by_id(ident)


async def test_project_binding_does_not_follow_recreated_model(tmp_path):
    async with running_project(tmp_path) as (client, state):
        path = client.project + '/model-binding'
        config = dict(api_base='http://127.0.0.1:1/v1', api_key='local-only', model='mock',
                      provider='custom', max_context=8192, max_tokens=1024)
        for name in ('default', 'pinned'):
            (await client.post('configs', json=dict(config, name=name))).raise_for_status()
        initial = (await client.get(path)).raise_for_status().json()
        assert 'api_key' not in str(initial) and 'local-only' not in str(initial)
        ident = initial['models'][1]['id']
        assert initial['effective'] != ident and not initial['binding']
        payload = dict(binding=ident, expected_revision=0)
        saved = (await client.put(path, json=payload)).raise_for_status().json()
        assert saved['effective'] == ident and state.require_model_ready().name == 'pinned'
        assert state.translator.config.config_name == 'pinned'
        conflict(await client.put(path, json=payload), 'BINDING_CHANGED')
        (await client.delete('configs/pinned')).raise_for_status()
        (await client.post('configs', json=dict(config, name='pinned'))).raise_for_status()
        assert not state.translator
        with pytest.raises(ApiError, match='请先配置'):
            state.require_model_ready()
        missing = (await client.get(path)).json()
        assert missing['binding'] == ident and not missing['effective']
        conflict(await client.put(path, json=dict(payload, expected_revision=1)), 'MODEL_REMOVED')
        (await client.put(path, json=dict(binding='', expected_revision=1))).raise_for_status()
        assert state.require_model_ready().name == 'default'
        assert state.translator.config.config_name == 'default'


async def test_options_compare_and_swap_survives_second_tab(tmp_path):
    async with running_project(tmp_path) as (client, state):
        path = client.project + '/translate-options'
        second = (await client.post('sessions', json={'name':'sample'})).raise_for_status().json()
        other = 'sessions/' + second['sid'] + '/translate-options'
        first = (await client.get(path)).raise_for_status().json()
        payload = dict(preset='light', expected_revision=first['revision'])
        saved = (await client.put(other, json=payload)).raise_for_status().json()
        conflict(await client.put(path, json=dict(payload, preset='bulk')), 'OPTIONS_CHANGED')
        assert (await client.get(path)).json() == saved
        assert saved['preset'] == 'light'


def test_legacy_names_do_not_link_data_roots_and_failed_migration_never_loses_config(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from config_manager import ModelConfig
    first, second = (ConfigManager(str(tmp_path / name)) for name in ('a', 'b'))
    for cm in (first, second):
        cm.config_file.write_text(json.dumps({'version':2, 'active':'same',
                                            'models':[{'name':'same','future_option':'preserved'}]}))
    original = first.config_file.read_bytes()
    with monkeypatch.context() as patch:
        def fail(*args):
            raise OSError('disk')
        patch.setattr('config_manager._atomic_write_json', fail)
        assert not first.load_all_configs()
        assert not first.add_config(ModelConfig('new'))
        assert first.config_file.read_bytes() == original
    with ThreadPoolExecutor(max_workers=4) as executor:
        values = list(executor.map(lambda _: ConfigManager(str(first.config_dir)).get_active_config().config_id,
                                   range(8)))
    assert len(set(values)) == 1
    assert not second.get_config_by_id(values[0])
    raw = json.loads(first.config_file.read_bytes())['models'][0]
    assert raw['config_id'] == values[0] and raw['future_option'] == 'preserved'


async def test_select_global_never_activates_old_local_fallback(tmp_path):
    async with running_project(tmp_path) as (client, state):
        config = dict(api_base='http://127.0.0.1:1/v1', api_key='local-only', model='mock',
                      provider='custom', max_context=8192, max_tokens=1024)
        for name in ('global', 'pin'):
            (await client.post('configs', json=dict(config, name=name))).raise_for_status()
        await state.db_call(state.db.set_meta, 'model_config_name', 'pin')
        (await client.delete('configs/global')).raise_for_status()
        assert state.require_model_ready().name == 'pin'
        path = client.project + '/model-binding'
        legacy = (await client.get(path)).json()
        assert legacy['legacy']
        ident = legacy['effective']
        await client.put(path, json=dict(binding=ident, expected_revision=0))
        updated = (await client.put(path, json=dict(binding='',expected_revision=1))).raise_for_status().json()
        assert not updated['binding'] and not updated['effective'] and not updated['legacy']
        assert state.translator is None
        with pytest.raises(ApiError):
            state.require_model_ready()


def test_imported_explicit_model_requires_reselection(tmp_path):
    from contextlib import closing
    from project_manager import ProjectManager
    source = ProjectManager(str(tmp_path / 'source'))
    destination = ProjectManager(str(tmp_path / 'local'))
    with closing(source.create_project('demo', '')) as db:
        db.set_meta_many({'model_config_id':'a'*32, 'model_binding_revision':'1'})
    assert destination.import_from_zip(str(source.project_dir('demo')), 'imported')['success']
    with closing(destination.open_project('imported')) as db:
        assert db.get_meta('model_config_id') not in ('', 'a'*32)
