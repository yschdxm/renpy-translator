import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from db import ProjectDatabase
from services.export_healer import ExportHealer
from services.game_export import GameExporter
from services.tl_layer_isolation import analyze_legacy_row_mapping
from tl_parser import parse_translation_files


@pytest.mark.parametrize('indexed', [False, True])
def test_mixed_legacy_export_warns_and_keeps_layers_isolated(tmp_path, indexed):
    project = tmp_path / 'project'
    work = project / 'game'
    tl = work / 'game' / 'tl' / 'chinese'
    tl.mkdir(parents=True)
    source = tl / 'script.rpy'
    source.write_text(
        'translate chinese start_1:\n    # "Shared"\n    "Shared"\n\n'
        'translate CHINESE start_1:\n    # "Shared"\n    "Other disk"\n\n'
        'translate chinese strings:\n    old "Play"\n    new "Play"\n'
        '    old "Quit"\n    new "Quit"\n',
        encoding='utf-8',
    )
    before = source.read_bytes()
    db = ProjectDatabase(project / 'project.db')
    db.connect()
    try:
        # Same row shape as pre-layer projects after schema upgrade.
        db.insert_dialogues([
            dict(file_path='game/script.rpy', original_text='Shared',
                 translated_text=text, is_translated=1)
            for text in ('Manual A', 'Manual B')
        ])
        db.insert_ui_texts([
            dict(original_text='Play', translated_text='Manual UI', is_translated=1),
            dict(original_text='Quit', translated_text='Active UI',
                 is_translated=1, tl_language='chinese'),
        ])
        units = parse_translation_files(tl, str(work), target_language='chinese')['tl_units']
        mapping = analyze_legacy_row_mapping(db, units, target_language='chinese')
        assert not mapping['auto_backfill']
        if indexed:
            db.save_tl_units(units)
            assert dict(db.iter_translated_pairs()) == {'Quit': 'Active UI'}
        else:
            assert dict(db.iter_translated_pairs())['Play'] == 'Manual UI'

        db.close()
        db.connect()
        exporter = GameExporter(SimpleNamespace(project_dir=lambda _: project), db, Mock())
        exporter._require_user_fonts = Mock(return_value=[])
        exporter._add_chinese_font = Mock()
        logs = []
        output = tmp_path / 'output'
        result = exporter.export('mixed', logs.append, lambda *_: None,
                                 export_dir=output, language_switch='none')
        assert result['success'], result['message']
        rendered = (output / 'game' / 'tl' / 'chinese' / 'script.rpy').read_text(encoding='utf-8')
        assert 'new "Play"' in rendered and 'new "Active UI"' in rendered
        warning = next(i for i, msg in enumerate(logs)
                       if '3 条未定位旧译文' in msg and '核对磁盘层' in msg)
        assert warning < logs.index('复制游戏文件...')
        assert '"Shared"' in rendered and '"Other disk"' in rendered
        assert 'Manual' not in rendered
        assert 'Play' not in exporter.build_translation_dict()
        healer = ExportHealer(db, None, str(project), None, Mock(), exporter)
        healer._ai_fix = Mock(side_effect=AssertionError('Unlocated rows must not reach the model'))
        lines = rendered.splitlines()
        error = {'file': 'game/tl/chinese/script.rpy', 'line': lines.index('    new "Play"') + 1}
        assert asyncio.run(healer._heal_translations([error], output, logs.append)) is False
        healer._ai_fix.assert_not_called()
        assert source.read_bytes() == before
        assert [r['translated_text'] for r in db.get_all_dialogues()] == ['Manual A', 'Manual B']
        assert {r['translated_text'] for r in db.get_all_ui_texts()} == {'Manual UI', 'Active UI'}
        assert [r['tl_language'] for r in db.get_all_dialogues()] == ['', '']
        assert db.get_tl_layer_summary()['has_multiple_layers'] == indexed
    finally:
        db.close()


def test_single_layer_legacy_export_keeps_empty_layer_fallback(tmp_path):
    work = tmp_path / 'game'
    tl_root = work / 'game' / 'tl'
    for layer, translation in [('chinese', 'Play'), ('french', 'Jouer')]:
        tl = tl_root / layer
        tl.mkdir(parents=True)
        (tl / 'ui.rpy').write_text(
            f'translate {layer} strings:\n    old "Play"\n    new "{translation}"\n',
            encoding='utf-8',
        )
    db = ProjectDatabase(tmp_path / 'project.db')
    db.connect()
    try:
        db.insert_ui_texts([
            dict(original_text='Play', translated_text='Manual UI', is_translated=1),
        ])
        exporter = GameExporter(SimpleNamespace(project_dir=lambda _: tmp_path), db, Mock())
        exporter._require_user_fonts = Mock(return_value=[])
        exporter._add_chinese_font = Mock()
        logs = []
        output = tmp_path / 'output'
        result = exporter.export('single', logs.append, lambda *_: None,
                                 export_dir=output, language_switch='none')
        assert result['success'], result['message']
        assert not any('未定位旧译文' in msg for msg in logs)
        target = output / 'game' / 'tl'
        assert 'new "Manual UI"' in (target / 'chinese' / 'ui.rpy').read_text(encoding='utf-8')
        assert (target / 'french' / 'ui.rpy').read_bytes() == (tl_root / 'french' / 'ui.rpy').read_bytes()
    finally:
        db.close()
