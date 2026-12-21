"""Production-realistic flow tests for name_template multilingual, dynamic, and boundary policies."""

import json

import pytest

from services.name_matching.language import LanguageConfig
from services.name_template import (
    NameTemplates,
    RULESET_LEGACY,
    RULESET_V3,
    evaluate_shared_dynamic_group,
    is_anonymous_label,
    validate,
    validate_result,
)


def test_evaluate_shared_dynamic_group_block_reasons():
    # Missing source_var, too few members, inconsistent display names
    ev = evaluate_shared_dynamic_group('', [
        dict(id=1, display_name='Erik', is_dynamic=True),
    ])
    assert ev['eligible'] is False
    assert '缺少共享动态变量来源' in ev['block_reasons']
    assert '共用动态变量组至少需要 2 个有效角色' in ev['block_reasons']

    ev_diff = evaluate_shared_dynamic_group('er_name', [
        dict(id=1, display_name='Erik', is_dynamic=True),
        dict(id=2, display_name='Eric', is_dynamic=True),
    ])
    assert ev_diff['eligible'] is False
    assert '动态角色当前显示名不一致' in ev_diff['block_reasons']

    # Scope conflict and partial parse completeness
    ev_conflict = evaluate_shared_dynamic_group('hero_name', [
        dict(id=1, display_name='Alex', is_dynamic=True, scope_conflict=True, conflict_reason='跨章节默认值冲突'),
        dict(id=2, display_name='Alex', is_dynamic=True, parse_completeness='partial'),
    ])
    assert ev_conflict['eligible'] is False
    assert '跨章节默认值冲突' in ev_conflict['block_reasons']
    assert '动态变量源码解析不完整，暂不自动归组' in ev_conflict['block_reasons']

    # Distinct display name override and inconsistent policy modes
    ev_policy = evaluate_shared_dynamic_group(
        'er_name',
        [
            dict(id=1, display_name='Erik', is_dynamic=True),
            dict(id=2, display_name='Erik', is_dynamic=True),
        ],
        policy_modes={1: 'proper', 2: 'review'},
        distinct_display_names={'Erik'},
    )
    assert ev_policy['eligible'] is False
    assert '这些角色的正文关联策略不一致，请先统一设置' in ev_policy['block_reasons']
    assert '已显式标为不同人，保持待定' in ev_policy['block_reasons']


def test_is_anonymous_label_edge_cases():
    assert is_anonymous_label('') is True
    assert is_anonymous_label('???') is True
    assert is_anonymous_label('…') is True
    assert is_anonymous_label('A') is False
    assert is_anonymous_label('123') is False


def test_name_templates_shared_dynamic_surface_form_and_invalid_snapshot():
    chars = [
        dict(id=1, variable='er', display_name='Erik', cn_name='埃里克',
             is_dynamic=True, dynamic_source_var='Erik_name', has_player_input=False),
        dict(id=2, variable='erg', display_name='Erik', cn_name='埃里克',
             is_dynamic=True, dynamic_source_var='Erik_name', has_player_input=False),
    ]
    # Broken JSON snapshot is ignored rather than crashing.
    sf_broken = dict(
        character_id=1, lang='und', surface_form='Erik',
        form_type='shared_dynamic_spelling', auto_link=1, identity_snapshot='{broken',
    )
    nt_broken = NameTemplates(chars, surface_forms=[sf_broken])
    assert 'Erik' in nt_broken.shared_dynamic_spelling_primary
    res = nt_broken.analyze('Erik smiled.')
    assert res['occurrences'][0]['reason_code'] == 'shared_dynamic_confirmed'
    assert res['source_template'] == '@@RTN1@@ smiled.'

    # Player input disqualifies shared dynamic confirmation even if row exists.
    chars_input = [
        dict(chars[0], has_player_input=True),
        dict(chars[1]),
    ]
    nt_input = NameTemplates(chars_input, surface_forms=[sf_broken])
    assert 'Erik' not in nt_input.shared_dynamic_spelling_primary

    # Both members speaker_only -> excluded from body matching completely.
    nt_spk = NameTemplates(chars, policies={1: 'speaker_only', 2: 'speaker_only'})
    assert 'Erik' not in nt_spk.shared_dynamic_var_by_spelling
    res_spk = nt_spk.analyze('Erik waits.')
    assert res_spk['occurrences'][0]['reason_code'] == 'speaker_only'


def test_name_templates_confirmed_alias_and_distinct_duplicates():
    chars = [
        dict(id=1, variable='j1', display_name='José', cn_name='何塞'),
        dict(id=2, variable='s1', display_name='Sam', cn_name='山姆'),
        dict(id=3, variable='s2', display_name='Sam', cn_name='山姆'),
    ]
    sf_alias = dict(
        character_id=1, lang='es', surface_form='Jose',
        form_type='alias', auto_link=1,
    )
    nt = NameTemplates(chars, surface_forms=[sf_alias], distinct_display_names={'Sam'})
    res_es = nt.analyze('Hola Jose.', lang='es')
    assert res_es['occurrences'][0]['decision'] == 'auto'
    assert res_es['occurrences'][0]['reason_code'] == 'confirmed_surface_form'

    res_dup = nt.analyze('Sam arrived.')
    assert res_dup['occurrences'][0]['decision'] == 'ambiguous'
    assert res_dup['occurrences'][0]['reason_code'] == 'duplicate_name_distinct'


def test_name_templates_ui_speaker_conflict_and_ambiguous_special_chars():
    chars = [
        dict(id=1, variable='doc_spk', display_name='Doctor', cn_name='医生'),
        dict(id=2, variable='doc_body', display_name='Doctor', cn_name='博士'),
        dict(id=3, variable='weird', display_name='A@B', cn_name='奇名'),
    ]
    nt = NameTemplates(chars, policies={1: 'speaker_only'})
    spk, other = nt.ui_speaker_conflict_ids('Doctor')
    assert spk == ['1'] and other == ['2']
    assert nt.ui_speaker_conflict_ids('   ') == ([], [])

    res_ui = nt.analyze('Doctor', kind='ui')
    assert res_ui['occurrences'][0]['reason_code'] == 'ui_identity_conflict'
    assert res_ui['source_template'] == ''

    res_weird = nt.analyze('Hello A@B today.')
    assert res_weird['occurrences'][0]['reason_code'] == 'ambiguous_word'


def test_name_templates_turkish_possessive_and_unknown_lang_conservatism():
    chars = [
        dict(id=1, variable='ah', display_name='Ahmet', cn_name='艾哈迈德'),
        dict(id=2, variable='mk', display_name='May', cn_name='梅'),
    ]
    nt = NameTemplates(chars, language_config=LanguageConfig(project_language='tr'))
    res_tr = nt.analyze("Ahmet'in kitabı burada.", lang='tr')
    assert res_tr['occurrences'][0]['reason_code'] == 'inflected_form_candidate'
    assert res_tr['occurrences'][0]['suffix'] == "'in"
    assert res_tr['source_template'] == ''

    # Unknown language still treats ambiguous Latin word "May" conservatively.
    nt_und = NameTemplates(chars, ruleset=RULESET_V3)
    res_und = nt_und.analyze('May I come in?', lang='und')
    assert res_und['occurrences'][0]['decision'] in ('ambiguous', 'excluded')
    assert res_und['source_template'] == ''

    # Legacy ruleset path for _effective_ambiguous_and_hints.
    nt_leg = NameTemplates(chars, ruleset=RULESET_LEGACY)
    res_leg = nt_leg.analyze('May smiled.', lang='en')
    assert res_leg['occurrences'][0]['decision'] == 'ambiguous'


def test_name_templates_vietnamese_compound_place_and_ja_ko_suffixes():
    chars = [
        dict(id=1, variable='ha', display_name='Hà', cn_name='河'),
        dict(id=2, variable='ar', display_name='Arisu', cn_name='爱丽丝'),
    ]
    nt = NameTemplates(chars, ruleset=RULESET_V3)
    res_vi = nt.analyze('Tôi đi Hà Nội hôm nay.', lang='vi')
    occ_vi = [o for o in res_vi['occurrences'] if o['text'] == 'Hà']
    assert occ_vi and occ_vi[0]['decision'] == 'ambiguous'
    assert occ_vi[0]['reason_code'] == 'compound_name_boundary'

    # Japanese particle suffix recognized even without project language configured.
    res_ja = nt.analyze('Arisuは笑った。')
    assert res_ja['occurrences'][0]['text'] == 'Arisu'
    assert res_ja['occurrences'][0]['decision'] == 'auto'


def test_name_templates_spaceless_cjk_longer_name_blocked_and_uncertain():
    chars = [
        dict(id=1, variable='zs', display_name='张三', cn_name='张三'),
        dict(id=2, variable='zsf', display_name='张三丰', cn_name='张三丰'),
        dict(id=3, variable='lm', display_name='李明', cn_name='李明'),
    ]
    nt = NameTemplates(chars, ruleset=RULESET_V3)
    # Longer name 张三丰 must not be truncated into 张三.
    res_long = nt.analyze('张三丰来了。', lang='zh')
    assert [o['text'] for o in res_long['occurrences']] == ['张三丰']

    # Unclear adjacent CJK characters remain uncertain instead of blindly masking.
    res_unc = nt.analyze('我和李明去商店。', lang='zh')
    assert res_unc['occurrences']
    assert res_unc['occurrences'][0]['text'] == '李明'


def test_name_templates_russian_inflection_homograph_collision():
    chars = [
        dict(id=1, variable='an', display_name='Анна', cn_name='安娜'),
        dict(id=2, variable='al', display_name='Алексей', cn_name='阿列克谢'),
    ]
    nt = NameTemplates(chars, ruleset=RULESET_V3, language_config=LanguageConfig(project_language='ru'))
    res = nt.analyze('Я видел Анну и Алексея.', lang='ru')
    inf_occs = [o for o in res['occurrences'] if o['reason_code'] == 'inflected_form_candidate']
    assert inf_occs
    assert res['source_template'] == ''


def test_name_templates_lowercase_common_label_and_reserved_conflict():
    chars = [
        dict(id=1, variable='doc', display_name='Doctor', cn_name='医生'),
        dict(id=2, variable='al', display_name='Alice', cn_name='爱丽丝'),
        dict(id=3, variable='gr', display_name='Guard', cn_name='守卫'),
    ]
    nt = NameTemplates(chars, ruleset=RULESET_V3)
    res_low = nt.analyze('The doctor is here.', lang='en')
    assert res_low['occurrences'][0]['decision'] == 'ambiguous'
    assert res_low['occurrences'][0]['reason_code'] == 'speaker_label_candidate'

    # Lowercase common noun in body triggers ordinary_word_context exclusion when not a speaker hint.
    res_noun = nt.analyze('The guard stood by the gate.', lang='en')
    assert res_noun['occurrences'][0]['decision'] in ('excluded', 'ambiguous')

    # Literal reserved marker blocks automatic templating.
    res_res = nt.analyze('Alice saw @@RTN99@@.')
    assert res_res['has_reserved'] is True
    assert res_res['source_template'] == ''
    assert res_res['occurrences'][0]['reason_code'] == 'reserved_conflict'


def test_name_templates_bind_edit_prepare_and_validate_result():
    chars = [
        dict(id=1, variable='a', display_name='Alice', cn_name='爱丽丝'),
        dict(id=2, variable='b', display_name='B', cn_name=''),
    ]
    nt = NameTemplates(chars)
    assert nt.bind_with_spans('', '爱丽丝') == ('', [])
    assert nt.bind_with_spans('@@RTN99@@', '不存在') == ('', [])
    assert nt.bind_with_spans('@@RTN1@@', '没有出现') == ('', [])

    # edit() returns '' when previous template has an invalid token id or no unchanged spans.
    assert nt.edit('@@RTN99@@ smiled', 'Alice smiled') == ''
    assert nt.edit('@@RTN1@@ smiled', '完全重写了') == ''

    # prepare() discards stale approved template referencing deleted character ID.
    items = [{'id': 10, 'original_text': 'Alice waved.'}]
    masked, prompt = nt.prepare(items, 'Translate:', approved={10: '@@RTN99@@ waved.'})
    assert masked[0]['name_template'] == '@@RTN1@@ waved.'
    assert '@@RTN1@@ = Alice' in prompt

    # validate_result() protects literal reserved tokens on non-template lines.
    validate('@@RTN1@@ hi', '@@RTN1@@ 你好')
    with pytest.raises(ValueError, match='人名标记'):
        validate_result({'original_text': 'plain', 'name_template': ''}, 'bad @@RTN1@@')
    validate_result({'original_text': 'lit @@RTN1@@', 'name_template': ''}, '译文 @@RTN1@@')
