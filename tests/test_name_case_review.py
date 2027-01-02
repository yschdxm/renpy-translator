"""人名审查区分原文大小写，涵盖角色冲突、反向译名与旧快照。"""

import unicodedata

import pytest

from database import ProjectDatabase
from services.name_matching.language import LanguageConfig
from services.name_matching.resources import LANGUAGE_PACKS, SUPPORTED_40_LANGUAGES
from services.name_review import classify, group
from services.name_snapshot import read_summary, refresh_stale_scan, save_scan
from services.name_template import NameTemplates
from tests.test_multilingual_40_languages import LANG_FIXTURES


def _names(*spellings, lang='en', **kwargs):
    return NameTemplates(
        [dict(id=i, display_name=s) for i, s in enumerate(spellings, 1)],
        language_config=LanguageConfig(mode='locked', project_language=lang), **kwargs,
    )


def _row(original, raw=''):
    return dict(id=1, kind='dialogue', original=original, raw=raw, is_translated=bool(raw),
                file='script.rpy', line=1, label='', speaker='', src='', dst='', reviewed=0)


def test_lowercase_excluded_before_collisions_and_queue_projection():
    names = _names('You', 'You', 'Woman', 'Woman', 'Alice')
    row, = classify(names, [_row('[you] Hey, you! {i}woman{/i}, you! Alice.')], {}, True)
    assert group(row) == 'ready'
    assert row['candidates'] == [5] and not row['smart_candidate']
    assert [(p['source'], p['source_n'], p['decision']) for p in row['positions']] == [
        ('you', 2, 'ordinary'), ('woman', 1, 'ordinary'), ('you', 3, 'ordinary'), ('Alice', 1, 'bind'),
    ]
    assert not row['role_unresolved_spans'] and not row['occurrence_unresolved_spans']
    assert classify(names, [_row('you, woman!')], {}, False) == []
    mixed = names.analyze('You, you! Woman, woman! YOU!')
    assert [s['text'] for s in mixed['unresolved_spans']] == ['You', 'Woman', 'YOU']


def test_reverse_translation_does_not_reopen_an_excluded_label():
    names = NameTemplates([dict(id=1, display_name='Woman', cn_name='女人'),
                           dict(id=2, display_name='Alice', cn_name='爱丽丝')],
                          language_config=LanguageConfig(mode='locked', project_language='en'))
    row, = classify(names, [_row('Hey, woman!', '嘿，女人！')], {}, True)
    assert group(row) == 'more' and not row['smart_candidate']
    other, = classify(names, [_row('Hey, woman!', '嘿，女人！爱丽丝！')], {}, True)
    assert other['candidates'] == [2] and group(other) == 'check'
    assert 'reverse_only' in other['reason_codes']


@pytest.mark.parametrize('lang', SUPPORTED_40_LANGUAGES)
def test_each_source_language_case_and_generic_labels(lang):
    fx = LANG_FIXTURES[lang]
    label, name = fx['common_name'], fx['name']
    names = _names(label, label, name, lang=lang)
    result = names.analyze(label)
    assert result['unresolved_spans'][0]['effective_candidates'] == ['1', '2']
    assert names.source(name) == '@@RTN3@@'
    if label.lower() != label:
        assert LANGUAGE_PACKS[lang].has_case
        lower = unicodedata.normalize('NFD', label.lower())
        result = names.analyze(f'{lower}! {name}!')
        assert [s['text'] for s in result['excluded_spans']] == [lower]
        assert not result['unresolved_spans']
        assert result['source_template'] == f'{lower}! @@RTN3@@!'
    else:
        assert not LANGUAGE_PACKS[lang].has_case
        assert not result['excluded_spans']
    # 所有标为通用说话人称呼的词，在默认策略下不能因唯一而直接替换。
    for hint in LANGUAGE_PACKS[lang].speaker_label_hints:
        assert not _names(hint, lang=lang).source(hint), (lang, hint)
        titled = hint[:1].upper() + hint[1:]
        assert not _names(titled, lang=lang).source(titled), (lang, titled)


@pytest.mark.parametrize('lang,display,word', [
    ('und', 'You', 'you'), ('en-US', 'Woman', 'woman'), ('en', 'you', 'you'),
    ('en', 'woman', 'woman'), ('en', 'Young Woman', 'young woman'),
    ('tr', 'Işık', 'ışık'), ('tr', 'İrem', 'irem'), ('vi', 'Người lạ', 'người lạ'),
    ('sr-Cyrl', 'Жена', 'жена'), ('sr-Latn', 'Žena', 'žena'), ('nb', 'Kvinne', 'kvinne'),
    ('el', 'Άνδρας', 'άνδρας'), ('es-419', 'Mujer', 'mujer'),
])
def test_case_applies_to_actual_spelling(lang, display, word):
    result = _names(display, lang=lang).analyze(word)
    assert [s['text'] for s in result['excluded_spans']] == [word]
    assert not result['unresolved_spans'] and not result['auto_links']


def test_lowercase_inflection_cannot_reopen_russian_candidate():
    for names in (_names('Иван', lang='ru'), _names('Иван', 'Ивана', lang='ru')):
        result = names.analyze('ивана, Ивана!')
        assert [s['text'] for s in result['excluded_spans']] == ['ивана']
        assert [s['text'] for s in result['unresolved_spans']] == ['Ивана']
        assert not result['auto_links']


def test_explicit_choices_and_intentional_spellings():
    for policy in ('review', 'proper'):
        assert _names('Woman', policies={1: policy}).analyze('Hey, woman!')['unresolved_spans']
    assert _names('ivy', 'd’Artagnan').source('ivy, d’Artagnan!') == '@@RTN1@@, @@RTN2@@!'
    names = NameTemplates([dict(id=1, display_name='Alice', aliases=['ally']),
                           dict(id=2, display_name='Player', is_dynamic=True)])
    assert len(names.analyze('Hello ally, player!', lang='en')['unresolved_spans']) == 2
    confirmed = _names('You', surface_forms=[
        dict(character_id=1, surface_form='you', lang='en', form_type='alias', auto_link=True),
    ])
    assert confirmed.source('Hey, you!') == 'Hey, @@RTN1@@!'
    assert confirmed.source('I saw you.') == 'I saw @@RTN1@@.'
    assert _names('You', policies={1: 'review'}).analyze('I saw you.')['unresolved_spans']
    for ruleset in ('v2', 'legacy'):
        assert _names('Woman', ruleset=ruleset).analyze('Hey, woman!')['unresolved_spans']


@pytest.mark.parametrize('lang,label', [('zh-Hans', '医生'), ('zh-TW', '醫生'), ('zh-Hant', '旁白')])
def test_chinese_script_variants_use_label_resources(lang, label):
    result = _names(label, lang=lang).analyze(label)
    assert result['unresolved_spans'][0]['reason_code'] == 'speaker_label_candidate'


def test_old_snapshot_rebuilt_offline_preserving_manual_decision(tmp_path):
    path = str(tmp_path / 'names.db')
    db = ProjectDatabase(path)
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='en')
        db.insert_characters([dict(variable=v, display_name='You') for v in ('a', 'b')])
        db.insert_dialogues([dict(original_text=t) for t in ('Hey, you!', 'Just you!', 'You!')])
        row = db.review_index(True, True)['dialogue-2']
        db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'], positions=[
            dict(source='you', source_n=1, id=1, decision='bind', override=True),
        ])], True, True)
        save_scan(db)
        with db.exclusive_transaction() as conn:
            conn.execute("UPDATE name_scan_summary SET version='3/positions/obsolete'")
    finally:
        db.close()
    db = ProjectDatabase(path)
    try:
        assert read_summary(db)['stale']
        summary = refresh_stale_scan(db)
        assert (summary['occurrence_check'], summary['role_check']) == (0, 1)
        rows = db.review_index(True, True)
        assert group(rows['dialogue-1']) == 'more'
        saved = rows['dialogue-2']
        assert group(saved) == 'done' and saved['positions'][0]['decision'] == 'bind'
        assert saved['positions'][0]['origin'] == 'manual' and saved['bound'] == [1]
    finally:
        db.close()


@pytest.mark.parametrize('lang', ['zh', 'ja', 'th', 'km', 'my'])
def test_no_spaceless_fallback_inside_latin_words(lang):
    names = _names('You', 'Woman', 'Ann', lang=lang)
    assert names.analyze('your womanhood Annette')['occurrences'] == []
    result = names.analyze('我看到you和woman，还有Ann。')
    assert result['source_template'] == '我看到you和woman，还有@@RTN3@@。'
    assert not result['unresolved_spans']


@pytest.mark.parametrize('lang,word', [
    ('en', 'you'), ('es', 'tú'), ('fr', 'vous'), ('pt', 'você'), ('it', 'tu'),
    ('de', 'du'), ('nl', 'jij'), ('sv', 'du'), ('da', 'du'), ('no', 'du'),
    ('fi', 'sinä'), ('pl', 'ty'), ('cs', 'ty'), ('ro', 'tu'), ('hu', 'te'),
    ('tr', 'sen'), ('vi', 'bạn'), ('id', 'kamu'), ('ms', 'awak'), ('fil', 'ikaw'),
    ('ru', 'ты'), ('uk', 'ти'), ('bg', 'ти'), ('sr', 'ти'), ('el', 'εσύ'),
])
def test_lowercase_pronoun_is_not_a_name_even_when_label_is_lowercase(lang, word):
    result = _names(word, lang=lang).analyze(word)
    assert [s['text'] for s in result['excluded_spans']] == [word]
    assert not result['auto_links'] and not result['unresolved_spans']


def test_latin_labels_in_short_or_mixed_text():
    names = NameTemplates([dict(id=1, display_name='you'), dict(id=2, display_name='woman')])
    for text in ('you', 'woman', '我看到you和woman。'):
        result = names.analyze(text)
        assert result['excluded_spans'] and not result['auto_links'] and not result['unresolved_spans']


def test_locked_language_cannot_switch_to_another_latin_language_on_han_text():
    result = _names('woman').analyze('I saw a woman. 你好！')
    assert result['lang'] == 'en' and not result['auto_links']
    assert [o['text'] for o in result['excluded_spans']] == ['woman']


def test_mixed_latin_pronoun_does_not_mask_a_real_name():
    result = _names('You', 'Jack', lang='zh').analyze('她说You are here. Jack!')
    assert result['source_template'] == '她说You are here. @@RTN2@@!'
    assert [o['text'] for o in result['unresolved_spans']] == ['You']


def test_hiragana_particle_and_honorific_do_not_split_a_longer_name():
    names = _names('さくら', 'ゆき', lang='ja')
    assert names.source('私はさくらさんに会った。') == '私は@@RTN1@@さんに会った。'
    assert not names.analyze('ゆきのりさん')['occurrences']
    assert not names.analyze('ゆきのさんが来た。')['occurrences']
    assert names.source('ゆきの本') == '@@RTN2@@の本'


@pytest.mark.parametrize('lang,name', [('zh', '张三'), ('th', 'สมชาย'), ('en', 'Bob')])
def test_digits_and_connector_punctuation_cannot_be_word_boundaries(lang, name):
    names = _names(name, lang=lang)
    for ch in '2_२٣':
        assert not names.analyze(f'{ch}{name} {name}{ch}')['occurrences']


@pytest.mark.parametrize('lang,word', [
    ('ar', 'أنت'), ('fa', 'شما'), ('he', 'אתה'), ('ur', 'آپ'), ('hi', 'आप'),
    ('bn', 'তুমি'), ('mr', 'तुम्ही'), ('ta', 'நீங்கள்'), ('te', 'మీరు'),
    ('zh', '你们'), ('ja', 'あなた'), ('ko', '당신'), ('th', 'คุณ'), ('km', 'អ្នក'), ('my', 'မင်း'),
])
def test_caseless_pronouns_need_evidence_before_binding(lang, word):
    assert _names(word, lang=lang).analyze(word)['unresolved_spans']
    assert _names(word, lang=lang, policies={1: 'proper'}).source(word) == '@@RTN1@@'


def test_legacy_reverse_matching_unchanged():
    names = NameTemplates([dict(id=1, display_name='Woman', cn_name='女人')], ruleset='v2')
    row, = classify(names, [_row('The woman!', '那个女人！')], {}, True)
    assert 'reverse_only' in row['reason_codes']


def test_upgrade_does_not_replace_partial_manual_templates(tmp_path):
    from services.name_readiness import _read_readiness_rows

    db = ProjectDatabase(str(tmp_path / 'upgrade.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='en')
        db.insert_characters([dict(variable=v, display_name=v) for v in ('Alice', 'Woman', 'Bob')])
        db.insert_dialogues([dict(original_text='Alice, woman!')])
        row = db.review_index(True, True)['dialogue-1']
        db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'], partial_save=True,
                               positions=[dict(source='Alice', id=3, decision='bind', override=True),
                                          dict(source='woman', decision='deferred')])], True, True)
        refreshed = db.review_index(True, True, rescan=True)['dialogue-1']
        assert refreshed['_src_template'] == '@@RTN3@@, woman!'
        assert not db.compute_template_diffs(db.name_templates(), _read_readiness_rows(db))
        assert group(refreshed) == 'done'
        assert refreshed['positions'][0]['id'] == 3
        assert refreshed['positions'][1]['decision'] == 'ordinary'
        with pytest.raises(ValueError, match='人工绑定状态已变化'):
            with db.exclusive_transaction() as conn:
                db._apply_template_diffs_conn(conn, [
                    ('dialogues', 1, 'Alice, woman!', '@@RTN3@@, woman!', '@@RTN1@@, woman!'),
                ])
    finally:
        db.close()
