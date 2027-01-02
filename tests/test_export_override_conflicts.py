# -*- coding: utf-8 -*-
"""导出字典：术语表/人名表兜底注入不得覆盖已译条目

背景：术语表/人名表在 build_translation_dict 里于库内译文之后灌入，
同名时无条件覆盖——用户在翻译界面改了条目译文，导出包仍是术语表
的旧值（窗口标题栏等整串等于术语的条目最先暴露）。术语表定位是
提示词参考 + 导出兜底，条目译文才是权威来源；同名且译名不同记为
冲突，由导出前校验与导出日志报告。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from database import ProjectDatabase            # noqa: E402
from services.game_export import (GameExporter, iter_override_conflicts,   # noqa: E402
                                  scan_override_conflicts)

TITLE = "Temptation's Ballad"


class _Logger:
    def error(self, *args, **kwargs):
        pass


def _db(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'project.db'))
    db.connect()
    return db


def _exporter(db):
    return GameExporter(project_manager=None, db=db, logger=_Logger())


def test_glossary_does_not_override_translated_entry(tmp_path):
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.add_glossary_term(TITLE, '旧译名', term_type='other', source='ai')

    assert _exporter(db).build_translation_dict()[TITLE] == '诱惑之'


def test_character_name_does_not_override_translated_entry(tmp_path):
    db = _db(tmp_path)
    db.insert_dialogues([{'original_text': 'Stephanie',
                          'translated_text': '斯蒂芬妮', 'is_translated': True}])
    db.insert_characters([{'variable': 'stephanie', 'display_name': 'Stephanie',
                           'cn_name': '史蒂芬妮'}])

    assert _exporter(db).build_translation_dict()['Stephanie'] == '斯蒂芬妮'


def test_conflict_is_recorded(tmp_path):
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.add_glossary_term(TITLE, '旧译名', term_type='other', source='ai')

    exporter = _exporter(db)
    exporter.build_translation_dict()

    assert exporter._override_conflicts == [{
        'kind': 'glossary', 'label': '术语表', 'original': TITLE,
        'entry': '诱惑之', 'injected': '旧译名',
        'variable': '', 'term_type': 'other', 'source': 'ai',
    }]


def test_glossary_fills_untranslated_entry(tmp_path):
    """兜底保留：条目未翻译时术语值照常注入，且不算冲突"""
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '',
                         'is_translated': False}])
    db.add_glossary_term(TITLE, '术语译名', term_type='other', source='ai')

    exporter = _exporter(db)

    assert exporter.build_translation_dict()[TITLE] == '术语译名'
    assert exporter._override_conflicts == []


def test_glossary_fills_key_absent_from_entries(tmp_path):
    db = _db(tmp_path)
    db.add_glossary_term('Living Room', '客厅', term_type='other', source='ai')

    assert _exporter(db).build_translation_dict()['Living Room'] == '客厅'


def test_same_value_is_not_a_conflict(tmp_path):
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.add_glossary_term(TITLE, '诱惑之', term_type='other', source='manual')

    exporter = _exporter(db)
    exporter.build_translation_dict()

    assert exporter._override_conflicts == []


def test_glossary_still_overrides_name_injection(tmp_path):
    """注入之间的先后沿用旧语义：库内无此条目时术语覆盖人名"""
    db = _db(tmp_path)
    db.insert_characters([{'variable': 'x', 'display_name': 'X', 'cn_name': '甲'}])
    db.add_glossary_term('X', '乙', term_type='other', source='ai')

    assert _exporter(db).build_translation_dict()['X'] == '乙'


def test_fill_strings_writes_entry_translation(tmp_path):
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.add_glossary_term(TITLE, '旧译名', term_type='other', source='ai')
    tl = tmp_path / 'tl'
    tl.mkdir()
    (tl / 'options.rpy').write_text(
        'translate chinese strings:\n\n'
        f'    old "{TITLE}"\n'
        f'    new "{TITLE}"\n', encoding='utf-8')

    exporter = _exporter(db)
    filled = exporter._fill_strings(tl, exporter.build_translation_dict())

    written = (tl / 'options.rpy').read_text(encoding='utf-8')
    assert filled == 1
    assert 'new "诱惑之"' in written
    assert '旧译名' not in written


def test_scan_counts_conflicts(tmp_path):
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.insert_dialogues([{'original_text': 'Stephanie',
                          'translated_text': '斯蒂芬妮', 'is_translated': True}])
    db.add_glossary_term(TITLE, '旧译名', term_type='other', source='ai')
    db.add_glossary_term('一致词', '一致译名', term_type='other', source='ai')
    db.insert_characters([{'variable': 'stephanie', 'display_name': 'Stephanie',
                           'cn_name': '史蒂芬妮'}])

    result = scan_override_conflicts(db)

    assert result['count'] == 2
    assert [s['kind'] for s in result['samples']] == ['name', 'glossary']
    assert result['samples'][1] == {
        'kind': 'glossary', 'label': '术语表', 'original': TITLE,
        'entry': '诱惑之', 'injected': '旧译名',
        'variable': '', 'term_type': 'other', 'source': 'ai',
        'entry_kind': 'ui', 'entry_id': 1,
    }


def test_scan_samples_are_capped(tmp_path):
    db = _db(tmp_path)
    for i in range(3):
        db.insert_ui_texts([{'original_text': f'词{i}', 'translated_text': f'条目{i}',
                             'is_translated': True}])
        db.add_glossary_term(f'词{i}', f'术语{i}', term_type='other', source='ai')

    result = scan_override_conflicts(db, sample_limit=2)

    assert result['count'] == 3
    assert len(result['samples']) == 2


def test_scan_matches_export_conflicts(tmp_path):
    """导出前校验与导出报告必须同源：同一份库给出同一份冲突清单"""
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.add_glossary_term(TITLE, '旧译名', term_type='other', source='ai')

    exporter = _exporter(db)
    exporter.build_translation_dict()

    assert exporter._override_conflicts == list(iter_override_conflicts(db))


def test_report_logs_and_clears(tmp_path):
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.add_glossary_term(TITLE, '旧译名', term_type='other', source='ai')
    exporter = _exporter(db)
    exporter.build_translation_dict()
    logs = []

    exporter._report_override_conflicts(logs.append)

    assert exporter._override_conflicts == []
    assert any(TITLE in m and '诱惑之' in m and '旧译名' in m for m in logs)
    logs.clear()
    exporter._report_override_conflicts(logs.append)
    assert logs == []


async def test_heal_refill_reports_override_conflicts(tmp_path):
    """自愈重填路径同样必须报告同名冲突，不能静默落进最终包"""
    from services.export_healer import ExportHealer
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.add_glossary_term(TITLE, '旧译名', term_type='other', source='ai')
    tl_file = tmp_path / 'game/tl/chinese/options.rpy'
    tl_file.parent.mkdir(parents=True)
    tl_file.write_text(
        'translate chinese strings:\n\n'
        f'    old "{TITLE}"\n'
        f'    new "{TITLE}"\n', encoding='utf-8')
    exporter = _exporter(db)
    healer = ExportHealer.__new__(ExportHealer)
    healer.db = db
    healer.exporter = exporter
    healer._cancel_check = None
    healer._ai_fix = lambda *args: ('fix', '诱惑之')
    logs = []
    errors = [{'file': 'game/tl/chinese/options.rpy', 'line': 4,
               'msg': 'synthetic error'}]

    assert await healer._heal_translations(errors, tmp_path, logs.append)

    assert exporter._override_conflicts == []
    assert any(TITLE in m and '旧译名' in m for m in logs)


async def test_export_info_reports_override_conflicts(tmp_path):
    """导出前校验：导出页信息接口必须带同名冲突统计"""
    from types import SimpleNamespace
    from server.api.export import export_info
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.add_glossary_term(TITLE, '旧译名', term_type='other', source='ai')

    async def db_call(fn, *args):
        return fn(*args)

    async def run_sync(fn, *args):
        return fn(*args)

    state = SimpleNamespace(
        db=db, db_call=db_call, run_sync=run_sync, root=str(tmp_path),
        current_project='p',
        project_manager=SimpleNamespace(project_dir=lambda name: tmp_path))

    info = await export_info(state)

    assert info['override_conflicts']['count'] == 1
    assert info['override_conflicts']['samples'][0]['original'] == TITLE
    # 没有游戏脚本时内嵌按钮不可用（界面据此置灰该选项）
    assert info['language_inline_available'] is False


async def test_conflict_list_endpoint_returns_full_list(tmp_path):
    """逐条修订对话框读完整清单：超过样例上限的冲突也要返回，每条带定位字段"""
    from types import SimpleNamespace
    from server.api.export import list_conflicts
    db = _db(tmp_path)
    for i in range(25):
        db.insert_ui_texts([{'original_text': f'词{i}',
                             'translated_text': f'条目{i}', 'is_translated': True}])
        db.add_glossary_term(f'词{i}', f'术语{i}', term_type='other', source='ai')

    async def db_call(fn, *args):
        return fn(*args)

    state = SimpleNamespace(
        db=db, db_call=db_call, run_sync=db_call, root=str(tmp_path), current_project='p',
        translator=None, project_manager=SimpleNamespace(project_dir=lambda name: tmp_path))

    result = await list_conflicts(state)

    assert result['model_revision'] == ''
    assert len(result['rows']) == 25
    assert set(result['rows'][0]) == {
        'kind', 'label', 'original', 'entry', 'injected',
        'variable', 'term_type', 'source', 'entry_kind', 'entry_id', 'revision'}
    assert len(result['rows'][0]['revision']) == 64 and result['project'] == 'p'
    assert (result['rows'][0]['entry_kind'], result['rows'][0]['entry_id']) == ('ui', 1)
    # 导出页告警仍只带前 20 条样例
    assert scan_override_conflicts(db)['count'] == 25
    assert len(scan_override_conflicts(db)['samples']) == 20


def test_glossary_conflict_carries_term_details(tmp_path):
    db = _db(tmp_path)
    db.insert_ui_texts([{'original_text': TITLE, 'translated_text': '诱惑之',
                         'is_translated': True}])
    db.add_glossary_term(TITLE, '旧译名', term_type='ui', source='ai')

    exporter = _exporter(db)
    exporter.build_translation_dict()

    assert exporter._override_conflicts == [{
        'kind': 'glossary', 'label': '术语表', 'original': TITLE,
        'entry': '诱惑之', 'injected': '旧译名',
        'variable': '', 'term_type': 'ui', 'source': 'ai',
    }]


def test_name_conflict_carries_variable(tmp_path):
    db = _db(tmp_path)
    db.insert_dialogues([{'original_text': 'Stephanie',
                          'translated_text': '斯蒂芬妮', 'is_translated': True}])
    db.insert_characters([{'variable': 'stephanie', 'display_name': 'Stephanie',
                           'cn_name': '史蒂芬妮'}])

    exporter = _exporter(db)
    exporter.build_translation_dict()

    assert exporter._override_conflicts[0]['variable'] == 'stephanie'


def test_scan_points_to_effective_entry(tmp_path):
    db = _db(tmp_path)
    db.insert_ui_texts([
        {'original_text': TITLE, 'translated_text': '旧行', 'is_translated': True},
        {'original_text': TITLE, 'translated_text': '诱惑之', 'is_translated': True},
    ])
    db.add_glossary_term(TITLE, '旧译名', term_type='other', source='ai')

    sample = scan_override_conflicts(db)['samples'][0]

    assert (sample['entry_kind'], sample['entry_id']) == ('ui', 2)
    assert sample['entry'] == '诱惑之'


def test_scan_points_to_dialogue_entry(tmp_path):
    db = _db(tmp_path)
    db.insert_dialogues([{'original_text': 'Stephanie',
                          'translated_text': '斯蒂芬妮', 'is_translated': True}])
    db.insert_characters([{'variable': 'stephanie', 'display_name': 'Stephanie',
                           'cn_name': '史蒂芬妮'}])

    sample = scan_override_conflicts(db)['samples'][0]

    assert (sample['entry_kind'], sample['entry_id']) == ('dialogue', 1)
