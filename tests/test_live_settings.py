"""在临时项目上通过生产接口改变配置，核对持久化、优先级和会话隔离。"""
from pathlib import Path

import pytest

from live_app import running, running_project, wait_job


def rejected(response, code, status=400):
    assert response.status_code == status
    assert response.json()['error']['code'] == code


async def test_model_configuration_contract(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        base = 'http://127.0.0.1:1/v1'
        cfg = dict(name='fixture', api_base=base, api_key='fixture-only-key', model='mock',
                   provider='custom', max_context=8192, max_tokens=1024)
        for change, code in [({'max_context': None}, 'BAD_CAPACITY'),
                             ({'name': '  '}, 'BAD_NAME'),
                             ({'temperature': -1}, 'BAD_TEMPERATURE'),
                             ({'thinking': 'unknown'}, 'BAD_THINKING')]:
            rejected(await client.post('configs', json=cfg | change), code)
        assert not (await client.get('configs')).json()
        assert (await client.get('config-presets')).raise_for_status().json()
        masked = cfg | {'api_key': '***'}
        for operation in ('models', 'test'):
            rejected(await client.post('configs/' + operation, json=masked), 'MASKED_KEY')
        rejected(await client.post('configs/models', json=cfg | {'api_key': ''}), 'EMPTY_KEY')
        assert (await client.post('configs', json=cfg)).json()['ok']
        rejected(await client.post('configs', json=cfg), 'NAME_EXISTS', 409)
        assert (await client.post('configs/fixture/activate')).json()['ok']
        assert (await client.get(client.project)).json()['has_translator']
        view = (await client.get('configs')).json()
        assert view[0]['api_key'] == '***' and view[0]['is_active'] and view[0]['capacity_valid']
        rejected(await client.put('configs/fixture', json=cfg | {'name': 'next'}), 'RENAME_NOT_ALLOWED')
        assert (await client.put('configs/fixture', json=masked | {'model': 'other'})).json()['ok']
        assert (await client.get('configs/fixture/key')).json() == {'api_key': cfg['api_key']}
        assert (await client.get('configs')).json()[0]['model'] == 'other'
        # 在网络边界核对掩码回退使用的端点。故障不能清掉已激活的模型。
        from server.api import configs
        from model_catalog import ModelCatalogError
        seen = []

        def fetch(provider, endpoint, key):
            seen.append((endpoint, key))
            if len(seen) > 1:
                raise ModelCatalogError('模拟离线')
            return ['one', 'two']

        monkeypatch.setattr(configs, 'fetch_model_ids', fetch)
        request = masked | {'api_base': 'http://127.0.0.1:2/v1'}
        assert (await client.post('configs/models', json=request)).json()['models'] == ['one', 'two']
        rejected(await client.post('configs/models', json=request), 'MODEL_CATALOG_FAILED', 502)
        assert seen == [(base, cfg['api_key'])] * 2
        assert state.translator is not None
        assert (await client.delete('configs/fixture')).json()['ok']
        assert not (await client.get(client.project)).json()['has_translator']
        for response in (await client.delete('configs/fixture'), await client.get('configs/fixture/key'),
                         await client.put('configs/fixture', json=cfg),
                         await client.post('configs/fixture/activate')):
            rejected(response, 'NOT_FOUND', 404)


async def test_prompt_layers_and_translation_options(tmp_path, chinese_desktop):
    async with running_project(tmp_path) as (client, state):
        pid = 'scene.summary'
        path = 'prompts/' + pid

        async def current(home=False):
            prompts = (await client.get('prompts' if home else client.project + '/prompts')).json()['prompts']
            return next(entry for entry in prompts if entry['id'] == pid)

        before = await current()
        for scope, value in [('global', '全局模板'), ('project', '项目模板')]:
            saved = await client.put(path if scope == 'global' else client.project + '/' + path, json={'scope': scope, 'text': value})
            assert saved.json()['warnings']
            assert (await current())['effective_text'] == value
        rejected(await client.put(path, json={'scope': 'other', 'text': 'x'}), 'BAD_SCOPE')
        rejected(await client.put(client.project + '/' + path, json={'scope': 'project', 'text': ' '}), 'EMPTY_TEXT')
        rejected(await client.put('prompts/missing', json={'scope': 'project', 'text': 'x'}), 'NO_PROMPT', 404)
        rejected(await client.post(path + '/reset', json={'scope': 'other'}), 'BAD_SCOPE')
        rejected(await client.post('prompts/missing/reset'), 'NO_PROMPT', 404)
        (await client.delete(client.project)).raise_for_status()
        assert (await current(home=True))['effective_text'] == '全局模板'
        rejected(await client.put(path, json={'scope': 'project', 'text': 'x'}), 'BAD_SCOPE', 409)
        opened = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        client.project = 'sessions/' + opened['sid']
        assert (await current())['effective_text'] == '项目模板'
        (await client.post(client.project + '/' + path + '/reset', json={'scope': 'project'})).raise_for_status()
        assert (await current())['effective_text'] == '全局模板'
        (await client.post(path + '/reset', json={'scope': 'global'})).raise_for_status()
        assert (await current())['effective_text'] == before['default_text']
        (await client.post('prompts/reset', json={'scope': 'global'})).raise_for_status()

        url = client.project + '/translate-options'
        initial = (await client.get(url)).json()
        for invalid, code in [({}, 'BAD_OPTIONS'), ({'preset': 'bogus'}, 'BAD_PRESET'),
                              ({'context_lines': -1}, 'BAD_CONTEXT_LINES'),
                              ({'flags': {'context': 'yes'}}, 'BAD_FLAGS')]:
            rejected(await client.put(url, json=invalid), code)
            assert (await client.get(url)).json() == initial
        assert (await client.put(url, json={'preset': 'bulk', 'context_lines': 7, 'expected_revision': initial['revision']})).json()['preset'] == 'bulk'
        custom = (await client.put(url, json={'flags': {'context': True}, 'expected_revision': 1})).json()
        assert custom['preset'] == 'custom' and custom['context_lines'] == 7
        assert (await client.get(url)).json() == custom


async def test_first_run_defaults_and_mcp_token_rotation(tmp_path):
    async with running(tmp_path) as (client, state):
        data = (await client.get('settings')).json()
        assert Path(data['data_dir']).resolve() == tmp_path
        rejected(await client.put('settings/data-dir', json={'path': '  '}), 'EMPTY_PATH')
        rejected(await client.post('settings/sdk/download', json={'version': '8'}), 'BAD_VERSION')
        defaults = (await client.get('preferences')).json()['values']
        for directory in ('relative', str(tmp_path), str(tmp_path / 'absent')):
            rejected(await client.put('preferences', json={'directory': directory}), 'BAD_PATH')
        assert (await client.get('preferences')).json()['values'] == defaults
        values = defaults | {'preset': 'light', 'auto_check': False, 'style': '简洁风格', 'backup': False}
        assert (await client.put('preferences', json=values)).is_success
        assert (await client.post('preferences/keep')).is_success
        assert (await client.get('preferences')).json()['values'] == values
        path = 'settings/mcp'
        rejected(await client.put(path, json={'tool_mode': 'bad', 'enabled': True}), 'BAD_MODE')
        assert not (await client.get(path)).json()['enabled']
        setup = (await client.put(path, json={'tool_mode': 'full', 'enabled': True})).json()
        assert setup['enabled'] and not setup['has_token']
        token = (await client.post(path + '/token')).json()['token']
        token2 = (await client.post(path + '/token')).json()['token']
        assert token and token != token2
        view = (await client.get(path)).json()
        assert 'token' not in view and view['has_token'] and view['tool_mode'] == 'full'
        assert not (await client.delete(path + '/token')).json()['has_token']
        assert not (await client.put(path, json={'enabled': False})).json()['enabled']


@pytest.mark.parametrize('kind,params', [('project.export-zip', {}), ('graph.story-build', {'incremental': True})])
async def test_schedule_edits_validation_and_real_background_job(tmp_path, kind, params):
    async with running(tmp_path) as (client, state):
        req = dict(name='夜间', kind=kind, params=params, project='sample', schedule_type='delay',
                   repeat_policy='daily', schedule={'minutes': 30})
        for patch, error in [({'kind': 'bad'}, 'BAD_KIND'), ({'project': 'other'}, 'PROJECT_NOT_FOUND'),
                             ({'schedule': {'minutes': 0}}, 'BAD_SCHEDULE'),
                             ({'schedule_type': 'bad'}, 'BAD_SCHEDULE'),
                             ({'schedule_type': 'at', 'repeat_policy': 'bad'}, 'BAD_SCHEDULE'),
                             ({'schedule_type': 'window', 'schedule': {'start': 'bad'}}, 'BAD_SCHEDULE')]:
            rejected(await client.post('scheduled', json=req | patch), error,
                     404 if error == 'PROJECT_NOT_FOUND' else 400)
        assert not (await client.get('scheduled')).json()['tasks']
        path = 'scheduled/' + (await client.post('scheduled', json=req)).json()['id']
        tasks = (await client.get('scheduled')).json()['tasks']
        assert tasks[0]['repeat_policy'] == 'once' and tasks[0]['next_run_at']
        changes = dict(name='改期', enabled=False, params=params, schedule_type='window',
                       schedule={'start': '23:58', 'end': '02:00'}, repeat_policy='daily')
        assert (await client.put(path, json=changes)).json()['ok']
        record = (await client.get('scheduled')).json()['tasks'][0]
        assert all(record[key] == value for key, value in changes.items())
        assert record['next_run_at'] is None
        job_id = (await client.post(path + '/run-now')).json()['job_id']
        final = await wait_job(client, job_id, 'failed', 'succeeded')
        assert final['status'] == 'succeeded' and final['kind'] == kind
        assert (await client.get('scheduled')).json()['tasks'][0]['last_job_id'] == job_id
        if kind == 'project.export-zip':
            assert (tmp_path / 'exports/sample/sample-project.zip').is_file()
        assert (await client.delete(path)).json()['ok']
        for res in (await client.post(path + '/run-now'), await client.put(path, json=changes),
                    await client.delete(path)):
            rejected(res, 'NOT_FOUND', 404)


async def test_api_starts_while_frontend_assets_are_being_rebuilt(tmp_path, monkeypatch):
    from server import app

    dist = tmp_path / 'dist'
    dist.mkdir()
    monkeypatch.setattr(app, '_WEB_DIST', dist)
    async with running(tmp_path) as (client, _):
        assert (await client.get('bootstrap')).status_code == 200
        assets = dist / 'assets'
        assets.mkdir()
        (assets / 'late.js').write_text('export default 1', encoding='utf-8')
        response = await client.get('http://127.0.0.1/assets/late.js')
        assert response.status_code == 200 and response.text == 'export default 1'
        assert (await client.get('http://127.0.0.1/assets/missing.js')).status_code == 404


async def test_spa_handles_navigation_but_missing_api_returns_json(tmp_path, monkeypatch):
    from server import app

    dist = tmp_path / 'dist'
    (dist / 'assets').mkdir(parents=True)
    (dist / 'index.html').write_text('<main>fixture</main>', encoding='utf-8')
    (dist / 'icon.svg').write_text('<svg/>', encoding='utf-8')
    monkeypatch.setattr(app, '_WEB_DIST', dist)
    async with running(tmp_path) as (client, _):
        for path in ('/api', '/api/missing'):
            response = await client.get('http://127.0.0.1' + path)
            rejected(response, 'NOT_FOUND', 404)
            assert response.headers['x-error-id']
        index = await client.get('http://127.0.0.1/projects')
        assert index.text == '<main>fixture</main>'
        assert index.headers['cache-control'] == 'no-cache'
        assert (await client.get('http://127.0.0.1/icon.svg')).text == '<svg/>'


async def test_explicit_cache_config_contract_and_inheritance(tmp_path, monkeypatch):
    import json
    import translator as translator_mod

    dashscope_base = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
    base_cfg = dict(
        name='cache-test',
        provider='dashscope',
        api_base=dashscope_base,
        api_key='sk-synthetic-cache-key-1',
        model='qwen3.8-flash',
        max_context=32768,
        max_tokens=4096,
    )

    captured_configs = []

    class FakeTranslator:
        def __init__(self, config):
            self.config = config
            captured_configs.append(config)
            self.api_log_callback = None

        def update_config(self, config):
            self.config = config

        def test_connection(self):
            return {'success': True, 'model': self.config.model, 'response': 'ok'}

    monkeypatch.setattr(translator_mod, 'AITranslator', FakeTranslator)

    async with running_project(tmp_path) as (client, state):
        # 非严格布尔值必须拒绝
        for bad_value in ('true', 1, 0, None, []):
            assert (await client.post('configs', json=base_cfg | {'explicit_cache': bad_value})).status_code == 422
            assert (await client.post('configs/test', json=base_cfg | {'explicit_cache': bad_value})).status_code == 422

        # 不支持的端点或模型显式开启必须拒绝
        for unsupported in (
            {'model': 'qwen-plus'},
            {'provider': 'custom', 'api_base': 'http://127.0.0.1:9999/v1'},
            {'api_base': dashscope_base + '?proxy=1'},
        ):
            rejected(
                await client.post('configs', json=base_cfg | unsupported | {'explicit_cache': True}),
                'EXPLICIT_CACHE_UNSUPPORTED',
            )
            rejected(
                await client.post('configs/test', json=base_cfg | unsupported | {'explicit_cache': True}),
                'EXPLICIT_CACHE_UNSUPPORTED',
            )

        # 省略时默认关闭
        assert (await client.post('configs', json=base_cfg | {'name': 'default-off'})).json()['ok']
        items = {c['name']: c for c in (await client.get('configs')).json()}
        assert items['default-off']['explicit_cache'] is False

        # 支持的官方端点与模型开启后持久化并同步到激活的翻译器
        assert (await client.post('configs', json=base_cfg | {'explicit_cache': True})).json()['ok']
        assert (await client.post('configs/cache-test/activate')).json()['ok']
        items = {c['name']: c for c in (await client.get('configs')).json()}
        assert items['cache-test']['explicit_cache'] is True
        assert state.translator.config.explicit_cache is True

        # PUT 非布尔值必须拒绝且不破坏已有配置
        assert (await client.put('configs/cache-test', json=base_cfg | {'explicit_cache': 'yes'})).status_code == 422
        # PUT 不支持模型显式开启必须拒绝
        rejected(
            await client.put('configs/cache-test', json=base_cfg | {'model': 'qwen-plus', 'explicit_cache': True}),
            'EXPLICIT_CACHE_UNSUPPORTED',
        )

        # PUT 省略 explicit_cache 且端点（含尾斜杠/大小写归一化）、模型、账号均未变 -> 继承 True
        same_cfg = base_cfg | {
            'api_base': 'HTTPS://DASHSCOPE.ALIYUNCS.COM/compatible-mode/v1/',
            'api_key': '***',
            'max_tokens': 2048,
        }
        assert (await client.put('configs/cache-test', json=same_cfg)).json()['ok']
        items = {c['name']: c for c in (await client.get('configs')).json()}
        assert items['cache-test']['explicit_cache'] is True
        assert state.translator.config.explicit_cache is True

        # POST /configs/test 省略 explicit_cache 时不继承已保存配置
        assert (await client.post('configs/test', json=base_cfg | {'api_key': '***'})).json()['success'] is True
        assert captured_configs[-1].explicit_cache is False
        # POST /configs/test 显式传 True 时透传给翻译器
        assert (
            await client.post('configs/test', json=base_cfg | {'api_key': '***', 'explicit_cache': True})
        ).json()['success'] is True
        assert captured_configs[-1].explicit_cache is True

        # PUT 省略 explicit_cache 时若模型/端点/账号任一变化，则必须复位为 False
        for mutation in (
            {'model': 'qwen-plus'},
            {'api_base': dashscope_base + '?x=1'},
            {'api_key': 'sk-synthetic-cache-key-2'},
        ):
            # 先恢复为开启态
            assert (await client.put('configs/cache-test', json=base_cfg | {'explicit_cache': True})).json()['ok']
            assert (await client.put('configs/cache-test', json=base_cfg | mutation)).json()['ok']
            items = {c['name']: c for c in (await client.get('configs')).json()}
            assert items['cache-test']['explicit_cache'] is False
            assert state.translator.config.explicit_cache is False

        # ConfigManager 读取损坏的非布尔 explicit_cache 字段时安全回退为 False
        cfg_file = state.config_manager.config_file
        raw = json.loads(cfg_file.read_text(encoding='utf-8'))
        for entry in raw['models']:
            if entry['name'] == 'cache-test':
                entry['explicit_cache'] = 'true'
            elif entry['name'] == 'default-off':
                entry['explicit_cache'] = 1
        cfg_file.write_text(json.dumps(raw), encoding='utf-8')
        reloaded = {c.name: c for c in state.config_manager.load_all_configs()}
        assert reloaded['cache-test'].explicit_cache is False
        assert reloaded['default-off'].explicit_cache is False


async def test_model_configured_without_open_project(tmp_path):
    async with running(tmp_path) as (client, state):
        assert not (await client.get('bootstrap')).json()['model_configured']
        cfg = dict(name='fixture', api_base='http://127.0.0.1:1/v1', api_key='dummy',
                   model='mock', provider='custom', max_context=8192, max_tokens=1024)
        (await client.post('configs', json=cfg)).raise_for_status()
        (await client.post('configs/fixture/activate')).raise_for_status()
        session = (await client.get('bootstrap')).json()
        assert session['model_configured'] and not session['has_translator']
        assert not state.workspaces.runtimes and not hasattr(state, 'translator')
        (await client.delete('configs/fixture')).raise_for_status()
        assert not (await client.get('bootstrap')).json()['model_configured']
