"""更新合并时，先为整个新版保留稳定单元，再处理原文回退和微改。"""

import pytest

from services import project_update
from services.project_update import merge_translations


def _line(scene, text='Yes.', translation='', **fields):
    return dict({
        'tl_language': 'chinese', 'tl_file': 'story.rpy', 'tl_identifier': scene,
        'tl_block_occ': 0, 'tl_seq': 0, 'character': 'a',
        'original_text': text, 'translated_text': translation,
        'is_translated': bool(translation),
    }, **fields)


def test_insert_before_reordered_scenes_preserves_manual_translations_and_bindings():
    old = [
        _line('first', translation='同意', id=1, _decision_row=1, _name_binding=('first',)),
        _line('second', translation='收到', id=2, _decision_row=2, _name_binding=('second',)),
    ]
    new = [_line('inserted'), _line('second'), _line('first', tl_file='moved.rpy')]

    merged = merge_translations(old, [], {'dialogues': new})

    assert [(r['tl_identifier'], r['translated_text'], r.get('_decision_row'),
             r.get('_name_binding')) for r in merged['dialogues']] == [
        ('inserted', '', None, None), ('second', '收到', 2, ('second',)),
        ('first', '同意', 1, ('first',)),
    ]
    assert merged['stats'] == dict(carried=2, edited=0, new=1, still_untranslated=0,
                                   obsolete=0, review=0)
    assert merged['review'] == merged['obsolete'] == []
    assert all(not r['is_translated'] and '_decision_row' not in r for r in new)


@pytest.mark.parametrize('earlier', [
    _line('scene', tl_file='moved.rpy'),
    _line('scene', tl_block_occ=1),
    _line('scene', tl_seq=1),
    _line('scene', character='b', tl_unit_key='key'),
    _line('scene'),
])
def test_weaker_unit_cannot_preempt_full_key(earlier):
    old = [_line('scene', translation='手改', id=1, tl_unit_key='key')]
    new = [earlier, _line('scene', tl_unit_key='key')]
    result = merge_translations(old, [], {'dialogues': new})
    assert [r['translated_text'] for r in result['dialogues']] == ['', '手改']


def test_physical_units_precede_file_moves_and_strings_stay_separate():
    old = [_line('same', translation='对白', id=1)]
    ui = [_line('strings', translation='按钮', id=1, character='', tl_seq=2)]
    new = {
        'dialogues': [_line('same', tl_file='new.rpy'), _line('same')],
        'ui_texts': [_line('strings', tl_seq=1), _line('strings', tl_seq=2)],
    }
    result = merge_translations(old, ui, new)
    assert [r['translated_text'] for r in result['dialogues']] == ['', '对白']
    assert [r['translated_text'] for r in result['ui_texts']] == ['', '按钮']


def test_same_speaker_precedes_cross_speaker_fallback_without_stable_units():
    old = [_line('', translation='甲', id=1), _line('', translation='乙', id=2, character='b')]
    new = [_line('c', character='c'), _line('a'), _line('b', character='b')]
    result = merge_translations(old, [], {'dialogues': new})
    assert [r['translated_text'] for r in result['dialogues']] == ['', '甲', '乙']


@pytest.mark.parametrize('edit', ['{i}abcdefghij{/i}', 'abcdefghij!', 'abcdefghiX'])
def test_fuzzy_cannot_consume_later_exact_text_even_when_speaker_changes(edit):
    old = [_line('old', 'abcdefghij', '手改', id=1)]
    new = [_line('inserted', edit), _line('renamed', 'abcdefghij', character='b')]
    result = merge_translations(old, [], {'dialogues': new})
    assert [r['translated_text'] for r in result['dialogues']] == ['', '手改']
    assert result['review'] == result['obsolete'] == []
    assert result['stats'] == dict(carried=1, edited=0, new=1, still_untranslated=0,
                                   obsolete=0, review=0)


@pytest.mark.parametrize('keys', [False, True])
def test_tag_only_units_precede_text_fallback_without_copying_old_bindings(keys):
    first = {'tl_unit_key': 'first'} if keys else {}
    second = {'tl_unit_key': 'second'} if keys else {}
    old = [
        _line('first', 'Yes.', '同意', id=1, _decision_row=1, _name_binding=('Yes.',), **first),
        _line('second', '{b}Yes.{/b}', '收到', id=2, character='b', **second),
    ]
    new = [_line('first', '{i}Yes.{/i}', **first),
           _line('second', 'Yes.', character='b', **second)]
    result = merge_translations(old, [], {'dialogues': new})
    assert [r['translated_text'] for r in result['dialogues']] == ['同意', '收到']
    assert all('_name_binding' not in r and '_decision_row' not in r for r in result['dialogues'])
    assert result['stats'] == dict(carried=0, edited=2, new=0, still_untranslated=0,
                                   obsolete=0, review=0)
    assert result['review'] == result['obsolete'] == []
    assert old[0]['_decision_row'] == 1 and old[0]['_name_binding'] == ('Yes.',)
    assert all(not r['is_translated'] for r in new)


def test_tag_change_cannot_take_exact_unit_or_cross_speakers_or_layers():
    old = [_line('same', translation='原译', id=1, _decision_row=1)]
    for changed, exact in [
        (_line('same', '{i}Yes.{/i}'), _line('same', tl_file='moved.rpy')),
        (_line('same', '{i}Yes.{/i}', character='b'), _line('other')),
        (_line('same', '{i}Yes.{/i}', tl_language='Chinese'), _line('other')),
    ]:
        result = merge_translations(old, [], {'dialogues': [changed, exact]})
        assert [r['translated_text'] for r in result['dialogues']] == ['', '原译']
        assert result['dialogues'][1]['_decision_row'] == 1
        assert result['stats']['carried'] == 1 and result['stats']['edited'] == 0


def test_moved_context_tags_keep_their_exact_text_translations():
    old = [_line('strings', 'Open{#verb}', '打开', id=1, tl_seq=0),
           _line('strings', 'Open{#state}', '开启中', id=2, tl_seq=1)]
    new = [_line('strings', 'Open{#state}', tl_seq=0),
           _line('strings', 'Open{#verb}', tl_seq=1)]
    result = merge_translations([], old, {'ui_texts': new})
    assert [r['translated_text'] for r in result['ui_texts']] == ['开启中', '打开']
    assert result['stats']['carried'] == 2


def test_tag_index_skips_pending_and_consumed_rows_in_both_speaker_scopes():
    old = [_line(f'old{i}', 'abcdefghij', str(i), id=i) for i in range(1, 4)]
    new = [_line('edit', 'abcdefghiX'), _line('same', '{b}abcdefghij{/b}'),
           _line('other', '{i}abcdefghij{/i}', character='b'),
           _line('extra', '{b}abcdefghij{/b}')]
    result = merge_translations(old, [], {'dialogues': new})
    assert [r['translated_text'] for r in result['dialogues']] == ['', '2', '3', '']
    assert [(r['status'], r['old_translation']) for r in result['review']] == [('pending', '1')]
    assert [r['translated_text'] for r in result['obsolete']] == ['1']


@pytest.mark.parametrize('prefix', ['old', 'renamed'])
def test_batch_tag_changes_do_not_score_unrelated_lines(monkeypatch, prefix):
    count = 100
    old = [_line(f'old{i}', f'Line {i}', str(i), id=i + 1) for i in range(count)]
    new = [_line(f'{prefix}{i}', f'{{i}}Line {i}{{/i}}') for i in reversed(range(count))]

    def unexpected(*args, **kwargs):
        pytest.fail('标签归一化命中不应逐对计算相似度')

    monkeypatch.setattr(project_update.difflib, 'SequenceMatcher', unexpected)
    result = merge_translations(old, [], {'dialogues': new})
    assert [r['translated_text'] for r in result['dialogues']] == [
        str(i) for i in reversed(range(count))]
    assert result['stats']['edited'] == count
    assert result['review'] == result['obsolete'] == []


def test_many_identical_insertions_do_not_reuse_or_displace_old_rows():
    count = 500
    old = [_line(f's{i}', translation=str(i), id=i + 1) for i in range(count)]
    new = [_line(f'insert{i}') for i in range(count)]
    new.extend(_line(f's{i}') for i in reversed(range(count)))
    result = merge_translations(old, [], {'dialogues': new})
    assert [r['translated_text'] for r in result['dialogues']] == (
        [''] * count + [str(i) for i in reversed(range(count))])
    assert result['stats']['new'] == result['stats']['carried'] == count


def test_untranslated_unit_keeps_decision_and_official_translation():
    old = [_line('keep', id=1, _decision_row=1), _line('blank', id=2)]
    new = [_line('extra'), _line('blank'), _line('keep', translation='官译')]
    result = merge_translations(old, [], {'dialogues': new})
    assert [(r['translated_text'], r.get('_decision_row')) for r in result['dialogues']] == [
        ('', None), ('', None), ('官译', 1)]
    assert result['stats'] == dict(carried=1, edited=0, new=1, still_untranslated=1,
                                   obsolete=0, review=0)


def test_fuzzy_reviews_keep_new_indices_and_obsolete_keeps_old_order():
    old = [
        _line('other', 'abcdefghiX', '异角色', id=9, character='b'),
        _line('gone', 'abcdefghij', '同角色', id=3),
        _line('keep', translation='保留', id=4),
        _line('removed', '1234567890', '删除', id=1),
        _line('legacy', 'abcd', '空层', id=2, tl_language=''),
    ]
    ui = [_line('strings', '0123456789', '按钮', id=1)]
    new = {
        'layers': {'chinese': {}, 'Chinese': {}},
        'dialogues': [_line('insert'), _line('keep'), _line('changed', 'abcdefghiY'),
                      _line('tag', '{i}abcd{/i}')],
        'ui_texts': [_line('strings', '0123456789!')],
    }
    merged = merge_translations(old, ui, new)
    assert [(r['target_kind'], r['target_index'], r['status'], r['old_translation'])
            for r in merged['review']] == [
        ('dialogue', 2, 'pending', '同角色'), ('ui', 0, 'applied', '按钮')]
    assert [r['translated_text'] for r in merged['obsolete']] == ['异角色', '同角色', '删除', '空层']
    assert merged['stats'] == dict(carried=1, edited=1, new=3, still_untranslated=0,
                                   obsolete=4, review=1)


def test_repeated_fuzzy_insertions_compare_each_old_text_once_per_scope(monkeypatch):
    count = 60
    old = [_line('old', 'abcdefghij', str(i), id=i + 1) for i in range(count)]
    new = [_line('insert', 'abcdefghij!') for _ in range(count)]
    old.append(_line('other', 'unrelated', '失效', id=count + 1))
    new.extend(_line('extra') for _ in range(count))
    comparisons = 0
    matcher = project_update.difflib.SequenceMatcher

    def counted(*args, **kwargs):
        nonlocal comparisons
        comparisons += 1
        return matcher(*args, **kwargs)

    monkeypatch.setattr(project_update.difflib, 'SequenceMatcher', counted)
    result = merge_translations(old, [], {'dialogues': new})
    assert [r['translated_text'] for r in result['dialogues']] == (
        [str(i) for i in range(count)] + [''] * count)
    assert result['stats']['edited'] == result['stats']['new'] == count
    assert comparisons <= 3 * count
