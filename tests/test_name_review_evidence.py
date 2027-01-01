"""译文线索按角色汇总，双向证据仅供确认，任何不确定位置仍能复核。"""
import pytest

from database import ProjectDatabase
from services.name_matching.resources import SUPPORTED_40_LANGUAGES
from services.name_policy import (
    apply_policy_changes, apply_policy_undo, build_role_report, preview_policy_changes, preview_policy_undo,
)
from services.name_review import build_templates, group, page
from services.review_plan import Request, ReviewPageIn, plan
from tests.test_name_review_generic_labels import _names, _row


MEDIA = dict(zip(SUPPORTED_40_LANGUAGES, (
    'Movie', 'Película', 'Film', 'Filme', 'Film', 'Film', 'Film', 'Film', 'Film', 'Film',
    'Elokuva', 'Film', 'Film', 'Film', 'Film', 'Film', 'Phim', 'Film', 'Filem', 'Pelikula',
    'Фильм', 'Фільм', 'Филм', 'Филм', 'Ταινία', 'فيلم', 'فیلم', 'סרט', 'فلم',
    'फ़िल्म', 'চলচ্চিত্র', 'चित्रपट', 'திரைப்படம்', 'సినిమా', '电影', '映画', '영화', 'ภาพยนตร์', 'ភាពយន្ត', 'ရုပ်ရှင်',
), strict=True))


@pytest.mark.parametrize('lang,label', MEDIA.items())
def test_translated_label_still_has_an_actionable_role(lang, label):
    names = _names((label, 'MediaTitle'), ('Nova', 'RealName'), lang=lang)
    r = _row(names, '…', 'MediaTitle')
    assert group(r) == 'check' and r['action_scope'] == 'role'
    assert r['candidates'] == [1] and not r['smart_candidate']
    assert not r['positions'] and not r['links']
    mixed = _row(names, '…', 'MediaTitle RealName')
    assert mixed['action_scope'] == 'occurrence' and mixed['candidates'] == [1, 2]
    assert _row(names, '…', 'RealName')['action_scope'] == 'occurrence'


@pytest.mark.parametrize('lang,label', [
    ('en', 'Young Woman'), ('en', 'Tall Man'), ('es', 'Mujer joven'), ('fr', 'Jeune homme'),
    ('de', 'Junger Mann'), ('ru', 'Молодая женщина'), ('zh-Hant', '年輕女子'), ('ja', '若い男'),
    ('ko', '젊은 남자'), ('ar', 'رجل مسن'), ('vi', 'Người đàn ông trẻ'),
])
def test_compound_label_is_grouped_but_names_are_not(lang, label):
    names = _names((label, 'Somebody'), ('Rose Smith', 'RealName'), lang=lang)
    assert _row(names, '…', 'Somebody')['action_scope'] == 'role'
    assert _row(names, '…', 'RealName')['action_scope'] == 'occurrence'


def test_reverse_role_roundtrip_and_filter(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'case.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='en')
        db.insert_characters([dict(variable=v, display_name=v, cn_name=t)
                              for v, t in [('Film', '影片'), ('Nova', '诺瓦'), ('Nora', '诺拉')]])
        db.insert_dialogues([dict(original_text=f'Example {i}.', translated_text=t, is_translated=1)
                             for i, t in enumerate(['影片', '影片', '诺瓦', '诺拉', '诺瓦'])])
        rep = build_role_report(db)
        s, = rep['speaker_suggestions']
        assert s['pending_rows'] == s['reverse_rows'] == 2 and s['suggested_mode'] == 'auto'
        assert s['samples'][0]['raw'] == '影片' and s['samples'][0]['highlights'] == []
        assert s['samples'][0]['reverse_spans'] == [dict(start=0, end=2, text='影片')]
        req = ReviewPageIn(pending=True, deep=True, tab='check', candidate_id=2, selection=True, size=1)
        selected = page(db, req)
        assert selected['total'] == 2 and len(selected['rows']) == 1
        assert selected['rows'][0]['reverse_spans'] == [dict(start=0, end=2, text='诺瓦')]
        assert [r['key'] for r in selected['chosen']] == ['dialogue-3', 'dialogue-5']
        assert not page(db, req.model_copy(update={'candidate_id': 999}))['chosen']
        assert selected['candidate_counts'] == {2: 2, 3: 1}
        for scope in ('filtered', 'selected'):
            preview, targets = plan(db, Request(domain='names', mode='deep', scope=scope,
                                    filters=req.model_dump(), keys=['dialogue-3', 'dialogue-4', 'dialogue-5']))
            assert preview['total'] == 2
            assert {r['key'] for r in targets} == {'dialogue-3', 'dialogue-5'}
        ops = [dict(op='set_policy', character_id=1, mode='auto', confirm_auto=True)]
        preview = preview_policy_changes(db, ops)
        assert preview['impact']['affected_rows'] == 2
        apply_policy_changes(db, ops, preview['digest'])
        assert not build_role_report(db)['speaker_suggestions']
        assert page(db, req.model_copy(update={'candidate_id': 1}))['total'] == 2
        undo = preview_policy_undo(db)
        assert undo['impact']['affected_rows'] == 2
        apply_policy_undo(db, undo['history_id'], undo['digest'])
        assert build_role_report(db)['speaker_suggestions'][0]['pending_rows'] == 2
        exclude = [dict(op='set_policy', character_id=1, mode='speaker_only')]
        preview = preview_policy_changes(db, exclude)
        assert preview['impact']['affected_rows'] == 2
        apply_policy_changes(db, exclude, preview['digest'])
        assert not build_role_report(db)['speaker_suggestions']
        assert group(db.review_index(True, True)['dialogue-1']) == 'more'
    finally:
        db.close()


@pytest.mark.parametrize('lang,label,source', [
    ('en', 'Grace', 'Grace'), ('en', 'The Stars', 'the Stars'), ('fr', 'Les Anges', 'les Anges'),
    ('es', 'Los Amigos', 'los Amigos'), ('de', 'Die Wellen', 'die Wellen'),
])
def test_unique_target_supports_review_only(lang, label, source):
    names = _names((label, '星光组合'), lang=lang)
    row = _row(names, f'... {source}!', '星光组合！')
    assert group(row) == 'ready' and row['positions'][0]['decision'] == 'bind'
    assert build_templates(row, row['links'], names) == ('... @@RTN1@@!', '@@RTN1@@！')
    assert not names.source(f'... {source}!')
    for raw in ('星光', '星光组合 星光组合', '[星光组合]', '星光组合物'):
        assert group(_row(names, f'... {source}!', raw)) == 'check'


def test_no_inference_when_ambiguous_or_overridden():
    for opts in ({'policies': {1: 'review'}}, {'ruleset': 'v2'}, {'ruleset': 'legacy'}):
        names = _names(('Movie', '影片'), **opts)
        assert _row(names, '…', '影片')['action_scope'] == 'occurrence'
    for labels in [(('Rose', '罗丝'), ('Rosa', '罗丝')), (('Rose', '罗丝'), ('Ross', '罗丝琳'))]:
        assert group(_row(_names(*labels), 'Rose!', '罗丝琳！' if labels[1][1] == '罗丝琳' else '罗丝！')) == 'check'
    names = _names(('Grace', '格蕾丝'), policies={1: 'review'})
    assert group(_row(names, 'Grace!', '格蕾丝！')) == 'check'
    assert group(_row(_names(('The Stars', '星光组合')), 'THE STARS!', '星光组合！')) == 'check'


def test_legacy_missing_duplicate_keeps_existing_binding():
    names = _names(('Alex', '亚历克斯'), ('Alex', '亚历克斯'), ('Nova', '诺瓦'))
    row = _row(names, 'Nova met Alex.', '诺瓦与亚历克斯。', src='@@RTN3@@ met Alex.', dst='@@RTN3@@与亚历克斯。')
    assert row['action_scope'] == 'role' and row['historical_risk'] and row['bound'] == [3]
    assert row['positions'][0]['origin'] == 'legacy' and row['positions'][1]['decision'] == 'pending'
    extra = _row(names, 'Nova met Alex and Nova.', '诺瓦与亚历克斯。', src='@@RTN3@@ met Alex and Nova.', dst='@@RTN3@@与亚历克斯。')
    assert extra['action_scope'] == 'occurrence'


def test_emphatic_pronoun_keeps_duplicate_group():
    names = _names(('You', '甲方'), ('You', '乙方'))
    assert _row(names, 'YOU ARE HERE!', '你来了！')['action_scope'] == 'role'
    assert _row(names, 'YOU!', '甲方！')['action_scope'] == 'occurrence'
    assert _row(names, 'YOU ARE HERE!', '甲方来了！')['action_scope'] == 'occurrence'


def test_reverse_evidence_survives_ordinary_words_and_ineligible_longer_titles():
    names = _names(('Doctor', 'Dr. Alex'), ('Alexander', 'Alex'), ('Rose', '罗丝'))
    assert _row(names, '…', 'Dr. Alex!')['candidates'] == [2]
    assert _row(names, 'I got a rose from her.', '罗丝送了我一朵玫瑰。')['candidates'] == [3]


def test_mixed_shouting_does_not_hide_other_names():
    names = _names(('You', '甲方'), ('You', '乙方'), ('Nova', '诺瓦'))
    row = _row(names, 'YOU ARE HERE!', '诺瓦，你来了！')
    assert row['action_scope'] == 'occurrence' and row['smart_candidate']


def test_longer_historical_spelling_cannot_replace_title():
    names = _names(('Grace', 'Gracia'), history={'Grace': 'Doña Gracia'})
    row = _row(names, 'Grace!', 'Doña Gracia!')
    assert group(row) == 'check' and row['unresolved_spans'] and not row['links']


@pytest.mark.parametrize('name,target,mode,original,raw,affected', [
    ('Film', '影片', 'auto', '…', '影片 诺瓦', 0),
    ('Woman', '女人', 'proper', '…', '女人', 1),
    ('Grace', '格蕾丝', 'auto', 'Grace!', '格蕾丝！', 1),
])
def test_impact_matches_actual_review_changes(name, target, mode, original, raw, affected):
    from services.name_matching.language import LanguageConfig
    from services.name_policy import _compute_impact

    names = _names((name, target), ('Nova', '诺瓦'), ('Phone', '电话'))
    rows = [dict(id=i, original=o, raw=t, kind='dialogue', src=src, dst='', is_translated=1, reviewed=0)
            for i, (o, t, src) in enumerate([(original, raw, ''), ('Phone!', '电话!', '@@RTN3@@!')], 1)]
    state = dict(ruleset='v3', policies=[], identities=[], distinct=[])
    after = dict(state, policies=[dict(character_id=1, display_name=name, mode=mode)])

    def impact():
        return _compute_impact(list(names.char_by_id.values()), rows, state, after, collect_diffs=True,
                               language_config=LanguageConfig(mode='locked', project_language='en'))

    result = impact()
    assert result['affected_rows'] == affected
    assert not result['_template_diffs'] and not result['source_refreshed']
    rows[0]['raw'] += '!'
    assert (result['impact_digest'] != impact()['impact_digest']) == bool(affected)


def test_single_filtered_selection_does_not_default_to_ready(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'one.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='en')
        db.insert_characters([dict(variable='g', display_name='Grace', cn_name='格蕾丝')])
        db.insert_dialogues([dict(original_text=o, translated_text='格蕾丝！', is_translated=1)
                             for o in ('Grace!', '…')])
        idx = db.review_index(True, True)
        assert group(idx['dialogue-1']) == 'ready'
        assert group(idx['dialogue-2']) == 'check'
        for extra in ({}, {'tab': 'check'}):
            req = Request(domain='names', mode='one', scope='selected', keys=['dialogue-2'],
                          filters=dict(candidate_id=1, pending=True, deep=True, **extra))
            _, rows = plan(db, req)
            assert [r['key'] for r in rows] == ['dialogue-2']
        query = ReviewPageIn(tab='ready', candidate_id=1, pending=True, deep=True)
        preview = page(db, query)
        assert preview['total'] == 1 and not db._review_rows(True)[0]['dst']
        db.apply_reviews([], True, True, query=query, digest=preview['digest'])
        saved, pending = db._review_rows(True)
        assert saved['src'] == '@@RTN1@@!' and saved['dst'] == '@@RTN1@@！'
        assert saved['reviewed'] == 1 and saved['raw'] == '格蕾丝！'
        assert not pending['reviewed'] and not pending['dst']
    finally:
        db.close()


def test_ineligible_longer_target_does_not_prove_identity():
    names = _names(('Rose', '罗丝'), ('Woman', '夫人 罗丝'))
    row = _row(names, 'Rose!', '夫人 罗丝！')
    assert group(row) == 'check' and row['candidates'] == [1] and not row['links']


@pytest.mark.parametrize('lang,label', [
    ('fr-CA', 'Cinéma'), ('es-419', 'Película'), ('sr-Latn', 'Komšija'),
    ('nb', 'Nabo'), ('zh-Hant', '電影'), ('tr', 'FİLM'),
])
def test_review_label_language_variants(lang, label):
    import unicodedata
    names = _names((unicodedata.normalize('NFD', label), 'MediaTitle'), lang=lang)
    assert _row(names, '…', 'MediaTitle')['action_scope'] == 'role'
    assert not _row(names, '…', '[MediaTitle]')['candidates']
    names.language_config.row_overrides['dialogue-1'] = 'ko'
    assert _row(names, '…', 'MediaTitle')['action_scope'] == 'occurrence'


@pytest.mark.parametrize('lang,label', [('en', 'Movie'), ('ja', '映画'), ('ar', 'فيلم')])
def test_role_group_does_not_capture_aliases_or_dynamic_names(lang, label):
    from services.name_matching.language import LanguageConfig
    from services.name_template import NameTemplates

    for extra in (dict(is_dynamic=True), dict(aliases=['Alias']), dict(has_player_input=True)):
        names = NameTemplates([dict(id=1, display_name=label, cn_name='MediaTitle', **extra)],
                              language_config=LanguageConfig(mode='locked', project_language=lang))
        assert _row(names, '…', 'MediaTitle')['action_scope'] == 'occurrence'


def test_reverse_highlights_use_exact_match_ranges_without_binding():
    names = _names(('Nova', 'José'), ('Nora', 'José'), ('Lucia', '露西亚'), ('Woman', '女人'))
    raw = '😀 Jose\u0301 [José] {font=José}José{/font} Josés 女人 露西亚'
    row = _row(names, '…', raw)
    assert row['candidates'] == [1, 2, 3]
    assert row['reverse_spans'] == [
        dict(start=2, end=7, text='Jose\u0301'),
        dict(start=raw.index('}José') + 1, end=raw.index('}José') + 5, text='José'),
        dict(start=len(raw) - 3, end=len(raw), text='露西亚'),
    ]
    assert not row['positions'] and not row['links']
    assert not _row(names, 'Lucia!', '露西亚').get('reverse_spans')
    assert not _row(names, '…', raw, reviewed=-1).get('reverse_spans')
    assert not _row(names, '…', raw, is_translated=False).get('reverse_spans')


def test_reverse_role_sample_keeps_late_match_visible(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'long.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='en')
        db.insert_characters([dict(variable='m', display_name='Movie', cn_name='影片')])
        db.insert_dialogues([dict(original_text='…', translated_text='😀' * 200 + '影片！', is_translated=1)])
        sample = build_role_report(db)['speaker_suggestions'][0]['samples'][0]
        span, = sample['reverse_spans']
        assert len(sample['raw']) <= 160 and sample['raw'][span['start']:span['end']] == '影片'
    finally:
        db.close()
