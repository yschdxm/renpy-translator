"""剧情控制流解析、关系图谱与场景摘要服务的端到端流程测试。"""
import json
from pathlib import Path
from threading import Event
from unittest.mock import Mock

import pytest
from PIL import Image

from flow_parser import FlowParser, _parse_image_spec
from scene_builder import Scene
from services.relation_graph import COOCUR_MIN, build_relations
from services.scene_summarizer import BATCH, summarize_scenes
from services.story_graph import build_story_graph


def test_parse_image_spec_handles_at_expression_and_stop_keywords():
    assert _parse_image_spec('bg black with fade') == (['bg', 'black'], [], False)
    assert _parse_image_spec('anna happy at left, flip with dissolve') == (
        ['anna', 'happy'], ['left', 'flip'], False)
    assert _parse_image_spec('expression dynamic_var behind other') == (
        ['dynamic_var'], [], True)


def test_flow_parser_rooms_screens_bags_aliases_monologue_and_fallthrough(tmp_path):
    root = tmp_path / 'game'
    root.mkdir()
    # 生成 >160 个 target 的 hub screen 与 >30 个调用方的 ambient show screen
    hub_targets = [f'ev_{i}' for i in range(160)]
    hub_body = '\n'.join(f'    textbutton "E{i}" action Jump("{t}")' for i, t in enumerate(hub_targets))
    ambient_labels = '\n'.join(
        f'label amb_{i}:\n    show screen hud_scr\n    a "Line {i}"\n    return'
        for i in range(32)
    )
    event_labels = '\n'.join(f'label {t}:\n    a "Event {t}"\n    return' for t in hub_targets)

    (root / 'main.rpy').write_text(
        'define cafe_room = Room("cafe", _("Cafe"), "bg_cafe")\n'
        'define deck = []\n'
        'init python:\n'
        '    deck.append("ev_0")\n'
        '    deck.append("ev_1")\n'
        '    action_reg = Action("Go", True, "crisis_hit")\n'
        'screen hud_scr:\n'
        '    textbutton "Home" action Jump("ev_0")\n'
        '    textbutton "Back" action Call("ev_1")\n'
        'screen hub_scr:\n'
        f'{hub_body}\n'
        'screen nav_scr:\n'
        '    textbutton "Nav" action Jump("after_nav")\n'
        'screen pure_ui:\n'
        '    text "Just UI"\n'
        'screen dyn_scr:\n'
        '    textbutton "Dyn" action SetVariable("nav_var", "nav_scr")\n'
        'label start:\n'
        '    $ mc.change_location(cafe_room)\n'
        '    $ renpy.show("bg", what = bg_manager.background("bg_custom"))\n'
        '    $ the_person = anna\n'
        '    $ the_person.draw_person(position="stand")\n'
        '    show screen hud_scr\n'
        '    hide anna\n'
        '    hide screen hud_scr\n'
        '    call screen hub_scr\n'
        '    $ renpy.call_screen("pure_ui")\n'
        '    $ ev = deck.pop()\n'
        '    $ renpy.jump(ev)\n'
        '    menu "Choose":\n'
        '        "First":\n'
        '            a """Single line mono"""\n'
        '            a """\n'
        'Multi line\n'
        'mono\n'
        '"""\n'
        '            jump after_nav\n'
        '        "Second":\n'
        '            if flag:\n'
        '                $ nav_var = "nav_scr"\n'
        '                jump expression nav_var\n'
        '            elif other:\n'
        '                call expression crisis.effect\n'
        '            else:\n'
        '                "Narration"\n'
        '                jump after_nav\n'
        'label after_nav:\n'
        '    mc.name happy "Dotted speaker"\n'
        '    call screen hub_scr\n'
        '    $ picked = "ev_"\n'
        '    jump expression picked\n'
        'label hub_caller_b:\n'
        '    call screen hub_scr\n'
        '    return\n'
        'label crisis_hit:\n'
        '    a "Crisis happened"\n'
        '    return\n'
        'label fall_a:\n'
        '    a "Falls into fall_b"\n'
        'label fall_b:\n'
        '    a "After fall"\n'
        '    return\n'
        f'{ambient_labels}\n'
        f'{event_labels}\n',
        encoding='utf-8',
    )

    result = FlowParser(str(root)).parse()
    nodes = {n.label: n for n in result['nodes']}
    edges = result['edges']

    # start 中的地点切换、renpy.show、draw_person 注入 wipe_scene=False 全部入 snapshot
    ops = nodes['start'].scene_ops
    assert any(o.op == 'scene' and o.images == ['bg_cafe'] for o in ops)
    assert any(o.op == 'show' and o.images == ['bg_custom'] for o in ops)
    assert any(o.op == 'exec' and 'wipe_scene=False' in o.code for o in ops)
    assert any(o.op == 'hide' and o.images == ['anna'] for o in ops)
    assert not any(o.op == 'hide' and o.images and o.images[0] == 'screen' for o in ops)

    # monologue 单行 + 跨行各计 1 条；mc.name 归一为 mc
    assert nodes['start'].dialogue_count >= 2
    assert 'mc' in nodes['after_nav'].speakers

    # 隐式 fall-through 边 fall_a -> fall_b
    assert any(e.source == 'fall_a' and e.target == 'fall_b' and e.implicit for e in edges)

    # 事件袋 deck.pop() 与 crisis.effect 展开为真实边
    assert any(e.source == 'start' and e.target == 'ev_0' for e in edges)
    assert any(e.source == 'start' and e.target == 'crisis_hit' for e in edges)
    # SetVariable / 间接 screen 名展开
    assert any(e.source == 'start' and e.target == 'after_nav' for e in edges)
    # 前缀展开 picked = "ev_"
    assert any(e.source == 'after_nav' and e.target == 'ev_0' for e in edges)
    # pure_ui 无跳转边被丢弃；ambient show screen hud_scr 被滤除
    assert not any(e.via_screen and e.screen == 'hud_scr' for e in edges)
    # hub_scr 非代表调用方补回流边
    assert any(e.screen == 'hub_scr' and e.source in ('after_nav', 'hub_caller_b')
               and e.kind == 'jump' for e in edges)


def test_scene_summarizer_retries_splits_skips_and_handles_cancel():
    scenes = [
        Scene(scene_id=f's{i}', labels=[f'l{i}'], first_text=f'line {i}',
              speakers=['a'], dialogue_count=1, file_path='a.rpy')
        for i in range(4)
    ]

    # 无模型跳过
    assert summarize_scenes(scenes, None, lambda v: v) == {}

    # 批大小 4 反复失败 → 拆半 → s0/s1 成功，s2 单个彻底失败跳过，s3 成功
    model = Mock(cache_hit_total=10, cache_prompt_total=100)
    model.cache_stats_delta.return_value = (10, 100)

    from llm_client import bind_request_context, get_request_context
    seen = []

    def responder(prompt, task_type='scene'):
        seen.append(get_request_context().get('job_id'))
        if '"s2"' in prompt and '"s3"' in prompt:
            return 'no json here'
        if '"s2"' in prompt:
            return '[]'  # 解析为空触发 ValueError
        if '"s0"' in prompt and '"s1"' in prompt and '"s3"' in prompt:
            raise RuntimeError('transient batch error')
        if '"s0"' in prompt and '"s1"' in prompt:
            return json.dumps([
                {'id': 's0', 'title': '开场', 'summary': '开始'},
                {'id': 's1', 'title': '冲突', 'summary': '争执'},
            ], ensure_ascii=False)
        if '"s3"' in prompt:
            return json.dumps([{'id': 's3', 'title': '尾声', 'summary': '结束'}],
                              ensure_ascii=False)
        return '[]'

    model.analyze_text.side_effect = responder
    progress = []
    with bind_request_context(job_id='story-build'):
        out = summarize_scenes(scenes, model, lambda v: f'角色-{v}',
                               progress=lambda f, t: progress.append((f, t)))
    assert set(seen) == {'story-build'}
    assert set(out.keys()) == {'s0', 's1', 's3'}
    assert out['s0']['title'] == '开场'
    assert progress and progress[-1][0] == 1.0

    # 大于 BATCH（25）触发多批并发 + 取消检测
    many = [
        Scene(scene_id=f'b{i}', labels=[f'lb{i}'], first_text='x',
              speakers=[], dialogue_count=1, file_path='a.rpy')
        for i in range(BATCH + 1)
    ]
    cancel = Event()
    cancel_model = Mock(cache_hit_total=0, cache_prompt_total=0)
    cancel_model.cache_stats_delta.return_value = (0, 0)

    def cancel_on_call(prompt, task_type='scene'):
        cancel.set()
        return json.dumps([{'id': 'b0', 'title': 't', 'summary': 's'}])

    cancel_model.analyze_text.side_effect = cancel_on_call
    with pytest.raises(InterruptedError):
        summarize_scenes(many, cancel_model, lambda v: v, cancel_event=cancel)


def test_relation_graph_cooccurrence_roster_retries_and_errors(sample_project):
    # 无角色 / 无模型直接报错
    empty_db = Mock()
    empty_db.get_characters.return_value = []
    with pytest.raises(ValueError, match='没有角色数据'):
        build_relations(empty_db, Mock(), 'demo')

    with pytest.raises(ValueError, match='未配置模型'):
        build_relations(sample_project, None, 'demo')

    # 插入多位角色（包含无效 profile_json），制造共现节点与坏 JSON 节点
    sample_project.insert_characters([
        {'variable': 'b', 'display_name': 'Ben', 'cn_name': '本',
         'profile_json': '{bad json'},
        {'variable': 'c', 'display_name': 'Cara', 'cn_name': '卡拉',
         'profile_json': json.dumps({'role': 'pilot'})},
    ])
    nodes = [
        {'label': f'n{i}', 'file': 's.rpy', 'line_start': 1, 'line_end': 2,
         'speakers_json': json.dumps(['a', 'c']), 'dialogue_count': 1,
         'first_text': 'hi', 'first_text_cn': '', 'is_entry': i == 0,
         'has_return': False, 'is_terminal': False, 'thumb_file': ''}
        for i in range(COOCUR_MIN)
    ] + [
        {'label': 'bad_json', 'file': 's.rpy', 'line_start': 1, 'line_end': 2,
         'speakers_json': '{not-json', 'dialogue_count': 0,
         'first_text': '', 'first_text_cn': '', 'is_entry': False,
         'has_return': False, 'is_terminal': True, 'thumb_file': ''}
    ]
    sample_project.save_story_build(nodes, [], {}, {}, [], [])

    model = Mock(cache_hit_total=5, cache_prompt_total=50)
    model.cache_stats_delta.return_value = (5, 50)
    calls = []

    def flaky(prompt, task_type='graph'):
        calls.append(prompt)
        if len(calls) == 1:
            return 'no braces at all'
        return json.dumps({
            'relations': [{'source': 'Anna', 'target': 'Ben', 'relation': 'ally',
                           'category': 'friendly', 'polarity': 'positive',
                           'description': 'work together'}],
            'factions': [{'name': 'Anna', 'faction': 'port'}],
        })

    model.analyze_text.side_effect = flaky
    progress = []
    stats = build_relations(sample_project, model, 'demo',
                            progress=lambda f, t: progress.append((f, t)))
    assert len(calls) == 2
    assert stats['relations'] == 1
    assert stats['cooccur'] == 1  # a 与 c 共现 >= COOCUR_MIN 补边
    assert stats['factions'] == 1
    assert progress and progress[-1][0] == 1.0

    # AI 连续返回空关系 -> 抛错
    empty_rel_model = Mock(cache_hit_total=0, cache_prompt_total=0)
    empty_rel_model.cache_stats_delta.return_value = (0, 0)
    empty_rel_model.analyze_text.return_value = '{"relations": []}'
    with pytest.raises(ValueError, match='为空'):
        build_relations(sample_project, empty_rel_model, 'demo')

    # AI 连续返回无法解析 -> 抛错
    bad_model = Mock(cache_hit_total=0, cache_prompt_total=0)
    bad_model.cache_stats_delta.return_value = (0, 0)
    bad_model.analyze_text.return_value = 'totally broken'
    with pytest.raises(ValueError, match='连续失败'):
        build_relations(sample_project, bad_model, 'demo')

    # 取消在 AI 完成后、写入前触发
    cancel = Event()
    cancel_model = Mock(cache_hit_total=0, cache_prompt_total=0)
    cancel_model.cache_stats_delta.return_value = (0, 0)

    def set_cancel(*_a, **_kw):
        cancel.set()
        return json.dumps({'relations': [{'source': 'Anna', 'target': 'Ben', 'relation': 'x'}]})

    cancel_model.analyze_text.side_effect = set_cancel
    with pytest.raises(InterruptedError):
        build_relations(sample_project, cancel_model, 'demo', cancel_event=cancel)


def test_story_graph_pillow_mode_reuses_manifest_and_translates_menu(tmp_path, sample_project):
    src = tmp_path / 'game'
    (src / 'images' / 'bg').mkdir(parents=True)
    Image.new('RGB', (480, 270), (130, 160, 200)).save(src / 'images' / 'bg' / 'dock.png')
    (src / 'images' / 'chars').mkdir(parents=True)
    Image.new('RGBA', (180, 360), (200, 90, 90, 255)).save(src / 'images' / 'chars' / 'a.png')

    (src / 'script.rpy').write_text(
        'image bg dock = "images/bg/dock.png"\n'
        'label start:\n'
        '    scene bg dock\n'
        '    a "Welcome"\n'
        '    menu:\n'
        '        "Go north":\n'
        '            jump north\n'
        'label north:\n'
        '    a "North"\n'
        '    return\n',
        encoding='utf-8',
    )
    sample_project.insert_ui_texts([
        {'file_path': 'game/script.rpy', 'label': '', 'line_number': 6,
         'original_text': 'Go north', 'translated_text': '往北走', 'is_translated': 1},
    ])
    cache = tmp_path / 'graph_cache'
    stats1 = build_story_graph(sample_project, str(src), str(cache), translator=None)
    assert stats1['nodes'] == 2
    assert stats1['thumbs'] == 2
    assert stats1['avatars'] == 1
    edges = sample_project.get_story_graph()['edges']
    assert any(e['branch'] == 'menu' and e['text_cn'] == '往北走' for e in edges)

    # 二次构建复用缓存
    stats2 = build_story_graph(sample_project, str(src), str(cache), translator=None)
    assert stats2['thumbs'] == 2
