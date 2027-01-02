"""通称不能单靠译文生成逐句任务，真正的姓名与人工规则仍须保留。"""
import pytest

from services.name_matching.language import LanguageConfig
from services.name_matching.resources import LANGUAGE_PACKS, SUPPORTED_40_LANGUAGES
from services.name_review import classify, group
from services.name_template import NameTemplates
from tests.test_name_candidate_filters import LABELS
from tests.test_multilingual_40_languages import LANG_FIXTURES


def _names(*labels, lang='en', **options):
    return NameTemplates(
        [dict(id=i, display_name=name, cn_name=target) for i, (name, target) in enumerate(labels, 1)],
        language_config=LanguageConfig(mode='locked', project_language=lang), **options,
    )


def _row(names, original, raw, **kwargs):
    row = dict(id=1, kind='dialogue', original=original, raw=raw, is_translated=True,
               file='', line=1, label='', speaker='', src='', dst='', reviewed=0)
    row.update(kwargs)
    item, = classify(names, [row], {}, True)
    return item


@pytest.mark.parametrize('lang', SUPPORTED_40_LANGUAGES)
def test_only_personal_names_survive_reverse_lookup(lang):
    job, label = LABELS[lang]
    personal = LANG_FIXTURES[lang]['name']
    names = _names((job, 'Doctor'), (label, '称呼'), (personal, '姓名'), lang=lang)
    row = _row(names, '…', 'Doctor 称呼 [姓名]')
    assert group(row) == 'more' and not row['smart_candidate'] and not row['candidates']
    mixed = _row(names, '…', 'Doctor 称呼 姓名')
    assert group(mixed) == 'check' and mixed['candidates'] == [3]
    assert 'reverse_only' in mixed['reason_codes']


@pytest.mark.parametrize('lang', SUPPORTED_40_LANGUAGES)
def test_pronouns_and_channels_follow_each_language_pack(lang):
    pack = LANGUAGE_PACKS[lang]
    assert pack.subject_pronouns and pack.channel_labels
    for label in pack.channel_labels:
        names = _names((label, 'Device'), lang=lang)
        assert not _row(names, '…', 'Device')['candidates']
        assert not names.source(label)
    for pronoun in pack.subject_pronouns:
        word = pronoun[:1].upper() + pronoun[1:]
        names = _names((word, 'Pronoun'), lang=lang)
        # 同一书写系统中以小写或无大小写文字接续，避免跨语言的英语提示词。
        result = names.analyze(f'{word} {pronoun}.')
        assert any(s['start'] == 0 for s in result['excluded_spans']), word
        assert names.analyze(f'{word}!')['unresolved_spans'], word


@pytest.mark.parametrize('lang,label,original,target', [
    ('en', 'Woman', 'Two women waved.', '女人'),
    ('en', 'Man', 'Two men waved.', '男人'),
    ('en', 'Phone', 'Please call.', '电话'),
    ('es-419', 'Teléfono', 'Llama mañana.', 'Phone'),
    ('fr', 'Femme', 'Elles sont là.', 'Women'),
    ('ru', 'Женщина', 'У двух женщин.', '女性'),
    ('sr-Latn', 'Žena', '…', 'Women'),
    ('zh-Hant', '電話', '請回撥。', 'Call'),
    ('ja', '電話', 'かけ直して。', 'Call'),
])
def test_inflections_and_paraphrases_do_not_need_an_exact_source_hit(lang, label, original, target):
    names = _names((label, target), lang=lang)
    row = _row(names, original, target)
    assert group(row) == 'more' and 'reverse_only' not in row['reason_codes']


@pytest.mark.parametrize('lang,word,sentence', [
    ('en', 'You', 'You are here.'),
    ('en', 'You', 'Hello! You seem ready.'),
    ('es', 'Tú', 'Tú eres amable.'),
    ('fr', 'Vous', 'Vous êtes ici.'),
    ('ru', 'Вы', 'Вы уже здесь.'),
    ('ar', 'أنت', 'أنت هنا.'),
    ('hi', 'आप', 'आप यहाँ हैं।'),
    ('zh', '你们', '你们来了。'),
    ('ja', 'あなた', 'あなたは誰？'),
])
def test_pronoun_before_duplicate_resolution(lang, word, sentence):
    names = _names((word, 'Pronoun'), (word, 'Pronoun'), lang=lang)
    result = names.analyze(sentence)
    assert [s['text'] for s in result['excluded_spans']] == [word]
    assert not result['unresolved_spans']
    assert names.analyze(word + '!')['unresolved_spans']


def test_legacy_links_survive_pronoun_without_hiding_real_omissions():
    names = _names(('You', '你'), ('You', '你'), ('Alice', '爱丽丝'), ('Bob', '鲍勃'))
    for other in ('', ' and Bob'):
        row = _row(names, f'You know Alice{other}.', '你认识爱丽丝。',
                   src=f'You know @@RTN3@@{other}.', dst='你认识@@RTN3@@。')
        assert row['bound'] == [3]
        assert row['positions'][0]['decision'] == 'ordinary'
        assert row['positions'][1]['origin'] == 'legacy'
        assert ('legacy_coverage' in row['reason_codes']) == bool(other)
        assert group(row) == ('check' if other else 'done')


def test_per_role_policy_history_and_language_isolation():
    names = _names(('Woman', '同名'), ('Rose', '同名'), history={'Woman': '旧称', 'Rose': '旧名'})
    assert _row(names, '…', '同名')['candidates'] == [2]
    assert _row(names, '…', '旧称旧名')['candidates'] == [2]
    assert _row(names, 'Woman!', '同名')['candidates'] == [1, 2]
    for policy in ('proper', 'review'):
        explicit = _names(('You', '玩家'), policies={1: policy})
        assert _row(explicit, '…', '玩家')['candidates'] == [1]
        assert not explicit.analyze('You are here.')['excluded_spans']
    for ruleset in ('legacy', 'v2'):
        assert _row(_names(('Woman', '女人'), ruleset=ruleset), '…', '女人')['candidates'] == [1]
    names = _names(('Woman', '女人'), lang='fr')
    assert _row(names, '…', '女人')['candidates'] == [1]
    names.language_config.row_overrides['dialogue-1'] = 'en'
    assert not _row(names, '…', '女人')['candidates']


def test_keep_word_boundaries_explicit_aliases_and_dynamic_names():
    names = _names(('你', 'Pronoun'), lang='zh')
    assert not names.analyze('你来了。')['occurrences']
    assert group(_row(names, '你来了。', 'Pronoun')) == 'more'
    for options in [dict(is_dynamic=True), dict(aliases=['You'])]:
        names = NameTemplates([dict(id=1, display_name='You', cn_name='玩家', **options)],
                              language_config=LanguageConfig(mode='locked', project_language='en'))
        assert names.analyze('You are ready.')['unresolved_spans']
        if options.get('is_dynamic'):
            assert _row(names, '…', '玩家')['candidates'] == [1]
    names = _names(('You', '玩家'), surface_forms=[
        dict(character_id=1, surface_form='You', lang='en', form_type='alias', auto_link=True),
    ])
    assert names.source('You are ready.') == '@@RTN1@@ are ready.'
