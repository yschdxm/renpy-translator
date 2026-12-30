"""同名冲突的有效条目、人工译名和草稿资料范围。"""
import asyncio
import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from services.game_export import export_injections, snapshot_conflicts
from services.name_translation import NameTranslationService
from services.translation_quality import conflict_revisions
from translate_options import TranslateOptions
from translation_service import TranslationService
from translator import AITranslator, TranslationConfig


def conflicts(db):
    data = db.quality_snapshot()
    rows = snapshot_conflicts(data.texts, export_injections(db))
    conflict_revisions(data, rows)
    return rows


@pytest.mark.parametrize('mode', ['name', 'both', 'single'])
async def test_manual_reference_wins_during_name_request(sample_project, monkeypatch, mode):
    db = sample_project
    monkeypatch.setattr('token_budget._ENC_FAILED', True)
    db.insert_ui_texts([dict(original_text='Anna', translated_text='安娜一', is_translated=True)])
    row, = conflicts(db)
    model = Mock()
    service = TranslationService(model, db, Mock(), max_context_tokens=8192)
    names = NameTranslationService(db, model, service, Mock(), max_context_tokens=8192)

    def answer(*args, **kwargs):
        db.revise_quality('ui', row['entry_id'], row['revision'], 'save_reference',
                          '人工修订', reference='name', variable='a')
        return '【人名翻译】\n中文名：模型译名\n性格特点：温和' if mode == 'both' else '模型译名'

    model.translate_name.side_effect = model.analyze_text.side_effect = answer
    try:
        if mode == 'single':
            ok = await service.translate_single(1, 'name', 'Anna')
        else:
            ok = await names.translate_and_analyze('Anna', 'a', mode)
        assert db.get_character_by_name('Anna')['cn_name'] == '人工修订'
        assert not ok
        if mode == 'both':
            assert db.get_profile('a')['性格特点'] == '温和'
    finally:
        service.close()
        names.close()


@pytest.mark.parametrize('toggle', [False, True])
async def test_explicit_retranslation_preserves_keep_original_choice(sample_project, monkeypatch, toggle):
    db = sample_project
    monkeypatch.setattr('token_budget._ENC_FAILED', True)
    assert db.keep_original_names(True, untranslated_only=False, ids=[1]) == 1
    model = Mock()

    def answer(*args, **kwargs):
        if toggle:
            db.keep_original_names(False, untranslated_only=False, ids=[1])
        return '新译名'

    model.translate_name.side_effect = answer
    names = NameTranslationService(db, model, None, Mock(), max_context_k=8)
    try:
        assert await names.translate_name_only('Anna', 'a') is (not toggle)
        model.translate_name.assert_called_once()
        row = db.get_character_by_name('Anna')
        assert row['keep_original'] is (not toggle)
        assert row['cn_name'] == ('安娜' if toggle else '新译名')
    finally:
        names.close()


def test_single_name_and_profile_rollback_and_conditional_write(sample_project):
    db = sample_project
    original = db.single_character_snapshot('Anna', 'a')
    db._conn.execute("""CREATE TEMP TRIGGER fail_profile BEFORE UPDATE OF profile_json ON characters
                        BEGIN SELECT RAISE(ABORT, 'profile failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match='profile failure'):
        db.save_single_character_result(original, '重译', {'性格特点': '温和'})
    db.close()
    db.connect()
    assert db.get_character_by_name('a')['cn_name'] == '安娜'
    assert not db.get_profile('a')
    db.save_profile('Anna', {'性格特点': '人工画像'}, variable='a')
    assert not db.save_single_character_result(original, '重译', {'性格特点': '旧画像'})
    assert db.get_character_by_name('a')['cn_name'] == '重译'
    assert db.get_profile('a')['性格特点'] == '人工画像'
    db.insert_characters([dict(variable='b', display_name='Anna', cn_name='同名角色')])
    assert db.single_character_snapshot('Anna') is None
    assert db.single_character_snapshot('已改名', 'a') is None
    assert db.single_character_snapshot('Anna', 'b')['cn_name'] == '同名角色'


@pytest.mark.parametrize('action', ['suggest', 'save', 'save_reference'])
@pytest.mark.parametrize('winner,value', [('ui', '港口'), ('dialogue', '另一个译文')])
def test_old_reference_requires_current_export_winner(sample_project, action, winner, value):
    db = sample_project

    def add(kind, text, layer='chinese'):
        insert = db.insert_ui_texts if kind == 'ui' else db.insert_dialogues
        insert([dict(original_text='Harbor', translated_text=text, is_translated=bool(text),
                     tl_language=layer)])

    add('dialogue', '旧条目')
    add('ui', '其他层', 'French')
    add('dialogue', '')
    old, = conflicts(db)
    assert db.revise_quality('dialogue', old['entry_id'], old['revision'], 'suggest',
                             reference='glossary')['translation'] == '旧条目'
    add(winner, value)
    fresh = conflicts(db)
    if winner == 'ui':
        assert not fresh
    else:
        assert fresh[0]['entry_id'] != old['entry_id']
    with pytest.raises(ValueError, match='已变化'):
        db.revise_quality('dialogue', old['entry_id'], old['revision'], action,
                          '不应写入', reference='glossary')
    assert db.get_dialogue(old['entry_id'])['translated_text'] == '旧条目'
    assert db.get_glossary_term('Harbor')['cn_term'] == '港口'


async def test_disappeared_name_conflict_rejects_all_actions(tmp_path, monkeypatch):
    from live_app import running_project, conflict
    from test_names_batch import configure

    calls = Mock(return_value=('模型译文', []))
    monkeypatch.setattr(AITranslator, 'translate_text', calls)
    monkeypatch.setattr('llm_client.LLMClient._init_client', lambda self: None)
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        db = state.db
        db.update_character_cn_name('Anna1', '甲', 'a1')
        db.insert_dialogues([dict(original_text='Anna1', translated_text='乙', is_translated=True)])
        url = client.project + '/export/override-conflicts'
        data = (await client.get(url)).raise_for_status().json()
        row, = data['rows']
        db.insert_ui_texts([dict(original_text='Anna1', translated_text='甲', is_translated=True)])
        assert not (await client.get(url)).raise_for_status().json()['rows']
        for action in ('suggest', 'save', 'save_reference'):
            response = await client.post(f"{client.project}/quality/dialogue/{row['entry_id']}", json=dict(
                action=action, project=data['project'], revision=row['revision'], reference='name',
                variable='a1', translation='过期', model_revision=data['model_revision']))
            conflict(response, 'QUALITY_CONFLICT')
        assert not calls.called
        assert db.get_character_by_name('Anna1')['cn_name'] == '甲'
        assert db.get_dialogue(row['entry_id'])['translated_text'] == '乙'


@pytest.mark.parametrize('names', [True, False])
@pytest.mark.parametrize('glossary', [True, False])
async def test_name_draft_reference_flags(sample_project, monkeypatch, names, glossary):
    db = sample_project
    db.set_meta('translate_options', TranslateOptions(names=names, glossary=glossary).to_json())
    db.insert_characters([dict(variable='b', display_name='Bob', cn_name='Bob')])
    messages = []

    def create(**kwargs):
        messages.append(kwargs['messages'])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='鲍勃'),
                                                        finish_reason='stop')],
                               model_dump=lambda: {})

    def init(llm):
        llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    monkeypatch.setattr('llm_client.LLMClient._init_client', init)
    monkeypatch.setattr('token_budget._ENC_FAILED', True)
    model = AITranslator(TranslationConfig(api_base='http://127.0.0.1:1/v1', max_tokens=512))
    service = TranslationService(model, db, Mock())
    try:
        assert await service.translate_single(
            2, 'name', 'Bob', preview=True, preview_config=service.preview_config(),
            before_send=Mock(), db_call=asyncio.to_thread) == '鲍勃'
        payload, = messages
        text = '\n'.join(m['content'] for m in payload)
        assert ('Anna → 安娜' in text) is names
        assert ('Harbor → 港口' in text) is glossary
        assert 'Save Slot → 存档位' not in text
        assert db.get_character_by_name('Bob')['cn_name'] == 'Bob'
    finally:
        service.close()
