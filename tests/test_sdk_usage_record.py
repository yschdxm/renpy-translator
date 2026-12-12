"""项目库记录实际使用的 SDK 版本（项目管理页/概览展示用）"""
from database import ProjectDatabase
from project_manager import ProjectManager
from services.game_pipeline import record_sdk_usage


def _db(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'project.db'))
    db.connect()
    return db


def _game(tmp_path, version=None):
    root = tmp_path / 'game-root'
    (root / 'game').mkdir(parents=True, exist_ok=True)
    if version is not None:
        (root / 'game' / 'script_version.txt').write_text(version,
                                                          encoding='utf-8')
    return root


def _sdk(tmp_path, name):
    sdk = tmp_path / name
    sdk.mkdir()
    return str(sdk)


def test_records_exact_version(tmp_path):
    db = _db(tmp_path)

    record_sdk_usage(db, _game(tmp_path, '(8, 2, 3)'),
                     _sdk(tmp_path, 'renpy-8.2.3-sdk'))

    assert db.get_meta('sdk_version') == '8.2.3'
    assert db.get_meta('sdk_exact') == '1'


def test_records_mismatch(tmp_path):
    db = _db(tmp_path)

    record_sdk_usage(db, _game(tmp_path, '(8, 2, 3)'),
                     _sdk(tmp_path, 'renpy-8.5.3-sdk'))

    assert db.get_meta('sdk_version') == '8.5.3'
    assert db.get_meta('sdk_exact') == '0'


def test_unknown_engine_version_is_not_claimed_exact(tmp_path):
    db = _db(tmp_path)

    record_sdk_usage(db, _game(tmp_path), _sdk(tmp_path, 'renpy-8.5.3-sdk'))

    assert db.get_meta('sdk_version') == '8.5.3'
    assert db.get_meta('sdk_exact') == ''


def test_no_sdk_records_empty(tmp_path):
    db = _db(tmp_path)

    record_sdk_usage(db, _game(tmp_path, '(8, 2, 3)'), '')

    assert db.get_meta('sdk_version') == ''
    assert db.get_meta('sdk_exact') == ''


def test_list_projects_exposes_sdk_fields(tmp_path):
    pm = ProjectManager(projects_dir=str(tmp_path))
    db = pm.create_project('with-sdk', str(_game(tmp_path, '(8, 2, 3)')))
    record_sdk_usage(db, _game(tmp_path, '(8, 2, 3)'),
                     _sdk(tmp_path, 'renpy-8.5.3-sdk'))
    db.close()
    pm.create_project('legacy', str(_game(tmp_path))).close()

    items = {p.name: p for p in pm.list_projects()}

    assert items['with-sdk'].sdk_version == '8.5.3'
    assert items['with-sdk'].sdk_exact is False
    assert items['legacy'].sdk_version == ''
    assert items['legacy'].sdk_exact is None
