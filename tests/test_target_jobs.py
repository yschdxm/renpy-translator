import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from live_app import running_project, wait_job
from scripts.smoke import Model
from db import ProjectDatabase
import prompt_store as ps


@pytest.mark.parametrize("locale,layer,blocked", [
    ("zh-Hans", "chinese", False),
    ("ja", "japanese", False),
    ("ja", "japanese", True),
])
async def test_scheduled_prompt_isolated(tmp_path, chinese_desktop, locale, layer, blocked):
    root = tmp_path
    async with running_project(root) as (c, state):
        base = ps.REGISTRY['ui.system'].default_text
        override = dict(scope='project', project='sample', text='TAG_A\n' + base, expected=None)
        (await c.put(c.project + '/prompts/ui.system', json=override)).raise_for_status()
        p = root / 'projects' / 'second'
        db = state.project_manager.create_project('second', '')
        db.set_meta('tl_target_language', layer)
        db.set_meta('translation_target_locale', locale)
        db.set_meta('tl_target_dir', layer)
        if blocked:
            base = 'legacy-template'
        db.set_meta('prompt_overrides', json.dumps({'ui.system': 'TAG_B\n' + base}))
        db.insert_ui_texts([dict(file_path='game/ui.rpy', label='', line_number=1,
                                original_text='TASK_B', tl_language=layer)])
        db.close()
        with ThreadingHTTPServer(('127.0.0.1', 0), Model) as model:
            model.calls = [{}]  # 回环模型首个请求模拟 401，本例从成功回复开始。
            thread = threading.Thread(target=model.serve_forever, daemon=True)
            thread.start()
            try:
                cfg = dict(name='offline', provider='custom', model='mock',
                           api_base=f'http://127.0.0.1:{model.server_port}/v1',
                           api_key='fixture-only', max_context=32768, max_tokens=4096)
                (await c.post('configs', json=cfg)).raise_for_status()
                (await c.post('configs/offline/activate', json={})).raise_for_status()
                params = dict(name='Offline', kind='texts.translate-all.ui', project='second',
                              params=dict(search='TASK_B'), schedule_type='delay',
                              schedule=dict(minutes=360))
                task = (await c.post('scheduled', json=params)).raise_for_status().json()
                url = f"scheduled/{task['id']}/run-now"
                job = (await c.post(url, json={})).raise_for_status().json()['job_id']
                if blocked:
                    assert not job and len(model.calls) == 1
                    assert '确认旧提示词' in (await c.get('scheduled')).text
                    return
                result = await wait_job(c, job, 'failed', 'succeeded', 'cancelled')
                msg = json.dumps(model.calls[-1].get('messages', []), ensure_ascii=False)
                assert result['status'] == 'succeeded'
                assert len(model.calls) == 2
                assert msg.count(ps.REGISTRY['target.' + locale].default_text) == 1
                assert 'TASK_B' in msg and 'TAG_B' in msg and 'TAG_A' not in msg
                assert ps.request_snapshot(state.db)['prompt_layers'][0]['ui.system'].startswith('TAG_A')
                db = ProjectDatabase(p / 'project.db')
                db.connect()
                assert db.get_ui_texts_filtered()[0]['translated_text']
                db.close()
            finally:
                model.shutdown()
                thread.join()
