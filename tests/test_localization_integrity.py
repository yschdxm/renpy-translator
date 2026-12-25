"""全量扫描所有翻译包中机器消费的字段，不限制自然语言的词序。"""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def catalogs(folder):
    paths = sorted((ROOT / folder).glob('*.json'))
    assert len(paths) == 40
    for path in paths:
        yield path.stem, json.loads(path.read_text(encoding='utf8'))


def test_prompt_protocol_literals_survive_localization():
    required = {
        'name_advice.batch': ('kind proper review dismiss candidates set_identity_group '
                              'character_id add_alias mark_distinct speaker_only allowed_actions'),
        'screener.refine_system': 'file:line fstring',
        'screener.anchor_section': 'file:line',
    }
    errors = []
    for locale, templates in catalogs('src/prompt_templates'):
        for key, words in required.items():
            for word in words.split():
                if not re.search(r'(?<![a-zA-Z0-9_])' + re.escape(word) + r'(?![a-zA-Z0-9_])',
                                 templates[key]['default_text']):
                    errors.append((locale, key, word))
    assert not errors, errors[:10]


def test_interface_literals_and_spurious_content():
    defects = []
    for locale, messages in catalogs('web/src/i18n/locales'):
        for key, value in messages.items():
            if re.search('⁇|�|youtube|mediawiki|wikipedia|facebook|instagram|<ref', value, re.I):
                defects.append((locale, key))
            for token in ('RTL', 'LTR', 'MCP', 'Bearer', 'app.db', '--header', 'max_tokens'):
                if token in key and token not in value:
                    defects.append((locale, key, token))
    assert not defects, defects[:10]


def test_destructive_label_explicitly_says_clear():
    # 这三个译文曾把“清空详情”误译成名词“详情”或“详情为空”。
    messages = dict(catalogs('web/src/i18n/locales'))
    for locale, verb in [('ja', '消去'), ('de', 'löschen'), ('th', 'ล้าง')]:
        assert verb in messages[locale]['清空详情']
        assert verb in messages[locale]['清空本地 AI 调用详情？']


def test_opposite_controls_have_distinct_labels():
    pairs = [
        ('导入 JSON', '导出 JSON'), ('已导入', '已导出'), ('导入译文…', '导出译文…'),
        ('全部开启保留原名…', '全部关闭保留原名…'), ('未关联', '已关联'),
        ('导入翻译文本', '导出翻译文本'), ('原文', '译文'), ('已翻译', '未翻译'),
        ('清空', '取消'), ('本批完成后停止', '立即中止'),
    ]
    conflicts = [(locale, a, b) for locale, messages in catalogs('web/src/i18n/locales')
                 for a, b in pairs if messages[a].strip() == messages[b].strip()]
    assert not conflicts, conflicts


def test_unrelated_text_does_not_replace_control_labels():
    for locale, messages in catalogs('web/src/i18n/locales'):
        if locale == 'cs':
            assert not any('V roce 2013' in value for value in messages.values())
        if locale == 'de':
            assert not any('Die Kommission' in value for value in messages.values())


def test_scene_summary_keeps_input_field_names_and_length_range():
    fields = ('id', 'labels', 'first', 'speakers', 'lines', 'file', 'title', 'summary')
    errors = []
    for locale, templates in catalogs('src/prompt_templates'):
        text = templates['scene.summary']['default_text']
        for field in fields:
            if not re.search(r'(?<![a-zA-Z0-9_])' + field + r'(?![a-zA-Z0-9_])', text):
                errors.append((locale, field))
        if '⁇' in text or '�' in text:
            errors.append((locale, 'invalid range'))
    assert not errors, errors


def test_readme_uses_localized_tray_commands_and_badges():
    labels = json.loads((ROOT / 'src/startup_messages.json').read_text('utf8'))
    for locale, messages in labels.items():
        if locale == 'zh-Hans':
            continue
        readme = (ROOT / 'docs' / locale / 'README.md').read_text('utf8')
        for key in ['open', 'browser', 'quit']:
            assert messages[key] in readme, (locale, key)
        assert 'label=%E7%89%88%E6%9C%AC' not in readme, locale

def test_translated_term_and_position_prompts_use_actual_schema_fields():
    for code, prompts in catalogs('src/prompt_templates'):
        terms = prompts['dialogue.batch_user']['default_text']
        for field in ('en_term', 'cn_term'):
            assert re.search(r'\b' + field + r'\b', terms, re.ASCII), (code, field)
        assert 'ordinary_spans' in prompts['name_review.positions']['default_text'], code


def test_all_translated_selection_counts_can_be_interpolated():
    for code, messages in catalogs('web/src/i18n/locales'):
        for key in ('已选 {count} 人（跨页）', '已选 {count} 条（跨页）'):
            assert messages[key].count('{count}') == 1, (code, key)


def test_localized_defaults_preserve_port_tool_count_and_help_chapter():
    # 译文曾逐行错位，把端口号换成了角色选择说明。允许各文字系统的十进制数字。
    for code, messages in catalogs('web/src/i18n/locales'):
        for key, value in [('，默认 7861。设置页会显示实际地址并支持一键复制。', 7861),
                           ('：30 个高层工具，按工作流设计（', 30),
                           ('，详见说明书第 16 章。', 16)]:
            assert value in map(int, re.findall(r'\d+', messages[key])), (code, key)
