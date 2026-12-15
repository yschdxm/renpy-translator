from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from services.game_export import GameExporter
from services.name_template import NameTemplates, validate
from translation_service import TranslationService
from translate_options import options_from_preset


@pytest.fixture
def db(tmp_path):
    database = ProjectDatabase(str(tmp_path / 'names.db'))
    database.connect()
    yield database
    database.close()


def characters(db):
    db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
                          dict(variable='b', display_name='Bob', cn_name='鲍勃')])


def test_protected_and_ambiguous():
    names = NameTemplates([dict(id=i, display_name=n) for i, n in enumerate(
        ['Ann', 'Ann Lee', 'May', 'Rose', 'Bob', 'Bob'], 1)])
    assert names.source("Ann Lee, Ann! Anniversary [Ann] {font=Ann}Ann{/font}") == (
        '@@RTN2@@, @@RTN1@@! Anniversary [Ann] {font=Ann}@@RTN1@@{/font}')
    assert not names.source('May I? Rose Bob')
    assert not names.source('Ann @@RTN1@@')
    validate('@@RTN2@@ @@RTN1@@', '@@RTN1@@对@@RTN2@@')
    for bad in ('无', '@@RTN1@@'*2, '@@RTN2@@', '[@@RTN1@@]', '@@RTN1@@ @RTN2@'):
        with pytest.raises(ValueError):
            validate('@@RTN1@@', bad)


def test_dynamic_names(db):
    characters(db)
    db.insert_dialogues([dict(original_text='Alice and Bob', translated_text='爱丽丝和鲍勃',
                              is_translated=True)])
    db.insert_ui_texts([dict(original_text='Alice', translated_text='爱丽丝', is_translated=True)])
    assert db.keep_original_names(True, False, [1]) == 1
    assert db.get_characters()[0]['cn_name'] == '爱丽丝'
    assert db.get_dialogue(1)['translated_text'] == 'Alice和鲍勃'
    assert db.get_ui_text(1)['translated_text'] == 'Alice'
    assert 'Alice → Alice' in db.get_characters_for_prompt()
    assert not db.get_dialogues_page(search='爱丽丝')[1]
    assert GameExporter(None, db, None).build_translation_dict()['Alice'] == 'Alice'
    db.close()
    db.connect()
    db.update_dialogue(1, '你好，Alice和小鲍')
    db.update_character_cn_name('Alice', '艾莉丝')
    db.keep_original_names(False, False)
    assert db.get_dialogue(1)['translated_text'] == '你好，艾莉丝和小鲍'
    assert db.get_ui_text(1)['translated_text'] == '艾莉丝'
    assert db.get_dialogues_page(search='艾莉丝')[1] == 1
    preview = db.replace_translations('dialogue', '你好', '早安')
    db.replace_translations('dialogue', '你好', '早安', expected_digest=preview['digest'])
    db.check_name_templates()
    db.keep_original_names(True, False)
    assert db.get_dialogue(1)['translated_text'] == '早安，Alice和小鲍'
    db.clear_translations('dialogue', [1])
    assert not db.get_dialogue(1)['translated_text']


def test_history_and_preview(db):
    db.insert_dialogues([dict(original_text='Hello Alice', translated_text='你好爱丽丝',
                              is_translated=True)])
    db.insert_ui_texts([dict(original_text='Alice', translated_text='爱丽丝', is_translated=True)])
    db.insert_characters([dict(display_name='Alice')])
    assert db.keep_original_names() == 1
    assert not db.get_untranslated_characters()
    preview = db.bind_history()
    assert preview['count'] == 2
    assert preview['proposed'] == ['Alice → 爱丽丝']
    assert db.get_dialogue(1)['translated_text'] == '你好爱丽丝'
    db.update_dialogue(1, '早安爱丽丝')
    with pytest.raises(ValueError):
        db.bind_history(preview['digest'])
    db.bind_history(db.bind_history()['digest'])
    assert db.get_dialogue(1)['translated_text'] == '早安Alice'
    assert db.get_ui_text(1)['translated_text'] == 'Alice'
    db.keep_original_names(False, False)
    assert db.get_dialogue(1)['translated_text'] == '早安爱丽丝'
    assert db.bind_history()['count'] == 0


async def test_translation_paths(db):
    characters(db)
    db.insert_dialogues([dict(original_text='Hello Alice')])
    db.insert_ui_texts([dict(original_text='Hello Bob')])
    translator = Mock(config=SimpleNamespace(context_lines=0))
    translator.cache_stats_delta.return_value = (0, 0)
    translator.cache_hit_total = translator.cache_prompt_total = 0
    translator.translate_batch.return_value = ({0: '你好@@RTN1@@'}, [], {}, {})
    translator.translate_ui.return_value = ('你好@@RTN2@@', [])
    svc = TranslationService(translator, db, Mock())
    svc._load_options = lambda: options_from_preset('bulk')
    try:
        assert await svc.translate_batch([db.get_dialogue(1)], 'dialogue') == {1: '你好爱丽丝'}
        assert translator.translate_batch.call_args.args[0][0]['original_text'] == 'Hello @@RTN1@@'
        assert await svc.translate_single(1, 'ui', 'Hello Bob')
        assert translator.translate_ui.call_args.args[0] == 'Hello @@RTN2@@'
        assert db.get_ui_text(1)['translated_text'] == '你好鲍勃'
        db.keep_original_names(True, False)
        assert dict(db.iter_translated_pairs()) == {'Hello Alice': '你好Alice', 'Hello Bob': '你好Bob'}
        translator.translate_batch.return_value = ({0: '坏结果'}, [], {}, {})
        assert not await svc.translate_batch([db.get_dialogue(1)], 'dialogue')
        assert db.list_failed_batches()
        assert db.get_dialogue(1)['translated_text'] == '你好Alice'
        assert '@@RTN' not in str(db.get_dialogue(1))
    finally:
        svc.close()


def test_export_guard(db):
    db.insert_ui_texts([dict(original_text='hello', translated_text='@@RTN9@@', is_translated=True)])
    with pytest.raises(ValueError, match='ui_texts #1'):
        GameExporter(None, db, None).build_translation_dict()


def test_legacy_identity_is_opt_in(db):
    db.insert_ui_texts([dict(original_text='Alice', translated_text='爱丽丝', is_translated=True)])
    db.insert_characters([dict(display_name='Alice', cn_name='Alice'),
                          dict(display_name='Bob', cn_name='Bob')])
    preview = db.bind_history(legacy_ids=[1])
    assert preview['legacy'] == ['Alice']
    assert db.get_characters()[0]['cn_name'] == 'Alice'
    db.bind_history(preview['digest'], [1])
    alice, bob = db.get_characters()
    assert alice['cn_name'] == '爱丽丝' and alice['keep_original']
    assert not bob['keep_original'] and bob['cn_name'] == 'Bob'
    assert db.to_json_dict()['ui_texts'][0]['translated_text'] == 'Alice'
    db.keep_original_names(False, False)
    assert db.get_ui_text(1)['translated_text'] == '爱丽丝'


def test_placeholder_refresh_editable(db):
    characters(db)
    db.insert_dialogues([dict(original_text='Alice', translated_text='爱丽丝', is_translated=True)])
    db.insert_characters([dict(variable='a', display_name='[a]', is_placeholder=True)])
    assert db.get_dialogue(1)['translated_text'] == '爱丽丝'
    with pytest.raises(ValueError, match='dialogues #1'):
        db.check_name_templates()
    db.update_dialogue(1, '本地改名')
    db.check_name_templates()


def test_literal_marker_export(db):
    db.insert_ui_texts([dict(original_text='@@RTN11@@', translated_text='@@RTN11@@', is_translated=True),
                        dict(original_text='mail', translated_text='a@rtn.com', is_translated=True)])
    db.check_name_templates()
    db.update_ui_text(1, '@@RTN11@@ @@RTN14@@')
    with pytest.raises(ValueError, match='ui_texts #1'):
        db.check_name_templates()


def test_manual_unbound_edit_respects_literal_name(db):
    characters(db)
    db.keep_original_names(True, False)
    db.insert_dialogues([dict(original_text='Hi Alice', translated_text='你好小爱', is_translated=True)])
    db.update_dialogue(1, '你好爱丽丝')
    assert db.get_dialogue(1)['translated_text'] == '你好爱丽丝'
    db.bind_history(db.bind_history()['digest'])
    assert db.get_dialogue(1)['translated_text'] == '你好Alice'


def test_exact_update_preserves_binding_and_raw_text(db):
    characters(db)
    db.insert_ui_texts([dict(original_text='Alice', translated_text='爱丽丝', is_translated=True)])
    db.keep_original_names(True, False)
    items = db.get_all_ui_texts()
    db.snapshot_templates('ui_texts', items)
    key, = db.replace_ui_texts(items)
    assert db.get_ui_text(key)['translated_text'] == 'Alice'
    raw = db._conn.execute('SELECT translated_text FROM ui_texts').fetchone()[0]
    assert raw == '爱丽丝'
    db.keep_original_names(False, False)
    assert db.get_ui_text(key)['translated_text'] == '爱丽丝'
