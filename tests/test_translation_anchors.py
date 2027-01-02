"""发行版删去原文注释时，用合成 SDK 模板验证恢复及真实解析结果。"""
from threading import Event
from unittest.mock import Mock

import pytest

from services.translation_anchors import restore_dialogue_anchors
from services.translation_targets import Target, checked_identifier
from tl_parser import parse_translation_files


TARGET = Target('zh-Hans', '简体中文', '简体中文', 'Chinese', 'chinese')


def _write(root, name, text):
    path = root / 'game' / 'tl' / TARGET.directory / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode())
    return path


def _dialogues(root):
    folder = root / 'game' / 'tl' / TARGET.directory
    return parse_translation_files(folder, str(root), target_language=TARGET.layer)['dialogues']


def _sdk(root, template, result=None):
    def generate(game_dir, language, *, cancel_event):
        assert game_dir == str(root)
        assert checked_identifier(language).lower() != TARGET.directory
        folder = root / 'game' / 'tl' / language
        (folder / 'scripts').mkdir(parents=True)
        (folder / 'scripts' / 'original.rpy').write_bytes(template.replace('LANG', language).encode())
        if isinstance(result, Exception):
            raise result
        return result or {'success': True}

    return Mock(generate_translations=Mock(side_effect=generate))


def test_restore_zero_dialogues_by_id_across_files_preserves_bytes(tmp_path):
    before = ('\ufefftranslate Chinese second:\r\n    e "第二句"\r\n'
              '# game/old.rpy:8\r\ntranslate Chinese first:\r\n\r\n    "第一句"')
    path = _write(tmp_path, 'other/merged.rpy', before)
    assert _dialogues(tmp_path) == []
    sdk = _sdk(tmp_path, '''# game/original.rpy:10
translate LANG first:
    # "One"
    "One"

# game/original.rpy:20
translate LANG second:
    # e "Two"
    e "Two"
''')
    event = Event()
    assert restore_dialogue_anchors(sdk, tmp_path, TARGET, event) == 2
    assert sdk.generate_translations.call_args.kwargs == {'cancel_event': event}
    assert path.read_bytes() == (before.replace('translate Chinese second:',
                                               '# game/original.rpy:20\r\ntranslate Chinese second:')
                                 .replace('    e "第二句"', '    # e "Two"\r\n    e "第二句"')
                                 .replace('    "第一句"', '    # "One"\r\n    "第一句"')).encode()
    assert [(d['original_text'], d['translated_text'], d['line_number'])
            for d in _dialogues(tmp_path)] == [('Two', '第二句', 20), ('One', '第一句', 8)]
    assert list((tmp_path / 'game/tl').iterdir()) == [tmp_path / 'game/tl/chinese']
    assert restore_dialogue_anchors(sdk, tmp_path, TARGET) == 0
    sdk.generate_translations.assert_called_once()


def test_mixed_layers_and_multiple_statements(tmp_path):
    before = '''translate Chinese kept:
    # a "Existing"
    a "已有"
translate chinese mixed:
    a "其他层"
translate Chinese mixed:
    # 备注
    $ count += 1
    a "甲"
    b "乙"
translate Chinese unknown:
    "未知"
translate Chinese strings:
    old "Start"
    new "开始"
'''
    path = _write(tmp_path, 'merged.rpy', before)
    sdk = _sdk(tmp_path, '''translate LANG kept:
    # a "Never replace"
    a "Never replace"
translate Other mixed:
    # a "Wrong layer"
    a "Wrong layer"
translate LANG mixed:
    # game/demo.rpy:51
    # a "A"
    # b "B"
    a "A"
    b "B"
''')
    assert restore_dialogue_anchors(sdk, tmp_path, TARGET) == 2
    rows = _dialogues(tmp_path)
    assert [(d['original_text'], d['translated_text'], d['line_number']) for d in rows] == [
        ('Existing', '已有', 0), ('A', '甲', 51), ('B', '乙', 51)]
    assert [line for line in path.read_bytes().decode().splitlines()
            if line.strip() not in {'# a "A"', '# b "B"', '# game/demo.rpy:51'}] == before.splitlines()


def test_no_sdk_for_intact_or_non_dialogue_blocks(tmp_path):
    sdk = Mock()
    assert restore_dialogue_anchors(sdk, tmp_path, TARGET) == 0
    text = '''translate Chinese existing:
    # "Intact"
    "已有"
translate chinese missing:
    "不归目标层"
translate Chinese strings:
    old "Play"
    new "继续"
translate Chinese python:
    label = "label"
translate Chinese style name:
    font "demo.ttf"
translate Chinese code_only:
    $ result = "ignored"
    pass
'''
    path = _write(tmp_path, 'ok.rpy', text)
    assert restore_dialogue_anchors(sdk, tmp_path, TARGET) == 0
    sdk.generate_translations.assert_not_called()
    assert path.read_bytes() == text.encode()


@pytest.mark.parametrize('template', [
    '',
    'translate LANG case:\n    # "A"\n    "A"\n',
    'translate LANG Case:\n    # "A"\n    "A"\n' * 2,
    'translate LANG Case:\n    # "A"\n    # "B"\n    "A"\n    "B"\n',
])
def test_no_reliable_match_explains_recovery_without_writing(tmp_path, template):
    before = 'translate Chinese Case:\n    "已有"\n'
    path = _write(tmp_path, 'missing.rpy', before)
    with pytest.raises(RuntimeError, match='原文.*请'):
        restore_dialogue_anchors(_sdk(tmp_path, template), tmp_path, TARGET)
    assert path.read_bytes() == before.encode()
    assert list(path.parent.parent.iterdir()) == [path.parent]


@pytest.mark.parametrize('result, message', [
    ({'success': False, 'cancelled': True}, '取消'),
    ({'success': False, 'message': 'sensitive', 'output': 'sensitive'}, 'SDK'),
    (OSError('模拟中断'), '模拟中断'),
])
def test_cleanup_on_sdk_failure(tmp_path, result, message):
    before = 'translate Chinese line:\n    "保持"\n'
    path = _write(tmp_path, 'script.rpy', before)
    with pytest.raises((RuntimeError, OSError), match=message) as error:
        restore_dialogue_anchors(_sdk(tmp_path, '', result), tmp_path, TARGET)
    assert 'sensitive' not in str(error.value)
    assert path.read_bytes() == before.encode()
    assert list(path.parent.parent.iterdir()) == [path.parent]


def test_skip_changed_speaker_order_and_duplicate_target_ids(tmp_path):
    before = '''translate Chinese multi:
    b "乙"
    a "甲"
translate Chinese duplicate:
    "译文甲"
'''
    path = _write(tmp_path, 'script.rpy', before)
    other = _write(tmp_path, 'second.rpy', 'translate Chinese duplicate:\n    "译文乙"\n')
    sdk = _sdk(tmp_path, '''translate LANG multi:
    # a "A"
    # b "B"
    a "A"
    b "B"
translate LANG duplicate:
    # "C"
    "C"
''')
    with pytest.raises(RuntimeError, match='原文'):
        restore_dialogue_anchors(sdk, tmp_path, TARGET)
    assert path.read_bytes() == before.encode()
    assert other.read_bytes() == 'translate Chinese duplicate:\n    "译文乙"\n'.encode()


def test_multiple_locations_and_translator_note(tmp_path):
    before = '''translate Chinese multi:
    # 译者备注
    a "甲"
    # game/existing.rpy:92
    b "乙"
    c "丙"
'''
    path = _write(tmp_path, 'merged.rpy', before)
    sdk = _sdk(tmp_path, '''translate LANG multi:
    # game/demo.rpy:1
    # a "A"
    a "A"
    # game/demo.rpy:2
    # b "B"
    b "B"
    # game/demo.rpy:3
    # c "C"
    c "C"
''')
    assert restore_dialogue_anchors(sdk, tmp_path, TARGET) == 3
    assert [(d['translated_text'], d['line_number']) for d in _dialogues(tmp_path)] == [
        ('甲', 1), ('乙', 92), ('丙', 3)]
    assert '# 译者备注' in path.read_text(encoding='utf-8')
    assert '# game/demo.rpy:2' not in path.read_text(encoding='utf-8')


def test_cancelled_before_generation_never_calls_sdk(tmp_path):
    event = Event()
    event.set()
    sdk = Mock()
    _write(tmp_path, 'script.rpy', 'translate Chinese line:\n    "保持"\n')
    with pytest.raises(RuntimeError, match='取消'):
        restore_dialogue_anchors(sdk, tmp_path, TARGET, event)
    sdk.generate_translations.assert_not_called()
