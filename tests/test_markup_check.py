"""译文标记一致性校验测试

背景（生产事故）：AI 把 [tribe_name] 译成 [部落名]、丢 {w}/{i} 标签，
提示词的"保留原样"是软约束，全链路无代码级检查，坏译文直达游戏。
markup_check 把约束变硬校验，接入三处：批次翻译（进重试）、单句翻译
（带纠正重译）、导出闸门（保留英文 + 拦截清单）。
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from markup_check import check_newline, check_pair, extract_interps, extract_tags
from translator import AITranslator, TranslationConfig
from services.game_export import GameExporter


@pytest.fixture
def translator():
    # api_key 非空才会建 OpenAI client（纯构造，不发请求）
    return AITranslator(TranslationConfig(api_key='offline-test-key'))


# ---- 校验器单元 ----

def test_pass_when_translation_preserves_markup():
    assert check_pair('Hello [name], {i}please{/i}!',
                      '你好 [name]，{i}请{/i}！') == []


def test_rewritten_interp_rejected():
    """改写插值表达式（生产事故原型：[tribe_name] → [部落名]）"""
    probs = check_pair('Honor to [tribe_name].', '向[部落名]致敬。')
    assert any('[部落名]' in p and '没有的插值' in p for p in probs)


def test_lost_interp_rejected():
    """丢失玩家名插值 → 动态内容不再显示"""
    probs = check_pair('Prince [player_name]!', '王子殿下！')
    assert any('丢失了原文的插值' in p and '[player_name]' in p for p in probs)


def test_new_tag_rejected_and_lost_tag_rejected():
    probs = check_pair('plain text', '{size=-5}加了标签{/size}')
    assert any('没有的文本标签' in p for p in probs)
    probs = check_pair('Wait {w}here', '等{w}一下')  # 保留 {w} 通过
    assert probs == []
    probs = check_pair('I...{w}It is fine.', '我……没事。')
    assert any('丢失了原文的文本标签' in p for p in probs)


def test_unbalanced_bracket_rejected():
    probs = check_pair('tell [h] there', '告诉[h 那里')
    assert any('未闭合' in p for p in probs)
    probs = check_pair('a {i} b', '甲 { 乙')
    assert any('未闭合' in p for p in probs)


def test_unbalanced_original_exempt():
    """原文本身不平衡是源头的错误（英文版同样会炸），译文保持原样不拦"""
    assert check_pair('tell [h there', '告诉[h 那里') == []
    assert check_pair('a { b', '甲 { 乙') == []


def test_lone_close_bracket_is_literal():
    """[[b] 显示为 [b]：孤立的 ] 是合法字面字符，不误报"""
    assert check_pair('a [[b] tail', '甲 [[乙] 尾') == []


def test_escaped_brackets_not_markup():
    """[[ 与 {{ 是字面转义，不参与插值/标签比较"""
    assert check_pair('a [[b] and {{c}', '甲 [[乙] 与 {{丙}') == []


def test_comment_tag_ignored():
    """{#...} 注释标签渲染时丢弃，两端有无不影响判定"""
    assert check_pair('Save{#b}', '保存') == []
    assert check_pair('Save{# note }', '保存') == []


def test_tag_whitespace_is_not_normalized():
    """标签名前导空格是运行时语法错误，不能归一成合法标签。"""
    original = "A shy,{w=.3} fond smile spread across Sidd's face."
    assert check_pair(original, '一抹羞怯而{w=.3}温柔的笑意。') == []
    probs = check_pair(original, '一抹羞怯而{ w=.3}温柔的笑意。')
    assert any('丢失了原文的文本标签' in p and '{w=.3}' in p for p in probs)
    assert any('没有的文本标签' in p and '{ w=.3}' in p for p in probs)


def test_numeric_wait_tag_change_rejected():
    """数值拼写也属于标签原文，前导零变化继续严格拦截。"""
    probs = check_pair('Wait{w=0.3}here', '等待{w=.3}一下')
    assert any('丢失了原文的文本标签' in p and '{w=0.3}' in p for p in probs)
    assert any('没有的文本标签' in p and '{w=.3}' in p for p in probs)


def test_spaced_comment_tag_not_whitelisted():
    """只有首字符为 # 才是注释；前导空格不能绕过严格标签检查。"""
    assert check_pair('Save{# note }', '保存') == []
    probs = check_pair('Save', '保存{ # note }')
    assert any('没有的文本标签' in p and '{ # note }' in p for p in probs)


def test_whitespace_normalized():
    assert extract_interps('[ player_name ]') == {'player_name'}


def test_conversion_suffix_preserved():
    """!q 等转换后缀属于表达式的一部分，改动视为改写"""
    assert check_pair('[x!q]', '[x!q]') == []
    assert any('没有的插值' in p for p in check_pair('[x]', '[x!q]'))


def test_nested_interp_and_format_placeholder_legal():
    """嵌套方括号插值 [len(x[i])] 与 Python format 占位符 {} 是合法语法
    （生产库真实误报回归：BrothelSlop 'Queue: [len(custom_playlists[i])]'、
    renpy/common 'While unpacking {}, unknown type {}.'）"""
    assert check_pair('Queue: [len(custom_playlists[i])]',
                      '队列：[len(custom_playlists[i])]') == []
    assert check_pair('Page {}', '第 {} 页') == []
    assert check_pair('While unpacking {}, unknown type {}.',
                      '解包 {} 时出现未知类型 {}。') == []
    assert check_pair('slot {0:>3}', '槽位 {0:>3}') == []


def test_nested_outer_rewrite_detected():
    """嵌套插值的外层改写也要拦：栈式提取取最外层完整表达式，
    只取内层的做法会把 len( → size( 这类改写漏检"""
    assert extract_interps('Queue: [len(x[i])]') == {'len(x[i])'}
    probs = check_pair('Queue: [len(x[i])]', '队列：[size(x[i])]')
    assert any('没有的插值' in p and '[size(x[i])]' in p for p in probs)
    assert any('丢失了原文的插值' in p and '[len(x[i])]' in p for p in probs)


# ---- 译文真实换行检查 ----

def test_raw_newline_rejected():
    """原文是字面 \\n（两字符），译文却展开成真实换行——违规
    （官方文档：Ren'Py 字符串不支持跨行，换行必须写 \\n 转义）"""
    probs = check_newline('Join them\\nNext line.',
                          '加入他们\n下一行。')
    assert len(probs) == 1 and '换行' in probs[0] and '\\n' in probs[0]


def test_literal_backslash_n_passes():
    """译文按原文形式写字面 \\n → 通过"""
    assert check_newline('Join them\\nNext.', '加入他们\\n下一行。') == []


def test_raw_newline_in_original_exempt():
    """原文本身含真实换行（多行模板/_p 块），译文同形不算违规"""
    assert check_newline('第一行\n第二行', 'one\ntwo') == []


def test_no_newline_passes():
    assert check_newline('plain', '普通') == []


# ---- 批次翻译接入：违规进存疑并带纠正指令重试 ----

def _fake_message(translations):
    args = json.dumps({'translations': translations, 'terms': []},
                      ensure_ascii=False)
    fn = SimpleNamespace(arguments=args)
    return SimpleNamespace(tool_calls=[SimpleNamespace(function=fn)])


def test_parse_marks_bad_markup_suspicious():
    items = [{'original_text': 'Honor to [tribe_name].'}]
    msg = _fake_message([{'id': 1, 'translation': '向[部落名]致敬。'}])
    placed, _, suspicious, _ = AITranslator._parse_tool_response(msg, items)
    assert placed == {}
    assert '标记校验未通过' in suspicious[0]


def test_batch_retry_receives_correction_hint(translator, monkeypatch):
    """第一轮译文破坏插值 → 存疑并重试，第二轮 prompt 带纠正指令；
    修正后正常合并"""
    prompts = []

    def fake_call_api(messages, temperature, max_tokens, tools=None,
                      tool_choice=None, return_message=False, task_type=''):
        prompts.append(messages[1]['content'])
        if len(prompts) == 1:
            return _fake_message([{'id': 1, 'translation': '向[部落名]致敬。'}])
        return _fake_message([{'id': 1, 'translation': '向[tribe_name]致敬。'}])

    monkeypatch.setattr(translator, '_call_api', fake_call_api)
    merged, _, fail_reasons, _rej = translator.translate_batch(
        [{'original_text': 'Honor to [tribe_name].'}],
        content_type='dialogue')

    assert len(prompts) == 2
    assert '标记校验未通过' in prompts[1] and '[部落名]' in prompts[1]
    assert merged == {0: '向[tribe_name]致敬。'}
    assert fail_reasons == {}


def test_batch_gives_up_keeps_reason(translator, monkeypatch):
    """重试耗尽仍破坏插值：条目不进结果，原因可读"""

    def always_bad(messages, temperature, max_tokens, tools=None,
                   tool_choice=None, return_message=False, task_type=''):
        return _fake_message([{'id': 1, 'translation': '向[部落名]致敬。'}])

    monkeypatch.setattr(translator, '_call_api', always_bad)
    merged, _, fail_reasons, _rej = translator.translate_batch(
        [{'original_text': 'Honor to [tribe_name].'}],
        content_type='dialogue')
    assert merged == {}
    assert '标记校验未通过' in fail_reasons[0]


# ---- 单句翻译接入：带纠正指令重译一次 ----

def test_single_translate_retries_with_correction(translator, monkeypatch):
    prompts = []

    def fake_call_api(messages, temperature, max_tokens, task_type=''):
        prompts.append(messages[1]['content'])
        if len(prompts) == 1:
            return '向[部落名]致敬。'
        return '向[tribe_name]致敬。'

    monkeypatch.setattr(translator, '_call_api', fake_call_api)
    translated, _ = translator.translate_text('Honor to [tribe_name].')
    assert translated == '向[tribe_name]致敬。'
    assert '未通过校验' in prompts[1]


def test_single_translate_keeps_better_of_two(translator, monkeypatch):
    """重译仍失败时保留原版（导出闸门兜底）"""

    def always_bad(messages, temperature, max_tokens, task_type=''):
        return '向[部落名]致敬。'

    monkeypatch.setattr(translator, '_call_api', always_bad)
    translated, _ = translator.translate_text('Honor to [tribe_name].')
    assert translated == '向[部落名]致敬。'


# ---- 导出闸门：违规译文保留英文并出清单 ----

TL_CONTENT = '''translate chinese strings:

    old "Honor to [tribe_name]."
    new ""

translate chinese strings:

    old "Plain sentence."
    new ""
'''

SAY_CONTENT = '''translate chinese abc_123:

    # e "Honor to [tribe_name]."
    e "Honor to [tribe_name]."

    # e "Plain sentence."
    e "Plain sentence."
'''


@pytest.fixture
def exporter(tmp_path):
    ex = object.__new__(GameExporter)
    ex._blocked = []
    ex._extract_miss = []
    ex._cancel_event = None
    # _fill_dialogue 引号说话人替换需要人名表；空表即不替换
    ex.db = type('StubDB', (), {'get_characters': lambda self: []})()
    tl = tmp_path / 'tl'
    tl.mkdir()
    (tl / 's.rpy').write_text(TL_CONTENT, encoding='utf-8')
    (tl / 'd.rpy').write_text(SAY_CONTENT, encoding='utf-8')
    return ex, tl


def test_fill_strings_blocks_bad_translation(exporter):
    ex, tl = exporter
    mapping = {'Honor to [tribe_name].': '向[部落名]致敬。',
               'Plain sentence.': '普通句子。'}
    filled = ex._fill_strings(tl, mapping)
    out = (tl / 's.rpy').read_text(encoding='utf-8')
    assert filled == 1                      # 好译文正常填
    # 坏译文恢复为可运行的 old（含值通道 !t），不保留空模板或旧坏 new。
    assert 'new "Honor to [tribe_name!t]."' in out
    assert '向[部落名]' not in out
    assert len(ex._blocked) == 1
    assert '[部落名]' in ex._blocked[0][1]


def test_fill_strings_unmapped_translation_preserves_manual(exporter):
    """普通导出不得删除未入库的人工 strings 译文；blank 由自愈定向恢复。"""
    ex, tl = exporter
    (tl / 'manual_strings.rpy').write_text(
        'translate chinese strings:\n\n'
        '    old "Original UI."\n'
        '    new "既有人工译文。"\n', encoding='utf-8')
    filled = ex._fill_strings(tl, {})
    out = (tl / 'manual_strings.rpy').read_text(encoding='utf-8')
    assert filled == 0
    assert 'new "既有人工译文。"' in out
    assert ex._blocked == []


def test_fill_strings_literal_bracket_bang_t_not_normalized(exporter):
    """字面 [[!t 不含真实插值，不得剥 !t 后错查另一原文。"""
    ex, tl = exporter
    (tl / 'literal_flag.rpy').write_text(
        'translate chinese strings:\n\n'
        '    old "Literal [[!t"\n'
        '    new ""\n', encoding='utf-8')
    filled = ex._fill_strings(tl, {'Literal [[': '不应命中'})
    out = (tl / 'literal_flag.rpy').read_text(encoding='utf-8')
    assert filled == 0
    assert 'new ""' in out
    assert '不应命中' not in out


def test_fill_strings_rejected_replacement_restores_escaped_old(exporter):
    """strings 违规重填也恢复 old，并保留 !t 与 % 的运行时转义。"""
    ex, tl = exporter
    original = 'Choice 100% [name]'
    bad = '坏译文 [wrong]'
    (tl / 'rejected_strings.rpy').write_text(
        'translate chinese strings:\n\n'
        f'    old "{original}"\n'
        f'    new "{bad}"\n', encoding='utf-8')
    filled = ex._fill_strings(tl, {original: bad})
    out = (tl / 'rejected_strings.rpy').read_text(encoding='utf-8')
    assert filled == 0
    assert 'new "Choice 100%% [name!t]"' in out
    assert bad not in out
    assert len(ex._blocked) == 1


def test_fill_dialogue_blocks_bad_translation(exporter):
    ex, tl = exporter
    mapping = {'Honor to [tribe_name].': '向[部落名]致敬。',
               'Plain sentence.': '普通句子。'}
    filled = ex._fill_dialogue(tl, mapping)
    out = (tl / 'd.rpy').read_text(encoding='utf-8')
    assert filled == 1
    # 坏译文不填：重放行保留英文原文
    assert 'e "Honor to [tribe_name]."' in out
    assert '向[部落名]' not in out
    assert len(ex._blocked) == 1


def test_wait_tag_export_blocks_leading_space(exporter):
    """实际事故形态：仅标签名前导空格变化也必须触发导出闸门。"""
    ex, tl = exporter
    original = "A shy,{w=.3} fond smile spread across Sidd's face."
    bad = '一抹羞怯而{ w=.3}温柔的笑意浮现在Sidd脸上。'
    (tl / 'wait.rpy').write_text(
        'translate chinese start_wait:\n\n'
        f'    # "{original}"\n'
        f'    "{original}"\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {original: bad})
    out = (tl / 'wait.rpy').read_text(encoding='utf-8')
    assert filled == 0
    assert bad not in out
    assert f'    "{original}"' in out
    assert len(ex._blocked) == 1


@pytest.mark.parametrize('speaker', ['e ', ''])
def test_rejected_replacement_restores_anchor(exporter, speaker):
    """重填的新译文仍违规时恢复原文，不能保留导致编译失败的旧译文。"""
    ex, tl = exporter
    original = 'Original.'
    old = '旧译文 [broken'
    bad = '新译文 [still broken'
    (tl / 'rejected.rpy').write_text(
        'translate chinese start_rejected:\n\n'
        f'    # {speaker}"{original}"\n'
        f'    {speaker}"{old}"\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {original: bad})
    out = (tl / 'rejected.rpy').read_text(encoding='utf-8')
    assert filled == 0
    assert f'{speaker}"{original}"' in out
    assert old not in out
    assert len(ex._blocked) == 1


def test_rejected_misordered_statement_restores_selected_original(exporter):
    """语句键命中时，违规回退也必须恢复该语句原文而非乱序锚点。"""
    ex, tl = exporter
    (tl / 'rejected_order.rpy').write_text(
        'translate chinese start_rejected_order:\n\n'
        '    # e "A"\n'
        '    # e "B"\n'
        '    e "B"\n'
        '    e "A"\n', encoding='utf-8')
    ex._fill_dialogue(tl, {'A': '甲', 'B': '乙 [broken'})
    lines = (tl / 'rejected_order.rpy').read_text(encoding='utf-8').splitlines()
    assert lines[-2:] == ['    e "B"', '    e "甲"']


def test_fill_passes_good_translations(exporter):
    ex, tl = exporter
    mapping = {'Honor to [tribe_name].': '向[tribe_name]致敬。',
               'Plain sentence.': '普通句子。'}
    filled = ex._fill_strings(tl, mapping)
    assert filled == 2
    assert ex._blocked == []
    out = (tl / 's.rpy').read_text(encoding='utf-8')
    # 值通道：回填的插值带 !t（值也过 strings 表）
    assert '向[tribe_name!t]致敬。' in out


# ---- say 行说话人形态：点分属性/字符串字面量/下标 ----

SAY_WHO_VARIANTS = '''translate chinese a_1:

    # mc.name "So everything's still in there?"
    mc.name "So everything's still in there?"

translate chinese a_2:

    # "Janitor" "They left all their stuff."
    "Janitor" "They left all their stuff."

translate chinese a_3:

    # the_group[0] "We both say hi."
    the_group[0] "We both say hi."

translate chinese a_4:

    # "She said \\"hi\\" loudly."
    "She said \\"hi\\" loudly."

translate chinese a_5:

    # Mc terrified "Actual axe."
    Mc terrified "Actual axe."
'''


def test_fill_dialogue_speaker_variants(exporter):
    """mc.name / "Janitor" / the_group[0] / 图像属性 say 都要能填充。

    旧实现 who 只认 \\w+：mc.name 这类动态说话人整行被静默跳过
    （LR2 系游戏上万条）；带引号说话人还会被宽松旁白匹配误吞；
    属性 say（Mc terrified "..."）属性必须原样回写——丢属性会改变
    游戏演出，属性并进 who 组会破坏引号说话人去引号。"""
    ex, tl = exporter
    (tl / 'who.rpy').write_text(SAY_WHO_VARIANTS, encoding='utf-8')
    mapping = {"So everything's still in there?": '东西都还在？',
               'They left all their stuff.': '他们把东西都留下了。',
               'We both say hi.': '我们俩打个招呼。',
               'She said "hi" loudly.': '她大声说了"嗨"。',
               'Actual axe.': '真正的斧头。'}
    filled = ex._fill_dialogue(tl, mapping)
    out = (tl / 'who.rpy').read_text(encoding='utf-8')
    assert filled == 5
    assert 'mc.name "东西都还在？"' in out
    assert '"Janitor" "他们把东西都留下了。"' in out
    assert 'the_group[0] "我们俩打个招呼。"' in out
    assert '她大声说了' in out
    # 属性 say：回写后属性保留在 who 与引号之间
    assert 'Mc terrified "真正的斧头。"' in out
    assert ex._blocked == []


# ---- 导出预检：库内坏译文前置清单 ----

def test_scan_markup_issues(tmp_path):
    """scan_markup_issues 扫出库内破坏插值/标签的已译条目（与导出闸门同一套
    校验），未翻译与好译文不计"""
    from database import ProjectDatabase
    from services.game_export import scan_markup_issues

    db = ProjectDatabase(str(tmp_path / 'p.db'))
    db.connect()
    try:
        db.insert_dialogues([
            {'file_path': 'a.rpy', 'line_number': 1, 'label': 's',
             'character': 'e', 'original_text': 'Honor to [tribe_name].'},
            {'file_path': 'a.rpy', 'line_number': 2, 'label': 's',
             'character': 'e', 'original_text': 'Plain sentence.'},
            {'file_path': 'a.rpy', 'line_number': 3, 'label': 's',
             'character': 'e', 'original_text': 'Not translated.'},
        ])
        db.insert_ui_texts([
            {'file_path': 'b.rpy', 'line_number': 1, 'label': '',
             'original_text': 'Page [n]'},
        ])
        rows = {r['original_text']: r for r in db.get_all_dialogues()}
        db.update_dialogue(rows['Honor to [tribe_name].']['id'],
                           '向[部落名]致敬。')          # 坏：编造插值
        db.update_dialogue(rows['Plain sentence.']['id'], '普通句子。')  # 好
        ui = db.get_all_ui_texts()[0]
        db.update_ui_text(ui['id'], '第 [n] 页')        # 好
        # 未译出的 'Not translated.' 不计

        issues = scan_markup_issues(db)
        assert issues['count'] == 1
        assert issues['samples'][0]['kind'] == 'dialogue'
        assert '[部落名]' in issues['samples'][0]['reason']

        # 修好后清零
        db.update_dialogue(rows['Honor to [tribe_name].']['id'],
                           '向[tribe_name]致敬。')
        assert scan_markup_issues(db)['count'] == 0
    finally:
        db.close()


# ---- say/旁白行尾参数（color=... 等）：填充 + 回写保留 ----

SAY_TAIL_ARGS = '''translate chinese t_1:

    # nvl_d_unknown "Took you long enough." (color="#487269")
    nvl_d_unknown "Took you long enough." (color="#487269")

translate chinese t_2:

    # Mc "It doesn't seem that weir-{w=0.6}{nw}" (what_suffix='')
    Mc "It doesn't seem that weir-{w=0.6}{nw}" (what_suffix='')

translate chinese t_3:

    # "Narration with args." (what_color="#8c8")
    "Narration with args." (what_color="#8c8")

translate chinese t_4:

    # nvl_n "Hi there." (what_prefix="{size=+2}", what_suffix="{/size}")
    nvl_n "Hi there." (what_prefix="{size=+2}", what_suffix="{/size}")

translate chinese t_5:

    # "Janitor" "They left with it." (color="#123")
    "Janitor" "They left with it." (color="#123")
'''


def test_fill_dialogue_tail_args(exporter):
    """行尾参数形态：文本正确提取入库命中，尾参原样保留。

    旧文本组 `"(.*)"` 贪婪把 `(color="#487269")` 吞进原文查库必失败；
    旁白正则 `\s*$` 锚定使带尾参旁白整行不匹配；回写模板丢尾参会
    改变游戏演出（颜色/what_prefix 等）。尾参是代码不是译文，不走
    escape_translation。"""
    ex, tl = exporter
    (tl / 'tail.rpy').write_text(SAY_TAIL_ARGS, encoding='utf-8')
    mapping = {
        'Took you long enough.': '你可算来了。',
        "It doesn't seem that weir-{w=0.6}{nw}": '这好像没那么怪-{w=0.6}{nw}',
        'Narration with args.': '带参数的旁白。',
        'Hi there.': '你好。',
        'They left with it.': '他们带着它走了。',
    }
    filled = ex._fill_dialogue(tl, mapping)
    out = (tl / 'tail.rpy').read_text(encoding='utf-8')
    assert filled == 5
    assert ex._blocked == []
    # say 尾参（双引号参数值）：译文落地 + 尾参保留
    assert 'nvl_d_unknown "你可算来了。" (color="#487269")' in out
    # say 尾参（单引号参数值）
    assert 'Mc "这好像没那么怪-{w=0.6}{nw}" (what_suffix=\'\')' in out
    # 旁白尾参
    assert '"带参数的旁白。" (what_color="#8c8")' in out
    # 多尾参 + {w} 标记文本
    assert 'nvl_n "你好。" (what_prefix="{size=+2}", what_suffix="{/size}")' in out
    # 引号说话人 + 尾参：who 不被吞进文本，尾参保留
    assert '"Janitor" "他们带着它走了。" (color="#123")' in out


def test_fill_dialogue_no_tail_args_unchanged(exporter):
    """无尾参行回写与现状逐字节一致（回归护栏）"""
    ex, tl = exporter
    # fixture 已写入 d.rpy（SAY_CONTENT：两条无尾参 say）
    mapping = {'Honor to [tribe_name].': '向[tribe_name]致敬。',
               'Plain sentence.': '普通句子。'}
    filled = ex._fill_dialogue(tl, mapping)
    out = (tl / 'd.rpy').read_text(encoding='utf-8')
    assert filled == 2
    assert 'e "向[tribe_name]致敬。"' in out
    assert 'e "普通句子。"' in out
    # 回写行不得带出任何尾参段
    for line in out.splitlines():
        if '普通句子' in line or '致敬' in line:
            assert '(' not in line


# ---- 行尾参数边界形态（嵌套括号/行尾注释/转义引号往返） ----

SAY_TAIL_EDGE = '''translate chinese e_1:

    # "Night fell."
    "Night fell." # fade in

translate chinese e_2:

    # "He waited."
    "He waited." (at_transform=dissolve(0.5))

translate chinese e_3:

    # e "She said \\"hi\\"."
    e "She said \\"hi\\"." (color="#8c8")
'''


def test_fill_dialogue_tail_comment(exporter):
    """旁白行尾注释（"text" # note）：填充 + 注释原样保留"""
    ex, tl = exporter
    (tl / 'edge1.rpy').write_text(
        'translate chinese e_1:\n\n'
        '    # "Night fell."\n'
        '    "Night fell." # fade in\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'Night fell.': '夜幕降临。'})
    out = (tl / 'edge1.rpy').read_text(encoding='utf-8')
    assert filled == 1
    assert '    "夜幕降临。" # fade in' in out


def test_fill_dialogue_tail_nested_parens(exporter):
    """旁白尾参括号体内嵌括号（at_transform=dissolve(0.5)）不得整行失配"""
    ex, tl = exporter
    (tl / 'edge2.rpy').write_text(
        'translate chinese e_2:\n\n'
        '    # "He waited."\n'
        '    "He waited." (at_transform=dissolve(0.5))\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'He waited.': '他等待着。'})
    out = (tl / 'edge2.rpy').read_text(encoding='utf-8')
    assert filled == 1
    assert '    "他等待着。" (at_transform=dissolve(0.5))' in out


def test_fill_dialogue_escaped_quote_with_tail(exporter):
    """文本内转义引号 + 尾参：提取/回写往返逐字节一致（尾参不被转义）"""
    ex, tl = exporter
    (tl / 'edge3.rpy').write_text(
        'translate chinese e_3:\n\n'
        '    # e "She said \\"hi\\"."\n'
        '    e "She said \\"hi\\"." (color="#8c8")\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'She said "hi".': '她说了"嗨"。'})
    out = (tl / 'edge3.rpy').read_text(encoding='utf-8')
    assert filled == 1
    assert '    e "她说了\\"嗨\\"。" (color="#8c8")' in out


def test_say_regex_units():
    """正则单元：非文本 say 变体不匹配；引号说话人不被旁白正则误吞"""
    from services.game_export import _SAY_CONTENT_RE, _SAY_NARRATION_RE
    # nvl clear 等无引号 say 变体：两正则均不匹配（不会把 clear 当文本）
    assert _SAY_CONTENT_RE.match('    nvl clear') is None
    assert _SAY_NARRATION_RE.match('    nvl clear') is None
    # 引号说话人行不得被旁白正则吞成文本=who（含带尾参形态）
    assert _SAY_NARRATION_RE.match('    "Janitor" "They left."') is None
    assert _SAY_NARRATION_RE.match(
        '    "Janitor" "They left." (color="#1")') is None
    # 引号说话人由 say 正则捕获：who 含引号、文本正确
    m = _SAY_CONTENT_RE.match('    "Janitor" "They left." (color="#1")')
    assert m and m.group(1) == '"Janitor"'
    assert m.group(3) == 'They left.'
    assert m.group(4) == ' (color="#1")'


# ---- 提取失败警告：库有译文但形态解析异常不得静默 ----

SAY_EXTRACT_MISS = '''translate chinese x_1:

    # nvl_d_unknown "Took you long enough." (color="#487269")
    nvl_d_unknown Took you long enough. (color="#487269")

translate chinese x_2:

    # e "Real original."
    e "Polluted original."

translate chinese x_3:

    # e "Not translated at all."
    e "Not translated at all."
'''


def test_fill_dialogue_extract_miss_warning(exporter):
    """注释锚点是权威原文：可解析错位直接纠正，不可解析才报警。

    内容行形态解析不出（如无引号台词）时记入提取失败清单；内容行
    虽被污染但结构可解析时按锚点重填，不再把可修复问题报成异常。
    锚点也不在库的正常未翻译不得误报。"""
    ex, tl = exporter
    (tl / 'miss.rpy').write_text(SAY_EXTRACT_MISS, encoding='utf-8')
    mapping = {'Took you long enough.': '你可算来了。',
               'Real original.': '真正的原文。'}
    filled = ex._fill_dialogue(tl, mapping)
    out = (tl / 'miss.rpy').read_text(encoding='utf-8')
    assert filled == 1
    assert 'e "真正的原文。"' in out
    assert ex._blocked == []
    miss_origs = [orig for orig, _ in ex._extract_miss]
    assert 'Took you long enough.' in miss_origs
    assert 'Real original.' not in miss_origs
    # 正常未翻译（锚点不在库）不得进清单
    assert 'Not translated at all.' not in miss_origs
    assert len(ex._extract_miss) == 1


def test_no_duplicate_comment_rewrite(exporter):
    """内容行无法解析的条目（nvl clear 等）注释行不得双写。

    旧代码注释行分支在内容行不匹配时掉到行透传分支，注释行被写
    两次——导出 tl 里「两个相同注释 + 内容行」的三行形态即此产物。"""
    ex, tl = exporter
    (tl / 'dup.rpy').write_text(
        'translate chinese d_1:\n\n'
        '    # nvl clear\n'
        '    nvl clear\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {})
    out = (tl / 'dup.rpy').read_text(encoding='utf-8')
    assert filled == 0
    assert out.count('# nvl clear') == 1
    assert out.count('\n    nvl clear') == 1


# ---- 多语句 translate 块（注释序列 + 语句序列位置配对） ----

MULTI_STMT_BLOCK = '''translate chinese m_1:

    # nvl clear
    # nvl_d "If someone looked at the town from a distance."
    nvl clear
    nvl_d "If someone looked at the town from a distance."

translate chinese m_2:

    # nvl clear
    # Mikko "So you did move out of the country, in the end."
    nvl clear
    Mikko "So you did move out of the country, in the end."
'''


def test_fill_dialogue_multi_statement_block(exporter):
    """多语句块：注释序列与语句序列位置一一配对，文本语句照常填充。

    Ren'Py SDK 对多语句 translate 块的排布是注释全部在前、语句全部
    在后（第 N 条注释对应第 N 条语句）。旧状态机只认「注释紧贴下一行」，
    这类块的文本条目全部漏填——游戏里显示原文。"""
    ex, tl = exporter
    (tl / 'multi.rpy').write_text(MULTI_STMT_BLOCK, encoding='utf-8')
    mapping = {
        'If someone looked at the town from a distance.': '假如有人从远处眺望小镇。',
        'So you did move out of the country, in the end.': '那么你最后还是搬出了这个国家。',
    }
    filled = ex._fill_dialogue(tl, mapping)
    out = (tl / 'multi.rpy').read_text(encoding='utf-8')
    assert filled == 2
    assert 'nvl_d "假如有人从远处眺望小镇。"' in out
    assert 'Mikko "那么你最后还是搬出了这个国家。"' in out
    # 语句序列结构保留（nvl clear 在前）
    assert '    nvl clear\n    nvl_d "假如' in out
    # 不再产生解析异常告警
    assert ex._extract_miss == []

    # 已填中文后再次重填：位置配对与内容均不变，也不得批量误报。
    first_out = out
    ex._fill_dialogue(tl, mapping)
    assert (tl / 'multi.rpy').read_text(encoding='utf-8') == first_out
    assert ex._extract_miss == []


def test_fill_dialogue_anchor_refill_idempotent_and_updates(exporter):
    """二次重填以注释锚点查库：同译文幂等，新译文覆盖旧中文。"""
    ex, tl = exporter
    speaker_original = 'Wait{w=.3}for me.'
    narration_original = 'The rain continued.'
    (tl / 'refill.rpy').write_text(
        'translate chinese start_refill:\n\n'
        f'    # Mc terrified "{speaker_original}" (color="#487269")\n'
        f'    Mc terrified "{speaker_original}" (color="#487269")\n\n'
        'translate chinese start_refill_narration:\n\n'
        f'    # "{narration_original}"\n'
        f'    "{narration_original}"\n', encoding='utf-8')
    old_mapping = {
        speaker_original: '等我{w=.3}一下。',
        narration_original: '雨还在下。',
    }
    assert ex._fill_dialogue(tl, old_mapping) == 2
    first_out = (tl / 'refill.rpy').read_text(encoding='utf-8')
    assert 'Mc terrified "等我{w=.3}一下。" (color="#487269")' in first_out
    assert '"雨还在下。"' in first_out
    assert ex._extract_miss == []

    ex._fill_dialogue(tl, old_mapping)
    assert (tl / 'refill.rpy').read_text(encoding='utf-8') == first_out
    assert ex._extract_miss == []

    new_mapping = {
        speaker_original: '等我{w=.3}一会儿。',
        narration_original: '雨仍旧下个不停。',
    }
    ex._fill_dialogue(tl, new_mapping)
    updated = (tl / 'refill.rpy').read_text(encoding='utf-8')
    assert 'Mc terrified "等我{w=.3}一会儿。" (color="#487269")' in updated
    assert '"雨仍旧下个不停。"' in updated
    assert '等我{w=.3}一下' not in updated
    assert '"雨还在下。"' not in updated
    assert ex._extract_miss == []


def test_fill_dialogue_anchor_miss_falls_back_to_statement(exporter):
    """锚点不在库时保留语句文本回退；可解析条目不产生误报。"""
    ex, tl = exporter
    (tl / 'fallback.rpy').write_text(
        'translate chinese start_fallback:\n\n'
        '    # e "Comment not in dictionary."\n'
        '    e "Statement original."\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'Statement original.': '语句原文译文。'})
    assert filled == 1
    assert 'e "语句原文译文。"' in (tl / 'fallback.rpy').read_text(encoding='utf-8')
    assert ex._extract_miss == []


def test_fill_dialogue_mismatched_comment_count_uses_statement(exporter):
    """历史重复注释使位置配对不可靠时，禁用锚点覆盖以防张冠李戴。"""
    ex, tl = exporter
    (tl / 'mismatch.rpy').write_text(
        'translate chinese start_mismatch:\n\n'
        '    # e "A"\n'
        '    # e "A"\n'
        '    # e "B"\n'
        '    e "A"\n'
        '    e "B"\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'A': '甲', 'B': '乙'})
    out = (tl / 'mismatch.rpy').read_text(encoding='utf-8')
    assert filled == 2
    assert out.count('e "甲"') == 1
    assert out.count('e "乙"') == 1
    assert ex._extract_miss == []


def test_fill_dialogue_equal_count_misordered_comments_prefer_statement(exporter):
    """数量相等但注释乱序时，可识别的语句原文优先于位置锚点。"""
    ex, tl = exporter
    (tl / 'misordered.rpy').write_text(
        'translate chinese start_misordered:\n\n'
        '    # e "A"\n'
        '    # e "B"\n'
        '    e "B"\n'
        '    e "A"\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'A': '甲', 'B': '乙'})
    lines = (tl / 'misordered.rpy').read_text(encoding='utf-8').splitlines()
    assert filled == 2
    assert lines[-2:] == ['    e "乙"', '    e "甲"']
    assert ex._extract_miss == []

    # 二次重填通过当前译文反查原文，也不能按乱序注释把两句换回去。
    ex._fill_dialogue(tl, {'A': '甲', 'B': '乙'})
    lines = (tl / 'misordered.rpy').read_text(encoding='utf-8').splitlines()
    assert lines[-2:] == ['    e "乙"', '    e "甲"']
    assert ex._extract_miss == []

    # 库译文更新后旧译文无法反查：多台词乱序块宁可保留旧行并报警，
    # 也不能退回位置锚点把两句交换。
    ex._fill_dialogue(tl, {'A': '新甲', 'B': '新乙'})
    lines = (tl / 'misordered.rpy').read_text(encoding='utf-8').splitlines()
    assert lines[-2:] == ['    e "乙"', '    e "甲"']
    assert len(ex._extract_miss) == 2


def test_ambiguous_original_translation_collision_skipped(exporter):
    """语句同时是另一原文及其译文时，多台词块不得猜锚点身份。"""
    ex, tl = exporter
    (tl / 'collision.rpy').write_text(
        'translate chinese start_collision:\n\n'
        '    # e "A"\n'
        '    # e "B"\n'
        '    e "B"\n'
        '    e "A"\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'A': 'B', 'B': '乙'})
    lines = (tl / 'collision.rpy').read_text(encoding='utf-8').splitlines()
    assert filled == 1
    assert lines[-2:] == ['    e "B"', '    e "B"']
    assert len(ex._extract_miss) == 1


def test_ambiguous_original_translation_collision_skipped(exporter):
    """语句同时是另一原文及其译文时，多台词块不得猜锚点身份。"""
    ex, tl = exporter
    (tl / 'collision.rpy').write_text(
        'translate chinese start_collision:\n\n'
        '    # e "A"\n'
        '    # e "B"\n'
        '    e "B"\n'
        '    e "A"\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'A': 'B', 'B': '乙'})
    lines = (tl / 'collision.rpy').read_text(encoding='utf-8').splitlines()
    assert filled == 1
    assert lines[-2:] == ['    e "B"', '    e "B"']
    assert len(ex._extract_miss) == 1


def test_duplicate_translation_origin_is_explicitly_ambiguous(exporter):
    """重复译文的反查歧义不得退回原文键 X 并写入 X 的译文。"""
    ex, tl = exporter
    (tl / 'duplicate_origin.rpy').write_text(
        'translate chinese start_duplicate:\n\n'
        '    # e "A"\n'
        '    # e "D"\n'
        '    e "X"\n'
        '    e "X"\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'A': 'X', 'D': 'X', 'X': 'Z'})
    lines = (tl / 'duplicate_origin.rpy').read_text(encoding='utf-8').splitlines()
    assert filled == 0
    assert lines[-2:] == ['    e "X"', '    e "X"']
    assert len(ex._extract_miss) == 2


def test_untranslated_original_blocks_reverse_collision(exporter):
    """完整原文集合包含未译 B，B 不得因 A→B 被误认成 A。"""
    ex, tl = exporter
    ex._identity_index = {
        'originals': {'A', 'B'},
        'translations': {'A': 'B'},
        'origins': {'B': {'A'}},
    }
    (tl / 'untranslated_collision.rpy').write_text(
        'translate chinese start_untranslated:\n\n'
        '    # e "B"\n'
        '    e "B"\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {'A': 'B'})
    out = (tl / 'untranslated_collision.rpy').read_text(encoding='utf-8')
    assert filled == 0
    assert 'e "B"' in out
    # B 是正常未翻译原文，不写入也不误报为提取异常。
    assert ex._extract_miss == []


def test_build_translation_dict_identity_excludes_tflag_aliases():
    """真实译文索引在 !t 别名注入前建立，别名不产生假歧义。"""
    original = 'A [name]'
    pairs = [(original, 'X'), ('X', 'Z')]

    class DB:
        def iter_translated_pairs(self):
            return pairs

        def get_characters(self):
            return []

        def get_glossary(self):
            return {}

        def get_all_dialogues(self):
            return [{'original_text': original}, {'original_text': 'X'}]

        def get_all_ui_texts(self):
            return []

    ex = object.__new__(GameExporter)
    ex.db = DB()
    mapping = ex.build_translation_dict()
    assert 'A [name!t]' in mapping
    assert ex._identity_index['origins']['X'] == {original}


def test_escaped_anchor_translation_wins_over_other_original(exporter):
    """单台词块比较转义后的锚点译文，避免 100%% 被认作另一原文。"""
    ex, tl = exporter
    (tl / 'escaped_collision.rpy').write_text(
        'translate chinese start_a:\n\n'
        '    # e "A"\n'
        '    e "100%%"\n\n'
        'translate chinese start_percent:\n\n'
        '    # e "100%%"\n'
        '    e "100%%"\n', encoding='utf-8')
    ex._fill_dialogue(tl, {'A': '100%', '100%%': 'percent'})
    lines = (tl / 'escaped_collision.rpy').read_text(encoding='utf-8').splitlines()
    statements = [line for line in lines if line.strip().startswith('e "')]
    assert statements == ['    e "100%%"', '    e "percent"']


def test_fill_dialogue_unmapped_translation_preserves_manual(exporter):
    """普通导出不得把未入库的人工译文替换成英文；blank 必须定向处理。"""
    ex, tl = exporter
    (tl / 'manual.rpy').write_text(
        'translate chinese start_manual:\n\n'
        '    # e "Original."\n'
        '    e "既有人工译文。"\n', encoding='utf-8')
    filled = ex._fill_dialogue(tl, {})
    out = (tl / 'manual.rpy').read_text(encoding='utf-8')
    assert filled == 0
    assert 'e "既有人工译文。"' in out
    assert ex._extract_miss == []


# ---- !t 值通道键对齐：old 补 !t 后与库 key（源码形态）错位 ----

TFLAG_STRINGS = '''translate chinese strings:

    # game/s.rpy:1
    old "Go to the pool with [devon_name!t]"
    new "Go to the pool with [devon_name]"
'''


def test_fill_strings_tflag_key_alignment(exporter):
    """!t 值通道键对齐：_sweep_ttag 给 old 补 !t（对齐运行时查找键）后，
    库 key 仍是源码形态（无 !t）——查库须命中；回填补 !t 让插值值
    也过 strings 表（值通道翻译）。

    断链症状：库有译文、old/new 均留英文，游戏内显示原文。"""
    ex, tl = exporter
    (tl / 'tflag.rpy').write_text(TFLAG_STRINGS, encoding='utf-8')
    mapping = {'Go to the pool with [devon_name]': '和[devon_name]一起去泳池。'}
    filled = ex._fill_strings(tl, mapping)
    out = (tl / 'tflag.rpy').read_text(encoding='utf-8')
    assert filled == 1
    assert ex._blocked == []
    assert 'new "和[devon_name!t]一起去泳池。"' in out


def test_check_pair_ignores_tflag_inside_tag_argument():
    """重导入导出包时，{a=[url!t]} 与源码形态 {a=[url]} 是同一标签。

    导出器会给标签参数里的插值补 !t；若标签集合不做同样归一，未译的
    英文回填会被误报为「丢失旧标签 + 新增标签」。
    """
    from markup_check import check_pair
    original = ('More details can be found in the '
                '{a=[url!t]}documentation{/a}.')
    translation = ('More details can be found in the '
                   '{a=[url]}documentation{/a}.')
    assert check_pair(original, translation) == []


# ---- strip_tflag 只动插值旗标，不动字面标点 ----

def test_strip_tflag_keeps_literal_punct():
    """fallback 键归一不得吞字面标点：'Really!' 剥成 'Really' 会张冠
    李戴查到另一条的译文写错位置"""
    from markup_check import strip_tflag
    assert strip_tflag('Really!') == 'Really!'
    assert strip_tflag('Wow!!') == 'Wow!!'
    assert strip_tflag('Take [x!t]!') == 'Take [x]!'
    assert strip_tflag('Go with [devon_name!t]') == 'Go with [devon_name]'
    assert strip_tflag('devon_name!t') == 'devon_name'
    assert strip_tflag('Really') == 'Really'


def test_strip_tflag_nested_and_dict_key():
    """嵌套/下标/字典键插值的最外层 !t 必须剥掉（与 add_tflag 栈式对称），
    否则 check_pair 对正确译文报「丢失+新增插值」双重误报拦回英文"""
    from markup_check import strip_tflag, add_tflag, check_pair
    o = add_tflag('Hi [d[_return][0]] and [names[0]]')
    assert strip_tflag(o) == 'Hi [d[_return][0]] and [names[0]]'
    assert strip_tflag(add_tflag('[mc.stats["str"]]')) == '[mc.stats["str"]]'
    # 正确译文（源码形态插值）不得被拦
    assert check_pair(o, '你好 [d[_return][0]] 和 [names[0]]') == []


def test_fill_strings_fallback_skips_bracketless(exporter):
    """兜底查找只对含 [ 的 old 做键归一——无括号原文 'Oh!t' 若被剥成
    'Oh' 会查到另一条的译文张冠李戴"""
    ex, tl = exporter
    (tl / 'nb.rpy').write_text(
        'translate chinese strings:\n\n'
        '    old "Oh!t"\n'
        '    new "Oh!t"\n', encoding='utf-8')
    mapping = {'Oh': '哦（另一条）', 'Oh!t': '哦！'}
    filled = ex._fill_strings(tl, mapping)
    out = (tl / 'nb.rpy').read_text(encoding='utf-8')
    assert filled == 1
    assert 'new "哦！"' in out
    assert '另一条' not in out
