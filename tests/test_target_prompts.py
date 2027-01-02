import json

import pytest

from live_app import running_project
from llm_client import bind_request_context
import prompt_store as ps
from prompt_preview import preview_request
from services.translation_targets import TARGETS


@pytest.mark.parametrize('locale', TARGETS)
def test_rule_selected_once(locale):
    target = TARGETS[locale]
    pid = 'target.' + locale
    rule = ps.REGISTRY[pid].default_text
    with bind_request_context(extra={'target_lang': locale, 'prompt_layers': ({}, {})}):
        for key in ('dialogue.system', 'ui.system', 'name.system', 'name.translate_analyze',
                    'name.analyze_only', 'name.continue', 'name.merge', 'style_guide', 'export.fix'):
            rendered = ps.render(key)
            assert target.name in rendered and rendered.count(rule) == 1
            assert '[[target_language' not in rendered
            assert not any(ps.REGISTRY['target.' + code].default_text in rendered
                           for code in TARGETS if code != locale)
        before = ps.prompt_signature('ui.system')
        preview = preview_request(pid, 'LANG_TEST [[text]]')
        assert 'LANG_TEST [[text]]' in preview['messages'][0]['content']
        assert ps.prompt_signature('ui.system') == before
        with bind_request_context(extra={'prompt_layers': ({pid: 'new'}, {})}):
            assert before != ps.prompt_signature('ui.system')


@pytest.mark.parametrize('choice', ['continue', 'builtin'])
async def test_first_use(tmp_path, choice):
    from server.target_prompts import checked
    from server.errors import ApiError
    async with running_project(tmp_path) as (client, state):
        async def save(text):
            (await client.put(client.project + '/prompts/ui.system', json=dict(
                project='sample', scope='project', text=text))).raise_for_status()

        async def blocked():
            with pytest.raises(ApiError) as exc:
                async with state.workspaces.use(client.project.split('/')[1], False, False):
                    await checked(state, 'ui.system')
            assert exc.value.code == 'PROMPT_CONFIRM_REQUIRED'
            info = json.loads(exc.value.detail)
            assert info['items'][0]['source'] == 'project'
            return dict(ticket=info['ticket'], project=info['project'], choice=choice)

        await save('old A')
        expired = await blocked()
        await save('old B')
        url = client.project + '/prompts/confirm-target'
        assert (await client.post(url, json=expired)).status_code == 409
        current = await blocked()
        other = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        assert (await client.post('sessions/' + other['sid'] + '/prompts/confirm-target',
                                  json=current)).status_code == 409
        (await client.post(url, json=current)).raise_for_status()
        assert (await client.post(url, json=current)).status_code == 409
        # 首次单条翻译的确认在首次批量任务生成项目 ID 后仍应有效。
        if not state.db.get_meta('translation_project_id'):
            state.db.set_meta('translation_project_id', 'new-batch-identity')
        state._set_project_prompts(state.db)
        with await checked(state, 'ui.system'):
            assert ps.render('ui.system') == ('old B' if choice == 'continue' else
                                              ps.render_text(ps.effective('ui.system')[0], {
                                                  'target_language': '简体中文',
                                                  'target_language_rules': ps.render('target.zh-Hans')}))
        await save('old C')
        await blocked()
