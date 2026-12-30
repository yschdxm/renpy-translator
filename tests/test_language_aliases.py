"""Import classification must not change the actual project layer or grant write access."""
from dataclasses import replace

import pytest

from services import translation_targets as targets


# Check both bibliographic and terminology codes, independently of the registry.
ISO = {
    'en': 'eng', 'es': 'spa', 'fr': 'fra fre', 'pt': 'por', 'it': 'ita', 'de': 'deu ger',
    'nl': 'nld dut', 'sv': 'swe', 'da': 'dan', 'no': 'nor', 'fi': 'fin', 'pl': 'pol',
    'cs': 'ces cze', 'ro': 'ron rum', 'hu': 'hun', 'tr': 'tur', 'vi': 'vie', 'id': 'ind',
    'ms': 'msa may', 'fil': 'tl tgl', 'ru': 'rus', 'uk': 'ukr', 'bg': 'bul', 'sr': 'srp',
    'el': 'ell gre', 'ar': 'ara', 'fa': 'fas per', 'he': 'heb', 'ur': 'urd', 'hi': 'hin',
    'bn': 'ben', 'mr': 'mar', 'ta': 'tam', 'te': 'tel', 'ja': 'jpn', 'ko': 'kor',
    'th': 'tha', 'km': 'khm', 'my': 'mya bur',
    'zh-Hans': 'schinese chs zhs zh_CN zh_Hans zh_SG simplified_chinese',
    'zh-Hant': 'cht zht zh_TW zh_Hant zh_HK zh_MO traditional_chinese',
}


@pytest.mark.parametrize('locale', targets.TARGETS)
def test_exact_alias_and_foreign_across_catalog(locale):
    target = targets.resolve(locale)
    assert targets.classify_identifier(target.layer, target) == 'exact'
    assert targets.classify_identifier(target.layer.upper(), target) == 'unknown'
    for value in [locale, *ISO[locale].split(), target.name, target.native]:
        assert targets.infer_locale(value) == locale
        expected = 'unknown' if value.lower() == target.layer else 'alias'
        assert targets.classify_identifier(value, target) == expected, value
        for other in targets.TARGETS.values():
            if other != target:
                assert targets.classify_identifier(value, other) == 'foreign', (value, other)


@pytest.mark.parametrize(('locale', 'names'), [
    ('zh-Hans', 'ZH-cn zh_hans_CN zh-CHS chinese_simplified simplifiedchinese 简体 简体中文'),
    ('zh-Hant', 'zh-Hant-TW zh_cht chinese_traditional traditionalchinese 繁体 繁體中文'),
    ('ko', 'koreana hangul'), ('ja', 'nihongo jp'), ('fr', 'francais français'),
    ('es', 'espanol castellano'), ('pt', 'portugues'), ('de', 'deutsch'),
    ('ru', 'русский'), ('he', 'iw'), ('fa', 'farsi'), ('fil', 'tagalog pilipino'),
    ('id', 'bahasa_indonesia'), ('vi', 'tieng_viet'), ('my', 'myanmar'),
])
def test_common_names_and_script_specific_codes(locale, names):
    for name in names.split():
        assert targets.classify_identifier(name, targets.resolve(locale)) == 'alias'
        assert targets.infer_locale(name) == locale


@pytest.mark.parametrize(('locale', 'names'), [
    ('pt', 'pt_BR pt-PT ptbr brazilian brazilian_portuguese portuguese_brazil'),
    ('es', 'es_419 es-MX es_ES latam spanish_latam latin_american_spanish'),
    ('en', 'en_US en-GB en_AU american_english british_english'),
    ('fr', 'fr_CA french_canadian french_france'), ('de', 'de_AT de_CH'),
    ('sr', 'sr_Cyrl sr_Latn sr-Latn-RS'), ('no', 'nb nn nob nno nb_NO'),
    ('ar', 'ar_EG ar_SA'), ('ja', 'ja-JP'), ('ko', 'ko_KR'),
])
def test_variants_need_confirmation(locale, names):
    for name in names.split():
        assert targets.classify_identifier(name, targets.resolve(locale)) == 'variant'
        assert targets.classify_identifier(name, targets.resolve('zh-Hans')) == 'foreign'
        assert targets.infer_locale(name) == locale


@pytest.mark.parametrize('name', ['zh', 'cn', 'ch', 'ZH', 'CN', 'Ch'])
def test_ambiguous_metadata_keeps_its_old_meaning_only_for_inference(name):
    assert targets.infer_locale(name) == 'zh-Hans'
    for target in targets.TARGETS.values():
        assert targets.classify_identifier(name, target) == 'unknown'


@pytest.mark.parametrize('name', [
    '', 'None', 'auto', 'und', 'chi', 'zho', '中文', 'custom', 'en_mod', 'en_xx',
    'zh_TW_fan', 'schinese2', 'zh-Hans-TW', ' zh_CN', '../en', 'pt/BR', 'fr\x00',
])
def test_unknown_never_guesses_from_prefix_or_path(name):
    assert targets.infer_locale(name) is None
    for target in targets.TARGETS.values():
        assert targets.classify_identifier(name, target) == 'unknown'


def test_exact_uses_the_actual_layer_even_when_it_is_custom():
    standard = targets.resolve('zh-Hans')
    for layer in ('Chinese', 'schinese', 'cn', 'FanLayer', 'zh_CN'):
        custom = replace(standard, layer=layer, directory='chinese')
        assert targets.classify_identifier(layer, custom) == 'exact'
        assert targets.classify_identifier(layer.swapcase(), custom) == 'unknown'
    assert targets.classify_identifier('Chinese', standard) == 'unknown'
    assert targets.classify_identifier('chinese', replace(standard, layer='schinese')) == 'alias'
    assert targets.classify_identifier('chinese', replace(standard, layer='Chinese')) == 'unknown'


def test_legacy_metadata_is_read_only_and_rejects_cross_script_and_unsafe_writes(tmp_path):
    from db import ProjectDatabase

    db = ProjectDatabase(tmp_path / 'aliases.db')
    db.connect()
    try:
        db.set_meta_many({'tl_target_language': 'zh_CN', 'tl_target_dir': 'schinese'})
        assert targets.from_db(db) == replace(targets.resolve('zh-Hans'), layer='zh_CN', directory='schinese')
        assert not db.get_meta('translation_target_locale')
        db.set_meta('translation_target_locale', 'zh-Hans')
        for bad in ('zh_TW', 'tchinese', 'zh-CN', '../chinese', 'CON', 'class', 'None', '简体中文'):
            db.set_meta('tl_target_dir', bad)
            with pytest.raises(ValueError):
                targets.from_db(db)
        db.set_meta_many({'translation_target_locale': 'fr', 'tl_target_language': 'fra',
                          'tl_target_dir': 'chinese', 'confirmed_legacy_layer': 'fr/fra/chinese'})
        assert targets.from_db(db) == replace(targets.resolve('fr'), layer='fra', directory='chinese')
        db.set_meta_many({'tl_target_language': 'eng', 'confirmed_legacy_layer': 'fr/eng/chinese'})
        with pytest.raises(ValueError):
            targets.from_db(db)
        for code, layer in [('zh-Hant', 'cht'), ('zh-Hant', 'zh_TW'), ('fr', 'french')]:
            db.set_meta_many({'translation_target_locale': code, 'tl_target_language': layer,
                              'confirmed_legacy_layer': f'{code}/{layer}/chinese'})
            with pytest.raises(ValueError):
                targets.from_db(db)
    finally:
        db.close()


def test_packaged_alias_keeps_physical_directory_and_case(tmp_path):
    from db import ProjectDatabase
    from project_manager import ProjectManager

    package = tmp_path / 'package'
    package.mkdir()
    db = ProjectDatabase(package / 'project.db')
    db.connect()
    try:
        db.set_meta_many({'name': 'sample', 'translation_target_locale': 'zh-Hans',
                          'tl_target_language': 'zh_CN', 'tl_target_dir': 'simplified_chinese'})
    finally:
        db.close()
    manager = ProjectManager(str(tmp_path / 'projects'))
    result = manager.import_from_zip(str(package))
    assert result['success']
    imported = manager.open_project(result['project_name'])
    try:
        target = targets.from_db(imported)
        assert (target.locale, target.layer, target.directory) == ('zh-Hans', 'zh_CN', 'simplified_chinese')
        assert targets.classify_identifier('zh_CN', target) == 'exact'
        assert targets.classify_identifier('zh_cn', target) == 'unknown'
        assert targets.classify_identifier('schinese', target) == 'alias'
        assert targets.classify_identifier('zh_TW', target) == 'foreign'
    finally:
        imported.close()
