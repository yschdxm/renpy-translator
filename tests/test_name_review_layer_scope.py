from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from services.name_review import classify
from services.project_creation import parse_tl_dir
from services.project_update import ProjectUpdater, merge_translations
from services.tl_layer_isolation import assert_review_writable


@pytest.fixture
def db(tmp_path):
    database = ProjectDatabase(str(tmp_path / 'layer-scope.db'))
    database.connect()
    try:
        yield database
    finally:
        database.close()


def _row(original, language='', translation='', *, line=0, label='scene'):
    return dict(
        original_text=original, translated_text=translation, is_translated=bool(translation),
        tl_language=language, file_path='game/chapter.rpy', line_number=line, label=label,
    )


def test_unknown_mixed_layers_are_read_only_but_legacy_empty_layer_is_writable(db):
    db.insert_dialogues([_row('Legacy')])
    legacy = db._review_rows(True)[0]
    with db.exclusive_transaction():
        assert_review_writable(db, legacy)

    db.insert_ui_texts([_row('Case-sensitive target', 'Chinese'), _row('Other', 'chinese')])
    assert db._review_rows(True) == []
    assert len(db.get_all_ui_texts()) == 2
    with db.exclusive_transaction(), pytest.raises(ValueError, match='可写'):
        assert_review_writable(db, legacy)

    db.set_meta('tl_target_language', 'Chinese')
    target, = db._review_rows(True)
    assert target['original'] == 'Case-sensitive target'
    assert db._review_rows(True, [{'kind': 'ui', 'id': 2}]) == []
    with db.exclusive_transaction():
        assert_review_writable(db, target)
        with pytest.raises(ValueError, match='翻译层已变化'):
            assert_review_writable(db, dict(target, id=2))
        with pytest.raises(ValueError, match='可写'):
            assert_review_writable(db, dict(target, id=2, tl_language='chinese'))


def test_only_writable_layer_contributes_name_evidence(db):
    db.set_meta('tl_target_language', 'chinese')
    db.insert_characters([dict(variable='alice', display_name='Alice')])
    db.insert_dialogues([_row('Meet Alice', 'chinese', '见见爱丽丝')])
    db.insert_ui_texts([_row('Alice', 'french', 'Alicia'), _row('Alice', '', '未定位')])
    assert db._snapshot_suggestions(db.name_templates(), True)[1] == {}
    preview = db.bind_history()
    assert preview['proposed'] == []
    assert preview['count'] == 0

    db.insert_ui_texts([_row('Alice', 'chinese', '爱丽丝')])
    proposed = db._snapshot_suggestions(db.name_templates(), False)[1]
    assert proposed == {1: '爱丽丝'}
    preview = db.bind_history()
    assert preview['proposed'] == ['Alice → 爱丽丝']
    db.bind_history(preview['digest'])
    assert db.get_characters()[0]['cn_name'] == '爱丽丝'
    assert db._conn.execute('SELECT translated_template FROM ui_texts ORDER BY id').fetchall()[0][0] == ''


def test_retained_units_count_as_layer_evidence_without_business_rows(db):
    db.set_meta('tl_target_language', 'chinese')
    db.insert_dialogues([_row('Unlocated'), _row('Active', 'chinese')])
    assert [row['id'] for row in db._review_rows(True)] == [1, 2]
    db.save_tl_units([dict(
        _row('Retained', 'French', 'Conservé'),
        row_kind='dialogue', unit_key='retained-french', is_active_layer=False,
    )])
    assert [row['id'] for row in db._review_rows(True)] == [2]


@pytest.mark.parametrize('include_pending', [True, False])
def test_review_ai_verifies_same_neighbors_as_scan(db, include_pending):
    db.set_meta('tl_target_language', 'chinese')
    db.insert_dialogues([
        _row('Older', 'chinese', '较早', line=1),
        _row('Other layer', 'french', 'Autre', line=2),
        _row('Earlier', 'chinese', '上文', line=3),
        _row('Focus', 'chinese', '正文', line=3),
        _row('Pending', 'chinese', line=4, label='other'),
        _row('Later', 'chinese', '下文', line=5),
    ])
    rows = db._review_rows(include_pending)
    current = next(r for r in classify(
        db.name_templates(), rows, {}, True, include_pending=include_pending,
    ) if r['id'] == 4)
    expected_context = ['Earlier'] if include_pending else ['Earlier', 'Later']
    assert current['context'] == expected_context
    response = (current, {'status': 'omit'})
    assert db.verify_review_rows_unchanged([response])[1] == 0
    db._conn.execute("UPDATE dialogues SET original_text='Different' WHERE id=2")
    db._conn.commit()
    assert db.verify_review_rows_unchanged([response])[1] == 0
    db._conn.execute("UPDATE dialogues SET original_text='Changed' WHERE id=3")
    db._conn.commit()
    assert db.verify_review_rows_unchanged([response])[1] == 1
    db.set_meta('tl_target_language', 'french')
    assert db.verify_review_rows_unchanged([response])[1] == 1


def test_import_keeps_unselected_units_outside_business_rows(tmp_path):
    folder = tmp_path / 'game' / 'tl' / 'chinese'
    folder.mkdir(parents=True)
    (folder / 'dialogue.rpy').write_text(
        '# game/chapter.rpy:10\n'
        'translate Chinese chapter_12345678:\n'
        '    # e "Hello"\n'
        '    e "你好"\n\n'
        'translate french strings:\n'
        '    old "Continue"\n'
        '    new "Continuer"\n',
        encoding='utf-8',
    )
    result = parse_tl_dir(folder, tmp_path, Mock())
    assert result['layer_selection']['ambiguous']
    assert result['active_language'] == ''
    assert result['dialogues'] == result['ui_texts'] == []
    assert [(u['tl_language'], u['is_active_layer']) for u in result['tl_units']] == [
        ('Chinese', False), ('french', False),
    ]

    selected = parse_tl_dir(folder, tmp_path, Mock(), target_language='Chinese')
    assert selected['active_language'] == 'Chinese'
    assert [d['translated_text'] for d in selected['dialogues']] == ['你好']
    assert [u['tl_language'] for u in selected['tl_units'] if not u['is_active_layer']] == ['french']

    (folder / 'dialogue.rpy').write_text(
        'translate french strings:\n    old "Continue"\n    new "Continuer"\n',
        encoding='utf-8',
    )
    only = parse_tl_dir(folder, tmp_path, Mock())
    assert only['active_language'] == 'french'
    assert only['ui_texts'][0]['translated_text'] == 'Continuer'


def test_update_never_inherits_untagged_mixed_rows_or_cross_layer_unit_keys():
    old = [dict(_row('Keep', '', 'Unknown'), id=1)]
    new = {'dialogues': [_row('Keep', 'chinese')]}
    assert merge_translations(old, [], new)['dialogues'][0]['translated_text'] == 'Unknown'
    old_ui = [dict(_row('UI', 'french', 'FR'), id=1)]
    assert merge_translations(old, old_ui, new)['dialogues'][0]['translated_text'] == ''
    assert merge_translations(
        old, [], new, old_layer_languages={'chinese', 'french'},
    )['dialogues'][0]['translated_text'] == ''

    old = [dict(_row('Keep', 'french', 'FR'), id=1, tl_unit_key='wrong-layer-key')]
    new = {'dialogues': [dict(_row('Keep', 'chinese'), tl_unit_key='wrong-layer-key')]}
    assert merge_translations(old, [], new)['dialogues'][0]['translated_text'] == ''


async def test_ambiguous_update_restores_old_game_and_translations(tmp_path, monkeypatch):
    from services import embedded_table, project_update

    project = tmp_path / 'project'
    old_game = project / 'game' / 'game'
    old_game.mkdir(parents=True)
    (old_game / 'old.rpy').write_text('label start:\n    return\n', encoding='utf-8')
    new_game = tmp_path / 'new' / 'game'
    new_game.mkdir(parents=True)
    (new_game / 'new.rpy').write_text('label start:\n    return\n', encoding='utf-8')
    database = ProjectDatabase(str(project / 'project.db'))
    database.insert_dialogues([_row('Hello', '', '旧译')])
    pm = SimpleNamespace(project_dir=lambda _: project, open_project=lambda _: database)

    async def unpack(*args, **kwargs):
        return []

    async def resolve_sdk(*args, **kwargs):
        return '/fake/sdk'

    async def generate_templates(_, work, *args, **kwargs):
        tl = work / 'game' / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 'strings.rpy').write_text(
            'translate french strings:\n    old "Hello"\n    new "Bonjour"\n\n'
            'translate german strings:\n    old "Hello"\n    new "Hallo"\n',
            encoding='utf-8',
        )

    monkeypatch.setattr(project_update, 'unpack_and_decompile', unpack)
    monkeypatch.setattr(project_update, 'resolve_sdk_or_raise', resolve_sdk)
    monkeypatch.setattr(project_update, 'generate_tl_templates', generate_templates)
    monkeypatch.setattr(embedded_table, 'regen_embedded_table', Mock())
    updater = ProjectUpdater(pm, Mock())
    try:
        with pytest.raises(ValueError, match='无法确定新版活动翻译层'):
            await updater.update('demo', str(new_game.parent), progress=Mock())
        assert (old_game / 'old.rpy').is_file()
        assert not (old_game / 'new.rpy').exists()
        assert database.get_all_dialogues()[0]['translated_text'] == '旧译'
        assert database.get_all_ui_texts() == []
    finally:
        database.close()
