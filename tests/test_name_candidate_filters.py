"""合成对照覆盖角色分类、未知专名、源语言隔离和审查快照。"""

import pytest

from database import ProjectDatabase
from services.name_discovery import process, undo
from services.name_matching import extract_unknown_proper_nouns
from services.name_matching.resources import LANGUAGE_PACKS
from services.name_policy import apply_policy_changes, build_role_report, preview_policy_changes
from services.name_review import build_discovery_summary
from services.name_snapshot import read_summary, save_scan
from services.name_template import NameTemplates
from tests.test_multilingual_40_languages import LANG_FIXTURES

# 每种源语言各取职业和普通说话人标签，另测所有通称都不能泄漏到未知专名。
LABELS = {
    'en': ('Nurse', 'Woman'), 'es': ('Médico', 'Ansiedad'), 'fr': ('Docteur', 'Voix'),
    'pt': ('Guarda', 'Você'), 'it': ('Dottore', 'Folla'), 'de': ('Arzt', 'Frau'),
    'nl': ('Bewaker', 'Jullie'), 'sv': ('Läkare', 'Kvinna'), 'da': ('Læge', 'Pige'),
    'no': ('Lege', 'Mann'), 'fi': ('Lääkäri', 'Ääni'), 'pl': ('Lekarz', 'Głos'),
    'cs': ('Lékař', 'Dívka'), 'ro': ('Paznic', 'Voce'), 'hu': ('Őr', 'Lány'),
    'tr': ('Doktor', 'Kadın'), 'vi': ('Bác Sĩ', 'Người Lạ'), 'id': ('Dokter', 'Orang Asing'),
    'ms': ('Pengawal', 'Suara'), 'fil': ('Guwardiya', 'Boses'), 'ru': ('Врач', 'Голос'),
    'uk': ('Лікар', 'Хлопець'), 'bg': ('Лекар', 'Мъж'), 'sr': ('Чувар', 'Глас'),
    'el': ('Γιατρός', 'Φωνή'), 'ar': ('طبيب', 'صوت'), 'fa': ('پزشک', 'غریبه'),
    'he': ('רופא', 'קול'), 'ur': ('ڈاکٹر', 'آواز'), 'hi': ('डॉक्टर', 'आदमी'),
    'bn': ('ডাক্তার', 'কণ্ঠ'), 'mr': ('डॉक्टर', 'आवाज'), 'ta': ('மருத்துவர்', 'குரல்'),
    'te': ('డాక్టర్', 'గొంతు'), 'zh': ('醫生', '聲音'), 'ja': ('医者', '少女'),
    'ko': ('의사', '목소리'), 'th': ('หมอ', 'เสียง'), 'km': ('ឆ្មាំ', 'សំឡេង'),
    'my': ('ဆရာဝန်', 'အသံ'),
}


def _words(text, lang='en', protected=(), known=()):
    spans = extract_unknown_proper_nouns(text, list(protected), list(known), lang=lang)
    for s in spans:
        assert text[s['start']:s['end']] == s['text']
    return [s['text'] for s in spans]


@pytest.mark.parametrize('lang', LANGUAGE_PACKS)
def test_discovery_matrix(lang):
    pack = LANGUAGE_PACKS[lang]
    for label in pack.speaker_label_hints | pack.unknown_stopwords:
        assert not _words('test ' + label.title(), lang), label
    name = 'Marieke' if lang == 'nl' else LANG_FIXTURES[lang]['name']
    if pack.has_case and not pack.capitalizes_common_nouns:
        assert _words('test ' + name, lang) == [name]
    else:
        assert not _words('test Alice ' + name, lang)


@pytest.mark.parametrize('lang', LANGUAGE_PACKS)
def test_role_matrix(lang, tmp_path):
    job, generic = LABELS[lang]
    db = ProjectDatabase(str(tmp_path / 'project.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang=lang)
        labels = (job, generic, LANG_FIXTURES[lang]['name'])
        db.insert_characters([dict(variable=f'c{i}', display_name=w) for i, w in enumerate(labels)])
        db.insert_dialogues([dict(original_text=w + '!') for w in labels])
        report = build_role_report(db)
        assert {x['display_name']: x['speaker_kind'] for x in report['roles']} == dict(
            zip(labels, ('occupation', 'generic', 'individual'), strict=True))
        assert {x['display_name'] for x in report['speaker_suggestions']} == {job, generic}
    finally:
        db.close()


@pytest.mark.parametrize('lang,text,words', [
    ('en', "so I'm here, You're not, It's late, Don't go, We've left.", []),
    ('en', 'go WHAT, NOW, NOOO, Okay, Hahaha, Hmm, Hey, Monday, Main Menu, Save Game', []),
    ('en', "ask Alice's friend, O’Neill and Anne-Marie, then John Smith.", ['Alice', 'O’Neill', 'Anne-Marie', 'John Smith']),
    ('en', 'ask May and Rose, then Lord Vance and New Avalon.', ['May', 'Rose', 'Lord Vance', 'New Avalon']),
    ('en', 'ask Allan And Beth, the Doctor, my Dad and Woman', ['Allan', 'Beth']),
    ('en', "ask Uncle, Grandma, Daddy, Mum, Ma'am and Mister", []),
    ('es', 'con Hermana y Luna, luego Rosa', ['Luna', 'Rosa']),
    ('fr', 'avec Enfants et Rose', ['Rose']),
    ('vi', 'cùng Phụ Nữ, Đàn Ông, Mọi Người', []),
    ('ru', 'привет Мать, Отец, Девочка', []),
    ('el', 'γεια Μητέρα, Πατέρας', []),
    ('und', 'ask Woman and John, YOU are right', ['John']),
    ('en', 'try Alice42 and Alice_Bob or Alice２ and Zero‿Part', []),
    ('en', 'well\nOkay\nAlice went home. Now Bob left.', ['Bob']),
    ('en', 'see Jose\u0301, then Élodie', ['Jose\u0301', 'Élodie']),
    ('es-419', 'con José y Will y May', ['José', 'Will', 'May']),
    ('tr', 'ile İstanbul ve İpek', ['İstanbul', 'İpek']),
    ('sr-Latn', 'zdravo Čedomir i Lekar', ['Čedomir']),
    ('sr-Cyrl', 'здраво Марко и Лекар', ['Марко']),
    ('en', 'met Alіce and Al_ice', []),  # 混入西里尔字母 і
    ('en', 'say W-What, W-W-Wait and N-no. Ask Anne-Marie.', ['Anne-Marie']),
    ('en', 'meet Jack and August, then Will and McDonald.', ['Jack', 'August', 'Will', 'McDonald']),
    ('vi', 'gặp Nguyễn Văn An và Bác Sĩ', ['Nguyễn Văn An']),
    ('fr', 'avec Jean-Pierre et Marie-Claire', ['Jean-Pierre', 'Marie-Claire']),
    ('en', 'see John Smith', ['John Smith']),
    ('sr-Latn', 'test Марко', []),
    ('sr', 'test Мarkо and Marko Марко', ['Marko', 'Марко']),
    ('vi', 'gặp Lê Minh và Đỗ An và Nguyễn Minh Anh', ['Lê Minh', 'Đỗ An', 'Nguyễn Minh Anh']),
    ('en', 'ask Dr. John Smith and Prof. Brown', ['John Smith', 'Brown']),
    ('en', 'talk to Police Officer and Security Guard', []),
    ('xx', 'test Alice', []),
])
def test_unknown_spelling_and_context(lang, text, words):
    assert _words(text, lang) == words


def test_boundaries_and_protected_regions_do_not_create_names():
    text = 'met AliceBob and [Name Token] with Jose\u0301'
    assert _words(text, protected=[(17, 29)], known=[(4, 9)]) == ['Jose\u0301']
    assert not _words('met AliceBob', known=[(9, 12)])
    names = NameTemplates([dict(id=1, display_name='Vance')])
    row = names.analyze('ask {i}John Smith{/i} or Lord Vance, not [John Smith].', lang='en')
    assert [s['text'] for s in row['unknown_spans']] == ['John Smith']
    for text in ('ask John{b}son{/b}', 'ask {color=#f00}Carr{/color}ie',
                 'ask Queen Vance and Princess Vance'):
        assert not names.analyze(text, lang='en')['unknown_spans']


def test_nfc_discovery_preserves_offsets_and_dismissal(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'nfc.db'))
    try:
        db.insert_dialogues([dict(original_text='met José'), dict(original_text='met Jose\u0301')])
        assert save_scan(db)['discovery_words'] == 1
        rows = db.review_index(True, True)
        item, = build_discovery_summary(rows.values())['items']
        assert item['row_count'] == 2
        assert rows['dialogue-2']['unknown_spans'][0]['text'] == 'Jose\u0301'
        assert item['samples'][0]['spans']
        action = process(db, item['word'], 'dismiss')
        assert read_summary(db)['discovery_rows'] == 0
        undo(db, action['action']['id'])
        assert read_summary(db)['discovery_rows'] == 2
    finally:
        db.close()


def test_snapshot_and_role_suggestions_do_not_promote_frequency(tmp_path):
    path = str(tmp_path / 'project.db')
    db = ProjectDatabase(path)
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='es')
        db.insert_characters([dict(variable='a', display_name='Guard'), dict(variable='b', display_name='Mateo')])
        db.insert_dialogues([dict(original_text='con Guard y María, Mujer!')] +
                            [dict(original_text=f'con mateo {i}') for i in range(12)])
        assert save_scan(db)['discovery_words'] == 1
        for item in build_role_report(db)['roles']:
            assert not item['suggested_mode']
        db.dismiss_discovery_word('María')
        assert save_scan(db)['discovery_words'] == 0
    finally:
        db.close()
    db = ProjectDatabase(path)
    try:
        assert save_scan(db, force=True)['discovery_words'] == 0
    finally:
        db.close()


@pytest.mark.parametrize('lang,job', [
    ('en', 'Captain'), ('en', 'Professor'), ('fr', 'Médecin'), ('es', 'Capitán'),
    ('de', 'Professor'), ('pt', 'Médico'), ('it', 'Medico'), ('nl', 'Kapitein'),
    ('sv', 'Doktor'), ('ro', 'Medic'), ('bg', 'Доктор'),
    ('en', 'Security Guard'), ('en', 'Doctors'), ('es', 'Jefa'), ('fr', 'Docteure'),
    ('de', 'Polizistin'), ('ru', 'Капитан'), ('ar', 'الطبيب'), ('zh', '教师'),
    ('ja', '医師'), ('ko', '경비원'),
    ('zh-Hans', '护士'), ('zh-Hant', '護士'), ('ja', '看護師'), ('ko', '간호사'),
])
def test_job_title_is_not_automatically_bound(lang, job):
    names = NameTemplates([dict(id=1, display_name=job)])
    result = names.analyze(job + '!', lang=lang)
    assert not result['auto_links']
    assert result['unresolved_spans'][0]['reason_code'] == 'speaker_label_candidate'


def test_confirmed_role_keeps_row_language_instead_of_project_default(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'override.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='en')
        db.insert_characters([dict(variable='role', display_name='Médico')])
        db.insert_dialogues([dict(original_text='Médico!')])
        db.set_source_language_profile('row', 'dialogue-1', mode='locked', override_lang='es')
        assert build_role_report(db)['speaker_suggestions'][0]['speaker_kind'] == 'occupation'
        ops = [dict(op='set_policy', character_id=1, mode='speaker_only')]
        apply_policy_changes(db, ops, preview_policy_changes(db, ops)['digest'])
        report = build_role_report(db)
        assert not report['speaker_suggestions']
        assert report['roles'][0]['speaker_kind'] == 'occupation'
    finally:
        db.close()


def test_unverified_foreign_spelling_remains_reviewable_without_claiming_occupation(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'foreign.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='zh')
        db.insert_characters([dict(variable='a', display_name='Guard')])
        db.insert_dialogues([dict(original_text='请问 Guard 在吗？')])
        role, = build_role_report(db)['speaker_suggestions']
        assert role['speaker_kind'] == 'generic'
        assert role['pending_rows'] == 1
    finally:
        db.close()


def test_conflicting_languages_do_not_suggest_global_exclusion(tmp_path):
    from services.name_advice import collect
    db = ProjectDatabase(str(tmp_path / 'mixed.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='es')
        db.insert_characters([dict(variable='role', display_name='Guard')])
        db.insert_dialogues([dict(original_text='Guard!'), dict(original_text='Con Guard.')])
        db.set_source_language_profile('row', 'dialogue-1', mode='locked', override_lang='en')
        role, = build_role_report(db)['speaker_suggestions']
        assert role['suggested_mode'] == 'auto'
        assert role['speaker_kind'] == 'generic'
        assert not collect(db, 'role', list(db.review_index(True, True).values()))
    finally:
        db.close()
