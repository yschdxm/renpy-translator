"""运行时语言随前台窗口切换，不改持久偏好或既有任务快照。"""
from live_app import running
import prompt_store
from server import scheduler
from server.api import preferences


async def test_browser_locale_and_return_to_desktop(tmp_path, monkeypatch):
    monkeypatch.setattr(preferences, '_system_locale', lambda: 'de')
    async with running(tmp_path) as (client, state):
        old = prompt_store.request_snapshot()
        assert old['template_locale'] == 'de'
        persisted = state.app_db.get_setting('project_defaults')
        setup_done = state.app_db.get_setting('setup_done')
        url = 'preferences/runtime-locale'
        response = await client.post(url, json={'locale': 'ja'})
        assert response.raise_for_status().json()['runtime_locale'] == 'ja'
        setup = (await client.get('preferences')).json()
        assert setup['values']['ui_locale'] == 'system'
        assert setup['system_locale'] == 'de'
        assert setup['runtime_locale'] == 'ja'
        assert state.app_db.get_setting('project_defaults') == persisted
        assert state.app_db.get_setting('setup_done') == setup_done
        assert old['template_locale'] == 'de'
        assert prompt_store.request_snapshot()['template_locale'] == 'ja'

        async def capture_dispatch(state, task, rt):
            return prompt_store.request_snapshot()

        runtime = state.project_runtime('sample')
        runtime.translator = object()
        monkeypatch.setattr(state, 'project_runtime', lambda _: runtime)
        monkeypatch.setattr(scheduler, '_dispatch', capture_dispatch)
        tid = state.app_db.add_scheduled_task(dict(name='语言', project='sample', kind='texts.translate-all.ui',
                                                   schedule_type='delay', schedule={'minutes': 30}))
        try:
            scheduled = await scheduler.fire(state, state.app_db.get_scheduled_task(tid))
        finally:
            runtime.close()
        assert scheduled['template_locale'] == 'ja'
        assert (await client.post(url, json={'locale': setup['system_locale']})).is_success
        assert prompt_store.ui_locale() == 'de'
        assert scheduled['template_locale'] == 'ja'
        assert state.app_db.get_setting('project_defaults') == persisted


async def test_runtime_locale_rejects_unknown_and_stale_browser(tmp_path):
    async with running(tmp_path) as (client, state):
        url = 'preferences/runtime-locale'
        before = prompt_store.ui_locale()
        for locale in ('system', 'ui', 'fr-FR', '', None):
            assert (await client.post(url, json={'locale': locale})).status_code == 422
        assert prompt_store.ui_locale() == before
        assert (await client.put('preferences', json={'ui_locale': 'fr'})).is_success
        saved = state.app_db.get_setting('project_defaults')
        stale = await client.post(url, json={'locale': 'ja'})
        assert stale.status_code == 409
        assert stale.json()['error']['code'] == 'UI_LOCALE_FIXED'
        assert prompt_store.ui_locale() == 'fr'
        assert state.app_db.get_setting('project_defaults') == saved
