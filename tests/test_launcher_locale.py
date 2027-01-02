"""启动时不能依赖 FastAPI 就绪，读取语言不得创建或升级数据库。"""
import json
import sqlite3

from services.translation_targets import TARGETS


def test_startup_languages_and_fallback(tmp_path, monkeypatch):
    import launcher_locale as lang

    monkeypatch.setattr(lang, 'system_locale', lambda: 'ar')
    assert lang.startup_messages(tmp_path)['open'] == 'فتح الواجهة'
    assert not (tmp_path / 'data').exists()
    for code in TARGETS:
        messages = lang.MESSAGES[code]
        assert messages.keys() == lang.MESSAGES['en'].keys()
        assert all(v.strip() for v in messages.values())
        html = lang.startup_html(code)
        assert f'lang="{code}"' in html and messages['loading'] in html
        assert ('dir="rtl"' in html) == (code in ('ar', 'fa', 'he', 'ur'))
        error = lang.failure_html(code, '<failure>', 'A&B')
        assert '&lt;failure&gt;' in error and 'A&amp;B' in error
        assert messages['failed'] in error


def test_read_saved_locale_without_writing(tmp_path, monkeypatch):
    import launcher_locale as lang

    monkeypatch.setattr(lang, 'system_locale', lambda: 'fi')
    path = tmp_path / 'data' / 'app.db'
    path.parent.mkdir()
    with sqlite3.connect(path) as conn:
        conn.execute('create table settings(key text primary key, value text)')
        for choice in ['ja', 'system', 'bogus', 'zh-Hant']:
            conn.execute('insert or replace into settings values (?, ?)',
                         ('project_defaults', json.dumps({'ui_locale': choice})))
            conn.commit()
            before = path.read_bytes()
            assert lang.startup_locale(tmp_path) == (choice if choice in TARGETS else 'fi')
            assert path.read_bytes() == before
        conn.execute("update settings set value='{'")
        conn.commit()
        assert lang.startup_locale(tmp_path) == 'fi'
    conn.close()


def test_localized_service_errors():
    import launcher_locale as lang

    for code in TARGETS:
        for key in ('invalid_service', 'timeout', 'bind_failed'):
            reason = lang.service_error(code, key, 8765, 'server.log')
            assert '8765' in reason and 'server.log' in reason
            assert '{port}' not in reason
            if key == 'timeout':
                assert '60' in reason
            if key == 'bind_failed':
                assert 'PORT' in reason
            if code not in ('zh-Hans', 'zh-Hant', 'ja'):
                assert '服务' not in reason and '端口' not in reason
