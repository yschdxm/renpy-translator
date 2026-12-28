"""离线装配单条合成样例。只走提示词构造函数，不创建模型客户端。"""
import json
from os.path import commonprefix

from llm_client import bind_request_context
import prompt_store as store
import prompts as build
from prompt_protocols import protected_entries, translation_tools, SCREENER_TOOLS
from services.translation_terms import format_translation_references
from token_budget import count_tokens, estimate_messages_tokens, tokenizer_mode


def _pair(system, user):
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def _review(pid, name, line):
    from services.name_review import _name_review_prompt
    from services.name_template import NameTemplates
    names = NameTemplates([dict(id=1, display_name=name, cn_name='小安', variable='a')])
    row = dict(key='d1', original=line, raw='', speaker='', hits=[name], candidates=[1],
               context=[], file='demo.rpy', reason='ambiguous')
    if pid == 'name_review.positions':
        row['positions'] = [dict(occurrence_id='occ-1', source=name, source_n=1, start=0,
                                 end=len(name), candidates=[1], decision='pending',
                                 excluded=False, id=0, target='', target_n=0, origin='rule', reason='ambiguous')]
        pid = 'name_review.refine'
    return _name_review_prompt([row], names, pid, pid != 'name_review.initial')


def _analysis(pid, name, line):
    if pid.startswith('name_review.'):
        return _review(pid, name, line)
    if pid == 'name_advice.batch':
        from services.name_advice import _batch_prompt
        record = dict(key='r1', task_type='speaker_policy', name=name, allowed_actions=['set_policy'])
        return _batch_prompt([(record, json.dumps(record))])
    if pid in ('analysis.system', 'style_guide'):
        return build.build_style_guide_prompt(line)
    if pid == 'name.analyze_only':
        return build.build_analyze_only_prompt(
            name, line, 0, 1, '语气直接', format_translation_references([], [('Harbor', '港口')]))
    if pid == 'name.translate_analyze':
        return build.build_translate_analyze_prompt(
            name, line, 0, 1, format_translation_references([], [('Harbor', '港口')]), '语气直接')
    if pid == 'name.continue':
        return build.build_continue_prompt(name, line, 1, 2, ['语气直接'])
    if pid == 'name.merge':
        return build.build_merge_summaries_prompt(name, ['语气直接', '偶尔开玩笑'])
    roster = json.dumps([dict(name='Ada'), dict(name='Ben')])
    return store.render(pid, game='Demo', chars_json=json.dumps([dict(name=name)]),
                        roster_json=roster, batch_names_json=json.dumps([name]),
                        scenes_json=json.dumps([dict(id=1, text=line)]),
                        err_file='demo.rpy', err_line='12', err_msg='未闭合标签',
                        original=line, current='你好 {b}', context='label start:',
                        items_json=json.dumps([dict(id=1, text=line)]))


def _refine(pid, line):
    from ai_screener import refine_messages
    item = dict(id=1, text=line, file='demo.rpy', line=12)
    anchored = pid == 'screener.anchor_section'
    if anchored:
        item.update(prior_verdict=True, prior_reason='按钮文字')
    messages = refine_messages([item], anchored)
    tools = SCREENER_TOOLS
    if pid not in ('screener.refine_system', 'screener.anchor_section'):
        partial = pid == 'screener.verdict_partial_followup'
        content = store.render(pid, accepted_count=0, total_count=1,
                               err_note='缺少 id', missing_ids=[1])
        messages.append(dict(role='tool' if partial else 'user', content=content))
        if pid == 'screener.round_limit_force':
            tools = []
    return messages, tools


def _sample(pid, other=False):
    if pid.startswith('protected.'):
        if pid == 'protected.translation':
            return [], translation_tools()
        if pid == 'protected.screener':
            return [], SCREENER_TOOLS
        return [dict(role='user', content=protected_entries()[pid][2])], []
    name, label = ('Ben', 'Load') if other else ('Ada', 'Save')
    line = name + ', wait for [player]!'
    before = [dict(original_text='Ready?' if other else 'Hello.')]
    glossary = name + ' → ' + ('小安' if store.current_locale() == store.DEFAULT else name)
    if pid in ('name.system', 'name.user'):
        return _pair(build.build_name_system_prompt(glossary), build.build_name_user_prompt(name)), []
    if pid.startswith(('ui.', 'dialogue.', 'retry.')):
        glossary = format_translation_references(
            [(label, '加载' if other else '保存')], [('Harbor', '港口')])
    if pid.startswith('ui.'):
        system = build.build_ui_system_prompt(glossary, '简洁自然')
        user = build.build_ui_user_prompt(label, before, [dict(original_text='Back')], '菜单按钮')
        return _pair(system, user), []
    if pid.startswith(('dialogue.', 'retry.')):
        system = build.build_system_prompt(glossary, style_guide='现代口语')
        if pid in ('dialogue.batch_user', 'retry.batch_hint'):
            item = dict(original_text=line, character=name, label='start')
            if pid == 'retry.batch_hint':
                item['hint'] = store.render(pid, reason='缺少 [player]')
            user = build.build_batch_user_prompt([item], before)
            return build.batch_messages(system, user, 'dialogue', '现代口语'), translation_tools()
        user = build.build_user_prompt(line, name, before, [dict(original_text='Go!')])
        if pid == 'retry.must_fix':
            user = store.append_fragment(user, pid, problems='缺少 [player]')
        return _pair(system, user), []
    if pid.startswith('screener.') and not pid.startswith('screener.coarse'):
        return _refine(pid, line)
    return _pair(build.get_analysis_system_prompt(), _analysis(pid, name, line)), []


def _prefix(first, second, tools):
    """与输入估算共用帧开销，按工具在前估算，遇到第一个差异就停止。"""
    result = estimate_messages_tokens([], tools)
    for a, b in zip(first, second):
        if a['role'] != b['role']:
            break
        result += 4 + count_tokens(commonprefix([a['content'], b['content']]))
        if a != b:
            break
    return result


def preview_request(pid, text, target_locale=None):
    protected = pid.startswith('protected.')
    stage = 'ui' if pid.startswith('ui.') else 'dialogue'
    rule = pid.startswith('target.')
    locale = pid.split('.', 1)[1] if rule else target_locale or store.current_locale()
    extra = {'target_lang': store.resolve(locale).locale}
    if rule:
        # 即使旧自定义系统模板缺少规则插槽，也可以独立预览这条规则。
        extra['prompt_layers'] = ({}, {})
    sample = 'dialogue.system' if rule else pid
    with store.preview_draft(pid, text), bind_request_context(stage=stage, extra=extra):
        messages, tools = _sample(sample)
        second, _ = _sample(sample, other=True)
    total = estimate_messages_tokens(messages, tools)
    note = '合成单条样例，未联网。按工具在前估算两份样例的连续公共前缀，不代表实际缓存命中或计费。'
    if protected:
        note = '只读协议片段。' + note
    if pid.startswith(('screener.verdict', 'screener.round')):
        note += '追问省略了中间模型回复与工具调用记录。'
    return dict(messages=messages, tools=tools, input_tokens=total,
                prefix_tokens=min(total, _prefix(messages, second, tools)), tokenizer=tokenizer_mode(),
                warnings=[] if protected else store.warnings_for(pid, text), note=note)
