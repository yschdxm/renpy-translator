"""软件内字体接口的辅助函数：清单、名称校验、引用查询、删除"""
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

import rt_home  # noqa: E402
from server.api import fonts as api  # noqa: E402


def _patch(monkeypatch, tmp_path):
    data = tmp_path / 'data'
    app = tmp_path / 'app'
    (data / 'fonts').mkdir(parents=True)
    (app / 'fonts').mkdir(parents=True)
    monkeypatch.setattr(rt_home, 'home', lambda: data)
    monkeypatch.setattr(rt_home, 'exe_dir', lambda: app)
    return data, app


def _project(projects_dir: Path, name: str, default: str, replacements: dict):
    d = projects_dir / name
    d.mkdir(parents=True)
    con = sqlite3.connect(str(d / 'project.db'))
    con.execute('CREATE TABLE project_meta (key TEXT PRIMARY KEY, value TEXT)')
    con.execute('INSERT INTO project_meta VALUES (?, ?)',
                ('font_default', default))
    con.execute('INSERT INTO project_meta VALUES (?, ?)',
                ('font_replacements', json.dumps(replacements)))
    con.commit()
    con.close()


def test_list_entries_two_sources_dedupe(monkeypatch, tmp_path):
    data, app = _patch(monkeypatch, tmp_path)
    (data / 'fonts' / 'MiSans.ttf').write_bytes(b'd')
    (app / 'fonts' / 'MiSans.ttf').write_bytes(b'app')
    (app / 'fonts' / 'Other.otf').write_bytes(b'app')
    (data / 'fonts' / 'readme.txt').write_text('x', encoding='utf-8')

    entries = api.list_font_entries()

    assert [(e['name'], e['source']) for e in entries] == [
        ('MiSans.ttf', 'data'), ('Other.otf', 'app')]
    assert entries[0]['format'] == 'ttf'
    assert entries[0]['size'] == 1


def test_safe_name_rejects_traversal_and_non_fonts():
    for bad in ('../x.ttf', 'a/b.ttf', 'a\\b.ttf', 'C:x.ttf', '.hidden.ttf',
                'x.txt', '', 'x.ttf.exe'):
        assert api.safe_font_name(bad) is None, bad
    assert api.safe_font_name('MiSans-Regular.ttf') == 'MiSans-Regular.ttf'
    assert api.safe_font_name('font.ttc') == 'font.ttc'


def test_find_font_file_prefers_data_root(monkeypatch, tmp_path):
    data, app = _patch(monkeypatch, tmp_path)
    (data / 'fonts' / 'MiSans.ttf').write_bytes(b'data')
    (app / 'fonts' / 'MiSans.ttf').write_bytes(b'app')

    assert api.find_font_file('MiSans.ttf').read_bytes() == b'data'
    assert api.find_font_file('../fonts/MiSans.ttf') is None
    assert api.find_font_file('Missing.ttf') is None


def test_projects_using_font(monkeypatch, tmp_path):
    data, _ = _patch(monkeypatch, tmp_path)
    projects = data / 'projects'
    _project(projects, 'a', 'MiSans.ttf', {'file:x.TTF': 'Other.otf'})
    _project(projects, 'b', '', {'file:y.TTF': None})
    _project(projects, 'c', '', {})

    assert api.projects_using_font('MiSans.ttf') == ['a']
    assert api.projects_using_font('Other.otf') == ['a']
    assert api.projects_using_font('None.ttf') == []


def test_remove_font_in_use_requires_force(monkeypatch, tmp_path):
    data, _ = _patch(monkeypatch, tmp_path)
    (data / 'fonts' / 'MiSans.ttf').write_bytes(b'd')
    _project(data / 'projects', 'a', 'MiSans.ttf', {})

    with pytest.raises(api.FontError) as exc:
        api.remove_font('MiSans.ttf')
    assert exc.value.code == 'FONT_IN_USE'
    assert 'a' in exc.value.message
    assert (data / 'fonts' / 'MiSans.ttf').exists()

    assert api.remove_font('MiSans.ttf', force=True) == 'MiSans.ttf'
    assert not (data / 'fonts' / 'MiSans.ttf').exists()


def test_remove_font_rejects_app_dir_missing_and_bad_name(monkeypatch, tmp_path):
    _data, app = _patch(monkeypatch, tmp_path)
    (app / 'fonts' / 'OnlyApp.ttf').write_bytes(b'a')

    with pytest.raises(api.FontError) as exc:
        api.remove_font('OnlyApp.ttf')
    assert exc.value.code == 'FONT_READONLY'

    with pytest.raises(api.FontError) as exc:
        api.remove_font('Nope.ttf')
    assert exc.value.code == 'FONT_NOT_FOUND'

    with pytest.raises(api.FontError) as exc:
        api.remove_font('../x.ttf')
    assert exc.value.code == 'BAD_FONT'
