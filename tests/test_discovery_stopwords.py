"""直接核对各语言包的疑似新名过滤词，独立于候选提取和通称规则。"""

import unicodedata

import pytest

from services.name_matching.resources import LANGUAGE_PACKS, get_language_pack
from services.name_matching.unicode_text import safe_casefold


# 每包分别抽查人称、功能词、常见应答、界面动作和不应被截去的姓名。
CASES = {
    'en': ('I They Would Which Hey Yeah Please Ask Good Great Save Load Preferences',
           'Alice Don Hope Grace Lord Vance Jack August McDonald Anne-Marie'),
    'es': ('Yo Tú Nosotros Que Con Sí Gracias Adiós Guardar Cargar Opciones', 'José Rosa Luz'),
    'fr': ("Je Elle Nous Vous Pourquoi Alors Salut C'est J’ai Sauvegarder Charger Retour", 'Ana Jean Pierre'),
    'pt': ('Eu Você Nós Eles Também Quem Obrigada Salvar Carregar Voltar', 'João Silva'),
    'it': ('Io Tu Lui Lei Noi Perché Sì Prego Salva Carica Indietro', 'Marco Bianchi Mia Mai'),
    'nl': ('Jij Wij Ze Hoe Waarom Ja Nee Bedankt Opslaan Laden Terug', 'Anne Pieter'),
    'sv': ('Du Vi De Inte Varför Ja Nej Tack Spara Ladda Tillbaka', 'Åke Erik Hans'),
    'da': ('Du Vi De Ikke Hvorfor Ja Nej Tak Gem Indlæs Tilbage', 'Søren Mette Hans'),
    'no': ('Du Vi De Ikke Hvorfor Ja Nei Takk Lagre Last Tilbake', 'Bjørn Ingrid Hans'),
    'fi': ('Me Te He Mitä Miksi Kyllä Hei Kiitos Tallenna Lataa Takaisin', 'Matti Aino'),
    'pl': ('Ja Ty Ona Oni Dlaczego Proszę Dzięki Zapisz Wczytaj Wróć', 'Jan Zofia'),
    'cs': ('Já Ty Ona My Proč Prosím Díky Uložit Načíst Zpět', 'Lukáš Jana'),
    'ro': ('Eu Tu Noi Voi Cine Cum Bine Mulțumesc Salvează Încarcă Înapoi', 'Ștefan Elena'),
    'hu': ('Én Te Ő Mi Miért Hogyan Kérlek Köszönöm Mentés Betöltés Vissza', 'Kovács János'),
    'tr': ('Ben Sen Biz Siz İÇİN Neden HAYIR Lütfen Teşekkürler Kaydet Yükle Geri', 'Ali Can Işık İrem'),
    'vi': ('Tôi Bạn Chúng Họ Gì Đâu Xin Chào Vâng Lưu Tải Thoát', 'Minh Lan Nguyễn Văn An'),
    'id': ('Saya Kamu Kita Mereka Apa Mengapa Ya Maaf Simpan Muat Kembali', 'Budi Sari'),
    'ms': ('Saya Awak Kita Mereka Apa Kenapa Ya Maaf Simpan Muat Kembali', 'Aisyah Ahmad'),
    'fil': ('Ako Ikaw Kayo Sila Bakit Saan Oo Salamat I-save I-load Bumalik Mga Opsyon', 'Mateo Cruz'),
    'ru': ('Я Ты Мы Они Что Почему Да Нет Спасибо Сохранить Загрузить Назад', 'Иван Анна'),
    'uk': ('Я Ти Ми Вони Що Чому Так Ні Дякую Зберегти Завантажити Назад', 'Іван Олена'),
    'bg': ('Аз Ти Ние Те Какво Защо Да Не Благодаря Запази Зареди Назад', 'Георги Мария'),
    'sr': ('Ја Ти Ми Они Зашто Хвала Да Не Сачувај Учитај Назад '
           'Ja Ti Mi Oni Zašto Hvala Da Ne Sačuvaj Učitaj Nazad', 'Марко Ђорђе Marko Đorđe'),
    'el': ('Εγώ Εσύ Εμείς Τι Γιατί Ναι Όχι Ευχαριστώ Αποθήκευση Φόρτωση Πίσω', 'Νίκος Ελένη'),
}


def test_cases_cover_every_language_with_case_based_discovery():
    assert CASES.keys() == {
        code for code, pack in LANGUAGE_PACKS.items()
        if pack.has_case and not pack.capitalizes_common_nouns
    }


@pytest.mark.parametrize('lang', CASES)
def test_local_dialogue_and_menu_words(lang):
    words, _ = CASES[lang]
    stops = {safe_casefold(word, lang) for word in LANGUAGE_PACKS[lang].unknown_stopwords}
    assert not {word for word in words.split()
                if safe_casefold(unicodedata.normalize('NFD', word), lang) not in stops}


@pytest.mark.parametrize('lang', CASES)
def test_names_and_foreign_words_are_not_discarded(lang):
    _, names = CASES[lang]
    stops = {safe_casefold(word, lang) for word in LANGUAGE_PACKS[lang].unknown_stopwords}
    keep = names.split() + ['May', 'Will', 'Rose', 'John', 'Smith']
    if lang != 'en':
        keep.extend(['They', 'Which', 'Would'])
    assert not {word for word in keep if safe_casefold(word, lang) in stops}


@pytest.mark.parametrize(('tag', 'word'), [
    ('pt-BR', 'Você'), ('es-419', 'Ustedes'), ('nb', 'Ikke'), ('nn', 'Ikkje'),
    ('tl', 'Bakit'), ('sr-Cyrl', 'Здраво'), ('sr-Latn', 'Zdravo'),
])
def test_stopwords_for_regional_and_script_variants(tag, word):
    pack = get_language_pack(tag)
    assert safe_casefold(word, tag) in {safe_casefold(w, tag) for w in pack.unknown_stopwords}
