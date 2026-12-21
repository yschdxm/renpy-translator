"""角色与称呼工作台例句：完整码点范围、去重、截断边界与报告兼容性。"""
from database import ProjectDatabase
from services.name_policy import (
    ROLE_EXAMPLE_HIGHLIGHT_LIMIT,
    ROLE_EXAMPLE_TEXT_LIMIT,
    _role_example,
    build_role_report,
)


def test_role_example_returns_complete_codepoint_ranges_only():
    excerpt, highlights = _role_example(
        '😀 May met May.',
        [(2, 5), (10, 13), (10, 13), (11, 14), (-1, 2), (4, 2), (5, 5), (0, 99)],
    )
    assert excerpt == '😀 May met May.'
    assert highlights == [
        {'start': 2, 'end': 5, 'text': 'May'},
        {'start': 10, 'end': 13, 'text': 'May'},
    ]
    for span in highlights:
        assert excerpt[span['start']:span['end']] == span['text']


def test_role_example_clips_incomplete_highlight_and_bounds_count():
    original = 'a' * (ROLE_EXAMPLE_TEXT_LIMIT - 2) + 'May'
    excerpt, highlights = _role_example(original, [(0, 1), (158, 161)])
    assert len(excerpt) == ROLE_EXAMPLE_TEXT_LIMIT
    assert excerpt == original[:ROLE_EXAMPLE_TEXT_LIMIT]
    assert highlights == [{'start': 0, 'end': 1, 'text': 'a'}]

    many = 'May ' * (ROLE_EXAMPLE_HIGHLIGHT_LIMIT + 4)
    spans = [(index * 4, index * 4 + 3) for index in range(ROLE_EXAMPLE_HIGHLIGHT_LIMIT + 4)]
    _excerpt, bounded = _role_example(many, spans)
    assert len(bounded) == ROLE_EXAMPLE_HIGHLIGHT_LIMIT
    assert bounded[-1]['text'] == 'May'


def test_role_report_samples_highlight_every_match_and_deduplicate(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'role-examples.db'))
    try:
        db.insert_characters([
            dict(variable='may', display_name='May', cn_name='梅'),
            dict(variable='all', display_name='All', cn_name='众人'),
        ])
        db.insert_dialogues([
            dict(character='may', original_text='😀 May met May and May.'),
            dict(character='may', original_text='😀 May met May and May.'),
            dict(character='all', original_text='All is well.'),
            dict(character='may', original_text='I met May.'),
        ])
        db.refresh_name_sources()
        report = build_role_report(db)

        may = next(role for role in report['roles'] if role['display_name'] == 'May')
        assert [sample['original'] for sample in may['samples']] == [
            '😀 May met May and May.', 'I met May.',
        ]
        assert may['samples'][0]['highlights'] == [
            {'start': 2, 'end': 5, 'text': 'May'},
            {'start': 10, 'end': 13, 'text': 'May'},
            {'start': 18, 'end': 21, 'text': 'May'},
        ]
        assert may['samples'][0]['raw'] == ''
        assert may['samples'][0]['speaker'] == 'may'

        speaker = next(role for role in report['speaker_suggestions'] if role['display_name'] == 'All')
        assert speaker['samples'][0]['original'] == 'All is well.'
        assert speaker['samples'][0]['highlights'] == [{'start': 0, 'end': 3, 'text': 'All'}]
        assert {'file', 'line', 'speaker', 'kind', 'key'} <= set(speaker['samples'][0])
    finally:
        db.close()
