import pytest
from services import translation_targets as targets
from services.name_matching.resources import SUPPORTED_40_LANGUAGES
from services.embedded_table import write_strings_table
from tl_parser import parse_translation_files


def test_old_layer_needs_explicit_confirmation(tmp_path):
    from db import ProjectDatabase
    db = ProjectDatabase(tmp_path / 'legacy.db')
    db.connect()
    try:
        db.set_meta('tl_target_language', 'Unofficial')
        assert targets.target_info(db)['needs_review']
        assert not db.get_meta('translation_target_locale')
        with pytest.raises(ValueError):
            targets.from_db(db)
        targets.confirm_legacy(db, 'Unofficial', 'fr')
        db.close()
        db.connect()
        assert targets.from_db(db).layer == 'Unofficial'
        assert targets.from_db(db).locale == 'fr'
        with pytest.raises(ValueError):
            targets.confirm_legacy(db, 'Unofficial', 'it')
        db.set_meta('tl_target_language', 'chinese')
        with pytest.raises(ValueError):
            targets.from_db(db)
    finally:
        db.close()


def test_update_rolls_back_on_review_failure(tmp_path):
    from db import ProjectDatabase
    db = ProjectDatabase(tmp_path / 'update.db')
    db.connect()
    try:
        targets.save_target(db, targets.resolve('ja'))
        db.replace_dialogues([dict(original_text='Before', translated_text='手動', is_translated=True)])
        merged = dict(dialogues=[dict(original_text='After')], ui_texts=[dict(original_text='Start')],
                      review=[dict(target_kind='ui', target_index=10)], obsolete=[])
        with pytest.raises(IndexError):
            db.replace_updated_content(merged, [], 'japanese')
        db.close()
        db.connect()
        assert db.get_dialogues_filtered()[0]['translated_text'] == '手動'
        assert not db.get_ui_texts_filtered()
        merged['review'][0]['target_index'] = 0
        db.replace_updated_content(merged, [], 'japanese')
        assert db.get_update_review()[0]['target_id'] == db.get_ui_texts_filtered()[0]['id']
    finally:
        db.close()


def test_alias_detection_read_only_and_restore_block(tmp_path):
    from services.project_creation import existing_target_files
    target = targets.resolve('zh-Hans')
    original = tmp_path / 'game/tl/chs'
    original.mkdir(parents=True)
    source = original / 'demo.rpy'
    source.write_text('translate chinese python:\n    pass\ntranslate None python:\n    pass\n')
    assert existing_target_files(tmp_path, target) == 1
    assert source.is_file()
    source.write_text('translate tchinese strings:\n    old "A"\n    new "B"\n')
    with pytest.raises(ValueError):
        existing_target_files(tmp_path, target)
    assert source.is_file()


def test_catalog():
    assert set(targets.TARGETS) == (set(SUPPORTED_40_LANGUAGES) - {'zh'}) | {'zh-Hans', 'zh-Hant'}
    assert len({t.layer for t in targets.TARGETS.values()}) == 41
    for invalid in ('', 'und', 'auto', 'zh', '../ja', 'None'):
        with pytest.raises(ValueError):
            targets.resolve(invalid)


@pytest.mark.parametrize('locale', list(targets.TARGETS))
def test_target_roundtrip(locale, tmp_path):
    from db import ProjectDatabase
    target = targets.resolve(locale)
    db = ProjectDatabase(tmp_path / 'fixture.db')
    db.connect()
    try:
        targets.save_target(db, target)
        db.close()
        db.connect()
        assert targets.from_db(db) == target
        tl = tmp_path / 'game' / 'tl' / target.directory
        write_strings_table(tl, [dict(file='s.rpy', line=1, text='Test')], target.layer)
        parsed = parse_translation_files(tl, str(tmp_path), target_language=target.layer)
        assert [r['tl_language'] for r in parsed['ui_texts']] == [target.layer]
    finally:
        db.close()
