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
