"""补充可编辑提示词模板（ui.context / name_advice.batch / name_review.positions）测试。

使用独立 RT_HOME、合成数据和桩模型验证：
- 注册表合并与 prompt_defaults.py 未改动
- ui.context 空段处理与 build_ui_user_prompt 覆盖/恢复
- name_advice.batch 实际调用、估算、覆盖与恢复
- name_review.positions 签名、估算、注入分隔、空覆盖与安全解析
"""
import itertools
import json
from types import SimpleNamespace

import pytest

import prompt_defaults
import prompt_store
from prompts import build_ui_user_prompt
from services import name_advice, name_review
from services.name_template import NameTemplates
from token_budget import SingleItemOverflowError, count_tokens


@pytest.fixture(autouse=True)
def _isolated_prompt_state(tmp_path, monkeypatch):
    monkeypatch.setenv('RT_HOME', str(tmp_path / 'rt_home'))
    prompt_store.reset_state()
    yield
    prompt_store.reset_state()


def test_extra_templates_in_catalog():
    expected_ids = {'ui.context', 'name_advice.batch', 'name_review.positions'}
    for pid in expected_ids:
        assert prompt_store.DEFAULT_TEXTS[pid] == prompt_defaults.DEFAULT_TEXTS[pid]
        assert prompt_store.REGISTRY[pid].default_text == prompt_defaults.DEFAULT_TEXTS[pid]
        assert prompt_store.warnings_for(pid, prompt_store.REGISTRY[pid].default_text) == []


def test_extra_prompts_global_persistence_roundtrip(tmp_path):
    path = tmp_path / 'rt_home' / 'config' / 'prompts.json'
    overrides = {
        'ui.context': '自定义上下文\n[[?context_hint]]\n\n[[?context_before_block]]\n\n[[?context_after_block]]',
        'name_advice.batch': '自定义审查\n[[items_json]]',
        'name_review.positions': '自定义位置协议 positions answers occurrence_id decision ask=true',
    }
    prompt_store.set_global_overrides(overrides)
    prompt_store.save_global(path)

    prompt_store.reset_state()
    assert all(prompt_store.effective(pid)[1] == 'default' for pid in overrides)

    prompt_store.load_global(path)
    for pid, text in overrides.items():
        assert prompt_store.effective(pid) == (text, 'global')

    prompt_store.reset_state()
    for pid in overrides:
        assert prompt_store.effective(pid) == (prompt_defaults.DEFAULT_TEXTS[pid], 'default')


def test_ui_context_all_empty_combinations_match_sections():
    sample_hint = 'menu.rpy:12'
    sample_before = [{'original_text': 'Load', 'translated_text': '读取'}]
    sample_after = [{'original_text': 'Quit', 'translated_text': ''}]

    for has_hint, has_before, has_after in itertools.product((False, True), repeat=3):
        hint = sample_hint if has_hint else ''
        before = sample_before if has_before else None
        after = sample_after if has_after else None

        actual = build_ui_user_prompt(
            'Start Game',
            context_before=before,
            context_after=after,
            context_hint=hint,
        )
        base = prompt_store.render('ui.user', text='Start Game')
        sections = []
        if has_hint:
            sections.append('【出处提示】\nmenu.rpy:12')
        if has_before:
            sections.append('【前文参考（仅帮助理解，勿输出其译文）】\n[已译] "Load" → "读取"')
        if has_after:
            sections.append('【后文参考（仅帮助理解，勿输出其译文）】\n"Quit"')

        if not sections:
            expected = base
        else:
            head, tail = base.split('\n\n请翻译：\n', 1)
            expected = head + '\n\n' + '\n\n'.join(sections) + '\n\n请翻译：\n' + tail

        assert actual == expected
        assert '\n\n\n' not in actual


def test_ui_context_override_priority_empty_and_restore():
    before = [{'original_text': 'Load', 'translated_text': '读取'}]
    default_out = build_ui_user_prompt('Start', context_before=before, context_hint='screen main')
    assert '【出处提示】\nscreen main' in default_out
    assert '【前文参考（仅帮助理解，勿输出其译文）】\n[已译] "Load" → "读取"' in default_out

    prompt_store.set_global_overrides({
        'ui.context': 'GLOBAL_CTX\n[[?context_hint]]\n\n[[?context_before_block]]\n\n[[?context_after_block]]',
    })
    global_out = build_ui_user_prompt('Start', context_before=before, context_hint='screen main')
    assert 'GLOBAL_CTX\n【出处提示】\nscreen main' in global_out

    # 项目覆盖优先于全局覆盖
    prompt_store.set_project_overrides({
        'ui.context': 'PROJ_CTX\n[[?context_hint]]',
    })
    proj_out = build_ui_user_prompt('Start', context_hint='screen save')
    assert 'PROJ_CTX\n【出处提示】\nscreen save' in proj_out
    assert 'GLOBAL_CTX' not in proj_out

    # 自定义 ui.context 渲染为空时回退到 base，不留多余空行
    prompt_store.set_project_overrides({'ui.context': '# 只有注释'})
    assert build_ui_user_prompt('Start', context_hint='screen save') == prompt_store.render('ui.user', text='Start')

    # 自定义 ui.user 时上下文前置拼接
    prompt_store.set_project_overrides({
        'ui.user': 'CUSTOM_USER: [[text]]',
        'ui.context': 'CTX: [[?context_hint]]',
    })
    assert build_ui_user_prompt('Start', context_hint='menu') == 'CTX: 【出处提示】\nmenu\n\nCUSTOM_USER: Start'

    # 恢复默认
    prompt_store.reset_state()
    assert build_ui_user_prompt('Start', context_before=before, context_hint='screen main') == default_out


def _synthetic_advice_item():
    return {
        'id': 'role:policy:1',
        'key': 'role:policy:1',
        'kind': 'role',
        'task_type': 'speaker_policy',
        'title': '确认角色「Guard」的正文关联策略',
        'character_id': 1,
        'display_name': 'Guard',
        'allowed_actions': ['set_policy'],
        'allowed_modes': ['speaker_only', 'proper', 'review'],
        'evidence': {
            'source': 'role_report',
            'task': {'id': 1, 'display_name': 'Guard', 'suggested_mode': 'speaker_only'},
            'report_revision': 1,
            'rows': [{'key': 'dialogue-1', 'kind': 'dialogue', 'id': 1,
                      'file': 'a.rpy', 'line': 1, 'speaker': 'guard',
                      'original': 'The guard spoke.', 'raw': '守卫开口了。'}],
            'row_count': 1,
            'evidence_truncated': False,
        },
    }


def test_name_advice_batch_override_estimate_call_and_restore():
    item = _synthetic_advice_item()
    default_est = name_advice.estimate_advice_tokens([item])

    seen_prompts = []

    class _StubTranslator:
        def analyze_text(self, prompt, **kwargs):
            seen_prompts.append((prompt, kwargs))
            return json.dumps([{
                'key': item['key'],
                'action': 'set_policy',
                'confidence': 'high',
                'reason': '合成证据表明为普通称呼',
                'mode': 'speaker_only',
            }], ensure_ascii=False)

    # 默认调用包含原正文与 JSON 数组
    out_default = name_advice.analyze(_StubTranslator(), [item], job=None)
    assert len(out_default) == 1
    assert out_default[0]['action'] == 'set_policy'
    assert out_default[0]['payload'] == {'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}
    assert seen_prompts[0][0].startswith(prompt_defaults.DEFAULT_TEXTS['name_advice.batch'].split('[[items_json]]')[0])
    assert '"key":"role:policy:1"' in seen_prompts[0][0]

    # 覆盖后：估算、实际调用同步变化，且严格解析照常工作
    extra_padding = '补充规则。' * 200
    prompt_store.set_project_overrides({
        'name_advice.batch': f'CUSTOM_ADVICE_HEADER\n{extra_padding}\n[[items_json]]',
    })
    overridden_est = name_advice.estimate_advice_tokens([item])
    assert overridden_est['input'] > default_est['input']
    assert overridden_est['requests'] == default_est['requests'] == 1

    seen_prompts.clear()
    out_override = name_advice.analyze(_StubTranslator(), [item], job=None)
    assert len(out_override) == 1
    assert seen_prompts[0][0].startswith('CUSTOM_ADVICE_HEADER\n')
    assert extra_padding in seen_prompts[0][0]
    assert '"key":"role:policy:1"' in seen_prompts[0][0]
    assert seen_prompts[0][1]['task_type'] == 'name_advice'

    # 恢复默认
    prompt_store.reset_state()
    assert name_advice.estimate_advice_tokens([item]) == default_est


def _synthetic_position_row_and_names():
    names = NameTemplates([
        {'id': 1, 'variable': 'a', 'display_name': 'Alice', 'cn_name': '爱丽丝', 'keep_original': False},
    ])
    row = {
        'key': 'dialogue-1',
        'kind': 'dialogue',
        'id': 1,
        'file': 'a.rpy',
        'original': 'Alice greeted Alice.',
        'raw': '爱丽丝向她打招呼。',
        'is_translated': 1,
        'speaker': 'Narrator',
        'hits': ['Alice'],
        'candidates': [1],
        'unresolved_spans': [
            {'text': 'Alice', 'source_n': 1, 'start': 0, 'end': 5,
             'effective_candidates': [1], 'reason_code': 'ambiguous_word'},
            {'text': 'Alice', 'source_n': 2, 'start': 14, 'end': 19,
             'effective_candidates': [1], 'reason_code': 'ambiguous_word'},
        ],
        'positions': [
            {'occurrence_id': 'occ-1', 'source': 'Alice', 'source_n': 1,
             'start': 0, 'end': 5, 'candidates': [1], 'decision': 'pending',
             'id': 0, 'target': '', 'target_n': 0, 'excluded': False,
             'origin': 'rule', 'reason': 'ambiguous_word'},
            {'occurrence_id': 'occ-2', 'source': 'Alice', 'source_n': 2,
             'start': 14, 'end': 19, 'candidates': [1], 'decision': 'pending',
             'id': 0, 'target': '', 'target_n': 0, 'excluded': False,
             'origin': 'rule', 'reason': 'ambiguous_word'},
        ],
        'context': [],
        'reason': 'ambiguous',
    }
    return row, names


def test_name_review_positions_signature_prompt_estimate_and_parse():
    assert 'name_review.positions' in name_review.NAME_REVIEW_PROMPTS
    row, names = _synthetic_position_row_and_names()

    sig_default = name_review.current_prompt_version()
    prompt_default = name_review._name_review_prompt([row], names, 'name_review.initial', False)
    assert prompt_default.startswith(prompt_defaults.DEFAULT_TEXTS['name_review.positions'])

    # 无 positions 的行不注入 name_review.positions
    plain_row = dict(row, positions=[], unresolved_spans=[])
    plain_prompt = name_review._name_review_prompt([plain_row], names, 'name_review.initial', False)
    assert '条目有 positions 时' not in plain_prompt

    # 覆盖不带尾换行时自动补换行；签名随之变更
    prompt_store.set_global_overrides({'name_review.positions': 'GLOBAL_POS_RULE'})
    sig_global = name_review.current_prompt_version()
    assert sig_global != sig_default
    prompt_global = name_review._name_review_prompt([row], names, 'name_review.initial', False)
    assert prompt_global.startswith('GLOBAL_POS_RULE\n' + prompt_store.render('name_review.initial', items_json='['))

    # 项目覆盖优先于全局覆盖，并改变签名与估算容量
    huge_pos = 'POS_RULE ' * 400
    prompt_store.set_project_overrides({'name_review.positions': huge_pos})
    sig_proj = name_review.current_prompt_version()
    assert sig_proj not in (sig_default, sig_global)

    # 通过紧窗口验证 _plan_next_name_batch 按实际逐处判断协议计算输入预算
    translator_tight = SimpleNamespace(
        config=SimpleNamespace(max_context=1800, max_tokens=200, model='stub', thinking='off')
    )
    with pytest.raises(SingleItemOverflowError):
        name_review._plan_next_name_batch(
            [row], stage='name_review_smart', translator=translator_tight, include_ctx=False,
        )

    # 恢复默认后同一紧窗口可通过规划
    prompt_store.reset_state()
    assert name_review.current_prompt_version() == sig_default
    planned = name_review._plan_next_name_batch(
        [row], stage='name_review_smart', translator=translator_tight, include_ctx=False,
    )
    assert planned == [row]

    # 空覆盖（仅注释）时直接返回主提示词
    prompt_store.set_project_overrides({'name_review.positions': '# disabled'})
    prompt_empty = name_review._name_review_prompt([row], names, 'name_review.initial', False)
    assert prompt_empty == prompt_store.render('name_review.initial', items_json=prompt_empty.split('\n')[-1])

    # 安全解析：_parse + _validate_position_answers 仍严格校验位置答案
    prompt_store.reset_state()
    assert count_tokens(prompt_store.render('name_review.positions')) > 0
    answers = [
        {'occurrence_id': 'occ-1', 'decision': 'bind', 'id': 1,
         'target': '爱丽丝', 'target_n': 1, 'reason': '主语'},
        {'occurrence_id': 'occ-2', 'decision': 'pronoun', 'id': 1,
         'target': '她', 'target_n': 1, 'reason': '代词'},
    ]
    status, links, override_reason, complete, validated = name_review._validate_position_answers(
        row, names, answers=answers,
    )
    assert status == 'bind'
    assert complete is True
    assert override_reason == ''
    assert links == [{'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '爱丽丝', 'target_n': 1}]
    assert len(validated) == 2


def test_mixed_batch_reserves_position_rules_even_if_first_row_is_plain():
    row, _ = _synthetic_position_row_and_names()
    first = dict(row, key='plain', positions=[], unresolved_spans=[])
    translator = SimpleNamespace(
        config=SimpleNamespace(max_context=4000, max_tokens=1500, model='stub', thinking='off'))
    args = dict(stage='name_review_smart', translator=translator, include_ctx=False)
    assert name_review._plan_next_name_batch([first, row], **args) == [first, row]
    prompt_store.set_project_overrides({'name_review.positions': '复杂判断规则 ' * 2000})
    assert name_review._plan_next_name_batch([first, row], **args) == [first]
