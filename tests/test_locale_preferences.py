"""语言偏好只影响界面和今后新建的项目。"""
import json
import sqlite3
from types import SimpleNamespace

import pytest

from live_app import running, running_project
import launcher_locale
import prompt_store
from server.api import preferences
from services.translation_targets import TARGETS, from_db


@pytest.fixture
def restore_ui_locale():
    previous = prompt_store.ui_locale()
    yield
    prompt_store.set_ui_locale(previous)


async def test_locale_preferences_roundtrip(tmp_path, monkeypatch, restore_ui_locale):
    async with running_project(tmp_path) as (client, state):
        state.app_db.set_setting('project_defaults', '{"preset": "light"}')
        data = (await client.get('preferences')).raise_for_status().json()
        assert data['values']['ui_locale'] == 'system'
        assert data['values']['default_target'] == 'ui'
        assert data['system_locale'] == data['resolved_locale'] in TARGETS
        assert data['values']['preset'] == 'light'
        before = await state.db_call(from_db, state.db)

        monkeypatch.setattr(preferences, '_system_locale', lambda: 'ja')
        saved = {'ui_locale': 'zh-Hant', 'default_target': 'de'}
        assert (await client.put('preferences', json=saved)).is_success
        assert prompt_store.ui_locale() == 'zh-Hant'
        assert (await client.put('preferences', json={'preset': 'bulk'})).is_success
        data = (await client.get('preferences')).json()
        assert data['system_locale'] == 'ja'
        assert data['resolved_locale'] == 'zh-Hant'
        assert data['values'].items() >= saved.items()
        assert data['values']['preset'] == 'bulk'

        for key, value in [('ui_locale', 'ui'), ('default_target', 'system'),
                           ('ui_locale', 'en-US'), ('default_target', ''), ('ui_locale', None)]:
            assert (await client.put('preferences', json={key: value})).status_code == 422
        invalid = {'directory': 'relative', 'ui_locale': 'fr'}
        assert (await client.put('preferences', json=invalid)).status_code == 400
        assert prompt_store.ui_locale() == 'zh-Hant'
        assert (await client.get('preferences')).json() == data
        assert (await client.put('preferences', json={'ui_locale': 'system'})).is_success
        assert (await client.get('preferences')).json()['resolved_locale'] == 'ja'
        persisted = json.loads(state.app_db.get_setting('project_defaults'))
        assert persisted['default_target'] == 'de'
        assert persisted['ui_locale'] == 'system'
        assert (await client.put('preferences', json={'default_target': 'ui'})).is_success
        assert prompt_store.ui_locale() == 'ja'
        assert await state.db_call(from_db, state.db) == before


async def test_slow_system_detection_cannot_override_later_save(tmp_path, monkeypatch, restore_ui_locale):
    async with running(tmp_path) as (_, state):
        run_sync = state.run_sync

        async def interleaved(fn, *args, **kwargs):
            if fn is preferences._system_locale:
                await preferences.save_preferences(preferences.Preferences(ui_locale='de'), state)
                return 'ja'
            return await run_sync(fn, *args, **kwargs)

        monkeypatch.setattr(state, 'run_sync', interleaved)
        await preferences.save_preferences(preferences.Preferences(ui_locale='system'), state)
        assert preferences.preferences(state).ui_locale == prompt_store.ui_locale() == 'de'


def test_every_project_locale_is_selectable():
    assert len(TARGETS) == 41
    for code in TARGETS:
        prefs = preferences.Preferences(ui_locale=code, default_target=code)
        assert prefs.ui_locale == prefs.default_target == launcher_locale._match_locale(code) == code


async def test_failed_preferences_save_keeps_settings_and_runtime(tmp_path, restore_ui_locale):
    async with running(tmp_path) as (_, state):
        await preferences.save_preferences(preferences.Preferences(ui_locale='ja', auto_check=False), state)
        state.app_db._conn.execute("""
            CREATE TEMP TRIGGER stop_setup BEFORE UPDATE ON settings
            WHEN NEW.key='setup_done' BEGIN SELECT RAISE(ABORT, 'test rollback'); END
        """)
        with pytest.raises(sqlite3.IntegrityError, match='test rollback'):
            await preferences.save_preferences(preferences.Preferences(ui_locale='de', auto_check=True), state)
        saved = preferences.preferences(state)
        assert not saved.auto_check
        assert saved.ui_locale == prompt_store.ui_locale() == 'ja'


@pytest.mark.parametrize('raw, expected', [
    ('zh', 'zh-Hans'), ('zh_CN.UTF-8', 'zh-Hans'), ('ZH-HK', 'zh-Hant'),
    ('zh_MO', 'zh-Hant'), ('zh_TW', 'zh-Hant'), ('zh-Hans-TW', 'zh-Hans'),
    ('zh-Hant-CN', 'zh-Hant'), ('zh-CHT', 'zh-Hant'), ('zh-SG', 'zh-Hans'),
    ('pt_BR.UTF-8', 'pt'), ('sr-Latn-RS', 'sr'), ('nb-NO', 'no'), ('nn_NO', 'no'),
    ('iw-IL', 'he'), ('in_ID', 'id'), ('tl-PH', 'fil'), ('C', 'en'), ('xx', 'en'), ('', 'en'),
])
def test_desktop_tags(raw, expected):
    assert launcher_locale._match_locale(raw) == expected


def test_windows_uses_display_language(monkeypatch):
    import ctypes

    def to_name(lang_id, name, size, flags):
        assert lang_id == 0x411
        name.value = 'ja-JP'
        return len(name.value) + 1

    kernel = SimpleNamespace(GetUserDefaultUILanguage=lambda: 0x411, LCIDToLocaleName=to_name)
    monkeypatch.setattr(launcher_locale.sys, 'platform', 'win32')
    monkeypatch.setattr(ctypes, 'windll', SimpleNamespace(kernel32=kernel), raising=False)
    assert preferences._system_locale() == 'ja'
    kernel.LCIDToLocaleName = lambda *_: 0
    assert preferences._system_locale() == 'ja'


def test_macos_languages_and_unavailable_command(monkeypatch):
    monkeypatch.setattr(launcher_locale.sys, 'platform', 'darwin')
    monkeypatch.setattr(launcher_locale.subprocess, 'check_output', lambda *a, **kw: '("zh-Hant-HK", en)')
    assert preferences._system_locale() == 'zh-Hant'

    def unavailable(*args, **kwargs):
        raise OSError

    monkeypatch.setattr(launcher_locale.subprocess, 'check_output', unavailable)
    assert preferences._system_locale() == 'en'


def test_linux_message_language_priority(monkeypatch):
    monkeypatch.setattr(launcher_locale.sys, 'platform', 'linux')
    for key in ('LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG'):
        monkeypatch.delenv(key, raising=False)
    assert preferences._system_locale() == 'en'
    for key, value, expected in [('LANG', 'fr_FR.UTF-8', 'fr'), ('LC_MESSAGES', 'de_DE', 'de'),
                                 ('LC_ALL', 'pt_BR', 'pt'), ('LANGUAGE', 'ja:en', 'ja')]:
        monkeypatch.setenv(key, value)
        assert preferences._system_locale() == expected
