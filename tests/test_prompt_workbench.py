"""临时应用上的模板编辑、离线请求与回退。"""
import asyncio
import json

import pytest

import prompt_store as ps
from llm_client import bind_request_context
from live_app import running, running_project


@pytest.fixture(autouse=True)
def isolated_prompts():
    ps.reset_state()
    yield
    ps.reset_state()


def test_input_is_data_not_a_second_template():
    assert ps.render_text('[[text]] [[?name]]', dict(text='[[?name]]', name='Ada')) == '[[?name]] Ada'


async def test_language_layers_history_and_reset(tmp_path):
    async with running_project(tmp_path) as (client, state):
        def path(scope, suffix='name.user'):
            return (client.project + '/' if scope == 'project' else '') + 'prompts/' + suffix

        async def reset(params, suffix='reset'):
            for scope in ('global', 'project'):
                (await client.post(path(scope, suffix), json=params | dict(scope=scope))).raise_for_status()

        zh = {'template_locale': 'zh-Hans'}
        en = {'template_locale': 'en'}
        legacy = {'name.user': '旧版本', 'target.ja': '共享', 'unknown': '保留'}
        await state.db_call(state.save_global_prompts, legacy)
        await state.db_call(state.save_project_prompts, legacy)

        async def catalog(params):
            return (await client.get(client.project + '/prompts', params=params)).raise_for_status().json()

        def item(data, pid='name.user'):
            return next(row for row in data['prompts'] if row['id'] == pid)

        first = await catalog(en)
        assert item(first)['source'] == 'default'
        assert item(first)['default_text'] == ps.localized('name.user', 'en').default_text
        assert item(first, 'target.ja')['effective_text'] == '共享'
        assert item(await catalog(zh))['effective_text'] == '旧版本'
        zh_revision = (await catalog(zh))['revision']
        assert first['revision'] != zh_revision
        assert (await client.post(path('project', 'reset'), json=zh | dict(scope='project', revision=first['revision']))).status_code == 409
        for scope in ('global', 'project'):
            data = en | dict(scope=scope, text=scope, expected=None)
            (await client.put(path(scope), json=data)).raise_for_status()
            assert (await client.put(path(scope), json=data)).status_code == 409
            assert item(await catalog(en))['effective_text'] == scope
            (await client.put(path(scope), json=data | dict(expected=scope, text='new'))).raise_for_status()
        (await client.post(path('project') + '/reset', json=en | dict(scope='project'))).raise_for_status()
        assert item(await catalog(en))['source'] == 'global'
        assert (await catalog(zh))['revision'] == zh_revision
        await reset(en)
        assert ps.get_global_overrides() == json.loads(state.db.get_meta('prompt_overrides')) == legacy
        for scope in ('global', 'project'):
            query = path(scope) + '/history?scope=' + scope
            rows = (await client.get(query + '&template_locale=en')).json()['history']
            assert [r['text'] for r in rows] == ['new', scope]
            assert all(r['version'] == ps.localized('name.user', 'en').version for r in rows)
            assert (await client.get(query + '&template_locale=zh-Hans')).json()['history'] == []
        restored = dict(scope='global', expected=None, text='new', revision=(await client.get('prompts', params=en)).json()['revision'])
        (await client.put(path('global'), json=en | restored)).raise_for_status()
        await reset(zh)
        assert json.loads(state._prompts_config_path().read_text('utf8'))['overrides'] == {
            'en:name.user': 'new', 'target.ja': '共享', 'unknown': '保留'}
        assert json.loads(await state.db_call(state.db.get_meta, 'prompt_overrides')) == {
            'target.ja': '共享', 'unknown': '保留'}
        before_shared = (await catalog(zh))['revision']
        await reset(en, 'target.ja/reset')
        assert item(await catalog(zh), 'target.ja')['source'] == 'default'
        assert (await catalog(zh))['revision'] != before_shared
        shared = (await client.get(client.project + '/prompts/target.ja/history?scope=project&template_locale=zh-Hans')).json()
        assert shared['history'][0]['text'] == '共享'


async def test_default_language_and_preview_isolation(tmp_path):
    async with running(tmp_path) as (client, state):
        ps.set_ui_locale('en')
        assert (await client.get('prompts')).json()['template_locale'] == 'en'
        japanese = (await client.get('prompts?template_locale=ja')).json()
        assert japanese['ui_locale'] == 'en' and japanese['template_locale'] == 'ja'
        for locale in ('en', 'ja'):
            payload = dict(scope='global', text='SAMPLE_' + locale + ' [[target_language]]')
            if locale == 'ja':
                payload['template_locale'] = locale
            (await client.put('prompts/name.system', json=payload)).raise_for_status()
        assert set(ps.get_global_overrides()) == {'en:name.system', 'ja:name.system'}
        draft = dict(text='[[name]]', target_locale='de')
        samples = await asyncio.gather(*(client.post('prompts/name.user/preview', json=draft | params)
                                         for params in ({}, {'template_locale': 'ja'})))
        for response, locale in zip(samples, ('en', 'ja')):
            system = response.raise_for_status().json()['messages'][0]['content']
            assert 'SAMPLE_' + locale in system and '[[' not in system
        assert (await client.get('prompts')).json()['template_locale'] == 'en'
        (await client.post('prompts/reset', json={'scope': 'global'})).raise_for_status()
        assert set(ps.get_global_overrides()) == {'ja:name.system'}
        rows = (await client.get('prompts/name.system/history?scope=global')).json()['history']
        assert rows[0]['text'].startswith('SAMPLE_en')


async def test_localized_protocol_checks_and_preview(tmp_path):
    async with running_project(tmp_path) as (client, state):
        pid = 'dialogue.batch_user'
        catalog = (await client.get('prompts?template_locale=en')).json()
        prompt = next(p for p in catalog['prompts'] if p['id'] == pid)
        definition = ps.localized(pid, 'en')
        assert prompt['name'] == definition.name
        assert prompt['value_titles'] == definition.value_titles
        assert prompt['category'] in catalog['categories']
        data = dict(scope='project', template_locale='en', expected=None, text=prompt['default_text'])
        path = client.project + '/prompts/' + pid
        invalid = data | dict(text=data['text'].replace('[[items_json]]', ''))
        assert (await client.put(path, json=invalid)).json()['error']['code'] == 'BAD_PROTOCOL'
        invalid.pop('expected')
        assert (await client.put(path, json=invalid)).json()['error']['code'] == 'BAD_PROTOCOL'
        # 必填 JSON 不能随可选段落消失。
        optional = data | dict(text=data['text'].replace('[[items_json]]', '[[?items_json]]'))
        assert (await client.put(path, json=optional)).json()['error']['code'] == 'BAD_PROTOCOL'
        response = (await client.put(path, json=data)).raise_for_status()
        assert not response.json()['warnings']
        sample = (await client.post(path+'/preview', json={
            'text': data['text'], 'template_locale': 'en', 'target_locale': 'de',
        })).raise_for_status().json()
        assert not sample['warnings']
        assert ps.render('target.de') in sample['messages'][0]['content']
        assert json.loads(state.db.get_meta('prompt_overrides')) == {'en:' + pid: data['text']}
        system = next(p for p in catalog['prompts'] if p['id'] == 'dialogue.system')
        saved = await client.put('prompts/dialogue.system', json={
            'scope': 'global', 'template_locale': 'en', 'text': system['default_text'], 'expected': None,
        })
        assert not saved.raise_for_status().json()['warnings']


async def test_catalog_language_is_request_local(tmp_path):
    async with running(tmp_path) as (client, state):
        ui = ps.ui_locale()
        revisions = set()
        for locale in ps.TARGETS:
            response = await client.get('prompts', params={'template_locale': locale})
            data = response.raise_for_status().json()
            assert data['template_locale'] == locale and data['ui_locale'] == ui
            revisions.add(data['revision'])
            by_id = {row['id']: row for row in data['prompts']}
            for pid in ps.REGISTRY:
                definition = ps.localized(pid, locale)
                assert by_id[pid]['default_text'] == by_id[pid]['effective_text'] == definition.default_text
                assert by_id[pid]['category'] in data['categories']
        assert len(revisions) == len(ps.TARGETS)
        assert ps.ui_locale() == ui and ps.get_global_overrides() == ps.get_project_overrides() == {}


async def test_invalid_template_language_never_falls_back(tmp_path):
    async with running(tmp_path) as (client, state):
        path = 'prompts/name.user'
        for locale in ('', 'en:ja', 'system'):
            params = dict(template_locale=locale)
            for response in (await client.get('prompts', params=params),
                             await client.get(path+'/history', params=params | dict(scope='global')),
                             await client.post(path+'/preview', json=params | dict(text='draft')),
                             await client.put(path, json=params | dict(scope='global', text='bad')),
                             await client.post(path+'/reset', json=params),
                             await client.post('prompts/reset', json=params)):
                assert response.status_code == 400
                assert response.json()['error']['code'] == 'BAD_TEMPLATE_LOCALE'
        assert not ps.get_global_overrides()


async def test_catalog_and_offline_requests(tmp_path):
    async with running(tmp_path) as (c, state):
        catalog = (await c.get('prompts')).json()['prompts']
        assert {p['kind'] for p in catalog} == {'business', 'protocol', 'protected'}
        for p in catalog:
            path = 'prompts/' + p['id']
            sample = (await c.post(path + '/preview', json={'text': p['default_text']})).raise_for_status().json()
            assert sample['input_tokens'] >= sample['prefix_tokens'] >= 0
            assert sample['messages'] or sample['tools']
            assert not sample['warnings'], p['id']
            assert '[[' not in json.dumps(sample['messages']), p['id']
            if p['kind'] == 'protected':
                assert (await c.put(path, json={'scope': 'global', 'text': 'X'})).status_code == 403
                assert (await c.post(path + '/reset')).status_code == 403
            else:
                marker = 'SYNTHETIC_DRAFT'
                changed = (await c.post(path + '/preview', json={'text': marker + '\n' + p['default_text']})).json()
                assert marker in json.dumps(changed['messages']), p['id']
                assert ps.effective(p['id'])[1] == 'default'
            if p['id'] == 'dialogue.batch_user':
                assert sample['tools'][0]['function']['name'] == 'submit_translations'
                assert 0 < sample['prefix_tokens'] < sample['input_tokens']
                assert '"id":1' in sample['messages'][-1]['content']
        path = 'prompts/name.user/preview'
        drafts = ['甲 [[name]]', '乙 [[name]]']
        rows = await asyncio.gather(*(c.post(path, json={'text': text}) for text in drafts))
        for row, draft in zip(rows, drafts):
            assert row.json()['messages'][-1]['content'].startswith(draft[0])
        assert ps.effective('name.user')[1] == 'default'
        assert (await c.post(path, json={'text': '无姓名'})).json()['warnings']
        assert (await c.post('prompts/bad/preview', json={'text': 'x'})).status_code == 404


async def test_history_conflicts_and_persistence(tmp_path, chinese_desktop):
    async with running_project(tmp_path) as (c, state):
        for scope in ('global', 'project'):
            path = (c.project + '/' if scope == 'project' else '') + 'prompts/name.user'
            payload = dict(scope=scope, text=scope+' [[name]]', expected=None, project='sample')
            if scope == 'project':
                assert (await c.put(path, json=payload | {'project': 'old'})).status_code == 409
            (await c.put(path, json=payload)).raise_for_status()
            assert (await c.put(path, json=payload | {'text': 'late [[name]]'})).status_code == 409
            (await c.put(path, json=payload | {'text': 'new [[name]]', 'expected': payload['text']})).raise_for_status()
            assert (await c.post(path+'/reset', json=dict(scope=scope, expected='stale'))).status_code == 409
            (await c.post(path+'/reset', json={'scope': scope})).raise_for_status()
            saved = (await c.get(path+'/history', params={'scope': scope})).json()['history']
            assert [x['text'] for x in saved] == ['new [[name]]', payload['text']]
            assert all(x['version'] and x['saved_at'] for x in saved)
        assert ps.effective('name.user')[1] == 'default'
        assert json.loads(state._prompts_config_path().read_text('utf8'))['history']['name.user']
        assert json.loads(await state.db_call(state.db.get_meta, 'prompt_history'))['name.user']
        assert (await c.get(path+'/history?scope=invalid')).status_code == 400


async def test_protocol_validation_and_revision(tmp_path):
    async with running_project(tmp_path) as (c, state):
        revision = (await c.get(c.project + '/prompts')).json()['revision']
        path = c.project + '/prompts/name_review.refine'
        template = ps.effective('name_review.refine')[0]
        data = dict(scope='project', expected=None)
        for damaged in [template.replace('[[items_json]]', '# [[items_json]]'),
                        template.replace('confidence', 'X'), template+' [[broken']:
            result = await c.put(path, json=data | dict(text=damaged))
            assert result.status_code == 400 and result.json()['error']['code'] == 'BAD_PROTOCOL'
        result = await c.put(path, json=data | dict(text='谨慎判断。'+template))
        result.raise_for_status()
        assert (await c.post(c.project + '/prompts/reset', json=dict(scope='project', revision=revision))).status_code == 409
        with bind_request_context(extra=ps.request_snapshot(state.db)):
            assert ps.effective('name_review.refine')[1] == 'project'
        assert (await c.get(path+'/history?scope=project&project=other')).status_code == 409


@pytest.mark.parametrize('locale', ['zh-Hans', 'en'])
async def test_failed_second_write_restores_file_and_history(tmp_path, monkeypatch, locale):
    async with running_project(tmp_path) as (c, state):
        for scope in ['global', 'project']:
            for lang in ('zh-Hans', 'en'):
                data = dict(scope=scope, text=lang + scope + ' [[name]]', template_locale=lang)
                path = (c.project + '/' if scope == 'project' else '') + 'prompts/name.user'
                (await c.put(path, json=data)).raise_for_status()
        old = state._prompts_config_path().read_bytes()
        before = await state.db_call(state.db.get_meta, 'prompt_overrides')
        previous_history = await state.db_call(state.db.get_meta, 'prompt_history')

        def broken(_):
            raise OSError('模拟磁盘空间不足')

        monkeypatch.setattr(state.db, 'set_meta_many', broken)
        from server.api.prompts import PromptResetIn, reset_all
        with pytest.raises(OSError):
            await reset_all(state, PromptResetIn(scope='project', template_locale=locale))
        assert old == state._prompts_config_path().read_bytes()
        assert ps.get_global_overrides() == json.loads(old)['overrides']
        assert ps.request_snapshot(state.db)['prompt_layers'][0] == json.loads(before)
        for lang in ('zh-Hans', 'en'):
            with bind_request_context(extra=ps.request_snapshot(state.db)), ps.using_language(lang):
                assert ps.effective('name.user') == (lang + 'project [[name]]', 'project')
        assert await state.db_call(state.db.get_meta, 'prompt_overrides') == before
        assert await state.db_call(state.db.get_meta, 'prompt_history') == previous_history


async def test_concurrent_edits_and_bounded_history(tmp_path):
    async with running(tmp_path) as (c, state):
        path = 'prompts/name.user'
        def save(i):
            return c.put(path, json=dict(scope='global', expected=None, text=f'v{i} [[name]]'))
        results = await asyncio.gather(save(0), save(1))
        assert sorted(r.status_code for r in results) == [200, 409]
        for i in range(2, 14):
            (await c.put(path, json=dict(scope='global', text=f'v{i} [[name]]'))).raise_for_status()
        rows = (await c.get(path+'/history?scope=global')).json()['history']
        assert [r['text'] for r in rows] == [f'v{i} [[name]]' for i in range(12, 2, -1)]


def test_preview_matches_real_builder_and_stops_at_first_difference():
    import prompts
    from llm_client import bind_request_context
    from prompt_preview import preview_request
    from translator import _submit_translations_tools
    pid = 'dialogue.batch_user'
    with bind_request_context(stage='dialogue'):
        from services.translation_terms import format_translation_references
        references = format_translation_references([('Save', '保存')], [('Harbor', '港口')])
        system = prompts.build_system_prompt(references, style_guide='现代口语')
        user = prompts.build_batch_user_prompt(
            [dict(original_text='Ada, wait for [player]!', character='Ada', label='start')],
            [dict(original_text='Hello.')])
        sample = preview_request(pid, ps.effective(pid)[0])
        assert sample['messages'] == prompts.batch_messages(system, user, 'dialogue', '现代口语')
        assert sample['tools'] == _submit_translations_tools()
    # 即使文本恰好和默认相同，已保存的自定义版本仍走用户约定的分段和 JSON 排版。
    ps.set_global_overrides({pid: ps.REGISTRY[pid].default_text})
    custom = preview_request(pid, ps.effective(pid)[0])
    assert '"id": 1' in custom['messages'][-1]['content']
    assert 'submit_translations' in custom['messages'][-1]['content']
    ui = preview_request('ui.system', '[[glossary_text]]')['messages'][0]['content']
    assert '【内置 UI 字符串参考】' in ui and '【术语表】' in ui
    for pid in ('name.analyze_only', 'name.translate_analyze'):
        text = preview_request(pid, '[[dict_block]]')['messages'][1]['content']
        assert '【术语表】' in text and '内置 UI 字符串参考' not in text
    short = preview_request('name.system', '[[glossary_text]]')
    assert '【内置 UI 字符串参考】' not in short['messages'][0]['content']
    long = preview_request('name.system', '[[glossary_text]]' + '固定文本' * 50)
    assert long['input_tokens'] > short['input_tokens']
    assert long['prefix_tokens'] == short['prefix_tokens']


def test_complete_anchor_names_and_clean_fragment_defaults():
    for pid, anchor, longer in [('name_advice.batch', 'action', 'allowed_actions'),
                                ('name_review.initial', 'links', 'fixed_links'),
                                ('dialogue.batch_user', 'translations', 'submit_translations')]:
        warnings = ps.warnings_for(pid, f'# {anchor}\n{longer} [[{anchor}]]')
        assert any(w['kind'] == 'missing_anchor' and f'「{anchor}」' in w['message'] for w in warnings)
    assert all(not d.default_text.startswith('\n') for d in ps.REGISTRY.values())
    from prompt_preview import preview_request
    for pid, role in [('retry.must_fix', 1), ('screener.anchor_section', 0)]:
        for draft in ('单独片段', '\n\n单独片段'):
            msg = preview_request(pid, draft)['messages'][role]['content']
            assert msg.endswith('\n\n单独片段') and not msg.endswith('\n\n\n单独片段')
