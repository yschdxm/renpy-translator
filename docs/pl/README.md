<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo narzędzia do tłumaczenia gier Ren'Py">

# Narzędzie do tłumaczenia gier Ren'Py

**Kompleksowy warsztat tłumaczeń AI dla powieści wizualnych**
<br>
<sub>Od automatycznego rozpakowania przy imporcie, przez tłumaczenie z kontekstem postaci i przenoszenie przekładu między wersjami, po automatyczną naprawę błędów kompilacji i eksport jednym kliknięciem</sub>

<br>

[![Najnowsza wersja](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Najnowsza%20wersja)](https://github.com/yschdxm/renpy-translator/releases)
[![Łączna liczba pobrań](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=%C5%81%C4%85czna%20liczba%20pobra%C5%84)](https://github.com/yschdxm/renpy-translator/releases)
[![Obsługiwane platformy](https://img.shields.io/badge/Obs%C5%82ugiwane%20platformy-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Silnik Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Wesprzyj%20rozw%C3%B3j-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Typowe problemy](#po-co-to-narzędzie) · [Główne funkcje](#przegląd-głównych-funkcji) · [Proces lokalizacji](#lokalizacja-w-pięciu-krokach) · [Szybkie pobieranie](#szybki-start) · [Pełna instrukcja obsługi](guide.md) · [Rozwój i architektura](#rozwój-i-architektura-techniczna) · [Wesprzyj rozwój](#-wesprzyj-rozwój)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animacja prezentująca narzędzie do tłumaczenia gier Ren'Py" width="100%">
</picture>

</div>

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Eksport**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperymentalne)

Rozpakuj całe archiwum ZIP dla Androida i zainstaluj APK zgodnie z README.txt. Przy pierwszym uruchomieniu wybierz folder lub wszystkie pliki .rtdata naraz. Instrukcja instalacji i komunikaty dotyczące wyboru części w aplikacji są w języku docelowym projektu. Systemowe okno wyboru plików używa języka urządzenia.

- **ZIP z oryginalną strukturą**　Po udanym eksporcie plik o tej samej nazwie zostanie zastąpiony.
- **Pakiety według platform**　Pakiety są zachowywane dla każdej partii i platformy.

<br>

## Po co to narzędzie

Przy tradycyjnej lokalizacji powieści wizualnej Ren'Py często 80% pracy pochłaniają **błędy rozpakowywania, maszynowe tłumaczenia psujące odbiór, poprawki po aktualizacjach i awarie eksportowanej gry**. Narzędzie zaprojektowano od nowa wokół rzeczywistych problemów całego procesu lokalizacji.

| Koszmar tradycyjnej lokalizacji Ren'Py | Rozwiązania narzędzia do tłumaczenia gier Ren'Py |
| :--- | :--- |
| **Problemy z rozpakowaniem i środowiskiem**<br>Archiwa `.rpa`, pliki `.rpyc` bez źródeł i niezgodne wersje SDK Ren'Py 7.x / 8.x | **Utwórz projekt jednym kliknięciem, wybierając katalog lub przeciągając ZIP**. Narzędzie wykrywa wersję silnika, w pierwszej kolejności pobiera zgodny SDK, a następnie automatycznie rozpakowuje i dekompiluje pliki. |
| **Tłumaczenie maszynowe psuje odbiór**<br>Niespójne imiona i nazwy własne, a wszystkie postacie mówią tak samo | **Tłumaczenie AI uwzględniające kontekst**. Jedno wywołanie ustala przekład imion i tworzy profile osobowości oraz sposobu mówienia postaci. Glosariusz uzupełnia się automatycznie, a do każdej partii trafiają tylko odpowiednie wpisy, co oszczędza tokeny. |
| **Pominięte tłumaczenia i awarie silnika po eksporcie**<br>Przyciski bez `_()` w kodzie pozostają bez przekładu, niezescapowane `%` powodują błędy, a przypisane na stałe czcionki łacińskie wyświetlają kwadraty | **Skanowanie tekstu osadzonego i eksport z naprawą kompilacji**. Narzędzie skanuje kod lokalnie, pozwala sprawdzić wyniki przez AI, automatycznie zabezpiecza nieucieczone znaki `%` i podmienia czcionki tłumaczenia. Przy eksporcie SDK weryfikuje kompilację, a narzędzie próbuje naprawić wykryte błędy. |
| **Aktualizacja gry niweczy pracę nad lokalizacją**<br>Po wydaniu nowej wersji trudno dopasować dziesiątki tysięcy wcześniejszych tłumaczeń | **Aktualizacja projektu w miejscu jednym kliknięciem**. Istniejące tłumaczenia są przenoszone na podstawie dokładnej zgodności oryginału. Wiersze z drobnymi zmianami dostają propozycje według podobieństwa i trafiają do tabeli weryfikacji. Błąd lub anulowanie przywraca poprzednią wersję. |
| **Tłumaczenie tysięcy wierszy wymaga nadzoru, a zamknięcie okna przerywa pracę**<br>Zadania przerywają się po zamknięciu interfejsu, trudno wykorzystać nocne stawki API o połowę niższe i przekazać obsługę asystentowi AI | **Trzy tryby interfejsu, harmonogram i bezpośrednie połączenie MCP**. Usługa działa w tle niezależnie od zasobnika, okna i WebUI. Zadania wsadowe mogą działać w przedziale obejmującym północ. Claude Code lub Cursor mogą bezpośrednio obsługiwać narzędzie. |

---

## Przegląd głównych funkcji

Podczas tworzenia projektu możesz wybrać jeden z 41 języków docelowych, w tym chiński uproszczony i tradycyjny. Każdy projekt ma jeden ustalony cel. Z kopii oryginalnej gry możesz utworzyć osobne projekty dla kilku przekładów. Język interfejsu można dopasować do systemu lub wybrać ręcznie. Prompty wczytują reguły zgodnie z językiem interfejsu i celem projektu. Starsze własne szablony można zachować po sprawdzeniu przy pierwszym użyciu.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Pięć głównych funkcji" width="100%">
  </picture>
</div>

<br>

### Mapa rozgałęzień fabuły i mapa relacji postaci (funkcje eksperymentalne)

Oprócz tłumaczenia i eksportu dostępne są dwa widoki pomocnicze dla dużych powieści wizualnych.

- **Mapa rozgałęzień fabuły**. Analiza statyczna odczytuje opcje menu, skoki i wywołania oraz odtwarza skoki dynamiczne. AI streszcza każdą scenę. Karty zawierają miniatury i oznaczenia postępu (`zielony=całość` / `żółty=część` / `szary=brak tłumaczenia`). Można skakać do zakończeń, automatycznie rozwijać ścieżki do wyników wyszukiwania, filtrować po pliku i aktualizować mapę przyrostowo.
- **Mapa relacji postaci**. AI analizuje dialogi, aby rozpoznać frakcje i relacje. Możesz filtrować według frakcji, przełączać widoczność połączeń między postaciami występującymi razem oraz ręcznie dodawać, usuwać i edytować relacje. Kolejna analiza AI zachowuje ręczne zmiany. Karty postaci pokazują portret i listę relacji.
- **Renderowanie w silniku (eksperymentalne)**. Domyślnie miniatury i portrety składa Pillow. Włączenie funkcji uruchamia kod gry, więc używaj jej tylko w zaufanych grach. Program odtwarza sceny w piaskownicy z użyciem silnika Ren'Py samej gry, obsługując rzeczywiste animacje ATL, warstwowe portrety layeredimage i ilustracje CG.

> [!WARNING]
> **Informacja o funkcjach eksperymentalnych**. Mapa fabuły powstaje przez analizę statyczną skryptów i streszczenia AI, a mapa relacji opiera się na wnioskach AI z dialogów. **Funkcje nie zostały w pełni zweryfikowane i mogą odbiegać od faktycznej fabuły lub relacji w grze**. Służą do orientacji i nie wpływają na tłumaczenie ani eksport.
> Renderowanie w silniku jest szczególnie eksperymentalne. Gry z mocno zmodyfikowaną inicjalizacją mogą renderować się niepełnie lub wcale. W razie niepowodzenia program wyświetla błąd bez automatycznej zmiany trybu. Możesz w każdej chwili wyłączyć opcję i wrócić do Pillow.

<details>
<summary><b>📋 Rozwiń pełną listę funkcji (zarządzanie projektami / dopracowanie tłumaczeń / modele AI / diagnostyka zadań)</b></summary>

<br>

- **Zarządzanie projektami**
  - W bibliotece projektów na stronie głównej możesz otworzyć kilka projektów naraz i pracować nad każdym w osobnej karcie.
  - Projekty domyślnie używają modelu globalnego. Inną konfigurację możesz wybrać w sekcji „Tryb tłumaczenia” projektu. Jeśli ją usuniesz, wybierz nową przed wysłaniem kolejnych żądań.
  - Przeciągnij kartę projektu na pasek kart innego okna, aby ją tam przenieść. Dodatkowe okno zamknie się automatycznie po przeniesieniu lub zamknięciu ostatniej karty. Przeciągnij kartę poza okno, aby otworzyć nowe. Lokalne wersje robocze zapisują się automatycznie. Wybierz Zapisz, aby wprowadzić zmiany w projekcie.
  - Przed aktualizacją, zmianą nazwy lub usunięciem projektu zapisz zmiany i zamknij jego kartę.
  - Tworzenie projektu jednym kliknięciem z katalogu gry lub archiwum ZIP, automatyczne rozpakowanie `.rpa` i dekompilacja `.rpyc` (`unrpyc` jest wymagany tylko w grach zawierających wyłącznie rpyc)
  - Automatyczne wykrywanie Ren'Py 8.x / 7.x i dokładne dopasowanie SDK. Brakujący SDK jest pobierany automatycznie, a przy braku dokładnej wersji program wybiera inną z tej samej głównej gałęzi i informuje o tym w dzienniku
  - Automatyczne wykrywanie gotowego tłumaczenia w języku docelowym i pytanie o dalsze działanie, aby zapobiec podwójnemu importowi z szablonami SDK
  - Eksport i import całych projektów oraz ponowne używanie tłumaczeń między projektami o tym samym języku docelowym na podstawie oryginału, z porównaniem konfliktów po jednej pozycji
- **Tłumaczenie imion i analiza postaci**
  - Automatyczne wyodrębnianie definicji postaci, w tym `DynamicCharacter` i symboli zastępczych imion zmienianych przez gracza
  - Po wykryciu domyślnego imienia dla pustego pola tłumaczone jest tylko to imię. Imiona wpisane przez gracza pozostają bez zmian.
  - Jedno wywołanie AI tłumaczy imiona i analizuje osobowość, sposób mówienia oraz wskazówki translatorskie. Bardzo długie dialogi są automatycznie dzielone, a liczba partii zależy od okna kontekstu modelu
- **Tłumaczenie i korekta tekstów interfejsu oraz dialogów**
  - Wyszukiwanie, filtrowanie według stanu (wszystkie / nieprzetłumaczone / przetłumaczone / nieudane), stronicowanie, sortowanie i filtrowanie według postaci
  - Wielowierszowy edytor, podgląd zakresu filtra przed zbiorczą zamianą oraz czyszczenie tłumaczenia jednym kliknięciem w wybranych pozycjach lub pojedynczym wierszu
  - Tłumaczenie pojedynczej pozycji, zaznaczonych pozycji, bieżącej strony, wszystkich braków, bieżącego filtra lub wybranej postaci, z potwierdzeniem przed startem i możliwością zatrzymania w każdej chwili
  - Przełączanie między trzema trybami jednym kliknięciem (pełny szczegółowy / uproszczony z terminami, imionami i sugestiami / wyłącznie wsadowy) i pięć szczegółowych przełączników kontekstu
  - Przewodnik stylistyczny można napisać ręcznie lub wygenerować przez AI z próbki dialogów. Glosariusz pozwala dodawać, usuwać i edytować pozycje w interfejsie, sprawdzać źródło tekstu i filtrować według sposobu dodania
  - Podczas wyodrębniania tekstu osadzonego możesz prześledzić, jak stałe teksty trafiają do interfejsu w celu wyświetlenia, i sprawdzić je w kontekście kodu źródłowego. Po zatwierdzeniu trafią do tabeli tłumaczeń.
- **Eksport gry**
  - Wypełnianie tłumaczeń dialogów i tekstów interfejsu, zapisywanie bloków nadpisujących imiona `translate python`, dołączanie czcionek tłumaczenia wraz z `font_replacement_map` i dodawanie wyboru języka jednym kliknięciem
  - Automatyczna obsługa pułapek formatowania `%` w Ren'Py (zabezpieczenie niezescapowanych znaków `%` i zachowanie `strftime` oraz `%(name)s`)
  - Automatyczne usuwanie plików `.rpy` utworzonych przez dekompilację, aby pakiet uruchamiał oryginalny kod bajtowy gry. Jeśli starszy projekt nie ma kopii, program wyraźnie informuje o ponownej kompilacji przez SDK
- **Konfiguracja modeli AI**
  - Obsługa interfejsów zgodnych z OpenAI i protokołów takich jak Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go i inne). Przełączenie konfiguracji działa natychmiast bez przerywania bieżącego zadania. Dostępny jest test połączenia
  - Trzy stany trybu rozumowania (domyślny / włączony / wyłączony), zgodne z parametrem thinking o tej samej strukturze w DeepSeek V4, GLM, Doubao i innych. Pusta temperatura nie jest wysyłana
  - OpenCode Go (`opencode.ai`) automatycznie dodaje stabilny nagłówek sesji `x-opencode-session`
  - Motyw zmienisz na pasku kart. W Preferencjach znajdziesz opcje „O programie” i „Sprawdź aktualizacje”. Program sprawdza dostępność aktualizacji w GitHub Releases na żądanie lub automatycznie w tle przy uruchomieniu.
- **System zadań i diagnostyka**
  - Stan długotrwałych zadań w tle jest zapisywany. Dziennik SSE pokazuje zdarzenia na żywo, a znacznik sygnalizuje trwające operacje. Po odświeżeniu lub ponownym uruchomieniu aplikacja automatycznie wznawia połączenie i odtwarza zdarzenia.
  - Otwórz Centrum zadań z paska bocznego na stronie głównej. W projekcie otwórz Centrum zadań z górnego paska. Na pasku bocznym projektu nie ma tej opcji. Po powrocie na stronę główną lub zamknięciu karty projektu zadania w tle są nadal wykonywane.
  - Dziennik pod paskiem postępu pokazuje etapy, partie i wyniki wraz z godziną. Aplikacja odrzuca nowe zadania i zwykłe zmiany, które kolidują z trwającym zadaniem. Gdy model tłumaczy, można ręcznie zapisywać tłumaczenia. Operacje grożące utratą danych, takie jak zbiorcze usunięcie tych tłumaczeń, są wtedy zablokowane. Spróbuj ponownie po zakończeniu bieżącego zadania.
  - Można zaplanować 15 typów zadań. Automatyczne wyszukiwanie tekstu osadzonego używa wyłącznie reguł lokalnych, bez wywoływania modelu i bez potwierdzenia. Weryfikacja obejmuje tylko kopię zapasową oryginalnej gry już powiązaną z projektem docelowym.
  - Zadania interaktywne mogą czekać na potwierdzenie użytkownika, np. po wykryciu tłumaczenia lub w trakcie sprawdzania tekstu osadzonego. Po odświeżeniu strony okno dialogowe otwiera się automatycznie
  - Tłumaczenie można zatrzymać po obecnej partii lub przerwać od razu. Ponowienie obejmuje tylko nieukończone pozycje w potwierdzonym zakresie pierwotnego zadania
  - Jeśli podczas tłumaczenia dialogów lub interfejsu partiami połączenie strumieniowe zostanie przerwane, aplikacja automatycznie ponowi żądanie. Limit to łącznie 3 próby na żądanie. Opłata może zostać naliczona ponownie. Przekroczenie czasu oczekiwania na początek lub dalszą część odpowiedzi zatrzymuje zadanie.
  - Statystyki użycia pokazują trendy według modelu, typu tokenów i projektu. Obsługują stawki zależne od czasu oraz przeliczanie kosztów historycznych. Szczegóły dostępne są w dzienniku żądań. Dziennik aplikacji można filtrować według słowa kluczowego, poziomu i modułu, a domyślny okres przechowywania wynosi 30 dni
  - **Strona główna → Ustawienia → Statystyki użycia → Limity i budżety · Tylko lokalnie** Ostrzeżenie budżetowe tylko informuje. Ścisły budżet blokuje żądania, jeśli brakuje środków, cen lub potwierdzonej górnej granicy opłat.

</details>

---

## Lokalizacja w pięciu krokach

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="W pełni zautomatyzowany proces lokalizacji w pięciu krokach" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Szczegółowy opis interfejsu, dostrajanie parametrów, sprawdzanie osadzonego tekstu i konfigurację klienta MCP znajdziesz w pełnej ilustrowanej [**instrukcji obsługi**](guide.md).

---

## Szybki start

### 1. Pobierz i zainstaluj

Przejdź na [**stronę Releases**](https://github.com/yschdxm/renpy-translator/releases) i pobierz instalator lub wersję przenośną dla swojego systemu.

| Platforma | Zalecany format | Opis |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Instalator nie wymaga uprawnień administratora i zawiera środowisko dekompilacji. Wersja przenośna działa po rozpakowaniu |
| **macOS** | `*.dmg` | Natywny pakiet `.app` (architektura zależy od wydania) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Dostępne architektury `x86_64` i `ARM64` |

### 2. Pierwsze kroki w trzech etapach

Na stronie głównej możesz zarządzać projektami, konfigurować modele oraz przeglądać statystyki użycia i dziennik aplikacji.

1. **Uruchom aplikację**. Działa w zasobniku systemowym. Kliknij ikonę prawym przyciskiem, aby wybrać `Otwórz interfejs`, `Otwórz w przeglądarce` lub `Zatrzymaj usługę`. Domyślny adres WebUI to `http://localhost:7861`. **Preferencje → Usługa LAN** · Domyślnie wyłączona. Po włączeniu korzystaj z HTTPS.
   Domyślnie usługa lokalna próbuje najpierw użyć portu 7861, a usługa LAN portu 7862. Jeśli preferowany port jest zajęty lub zarezerwowany przez system, usługa automatycznie wybiera wolny port i pokazuje oba adresy, preferowany i faktycznie używany. Ustawienia pozostają bez zmian. Przy następnym uruchomieniu usługa ponownie zacznie od preferowanego portu.
   Aktualny adres HTTPS znajdziesz w ustawieniach usługi LAN. MCP korzysta z portu, na którym faktycznie nasłuchuje usługa lokalna. Gdy adres się zmieni, skopiuj nowy adres URL MCP jednym kliknięciem z ustawień i zaktualizuj go w klientach zewnętrznych.
2. **Skonfiguruj model AI**. W konfiguracji modelu dodaj dostawcę lub własny interfejs zgodny z OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go i inne). Sprawdź okno kontekstu i maksymalną długość wyjścia, przetestuj połączenie, zapisz i aktywuj konfigurację.
3. **Zaimportuj grę i zacznij tłumaczyć**. W zarządzaniu projektami wybierz katalog gry, przeciągnij archiwum `.zip` lub użyj kopii oryginalnej gry, po czym wybierz język docelowy. Podczas tworzenia projektu właściwy SDK Ren'Py jest pobierany w razie potrzeby. Możesz też pobrać go wcześniej w ustawieniach ścieżek.

<details>
<summary><b>📁 Przenoszenie katalogu danych i zależności dekompilacji gier zawierających wyłącznie rpyc</b></summary>

<br>

#### Katalog danych
- **Wersja przenośna**. Jeśli nie ustawiono własnej ścieżki i katalog jest zapisywalny, dane są domyślnie przechowywane obok pliku wykonywalnego. Przed aktualizacją ustal faktyczną ścieżkę, zamknij usługę i zapisz odrębną pełną kopię.
- **Wersja instalowana**. Kreator Windows domyślnie używa `%LOCALAPPDATA%\renpy-translator`. Ścieżkę można ustawić w kreatorze lub w aplikacji, w sekcji ustawień ścieżek i katalogu danych. Przed migracją w aplikacji zapisz kopię poza starym, nowym i instalacyjnym katalogiem. Ponowne uruchomienie instalatora wykryje obecną wersję i pozwoli na **aktualizację w dotychczasowej lokalizacji** z zachowaniem katalogu danych lub na nową instalację. Możesz wybrać język instalatora. Przy pierwszej instalacji domyślny jest język wyświetlania systemu Windows lub angielski, jeśli ten język jest niedostępny. Aktualizacja proponuje poprzedni wybór, a dezinstalator używa języka instalacji. W systemie Windows dezinstalacja domyślnie zachowuje dane. W trybie interaktywnym można potwierdzić usunięcie danych aplikacji ze wskazanego folderu, w tym projektów i lokalnych kopii zapasowych. Cicha dezinstalacja zawsze zachowuje dane.

#### Zależności dekompilacji (tylko dla gier zawierających rpyc bez źródeł)
- Instalator Windows i przenośny ZIP zawierają `unrpyc` oraz `python-embed`. Są one wywoływane tylko wtedy, gdy wykryto pliki `.rpyc` bez odpowiadających im źródeł.
- W środowisku deweloperskim lub w starszym pakiecie przenośnym Windows bez tych składników pobierz źródła [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), rozpakuj je i zmień nazwę katalogu na `tools/unrpyc/`. W zamrożonym środowisku wykonawczym rozpakuj także [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) do `tools/python-embed/`. Jeśli brakuje składników, przy tworzeniu projektu gry zawierającej tylko rpyc pojawi się instrukcja instalacji.

</details>

---

## Rozwój i architektura techniczna

Przed rozpoczęciem prac przeczytaj [wprowadzenie dla współtwórców](../../CONTRIBUTING.md). Zawiera opis uruchamiania w izolacji, przeznaczenie katalogów oraz odsyłacze do [frontendu i interfejsu](../../contributing/ui.md), [matrycy testów](../../contributing/testing.md) i [zasad commitów i wydań](../../contributing/delivery.md).

**Stos technologiczny**. Backend `FastAPI + SSE + SQLite (Python 3.12)`, frontend `Vue 3 + TypeScript + Naive UI + Pinia` oraz `pywebview + pystray` dla trzech trybów (zasobnik systemowy / okno aplikacji / WebUI w przeglądarce).

<details>
<summary><b>🛠️ Uruchamianie ze źródeł i testowanie</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Tryby uruchamiania** (domyślny adres WebUI to `http://localhost:7861`, można go zmienić przez zmienną `PORT`. Po zmianie frontendu wykonaj w `web/` polecenie `npm run build`):

```bash
uv run python run.py              # Tryb zasobnika (domyślny, automatycznie otwiera interfejs, z konsolą dziennika w trybie deweloperskim)
uv run python run.py --mode gui   # Tylko okno aplikacji (zamknięcie kończy pracę okna, usługa pozostaje w tle)
uv run python run.py --mode web   # Tylko przeglądarka
uv run python run.py --mode server # Usługa na pierwszym planie (do debugowania)
uv run python run.py --mode stop  # Zatrzymaj usługę w tle
```

**Uruchamianie testów**:

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Pakowanie wieloplatformowe i wydania CI</b></summary>

<br>

PyInstaller nie obsługuje kompilacji krzyżowej. GitHub Actions (`.github/workflows/build.yml`) buduje pakiety według matrycy platform przy wysłaniu tagu `v*` lub po uruchomieniu ręcznym:

```text
renpy-translator-setup-<ver>-windows.exe          Instalator Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows bez instalacji
renpy-translator-<ver>-macos.dmg                  macOS (pakiet .app, architektura zależna od wydania)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Uniwersalny Linux bez instalacji (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Uniwersalny Linux bez instalacji (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Przenośny Linux (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Przenośny Linux (ARM64)
```

> Numer wersji pochodzi automatycznie z tagu (np. wysłanie `v0.3.0` → `0.3.0`). Ręcznie wyzwalane kompilacje testowe używają oznaczenia `dev`.

**Budowanie lokalne (Windows)**

Przygotuj `staging/tools/unrpyc` i `staging/tools/python-embed` w czystym obszarze budowania. Nie pakuj w katalogu przenośnym, który zawiera projekty, ustawienia lub dzienniki użytkownika. Najpierw zbuduj instalator, a potem dodaj składniki analizy do przenośnego ZIP. Pełną konfigurację zależności i instrukcję wieloplatformową znajdziesz w [przepływie budowania](../../.github/workflows/build.yml).

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Zależności okna aplikacji w Linuksie**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (pakiety `.deb` / `.rpm` instalują je automatycznie, a bez zależności graficznych można użyć usługi na pierwszym planie i przeglądarki).

</details>

<details>
<summary><b>🏗️ Główne założenia, drzewo projektu i schemat bazy</b></summary>

<br>

#### Główne założenia
- **Rozdzielenie frontendu i backendu** · FastAPI REST + SSE. Każde okno wyświetla postęp i odpowiedzi modelu na żywo przez jedno połączenie SSE. Po ponownym połączeniu zapisane zdarzenia są pobierane bez powtarzania żądań do modelu.
- **Stała obecność w zasobniku**. Usługa, okno aplikacji i przeglądarka to odrębne procesy. Zadania w tle działają po zamknięciu wszystkich interfejsów.
- **Utrwalanie zadań**. Zadania i strumień zdarzeń są zapisywane w `data/app.db` i automatycznie odtwarzane po ponownym połączeniu. Kolidujące zadania nie mogą działać jednocześnie. Stan anulowania jest normalizowany (`cancelled` nie jest błędnie oznaczany jako `failed`).
- **Izolacja SQLite**. Każdy projekt ma własny `project.db`. Tryb WAL i blokada wielokrotnego wejścia na poziomie instancji serializują równoległe odczyty i zapisy. Tłumaczenia zapisywane są po jednej pozycji.
- **Diagnostyka błędów**. Interfejs wyświetla błędy, dziennik aplikacji zapisuje kontekst bez danych wrażliwych, a pakiet diagnostyczny można wyeksportować w razie potrzeby.
- **Ustalanie katalogu danych**. Kolejność `rt_home` to `RT_HOME` → wskaźnik platformy → wskaźnik obok programu → zapisywalny katalog przenośny lub katalog danych platformy.

#### Struktura projektu

```text
renpy-translator/
├── run.py                     # Wspólny punkt wejścia (tray/gui/web/server/stop)
├── renpy-translator.spec      # Konfiguracja pakowania PyInstaller z komentarzami do listy opóźnionego ładowania
├── installer/                 # Skrypt Inno / specyfikacja RPM / desktop / generowanie ikon
├── .github/workflows/         # Wieloplatformowy CI (test dymny sprawdza opóźnione zależności przez health/deep)
├── tests/                     # Testy pytest (samonaprawa eksportu / ponawianie partii / kontrola przed migracją)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Historia zadań, postęp, potwierdzanie, anulowanie i wzajemne wykluczanie
│   ├── mcp_service/           # Warstwa integracji MCP (Streamable HTTP @ /mcp + wybrane lub wszystkie narzędzia)
│   └── api/                   # Trasy REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Rdzeń logiki niezależny od interfejsu
│   ├── db/                    # Baza projektu (tabele podstawowe i repozytoria tekstów, postaci, glosariusza, tekstu osadzonego, aktualizacji, map i innych danych)
│   ├── database.py            # Fasada pakietu db (from db import ProjectDatabase)
│   ├── translator.py          # Fasada tłumaczenia AI (partia / pojedyncza pozycja / imiona / analiza)
│   ├── llm_client.py          # Klient zgodny z OpenAI (ponawianie / klasyfikacja błędów)
│   ├── prompts.py / prompt_data.py   # Szablony promptów i statyczne dane referencyjne
│   ├── token_budget.py        # Wspólne obliczanie budżetu tokenów (partia / kontekst / limit wyjścia)
│   ├── translation_service.py # Orkiestracja tłumaczenia (partie / kontekst / zapis do bazy)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Statyczna analiza przebiegu fabuły (gałęzie / sceny / odtwarzanie dynamicznych skoków, eksperymentalne)
│   ├── scene_builder.py / scene_composer.py   # Budowanie mapy fabuły i składanie miniatur scen przez Pillow
│   ├── render_sandbox.py      # Piaskownica renderowania Ren'Py (szczególnie eksperymentalna)
│   ├── ai_screener.py         # Weryfikacja tekstu osadzonego przez AI
│   ├── source_tree.py         # Pamięć podręczna drzewa źródeł (ponowne użycie operacji wejścia/wyjścia przy wstępnej i szczegółowej ocenie)
│   ├── embedded_strings.py    # Wyodrębnianie i oznaczanie tekstu osadzonego
│   ├── rt_home.py             # Ustalanie katalogu danych
│   ├── proc_registry.py       # Rejestr procesów potomnych (kończenie całych drzew procesów przy wyjściu, aby uniknąć osieroconych procesów)
│   ├── services/              # Warstwa usług (tworzenie i aktualizowanie projektu / eksport / imiona / tekst osadzony / mapy fabuły i relacji oraz wspólna orkiestracja game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Dane użytkownika (bez commitowania)
```

#### Schemat tabel bazy danych

| Tabela | Opis |
| :--- | :--- |
| `project_meta` | Metadane projektu (pary klucz–wartość) |
| `dialogues` | Tłumaczenia dialogów z przypisaniem do label |
| `ui_texts` | Tłumaczenia tekstów interfejsu |
| `characters` | Dane postaci (imię, profil i liczba kwestii, klucz podstawowy `id`) |
| `glossary` | Glosariusz |
| `embedded_candidates` | Kandydaci na tekst osadzony (utrwalone decyzje AI) |
| `story_nodes` / `story_edges` | Węzły scen i krawędzie skoków na mapie fabuły (eksperymentalne) |
| `story_scenes` / `story_scene_edges` | Karty scen, kandydaci na miniatury i ich przypisanie (eksperymentalne) |
| `char_relations` / `char_avatars` | Relacje postaci i portrety z grafik postaci (eksperymentalne) |
| `data/app.db: jobs / job_events / settings` | Zadania / strumień zdarzeń / ustawienia globalne |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Zadania zaplanowane / ślad wywołań LLM / dzienne użycie |

</details>

---

## Podziękowania, licencja i zgodność

Projekt jest udostępniany na **licencji MIT** (zobacz [LICENSE](../../LICENSE)). Dziękujemy szczególnie następującym projektom open source:

- **[Ren'Py](https://github.com/renpy/renpy)** ([oficjalna strona](https://www.renpy.org/)) — SDK generuje szablony tłumaczeń, a silnik uruchamia eksportowane gry. Większość kodu jest na licencji MIT, niektóre składniki są na LGPL, a prawa autorskie należą do Toma Rothamela i współtwórców. Narzędzie nie rozprowadza SDK. Aplikacja pomaga pobrać go z oficjalnej strony.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** — dekompilator `.rpyc` (licencja MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Pakiety zawierają pełny tekst licencji `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (licencja PSF, `tools/python-embed/LICENSE.txt`) — dołączany tylko do pakietów Windows, aby uruchamiać dekompilację w procesie potomnym zamrożonego środowiska.

> [!CAUTION]
> **Przed użyciem upewnij się, że spełniasz poniższe warunki**:
> 1. Narzędzie służy wyłącznie do **nauki, badań i użytku osobistego**. Tłumacz jedynie gry, do których masz odpowiednie prawa lub wyraźną zgodę autora. Nie używaj narzędzia do dystrybucji naruszającej prawa ani do celów komercyjnych.
> 2. Przed przystąpieniem do tłumaczenia lub aktualizacji wersji zaleca się wykonanie kopii oryginalnych plików gry.
> 3. Korzystając z narzędzia, potwierdzasz przeczytanie i akceptację pełnego zastrzeżenia poniżej oraz przyjmujesz odpowiedzialność prawną i za sposób korzystania.

<details>
<summary><b>📜 Rozwiń pełne zastrzeżenie prawne (9 pełnych postanowień)</b></summary>

<br>

#### 1. Przeznaczenie narzędzia
Narzędzie do tłumaczenia gier Ren'Py jest przeznaczone wyłącznie do **nauki, badań i użytku osobistego**. Ma pomagać tłumaczyć gry, **do których użytkownik ma odpowiednie prawa** lub **na których tłumaczenie uzyskał wyraźną zgodę autora**.

#### 2. Obowiązki użytkownika
Użytkownicy narzędzia powinni:
- **Przestrzegać prawa lokalnego**. Upewnić się, że ich sposób korzystania odpowiada przepisom kraju i regionu
- **Szanować własność intelektualną**. Tłumaczyć tylko gry, do których mają odpowiednie prawa lub upoważnienie
- **Uzyskać zgodę**. Przed tłumaczeniem dowolnej gry upewnić się, że autor lub właściciel praw autorskich wyraził wyraźną zgodę
- **Brać odpowiedzialność za korzystanie**. Użytkownicy ponoszą pełną odpowiedzialność za wszystkie skutki korzystania z narzędzia

#### 3. Zgodność z prawem
Poszczególne kraje i regiony odmiennie regulują następujące kwestie:
- **Prawo autorskie**. Prawo do tłumaczenia stanowi część praw autorskich, a tłumaczenie bez zgody może je naruszać
- **Regulacje dotyczące treści**. Kraje odmiennie regulują rozpowszechnianie treści cyfrowych
- **Prawa autorskie do treści cyfrowych**. DMCA i podobne ustawy przewidują szczególne zasady dla treści cyfrowych
- **Kontrola eksportu**. Niektóre treści mogą podlegać ograniczeniom eksportowym

**Użytkownicy odpowiadają za znajomość i przestrzeganie przepisów obowiązujących w ich regionie.**

#### 4. Wyłączenie odpowiedzialności twórców
Twórcy narzędzia:
- **Nie tworzą, nie przechowują i nie rozpowszechniają** żadnych treści gier
- **Nie zachęcają do naruszeń praw i nie popierają ich w żadnej formie**
- **Nie ponoszą odpowiedzialności prawnej za sposób korzystania przez użytkownika**
- **Nie ponoszą odpowiedzialności za bezpośrednie ani pośrednie straty wynikające z użycia narzędzia**
- **Zastrzegają sobie prawo do zmiany, aktualizacji lub wycofania narzędzia w dowolnym momencie**

#### 5. Informacja o prawach autorskich
- Prawa autorskie do silnika Ren'Py należą do [Tom Rothamel](https://www.renpy.org/)
- Narzędzie jedynie wspomaga tłumaczenie i nie ma praw autorskich do żadnej gry
- Prawa autorskie do przetłumaczonych gier należą do ich autorów
- Użytkownicy powinni szanować własność intelektualną i efekty pracy autorów

#### 6. Działania zabronione
Surowo zabrania się używania narzędzia do:
- Tłumaczenia utworów objętych prawami autorskimi bez zgody
- Rozpowszechniania tłumaczeń bez zgody
- Naruszania własności intelektualnej innych osób
- Rozpowszechniania treści niezgodnych z prawem
- Jakichkolwiek działań niezgodnych z prawem

#### 7. Wyłączenie odpowiedzialności i gwarancji
**Narzędzie jest udostępniane „w stanie, w jakim jest”, bez wyraźnych ani dorozumianych gwarancji. W żadnych okolicznościach twórcy nie ponoszą odpowiedzialności za:**
- Szkody bezpośrednie, pośrednie, uboczne, szczególne, o charakterze karnym lub następcze
- Skutki naruszenia lokalnego prawa
- Roszczenia z tytułu naruszenia praw autorskich

#### 8. Korzystanie oznacza akceptację
Korzystając z narzędzia, potwierdzasz, że:
- Przeczytałeś, rozumiesz i akceptujesz wszystkie postanowienia zastrzeżenia
- W twoim regionie można korzystać z narzędzia
- Zobowiązujesz się do przestrzegania wszystkich mających zastosowanie przepisów

#### 9. Prawo właściwe
Do interpretacji i wykonania tych postanowień stosuje się prawo regionu twórców. Wszelkie spory należy rozwiązywać polubownie.

*Na koniec szanuj pracę twórców gier i wspieraj legalne wydania. Przestrzegaj lokalnych przepisów i praw własności intelektualnej. Narzędzie służy do nauki i badań. Nie używaj go komercyjnie.*

</details>

---

## 💝 Wesprzyj rozwój

Narzędzie jest bezpłatne i otwartoźródłowe, choć korzystanie z zewnętrznych modeli może kosztować. Jeśli oszczędziło ci wiele godzin lokalizacji, możesz dać mu **Star** lub postawić autorowi kawę jedną z poniższych metod. Każda forma wsparcia pomaga tworzyć następne funkcje i usuwać błędy:

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Daj gwiazdkę!" width="660">
</a>

<sub>🐳 Ilustracja wsparcia pochodzi z <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a> — to usługa „grubej ryby” do README, której poziom automatycznie rośnie z liczbą gwiazdek GitHub. Dodaj taką rybę także w swoim repozytorium</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Wesprzyj mnie na Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Kod do płatności Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Kod do płatności WeChat Pay" height="320"> |

</div>
