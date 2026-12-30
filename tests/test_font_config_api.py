"""字体配置接口的辅助函数：检测结果 + 当前配置、校验并保存"""
import json
import pickle
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

import rt_home  # noqa: E402
from database import ProjectDatabase  # noqa: E402
from server.api.font_config import (  # noqa: E402
    FontConfigError,
    build_font_config,
    save_font_config,
)


def _make_rpa(path: Path, entries: dict):
    head_len = len(b'RPA-2.0 ') + 8 + 1
    body = bytearray()
    index = {}
    for name, blob in entries.items():
        index[name] = [(head_len + len(body), len(blob))]
        body += blob
    offset = head_len + len(body)
    path.write_bytes(b'RPA-2.0 ' + f'{offset:08x}'.encode() + b'\n'
                     + bytes(body) + pickle.dumps(index))
    return path


@pytest.fixture
def db(tmp_path):
    d = ProjectDatabase(str(tmp_path / 'project.db'))
    d.connect()
    yield d
    d.close()


def _game_root(tmp_path):
    """项目里的引擎目录：proj/game 是工程根，其下 game/ 放游戏内容。"""
    root = tmp_path / 'proj' / 'game'
    game = root / 'game'
    (game / 'Interface' / 'Fonts').mkdir(parents=True)
    (game / 'Interface' / 'Fonts' / 'A.TTF').write_bytes(b'a')
    _make_rpa(game / 'interface.rpa', {'Interface/Fonts/B.TTF': b'b'})
    return root


def _software(monkeypatch, tmp_path, names):
    data = tmp_path / 'data'
    (data / 'fonts').mkdir(parents=True)
    for n in names:
        (data / 'fonts' / n).write_bytes(b'x')
    monkeypatch.setattr(rt_home, 'home', lambda: data)
    monkeypatch.setattr(rt_home, 'exe_dir', lambda: data)


def test_build_font_config(tmp_path, db, monkeypatch):
    root = _game_root(tmp_path)
    _software(monkeypatch, tmp_path, ['MiSans.ttf', 'Other.ttf'])

    cfg = build_font_config(root, db)

    ids = [d['id'] for d in cfg['detected']]
    assert 'engine:DejaVuSans.ttf' in ids
    assert 'file:Interface/Fonts/A.TTF' in ids
    assert 'rpa:interface.rpa:Interface/Fonts/B.TTF' in ids
    by_id = {d['id']: d for d in cfg['detected']}
    assert by_id['file:Interface/Fonts/A.TTF']['preview'] is True
    assert by_id['rpa:interface.rpa:Interface/Fonts/B.TTF']['archive'] == \
        'interface.rpa'
    assert [e['name'] for e in cfg['software']] == ['MiSans.ttf', 'Other.ttf']
    assert cfg['default'] == 'MiSans.ttf'
    assert cfg['replacements'] == {}
    assert cfg['source_locale'] is None


@pytest.mark.parametrize(('language', 'expected'), [
    ('ja-JP', 'ja'), ('zh', 'zh-Hans'), ('zh-TW', 'zh-Hant'),
    ('zh-Hant-HK', 'zh-Hant'), ('nb-NO', 'no'), ('zz', None),
    ('sr-Latn-RS', 'sr-Latn'), ('sr-Cyrl', 'sr'),
])
def test_font_preview_uses_project_language(tmp_path, db, monkeypatch, language, expected):
    root = _game_root(tmp_path)
    _software(monkeypatch, tmp_path, [])
    db.set_source_language_profile('project', detected_lang=language)
    db.set_source_language_profile('bucket', 'ui', mode='locked', override_lang='fr')
    assert build_font_config(root, db)['source_locale'] == expected


def test_build_font_config_reads_saved_values(tmp_path, db, monkeypatch):
    root = _game_root(tmp_path)
    _software(monkeypatch, tmp_path, ['MiSans.ttf', 'Other.ttf'])
    db.set_meta('font_default', 'Other.ttf')
    db.set_meta('font_replacements',
                '{"file:Interface/Fonts/A.TTF": null}')

    cfg = build_font_config(root, db)

    assert cfg['default'] == 'Other.ttf'
    assert cfg['replacements'] == {'file:Interface/Fonts/A.TTF': None}


def test_save_font_config_validates_and_persists(tmp_path, db):
    ids = {'file:Interface/Fonts/A.TTF', 'file:Interface/Fonts/B.TTF'}
    names = ['MiSans.ttf', 'Other.ttf']

    with pytest.raises(FontConfigError):
        save_font_config(db, 'Nope.ttf', {}, ids, names)
    with pytest.raises(FontConfigError):
        save_font_config(db, None, {'file:zzz': 'MiSans.ttf'}, ids, names)
    with pytest.raises(FontConfigError):
        save_font_config(db, None,
                         {'file:Interface/Fonts/A.TTF': 'Gone.ttf'}, ids, names)
    with pytest.raises(FontConfigError):
        save_font_config(db, None, ['not', 'a', 'dict'], ids, names)

    save_font_config(db, 'Other.ttf', {
        'file:Interface/Fonts/A.TTF': None,
        'file:Interface/Fonts/B.TTF': 'Other.ttf',
    }, ids, names)

    assert db.get_meta('font_default') == 'Other.ttf'
    assert json.loads(db.get_meta('font_replacements')) == {
        'file:Interface/Fonts/A.TTF': None,
        'file:Interface/Fonts/B.TTF': 'Other.ttf',
    }


def _client(tmp_path, db, monkeypatch):
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from server.api.font_config import router
    from server.jobs.registry import JobRegistry
    from server.errors import register_error_handlers

    _software(monkeypatch, tmp_path, ['MiSans.ttf', 'Other.ttf'])
    root = _game_root(tmp_path)
    (root / 'game' / 'Interface' / 'Fonts' / 'C.TTC').write_bytes(b'c')

    async def _call(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    state = SimpleNamespace(
        db=db, current_project='demo', jobs=JobRegistry(None, None),
        project_manager=SimpleNamespace(project_dir=lambda n: root.parent),
        run_sync=_call, db_call=_call)
    app = FastAPI()
    app.state.app_state = state
    app.include_router(router, prefix='/api')
    register_error_handlers(app)
    return TestClient(app)


def test_routes_get_put_and_file(tmp_path, db, monkeypatch):
    db.set_source_language_profile('project', mode='locked', detected_lang='en', override_lang='ar')
    with _client(tmp_path, db, monkeypatch) as client:
        cfg = client.get('/api/current/fonts').json()
        assert cfg['source_locale'] == 'ar'
        ids = [d['id'] for d in cfg['detected']]
        assert 'engine:DejaVuSans.ttf' in ids
        assert 'file:Interface/Fonts/A.TTF' in ids
        assert cfg['default'] == 'MiSans.ttf'
        by_id = {d['id']: d for d in cfg['detected']}
        # 浏览器不支持 .ttc，预览标记为不可用
        assert by_id['file:Interface/Fonts/C.TTC']['preview'] is False
        assert by_id['file:Interface/Fonts/C.TTC']['has_file'] is True
        assert by_id['engine:DejaVuSans.ttf']['has_file'] is False
        assert by_id['rpa:interface.rpa:Interface/Fonts/B.TTF']['has_file'] is True

        bad = client.put('/api/current/fonts', json={
            'expected_revision': cfg['revision'],
            'default': 'MiSans.ttf',
            'replacements': {'file:nope': 'Other.ttf'}})
        assert bad.status_code == 400
        assert bad.json()['error']['code'] == 'BAD_FONT_ID'

        ok = client.put('/api/current/fonts', json={
            'expected_revision': cfg['revision'],
            'default': 'Other.ttf',
            'replacements': {'file:Interface/Fonts/A.TTF': None, 'engine:DejaVuSans.ttf': 'MiSans.ttf'}})
        assert ok.status_code == 200
        assert ok.json()['source_locale'] == 'ar'
        assert ok.json()['default'] == 'Other.ttf'
        assert ok.json()['replacements'] == {
            'file:Interface/Fonts/A.TTF': None, 'engine:DejaVuSans.ttf': 'MiSans.ttf'}
        saved = client.get('/api/current/fonts').json()
        assert saved['default'] == 'Other.ttf'
        assert saved['replacements'] == ok.json()['replacements']

        r = client.get('/api/current/fonts/file',
                       params={'id': 'file:Interface/Fonts/A.TTF'})
        assert r.status_code == 200 and r.content == b'a'
        # 只接受检测结果里的 id，路径形式的输入一律 404
        assert client.get('/api/current/fonts/file', params={
            'id': 'file:../../secret.ttf'}).status_code == 404


def _any_system_font():
    for p in (r'C:\Windows\Fonts\arial.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
              '/System/Library/Fonts/Supplemental/Arial.ttf'):
        if Path(p).is_file():
            return Path(p)
    return None


def test_preview_route_renders_detected_font(tmp_path, db, monkeypatch):
    font = _any_system_font()
    if font is None:
        pytest.skip('没有可用的系统字体')

    with _client(tmp_path, db, monkeypatch) as client:
        root = tmp_path / 'proj' / 'game'
        (root / 'game' / 'Interface' / 'Fonts' / 'A.TTF').write_bytes(
            font.read_bytes())

        r = client.get('/api/current/fonts/preview',
                       params={'id': 'file:Interface/Fonts/A.TTF'})
        assert r.status_code == 200
        assert r.headers['content-type'] == 'image/png'
        assert r.content[:8] == b'\x89PNG\r\n\x1a\n'

        # 不是字体文件的内容渲染不出来
        bad = client.get('/api/current/fonts/preview',
                         params={'id': 'file:Interface/Fonts/C.TTC'})
        assert bad.status_code == 422
        assert bad.json()['error']['code'] == 'FONT_UNRENDERABLE'
        # 只接受检测结果里的 id
        assert client.get('/api/current/fonts/preview', params={
            'id': 'file:../../secret.ttf'}).status_code == 404


def test_font_config_content_versions_and_stale_writes(tmp_path, db, monkeypatch):
    with _client(tmp_path, db, monkeypatch) as client:
        endpoint = '/api/current/fonts'
        cfg = client.get(endpoint).json()
        assert client.put(endpoint, json={'default': 'Other.ttf'}).status_code == 428
        payload = {'default': 'Other.ttf', 'expected_revision': cfg['revision']}
        assert client.put(endpoint, json=payload).status_code == 200
        assert client.put(endpoint, json=payload).status_code == 409
        from server.api.fonts import find_font_file
        path = find_font_file('Other.ttf')
        cfg2 = client.get(endpoint).json()
        path.write_bytes(b'new font')
        cfg3 = client.get(endpoint).json()
        assert cfg2['revision'] != cfg3['revision']
        assert cfg2['software'][1]['version'] != cfg3['software'][1]['version']
        assert client.put(endpoint, json={'default': 'MiSans.ttf',
                          'expected_revision': cfg2['revision']}).status_code == 409
        assert db.get_meta('font_default') == 'Other.ttf'
