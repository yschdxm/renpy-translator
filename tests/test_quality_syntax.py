"""使用合成文本、临时 SQLite 和模拟模型验证检查结果与导出内容。"""
from datetime import date
from unittest.mock import Mock

import pytest

import markup_check
from db import ProjectDatabase
from services.export_healer import ExportHealer
from services.game_export import GameExporter, escape_translation
from services.name_translation import NameTranslationService
from services.translation_quality import check, has_name_note, safety_problems
from translator import AITranslator, TranslationConfig


def _fill(tmp_path, source, target, *, blocked=False):
    path = tmp_path / 'ui.rpy'
    path.write_text(f'translate chinese strings:\n    old "{source}"\n    new ""\n', encoding='utf8')
    exporter = GameExporter(None, None, Mock())
    assert exporter._fill_strings(tmp_path, {source: target}) == int(not blocked)
    assert bool(exporter._blocked) == blocked
    line = path.read_text(encoding='utf8').splitlines()[2]
    assert line.startswith('    new "') and line.endswith('"')
    return line[9:-1]


def test_calendar_reordering_and_python_argument_order(tmp_path):
    source, target = 'Date %a %d %b', '日期 %d %b %a'
    assert not safety_problems(source, target)
    assert not check('ui', source, target)
    assert date(2026, 1, 2).strftime(_fill(tmp_path, source, target)) == date(2026, 1, 2).strftime(target)
    assert check('ui', '%Y-%m-%d', '日期 %d') == ['format']
    assert not safety_problems('%Y-%m-%d', '日期 %d')
    assert safety_problems('%s %d', '%d %s')


@pytest.mark.parametrize('field', ['1%dHP', '1%02dHP', '% d', '% 5d', '%+5dHP',
                                   '1%dms', '1%02dms', '2%.1fkg', '3%ds', '1%dpx'])
def test_numeric_field_survives_final_write(tmp_path, field):
    source, target = 'Slot ' + field, '槽位 ' + field
    assert safety_problems(source, '槽位')
    assert not check('ui', source, target)
    assert _fill(tmp_path, source, target) % 3 == target % 3


@pytest.mark.parametrize('literal', ['100%ready', '10%+5HP', '100% complete', '50% off', '40% done',
                                     '20%dmg', '100%exp', '15%EXP', '50% FREE', '100%done', '50%discount', '20%damage'])
def test_percentage_is_literal(literal):
    assert not check('ui', literal, '进度 50%')
    assert escape_translation(literal, 'string') % {} == literal


def test_dose_and_damage_use_distinct_percent_semantics(tmp_path):
    source, target = 'Dose 1%dmg + 20%dmg', '剂量 1%dmg + 20%dmg'
    assert safety_problems(source, '剂量 10mg + 20%dmg')
    assert not check('ui', source, target)
    assert _fill(tmp_path, source, target) % 3 == '剂量 13mg + 20%dmg'
    assert escape_translation('Weight: 25%dmg', 'string') % 4 == 'Weight: 254mg'
    assert escape_translation('Bonus 20%dmg', 'string') % {} == 'Bonus 20%dmg'


def test_zero_flag_with_variable_width(tmp_path):
    assert _fill(tmp_path, 'Slot 1%0*dHP', '槽位 1%0*dHP') % (3, 7) == '槽位 1007HP'


@pytest.mark.parametrize('target', ['得分 [n:.0%]', '丢失变量'])
def test_interpolation_percent_in_normal_and_restored_output(tmp_path, target):
    source = 'Score [n:.0%]'
    rejected = '[' not in target
    result = _fill(tmp_path, source, target, blocked=rejected)
    assert result == (source if rejected else target)
    assert format(0.5, result.split(':')[1][:-1]) == '50%'
    for mode in ('say', 'string'):
        assert escape_translation('50% [v[0]:.1%]', mode) == '50%% [v[0]:.1%]'
        assert escape_translation('[[50%]', mode) == '[[50%%]'


@pytest.mark.parametrize('empty', ['[]', '[ ]', '[\t]'])
def test_new_empty_interpolation_is_blocked(tmp_path, empty):
    assert markup_check.check_pair('Play', '玩' + empty)
    assert 'markup' in check('ui', 'Play', '玩' + empty)
    assert _fill(tmp_path, 'Play', '玩' + empty, blocked=True) == 'Play'
    assert not safety_problems('Play', '玩[[]')
    assert not safety_problems('Old []', '旧 []')
    assert safety_problems('Old []', '旧 [] []')


@pytest.mark.parametrize('source', ['Save %(slot)s', 'Save %s', 'Save %d'])
@pytest.mark.parametrize('extra', ['%Q', '%Y'])
def test_added_non_python_directive_is_blocked(tmp_path, source, extra):
    target = source.replace('Save', '存档') + ' ' + extra
    assert safety_problems(source, target)
    assert check('ui', source, target) == ['format']
    assert _fill(tmp_path, source, target, blocked=True) == source


@pytest.mark.parametrize('tag,value', [('a', 'jump:go'), ('alpha', '0.5'), ('outlinecolor', '#fff'),
                                       ('cps', '10'), ('rt', '')])
def test_paired_tag_order(tmp_path, tag, value):
    begin = '{' + tag + ('=' + value if value else '') + '}'
    end = '{/' + tag + '}'
    source, bad = begin + 'Go' + end, end + '走' + begin
    assert safety_problems(source, bad)
    assert _fill(tmp_path, source, bad, blocked=True) == source
    assert not safety_problems(source, begin + '走' + end)
    assert not safety_problems('Go{w}{p}', '走{w}{p}')


@pytest.mark.parametrize('source,bad', [
    ('[hero] (Text)', '[hero]（这是变量，保持不变）'),
    ('[hero] (Text)', '[hero]（这是变量，不需要翻译）'),
    ('[hero] (Text)', '[hero]（这是变量不需要翻译）'),
    ('[hero] (Text)', '[hero]（這是變數不需要翻譯）'),
    ('[hero] (Text)', '[hero]（這是變數，不需要翻譯）'),
    ('[hero] (Text)', '[hero]（這是變量，不需要翻譯）'),
    ('[hero] (Text)', '[hero] (variable, not translated)'),
    ('Agent %(id)s', '特工 %(other)s'),
    ('Agent %d', '特工'),
])
async def test_generated_name_rejected_before_save(tmp_path, monkeypatch, source, bad):
    if '[hero]' in source:
        assert has_name_note(source, bad)
        assert not has_name_note(source, '[hero]（短信）')
        assert not has_name_note(bad, bad)
    monkeypatch.setattr('translator.LLMClient', Mock())
    model = AITranslator(TranslationConfig(api_base='http://127.0.0.1:1/v1'))
    call = Mock(return_value=bad)
    monkeypatch.setattr(model, '_call_api', call)
    assert model.translate_name(source) == ''
    call.assert_called_once()

    db = ProjectDatabase(tmp_path / 'names.db')
    db.connect()
    fake = Mock()
    fake.translate_name.return_value = bad
    service = NameTranslationService(db, fake, None, Mock(), max_context_k=8)
    try:
        db.insert_characters([dict(variable='a', display_name=source, cn_name='人工译名')])
        assert not await service.translate_and_analyze(source, 'a', 'name')
        fake.translate_name.assert_called_once()
        assert db.get_characters()[0]['cn_name'] == '人工译名'
        fake.translate_name.return_value = source.replace('Agent', '特工').replace('(Text)', '（短信）')
        assert await service.translate_and_analyze(source, 'a', 'name')
        assert db.get_characters()[0]['cn_name'] == fake.translate_name.return_value
    finally:
        service.close()
        db.close()


@pytest.fixture
def healing_rounds(tmp_path):
    db = ProjectDatabase(tmp_path / 'rounds.db')
    db.connect()
    try:
        pairs = [('Slot %d', '人工 %d'), ('Play', '旧译文'), ('Quit', '退出')]
        db.insert_ui_texts([dict(file_path='game/ui.rpy', line_number=i, label='', original_text=src,
                                 translated_text=dst, is_translated=1, tl_language='chinese')
                            for i, (src, dst) in enumerate(pairs, 1)])
        rel = 'game/tl/chinese/ui.rpy'
        path = tmp_path / rel
        path.parent.mkdir(parents=True)
        path.write_text('translate chinese strings:\n' + ''.join(
            f'    old "{src}"\n    new "{dst}"\n' for src, dst in pairs), encoding='utf8')
        exporter = GameExporter(None, db, Mock())
        healer = ExportHealer(db, Mock(), str(tmp_path), '', Mock(), exporter)
        yield healer, path, [dict(file=rel, line=n, msg='synthetic') for n in (3, 5, 7)]
    finally:
        db.close()


async def test_mixed_healing_restores_only_rejected_output_and_preserves_edits(tmp_path, healing_rounds):
    healer, path, errors = healing_rounds
    healer._ai_fix = Mock(side_effect=[('fix', '槽位'), ('fix', '开始'), ('blank', '')])
    assert await healer._heal_translations(errors, tmp_path, lambda _: None)
    assert healer._ai_fix.call_count == 3
    assert path.read_text(encoding='utf8').splitlines()[2::2] == [
        '    new "Slot %d"', '    new "开始"', '    new "Quit"']
    db = healer.db
    db.close()
    db.connect()
    assert [db.get_ui_text(i)['translated_text'] for i in (1, 2, 3)] == ['人工 %d', '开始', '']
    assert db.get_ui_text(1)['is_translated'] and not db.get_ui_text(3)['is_translated']


async def test_rejected_fix_survives_refill_only_for_current_export(tmp_path, healing_rounds):
    healer, path, (a, b, _) = healing_rounds
    healer._validate = Mock(side_effect=[[a], [b], []])
    healer._ai_fix = Mock(side_effect=[('fix', '槽位'), ('fix', '开始')])
    assert await healer.validate_and_heal(tmp_path, Mock()) == 'ok'
    assert path.read_text(encoding='utf8').splitlines()[2::2] == [
        '    new "Slot %d"', '    new "开始"', '    new "退出"']
    assert healer.db.get_ui_text(1)['translated_text'] == '人工 %d'
    assert healer.db.get_ui_text(2)['translated_text'] == '开始'
    assert healer._ai_fix.call_count == 2

    # 复用同一个对象、相同的目录和行号。新的人工修订必须能随下一次重填生效。
    healer.db.update_ui_text(1, '修订 %d')
    healer._validate = Mock(side_effect=[[b], []])
    healer._ai_fix = Mock(return_value=('fix', '开始游戏'))
    assert await healer.validate_and_heal(tmp_path, Mock()) == 'ok'
    assert path.read_text(encoding='utf8').splitlines()[2::2] == [
        '    new "修订 %d"', '    new "开始游戏"', '    new "退出"']


async def test_already_restored_error_stops_without_resending(tmp_path, healing_rounds):
    healer, path, (a, _, _) = healing_rounds
    healer._validate = Mock(return_value=[a])
    healer._ai_fix = Mock(return_value=('fix', '缺少格式符'))
    assert await healer.validate_and_heal(tmp_path, Mock()) == 'fail'
    healer._ai_fix.assert_called_once()
    assert healer._validate.call_count == 2
    assert path.read_text(encoding='utf8').splitlines()[2] == '    new "Slot %d"'
    assert healer.db.get_ui_text(1)['translated_text'] == '人工 %d'


async def test_refill_never_restores_over_a_different_entry(tmp_path, healing_rounds):
    healer, path, (a, b, _) = healing_rounds

    def validate(_directory):
        if healer._validate.call_count == 1:
            return [a]
        lines = path.read_text(encoding='utf8').splitlines()
        lines[1:3], lines[5:7] = lines[5:7], lines[1:3]
        path.write_text('\n'.join(lines) + '\n', encoding='utf8')
        return [b]

    healer._validate = Mock(side_effect=validate)
    healer._ai_fix = Mock(side_effect=[('fix', '槽位'), ('fix', '开始')])
    assert await healer.validate_and_heal(tmp_path, Mock()) == 'fail'
    assert path.read_text(encoding='utf8').splitlines()[1:3] == ['    old "Quit"', '    new "退出"']
    assert healer.db.get_ui_text(1)['translated_text'] == '人工 %d'
