"""入口校验、旧库核对和项目包隔离，全部使用临时数据库。"""
from upload_client import async_upload
import pytest

from db import ProjectDatabase
from live_app import running_project
from project_manager import ProjectManager
from services import translation_targets as targets
from services.project_creation import existing_target_files, remove_target_files


async def test_target_api(tmp_path, chinese_desktop):
    async with running_project(tmp_path) as (client, state):
        choices = (await client.get('projects/translation-targets')).json()['targets']
        assert {row['locale'] for row in choices} == set(targets.TARGETS)
        for locale in ('zh', 'auto', 'und', '', '../ja'):
            data = dict(name='demo', target_locale=locale)
            path_result = await client.post('projects/create', json=dict(data, game_dir='test'))
            assert path_result.status_code == 400
            archive = await async_upload(client, 'projects/create-zip', data=data,
                                        files={'file': ('game.zip', b'fake')})
            assert archive.status_code == 400, locale
        assert not state.project_manager.project_exists('demo')
        preview = 'prompts/ui.system/preview'
        data = dict(text='[[target_language]] [[target_language_rules]]')
        assert (await client.post(preview, json=dict(data, target_locale='zz'))).status_code == 400
        sample = (await client.post(preview, json=dict(data, target_locale='ja'))).json()
        assert '日语' in sample['messages'][0]['content']
        assert '简体中文' in (await client.post(preview, json=data)).json()['messages'][0]['content']


async def test_legacy_target_api(tmp_path):
    async with running_project(tmp_path) as (client, state):
        url = client.project + '/names/language/confirm-target'
        payload = dict(project='sample', locale='fr', layer='fan')
        await state.db_call(state.db.set_meta, 'tl_target_language', 'fan')
        assert (await client.post(url, json=dict(payload, project='other'))).status_code == 409
        assert (await client.post(url, json=dict(payload, layer='Fan'))).status_code == 409
        result = (await client.post(url, json=payload)).raise_for_status().json()
        assert result['locale'] == 'fr' and result['layer'] == 'fan'
        assert (await client.post(url, json=dict(payload, locale='it'))).status_code == 409
        assert (await client.get(client.project + '/names/language')).json()['target'] == result


def test_package_identity_and_invalid_layer(tmp_path):
    package = tmp_path / 'package'
    package.mkdir()
    manager = ProjectManager(str(tmp_path / 'projects'))
    source = ProjectDatabase(package / 'project.db')
    source.connect()
    source.set_meta('name', 'novel')
    targets.save_target(source, targets.resolve('zh-Hant'))
    source.close()
    for name in ('novel', 'novel_1'):
        result = manager.import_from_zip(str(package))
        assert result['success'] and result['project_name'] == name
        db = manager.open_project(name)
        assert targets.from_db(db).locale == 'zh-Hant'
        db.close()
    assert {p.name for p in manager.list_projects()} == {'novel', 'novel_1'}
    source.connect()
    for invalid in ('../escape', 'None', 'class', 'chinese', 'CON'):
        source.set_meta('tl_target_language', invalid)
        source.checkpoint_wal()
        assert not manager.import_from_zip(str(package), 'bad')['success']
        assert not manager.project_exists('bad')
    source.close()


def test_work_copy_keep_and_remove_only_chosen_layer(tmp_path):
    root = tmp_path / 'game' / 'tl'
    for name in ('chs', 'tchinese'):
        (root / name).mkdir(parents=True)
        (root / name / 'test.rpy').write_text('translate chinese strings:\n')
    target = targets.resolve('zh-Hans')
    assert existing_target_files(tmp_path, target, normalize=True) == 1
    assert (root / 'chinese/test.rpy').exists()
    (root / 'chs').mkdir()
    (root / 'chs/other.rpy').touch()
    with pytest.raises(ValueError):
        remove_target_files(tmp_path, target)
    (root / 'chs/other.rpy').unlink()
    remove_target_files(tmp_path, target)
    assert not (root / 'chinese').exists()
    assert (root / 'tchinese/test.rpy').exists()
