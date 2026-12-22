"""临时应用上的模板编辑、离线请求与回退。"""
import asyncio
import json

import pytest

import prompt_store as ps
from live_app import running


@pytest.fixture(autouse=True)
def isolated_prompts():
    ps.reset_state()
    yield
    ps.reset_state()


def test_input_is_data_not_a_second_template():
    assert ps.render_text('[[text]] [[?name]]', dict(text='[[?name]]', name='Ada')) == '[[?name]] Ada'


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


async def test_history_conflicts_and_persistence(tmp_path):
    async with running(tmp_path) as (c, state):
        path = 'prompts/name.user'
        for scope in ('global', 'project'):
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
    async with running(tmp_path) as (c, state):
        revision = (await c.get('prompts')).json()['revision']
        path = 'prompts/name_review.refine'
        template = ps.effective('name_review.refine')[0]
        data = dict(scope='project', expected=None)
        for damaged in [template.replace('[[items_json]]', '# [[items_json]]'),
                        template.replace('confidence', 'X'), template+' [[broken']:
            result = await c.put(path, json=data | dict(text=damaged))
            assert result.status_code == 400 and result.json()['error']['code'] == 'BAD_PROTOCOL'
        result = await c.put(path, json=data | dict(text='谨慎判断。'+template))
        result.raise_for_status()
        assert (await c.post('prompts/reset', json=dict(revision=revision))).status_code == 409
        assert ps.effective('name_review.refine')[1] == 'project'
        assert (await c.get(path+'/history?scope=project&project=other')).status_code == 409


async def test_failed_second_write_restores_file_and_history(tmp_path, monkeypatch):
    async with running(tmp_path) as (c, state):
        for scope in ['global', 'project']:
            (await c.put('prompts/name.user', json=dict(scope=scope, text=scope+' [[name]]'))).raise_for_status()
        old = state._prompts_config_path().read_bytes()
        before = state.db.get_meta('prompt_overrides')

        def broken(_):
            raise OSError('模拟磁盘空间不足')

        monkeypatch.setattr(state.db, 'set_meta_many', broken)
        from server.api.prompts import reset_all
        with pytest.raises(OSError):
            await reset_all(state)
        assert old == state._prompts_config_path().read_bytes()
        assert ps.get_global_overrides()['name.user'] == 'global [[name]]'
        assert ps.effective('name.user') == ('project [[name]]', 'project')
        assert state.db.get_meta('prompt_overrides') == before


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
        system = prompts.build_system_prompt('Ada → 小安', style_guide='现代口语')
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
    short = preview_request('name.system', '[[glossary_text]]')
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
