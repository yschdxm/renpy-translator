# Narzędzie do tłumaczenia gier Ren'Py · Podręcznik użytkownika

[README](README.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

ZIP może zawierać foldery, zagnieżdżony ZIP z grą lub APK z plikami RPA. Osobne pliki RPA można też wybrać wraz z pakietem głównym. Jeśli wykryto kilka gier lub platform, rozpakuj zewnętrzny ZIP i wybierz jedno wydanie.

Oryginalny pakiet tej samej wersji dla platformy docelowej (opcjonalnie) · ZIP / APK / XAPK / APKS

**Eksport**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperymentalne)

Za pomocą tłumacza Ren'Py zaimportuj folder gry lub archiwum ZIP do lokalnego projektu, sprawdź tłumaczenia i wyeksportuj kopię gry do testów.

> Importuj tylko gry z zaufanych źródeł, które możesz przetwarzać za zgodą. Żądania do modelu mogą zawierać tekst źródłowy, tłumaczenia i kontekst oraz wiązać się z opłatami. Zacznij od próbnego tłumaczenia krótkiego fragmentu.

**Pierwsze użycie** Wybierz język oprogramowania w „Preferencjach”, a w „Konfiguracji modelu” przetestuj połączenie. Znak „?” obok tytułu strony otwiera odpowiadający rozdział. Zrzuty ekranu pokazują tylko położenie elementów; tekst przycisków zależy od bieżącego interfejsu.

Konfiguracja modelu → Nowy projekt → Imiona i postacie → Teksty interfejsu → Dialogi → Konfiguracja czcionek → Eksport gry

**Inne języki · Languages**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Konfiguracja modelu

Strona główna → Ustawienia → Konfiguracja modelu

![Konfiguracja modelu](../screenshots/07-settings.png)

Wybierz dostawcę lub wprowadź własny zgodny interfejs. Wpisz klucz i ID modelu, sprawdź okno kontekstu oraz maksymalną długość wyjścia. Przetestuj połączenie, zapisz konfigurację i ją aktywuj.

Kliknij „Pobierz listę modeli”, aby odczytać modele dostępne na bieżącym koncie i dodać je do listy. Operacja odczytuje wyłącznie katalog modeli i nie wysyła treści do przetłumaczenia. Na platformach z dużą liczbą modeli, takich jak SiliconFlow i OpenRouter, listę można pobrać online. Po wybraniu „Własny interfejs zgodny z OpenAI” możesz ręcznie wpisać adres Base URL i ID modelu, zachowując zgodność ze specjalnymi bramkami.

- **Okno kontekstu** Całkowita pojemność okna udostępniona przez usługę modelu (1 K = 1 024 tokeny, 1 M = 1 048 576 tokenów). W przypadku modelu lokalnego wpisz wartość faktycznie wczytaną.
- **Maksymalna długość wyjścia** Maksymalna liczba tokenów wyjściowych w jednym żądaniu, w tym koszt myślenia liczony przez dostawcę. Wartość ogranicza generowanie i służy do dynamicznego doboru partii.
- Tokeny myślenia wliczają się do maksymalnej długości wyjścia. To ustawienie dotyczy wszystkich funkcji tłumaczenia i przeglądu.

W ustawieniach zaawansowanych można zmienić temperaturę i tryb rozumowania. Jawne buforowanie jest domyślnie wyłączone i dostępne tylko dla zweryfikowanych połączeń adresu usługi i modelu. Zapis w pamięci podręcznej może wiązać się z opłatą.

Po zmianie dostawcy lub modelu ponownie sprawdź limity i ceny. Starsze wartości okna kontekstu zapisane w K są przeliczane na tokeny. Stare wersje używały wartości 1000 na oznaczenie nieokreślonego limitu wyjścia; po uaktualnieniu pole pozostaje puste, aby można było uzupełnić faktyczną pojemność. W nowej wersji można jawnie wpisać 1000.

Aktywna konfiguracja obowiązuje we wszystkich projektach. Ren'Py SDK i katalog danych opisano w rozdziale 2, dostęp klienta AI w rozdziale 16, a statystyki użycia w rozdziale 19.

## 2. Konfiguracja ścieżek

![Konfiguracja ścieżek](../screenshots/11-paths.png)

### Ren'Py SDK

Podczas tworzenia, aktualizowania i eksportowania projektu program szuka SDK dokładnie odpowiadającego wersji silnika gry i pobiera brakującą wersję. Gdy dokładna wersja nie jest dostępna, używa najnowszego wydania z tej samej głównej gałęzi i zapisuje informację w dzienniku zadania. Każdy SDK jest instalowany w katalogu `tools/` katalogu danych.

### Katalog danych

Tutaj zapisywane są projekty, ustawienia, dzienniki, pliki wyeksportowane i inne dane. Przed migracją poczekaj na zakończenie zadań, zapisz pełną kopię w innym miejscu i wybierz pusty katalog. Nie zatrzymuj usługi podczas migracji. Zmiana zewnętrznego położenia kopii oryginalnej gry nie przenosi istniejących kopii.

Przed uaktualnieniem wyeksportuj pakiet projektu, zatrzymaj usługę działającą w tle i skopiuj cały katalog danych. Oddzielnie zachowaj kopię oryginalnych plików gry. Aby cofnąć się do starszej wersji, otwórz nią kopię sprzed uaktualnienia, a tłumaczenia wykonane w nowszej wersji przechowuj osobno.

> Przed zmianą katalogu zapisz pełną kopię zapasową poza starym i nowym katalogiem oraz zapewnij miejsce na drugą kopię wszystkich danych. Program najpierw kopiuje i sprawdza pliki, dopiero po udanej zmianie usuwa wyłącznie zgodne oryginały. Sama aktualizacja programu nie wymaga ręcznego przenoszenia danych.

## 3. Zarządzanie projektami

![Zarządzanie projektami](../screenshots/01-projects.png)

Przed naprawą lub aktualizacją projektu zapisz zmiany i zamknij jego karty we wszystkich oknach.

Na stronie głównej możesz zarządzać projektami, konfigurować modele oraz przeglądać statystyki użycia i dziennik aplikacji. W bibliotece projektów na stronie głównej możesz otworzyć kilka projektów naraz i pracować nad każdym w osobnej karcie.

Naciśnij `Ctrl+Shift+M`, aby otworzyć aktywną kartę w osobnym oknie, lub `Ctrl+Shift+Alt+M`, aby przenieść ją z powrotem do okna głównego. Jeśli nie uda się otworzyć nowego okna, pierwotna karta pozostanie otwarta. Przeciągana karta podąża za wskaźnikiem myszy.

Projekty domyślnie używają modelu globalnego. Inną konfigurację możesz wybrać w sekcji „Tryb tłumaczenia” projektu. Jeśli ją usuniesz, wybierz nową przed wysłaniem kolejnych żądań.

Przeciągnij kartę projektu na pasek kart innego okna, aby ją tam przenieść. Dodatkowe okno zamknie się automatycznie po przeniesieniu lub zamknięciu ostatniej karty. Przeciągnij kartę poza okno, aby otworzyć nowe. Lokalne wersje robocze zapisują się automatycznie. Wybierz Zapisz, aby wprowadzić zmiany w projekcie. W bibliotece projektów wybierz Wersja robocza · Eksportuj, aby pobrać również wersje robocze zachowane przy usuwaniu projektu. W sieci LAN pozostają one tylko w bieżącej sesji przeglądarki.

Pakiet projektu przechowuje pracę nad tłumaczeniem. Kopia zapasowa oryginalnej gry służy do naprawy lub utworzenia kolejnego projektu. Wyeksportowana gra służy do próbnego uruchomienia. Te trzy elementy mają różne zastosowania i nie zastępują się nawzajem.

### Nowy projekt

![Nowy projekt](../screenshots/08-new-project.png)

Podczas tworzenia projektu wybierz jeden z 41 języków docelowych. Domyślny cel jest zgodny z językiem interfejsu i można go zmienić w preferencjach. Aby przetłumaczyć grę na inny język, utwórz kolejny projekt z oryginalnej gry.

Wybierz katalog gry zawierający podkatalog `game/`, archiwum ZIP albo kopię zapasową oryginalnej gry. Istniejący pakiet projektu można zaimportować z biblioteki projektów. Podczas tworzenia program w razie potrzeby rozpakowuje `.rpa`, wywołuje unrpyc dla `.rpyc` bez źródeł, a następnie generuje szablony tłumaczenia przez Ren'Py SDK i importuje je do SQLite. Pakiet dla Windows zawiera składniki dekompilacji.

Jeśli podczas tworzenia lub aktualizacji projektu w tle zostanie wykryte istniejące tłumaczenie, ponownie pojawi się okno potwierdzenia.

Przy tworzeniu i aktualizacji projektu aplikacja rozpoznaje popularne aliasy wszystkich 41 języków docelowych. Na przykład `chinese` i `schinese` oznaczają chiński uproszczony. Jeśli w oknie „Znaleziono istniejące tłumaczenia” jest jedno rozpoznane tłumaczenie docelowe, wybierz **Importuj istniejące tłumaczenia**, **Usuń tłumaczenie i przetłumacz ponownie** lub **Anuluj**.

Jeśli jest ich kilka, sprawdź podgląd, zaznacz wybrane tłumaczenia i kliknij **Importuj wybrane tłumaczenia**. W przypadku wariantu regionalnego lub nieznanego identyfikatora potwierdź, że tłumaczenie ma być użyte dla bieżącego języka docelowego. Jeśli nie ma jednoznacznego dopasowania, wybierz **Pomiń import**. Gdy brakuje komentarzy z oryginałem, aplikacja odzyskuje tłumaczenia kwestii pasujących do szablonów gry.

Usuwanie jest dostępne tylko wtedy, gdy folder jednoznacznie należy do tłumaczenia docelowego. Z kopii gry usuwane jest tylko to tłumaczenie, po czym szablony powstają na nowo. Oryginalna gra, pozostałe wersje językowe i ręczne tłumaczenia w projekcie pozostają bez zmian. Program nie wysyła automatycznie płatnych żądań.

Poprawienie wykrytego języka źródłowego nie zmienia języka docelowego projektu. Aktualizacja wersji, naprawa i import pakietu zachowują pierwotny cel projektu. Import między projektami działa tylko dla projektów o tym samym języku docelowym; chiński uproszczony i tradycyjny nie są importowane bezpośrednio między sobą. Jeśli starego projektu nie da się rozpoznać, najpierw zrób kopię zapasową, a potem w panelu języka projektu sprawdź język istniejących tłumaczeń. Potwierdzenie nie konwertuje istniejących przekładów.

### Kopie zapasowe gry

„Kopia zapasowa gry” zapisuje oryginalne pliki sprzed przetworzenia. „Eksport pakietu projektu” zapisuje projekt tłumaczeniowy; kopia oryginalnej gry nie wchodzi w skład pakietu projektu.

Tworzenie projektu i aktualizację można osobno włączyć lub wyłączyć. Kopia zapasowa jest bezkompresowana ZIP i zajmuje mniej więcej tyle miejsca, co gra; dodatkowe miejsce jest potrzebne do tymczasowego rozpakowania przesłanego ZIP.

Domyślne położenie to `backups/originals` w katalogu danych. Można użyć katalogu zewnętrznego. Zmiana położenia nie przenosi starych kopii zewnętrznych.

Ten sam archiwum jest przechowywany tylko raz. Jeśli tworzenie lub aktualizacja zostanie przerwane, gotową kopię można znaleźć w sekcji „Niepowiązane”.

- Dla starszego projektu kliknij „Dodaj kopię zapasową dla projektu”, wybierz projekt i podaj katalog lub ZIP oryginalnej gry tej samej wersji.
- „Napraw projekt” najpierw wybiera powiązaną kopię i sprawdza SHA-256 przed użyciem. Można również użyć „Utwórz projekt z kopii”. Przy weryfikacji i rozpakowywaniu kopii widać ilość przetworzonych danych i ich łączny rozmiar.
- Usunięcie projektu zachowuje kopię oryginalnej gry. Domyślnie przechowywane są dwa ostatnie warianty historyczne, starsze są oznaczane jako „Do wyczyszczenia”. Przed wyczyszczeniem sprawdź wszystkie powiązane projekty, zaznacz je i potwierdź usunięcie. Usunięcie kopii gry nie usuwa tłumaczeń.
- Jeśli walidacja kopii się nie powiedzie, podaj oryginalną grę ponownie. Gdy źródło zawiera dowiązania symboliczne lub łącza katalogów, zachowaj oryginały samodzielnie i zamknij to tworzenie kopii.

### Zarządzanie projektami

Po powrocie na stronę główną lub zamknięciu karty projektu zadania w tle są nadal wykonywane. Przed aktualizacją, zmianą nazwy lub usunięciem projektu zapisz zmiany i zamknij jego kartę.

| Przycisk | Opis |
|---|---|
| Otwórz | Otwiera projekt w osobnej karcie lub przełącza na nią, jeśli jest już otwarta |
| Zmień nazwę | Zmienia nazwę projektu bez zmiany języka docelowego |
| Aktualizuj wersję | Uaktualnia projekt po wydaniu nowej wersji gry (rozdział 12) |
| Napraw projekt | Po uaktualnieniu programu odświeża stary projekt z oryginalnej gry, zachowując dane tłumaczenia |
| Eksportuj | Eksportuje pakiet projektu do kopii zapasowej lub migracji; można go zaimportować na innym komputerze |
| Usuń | Usuwa dane projektu, nie wpływając na oryginalną grę |

## 4. Imiona i postacie

![Imiona i postacie](../screenshots/02-names.png)

Tłumaczenie imion i analiza postaci korzystają z terminów projektu wyodrębnionych z dialogów i tekstów UI. Pomijane są tylko wbudowane wzorce tekstów UI.

Imiona i analizy postaci można uzupełniać stopniowo; tłumaczenie nie wymaga gotowych profili wszystkich postaci. Najpierw ustal tłumaczenia głównych postaci, aby zmniejszyć ryzyko niezgodności.

- **Przetwarzanie postaci partiami** Zaznacz postacie, kliknij „Tłumacz wybrane (liczba)” i wybierz tłumaczenie z analizą, tylko tłumaczenie imion lub tylko analizę. Pole wyboru w nagłówku dotyczy bieżącej strony, a menu obok pozwala zaznaczyć wszystkie wyniki filtrowania. Postacie bez wyświetlanej nazwy nie są zaznaczane. Wybór jest zachowywany przy zmianie strony i usuwany po zmianie wyszukiwania lub filtra. „Anuluj wybór” lub Esc przywraca pełne menu. Operacje zbiorcze uzupełniają tylko braki; istniejące tłumaczenia, ustawienia zachowania oryginalnych nazw i analizy pozostają bez zmian.
- **Wyczyść tłumaczenia** usuwa przetłumaczone nazwy wybranych postaci, również wpisane ręcznie. Przełącznik zachowania oryginalnych nazw, analizy i tłumaczenia dialogów pozostają bez zmian.
- **Wyczyść analizy** usuwa profile analiz wybranych postaci. Tłumaczenia imion i istniejące tłumaczenia dialogów pozostają bez zmian.

Przed wyczyszczeniem tłumaczeń zaznacz wszystkich członków grupy o tej samej nazwie.

**Możliwy przypis**　Filtruj zapisane nazwy, aby sprawdzić objaśnienia zmiennych. Oznaczone nowe nazwy nie są zapisywane ani automatycznie tłumaczone ponownie.

**Kontrola tłumaczeń**　Na stronach „Nazwy postaci i postacie”, „Ciągi znaków UI” i „Dialog” sprawdzane są tylko przetłumaczone wpisy. Liczbę wpisów do sprawdzenia znajdziesz na stronie „Przegląd”. Popraw tłumaczenie i zapisz zmiany. Ostrzeżenia i informacje można ignorować, błędów nie. Zmiana oryginału lub tłumaczenia uruchamia ponowną kontrolę. Wybierz wpisy i potwierdź „Przetłumacz ponownie przez AI”. Powstanie tylko wersja robocza. Mogą zostać naliczone opłaty. Przed eksportem program ponownie sprawdza bezpieczeństwo.

### Zachowanie oryginalnych nazw

Zachowaj już wpisane tłumaczenia imion. Powiązane dialogi i teksty interfejsu reagują na przełącznik. W starych projektach powiązania można sprawdzić w „Weryfikacji powiązań imion”.

Nowe dialogi i teksty interfejsu są powiązane z imionami, które da się jednoznacznie rozpoznać. Po zmianie tłumaczenia lub przełącznika zmieniają się również powiązane fragmenty. Jeśli ręcznie zmienisz wystąpienie imienia na przydomek, można zachować niezależną formę. Aby zobaczyć zmianę w już wyeksportowanej grze, wyeksportuj ją ponownie.

Tłumaczenie równe oryginałowi → Konwersja zachowania oryginalnych nazw ze starej wersji

Po filtrowaniu zaznacz tylko postacie wymagające konwersji i wyklucz ręczne wartości równe oryginałowi, które powinny pozostać. Po potwierdzeniu wartości te zostaną wyczyszczone, przełącznik zachowania oryginalnych nazw zostanie włączony, a istniejące tłumaczenia w całym projekcie zostaną powiązane.

### Weryfikacja powiązań imion

Domyślnie aplikacja pomija wyrazy pospolite zapisane małymi literami, takie jak `you` i `woman`, zanim sprawdzi, czy postacie mają takie same imiona. W systemach pisma bez rozróżnienia wielkości liter uwzględnia formy zwracania się do osób i granice wyrazów w danym języku.

Domyślnie ogólne określenie występujące tylko w tłumaczeniu nie wymaga sprawdzania wiersza. Aplikacja rozpoznaje zaimki na początku zdania również na podstawie dalszego tekstu. Jeśli określenie jest imieniem postaci, oznacz je jako nazwę własną.

Niektóre opisy, zawody i oznaczenia mediów występujące tylko w tłumaczeniu są grupowane według postaci. Sprawdź przykłady i zatwierdź tryb automatyczny, aby przejrzeć poszczególne wiersze. Oczekujące wiersze można filtrować według postaci. Jednoznaczne tłumaczenie może dać propozycję powiązania dla zwykłych słów lub różnicy wielkości liter w rodzajniku. Sprawdź ją przed zatwierdzeniem. Znane imiona znalezione tylko w tłumaczeniu są wyróżnione na pomarańczowo do sprawdzenia.

Podczas wyszukiwania potencjalnych nowych imion aplikacja pomija częste wyrazy funkcyjne, okrzyki zapisane samymi wielkimi literami i ogólne etykiety. W języku niemieckim i w systemach pisma bez rozróżnienia wielkości liter nie rozpoznaje imion na podstawie wielkich liter. W „Postaciach i tytułach” aplikacja na podstawie języka źródłowego odróżnia nazwy zawodów od innych zwrotów do postaci i ogólnych etykiet. Zaimków i określeń grup nie zalicza do nazw zawodów.

Z poziomu przeglądu projektu można przejść bezpośrednio do pozycji wymagających decyzji. Jeśli kilka postaci pobiera imię z tej samej zmiennej, w „Postaciach i tytułach” można określić, którego tłumaczenia użyć w treści; postacie pozostają niezależne.

1. W **Można powiązać bezpośrednio** zaznacz po lewej jedno zdanie, a po prawej porównaj oryginał, bieżące tłumaczenie i efekt powiązania. Po potwierdzeniu lista automatycznie przechodzi do następnego zdania.
2. W **Wymaga decyzji** sprawdź przyczynę i kontekst. Jeśli imię wskazuje na postać, kliknij **Powiąż ręcznie**, wybierz postać i wpisz imię faktycznie użyte w zdaniu. Wybór pozycji jest potrzebny tylko wtedy, gdy ten sam fragment występuje kilka razy. Zapis zastępuje wszystkie powiązania tego zdania. Dla zwykłych słów lub przydomków, których nie chcesz łączyć, kliknij **Pomiń to zdanie**.
3. **Sugestia pominięcia** zbiera pozycje, które AI z dużą pewnością uznała za zwykłe słowa, zaimki lub opuszczenia. Po zaznaczeniu kliknij **Pomiń wybrane**. **Wykryto konflikt** pokazuje podejrzane błędy lub nieprawidłowe powiązania; sprawdź je przed decyzją.
4. **Inne wskazówki** zawierają teksty, które nie pasują do znanych postaci. W **Przetworzone** można sprawdzić powiązane i pominięte zdania; cofnięcie powiązania lub pominięcia przywraca zapisane tłumaczenie.

Po zaznaczeniu pozycji na wielu stronach w **Przetworzone** kliknij **Cofnij wybrane**, aby usunąć powiązania i przywrócić zapisane tłumaczenia bez zmiany tabeli postaci.

W **Przetworzone** wybierz filtr **Pominięte**, zaznacz zdania i kliknij **Cofnij pominięcie**. Jeśli poprzednie powiązanie nadal jest ważne i tekst się nie zmienił, zostanie ono przywrócone. Gdy stara wersja nie zapisała powiązania, postać jest nieaktywna lub tekst został zmieniony, zachowaj bieżący tekst i dopasuj go ponownie.

Zaznaczenie na początku wiersza zachowuje się przy zmianie stron. Pole wyboru w nagłówku przełącza tylko bieżącą stronę, a obok „Zaznacz wyniki filtrowania” obejmuje wszystkie strony. Przed uruchomieniem przeglądu AI sprawdź liczbę wysyłanych pozycji, sposób obsługi istniejących wyników oraz budżet tokenów w ustawieniach zaawansowanych. Przegląd imion może tylko generować sugestie albo automatycznie stosować wyniki spełniające warunki. Cofnięcie partii zachowuje późniejsze zmiany.

- Tylko sugestie
- Zrównoważone (zalecane) · Wyniki o wysokim prawdopodobieństwie są stosowane automatycznie, pozostałe pozostają sugestiami lub czekają na człowieka.
- Automatycznie · Stosuj jak najwięcej wyników w bezpiecznych granicach, nadal zachowując partię do cofnięcia.

Po niepowodzeniu lub przerwaniu najpierw sprawdź pierwotne zadanie w centrum zadań. Jeśli można je ponowić, uzupełnij tylko nieukończone pozycje z pierwotnego zakresu. Jeśli zakresu nie da się potwierdzić, wróć na pierwotną stronę i wybierz pozycje ponownie. Wysłane żądania mogą nadal zostać naliczone.

## 5. Teksty interfejsu

![Teksty interfejsu](../screenshots/03-strings.png)

Rozpocznij tłumaczenie → Tłumacz wszystkie nieprzetłumaczone / Tłumacz bieżący filtr / Tłumacz tę stronę

- **Kliknięcie tłumaczenia w tabeli** otwiera edytor wielowierszowy z tekstem źródłowym obok. Enter dodaje nową linię. Kliknij „Zapisz” lub użyj Ctrl/⌘+Enter. Nieudany zapis zachowuje szkic, a anulowanie odrzuca edycję.
- **Tłumaczenie lub czyszczenie wybranych pozycji** Zaznaczenia w wierszach są zachowywane między stronami. Pole wyboru w nagłówku dotyczy bieżącej strony, a „Zaznacz wszystkie wyniki filtra” obok obejmuje wszystkie strony. Kliknij „Tłumacz wybrane” i potwierdź, aby uzupełnić tylko nieprzetłumaczone pozycje; istniejące tłumaczenia pozostają. Aby przetłumaczyć ponownie, najpierw sprawdź zakres zaznaczenia, a następnie kliknij „Wyczyść wybrane tłumaczenia” i potwierdź.
- **Znajdź i zamień w tłumaczeniach** Zamienia dosłowne, rozróżniające wielkość liter dopasowania we wszystkich stronach bieżącego filtra. Podgląd pokazuje liczbę pasujących pozycji, liczbę wystąpień oraz porównanie przed i po dla pierwszych 30 pozycji. Dopiero potwierdzenie stosuje zmiany. Tekst źródłowy pozostaje bez zmian. Jeśli po podglądzie któreś tłumaczenia się zmienią, wykonuj podgląd ponownie. Zamiana może dopasować zmienne i znaczniki w tłumaczeniach, więc sprawdź podgląd.
- Kliknięcie **Tłumacz przez AI** w wierszu przetwarza pojedynczą pozycję, a **Kontekst** pokazuje jej miejsce w kodzie źródłowym.

### Przegląd tekstu osadzonego

Zadanie tworzenia projektu pokazuje postęp skanowania tekstu osadzonego i kojarzenia imion. Kończy się po wykonaniu obu kroków lokalnie, bez wywoływania modelu. Po aktualizacji wersji program w tle skanuje tekst osadzony przy użyciu lokalnych reguł, bez wywoływania modelu. Postęp można sprawdzić w przeglądzie projektu albo otworzyć **Przegląd tekstu osadzonego** ze strony tekstów. W przypadku starych projektów lub ręcznie zmodyfikowanych źródeł kliknij **Skanuj ponownie**.

Po ponownym przeskanowaniu starszego projektu możesz sprawdzić stałe teksty przekazywane do interfejsu za pośrednictwem kilku skryptów, np. treść SMS-ów, warianty odpowiedzi i tytuły list. Przed zastosowaniem zmian upewnij się, że tekst jest wyświetlany na ekranie. Te stałe wartości trafiają wyłącznie do tabeli tłumaczeń. Pozostaw bez zmian cele skoków, nazwy zasobów i wartości używane przez logikę gry. Skanowanie nie obejmuje tekstu na obrazach.

1. Wybierz tekst po lewej, aby po prawej zobaczyć uzasadnienie decyzji, kontekst kodu i sposób zastosowania. Filtrowanie odbywa się według treści, pliku lub typu.
2. **Sugestia wyodrębnienia** obejmuje wyniki filtrowania na wielu stronach. **Wymaga oceny** pozwala ocenić pozycje ręcznie lub poprosić AI o wstępną ocenę. Tekst używany wyłącznie dla zasobów lub logiki gry i oznaczony do pominięcia trafia do **Sugestii pominięcia**. W **Wykryto ryzyko** mogą znajdować się teksty używane jednocześnie na ekranie i w logice; sprawdź kod źródłowy. Zaznaczone pozycje można pominąć lub dodać do listy oczekujących na wielu stronach; dodanie pozycji ryzykownej powoduje dodatkowe ostrzeżenie.
3. **Dodaj do oczekujących** i **Pomiń** są zapisywane automatycznie. Otwórz **Oczekujące**, aby sprawdzić listę lub usunąć kandydatów. Kliknięcie **Wyodrębnij wybrane** przetwarza wszystkie pozycje oczekujące niezależnie od filtra. Po udanej operacji nowe pozycje pojawią się na stronie tekstów.
4. W **Przetworzone** można filtrować według wyodrębnionych lub pominiętych. Zaznacz pozycje i kliknij **Cofnij wybrane**; zaznaczenia mogą obejmować różne kategorie i strony. Cofnięcie wyodrębnienia odbudowuje tabelę tłumaczeń, zachowując istniejące ciągi i tłumaczenia. Ten sam tekst w innym miejscu może nadal obowiązywać.

Dopasowanie w tabeli tłumaczeń nie zmienia skryptów. Znaczniki tłumaczenia i dynamiczne szablony tekstu są przepisywane wyłącznie w kopii eksportowanej. Przegląd AI wysyła kandydatów i powiązany kod źródłowy po potwierdzeniu zakresu.

## 6. Dialogi

![Dialogi](../screenshots/04-dialogue.png)

Rozpocznij tłumaczenie → Tłumacz wszystkie nieprzetłumaczone / Tłumacz bieżący filtr / Tłumacz tę stronę albo wskaż konkretną postać. Zaznacz pozycje i kliknij „Tłumacz wybrane”, aby uzupełnić tylko nieprzetłumaczone elementy. Kliknij tłumaczenie, aby poprawić je ręcznie, i zapisz przez Ctrl/⌘+Enter.

Imiona i analizy postaci można uzupełniać stopniowo; tłumaczenie może rozpocząć się przed gotowością wszystkich profili. Najpierw ustal tłumaczenia głównych postaci, aby zachować ich zgodność.

### Tryb tłumaczenia

- Głęboki · pełne efekty: profile postaci + wyodrębnianie terminów + przewodnik stylu + kontekst (priorytet jakości)
- Lekki · słownik + lista imion + tylko wskazówki tłumaczenia
- Tylko partie · przetwarzaj wyłącznie bieżącą partię bez dodatkowych materiałów referencyjnych.

### Przewodnik stylu

W sekcji „Więcej” otwórz przewodnik stylu, napisz wymagania ręcznie albo poproś AI o wygenerowanie go na podstawie próbki kwestii. Po zapisaniu włącz przełącznik przewodnika w „Dostrajaniu”, aby był dołączany do żądań.

### Dostrajanie

- **Liczba wierszy kontekstu** może wynosić od 0 do 200. Przy wartości 0 nie dodawano wierszy kontekstu. Dla pojedynczego zdania program bierze kontekst przed i po nim, a dla partii tylko kontekst przed pierwszym wierszem. Gdy jest za mało miejsca, liczba wierszy jest zmniejszana.
- **Liczba zdań w partii** jest automatycznie dobierana do okna kontekstu, limitu wyjścia i faktycznej długości tekstu.
- **Kontekst** pokazuje etykietę skryptu należącą do zdania oraz tekst otaczający, co ułatwia ocenę tonu.

Wybór „Zatrzymaj po zakończeniu bieżącej partii” czeka na odpowiedzi już wysłanych żądań i zapisuje je bez uruchamiania kolejnych partii oraz ponowień. „Przerwij natychmiast” rozłącza żądania; dostawca może nadal naliczyć opłatę.

Po niepowodzeniu lub przerwaniu najpierw sprawdź pierwotne zadanie w centrum zadań. Jeśli można je ponowić, uzupełnij tylko nieukończone pozycje z pierwotnego zakresu. Jeśli zakresu nie da się potwierdzić, wróć na pierwotną stronę i wybierz pozycje ponownie. Wysłane żądania mogą nadal zostać naliczone.

Jeśli podczas tłumaczenia dialogów lub interfejsu partiami połączenie strumieniowe zostanie przerwane, aplikacja automatycznie ponowi żądanie. Limit to łącznie 3 próby na żądanie. Opłata może zostać naliczona ponownie. Przekroczenie czasu oczekiwania na początek lub dalszą część odpowiedzi zatrzymuje zadanie.

## 7. Słownik terminów

![Słownik terminów](../screenshots/05-glossary.png)

Po włączeniu słownika odpowiednie terminy są dostępne jako materiał referencyjny dla kolejnych tłumaczeń. Zmiana terminów nie przepisuje istniejących przekładów.

- **Dodaj**　Oryginał (wymagany) · Tłumaczenie · Źródło tekstu (Dialog / Ciągi znaków UI / Nieokreślone)
- **Sposób dodania**　AI / Ręcznie / Importuj / Przegląd nazw postaci
- **Szukaj** wyszukuje przybliżone w oryginale lub tłumaczeniu; nagłówki kolumn „Oryginał”, „Tłumaczenie”, „Sposób dodania” i „Utworzono” można kliknąć, aby sortować.
- **Kliknij tłumaczenie, aby je edytować** poprawia termin bezpośrednio; zmiana działa w kolejnych tłumaczeniach.
- **Usuń** wymaga potwierdzenia.

Zaznaczenia w wierszach są zachowywane między stronami. Pole wyboru w nagłówku dotyczy bieżącej strony, a „Zaznacz wszystkie wyniki filtra” obok obejmuje wszystkie strony.

- **Wyczyść zaznaczone tłumaczenia**　Usuwa tylko wybrane tłumaczenia. Oryginał, źródło tekstu i sposób dodania pozostają bez zmian.
- **Usuń wybrane wpisy** trwale usuwa wybrane wpisy wraz z tłumaczeniami; operacji nie można cofnąć.

## 8. Eksport / import

Na stronach dialogów, tekstów interfejsu, imion i słownika pasek narzędzi zawiera przyciski **Eksportuj** i **Importuj**. Strony dialogów, tekstów i imion mają dodatkowo **Import z innego projektu** (opis poniżej).

**Eksportuj** Zaznacz zawartość (cztery typy można dowolnie łączyć; domyślnie zaznaczony jest typ bieżącej strony), format i kolumny. Plik jest zapisywany w `exports/<nazwa-projektu>/`; w oknie dialogowym można go pobrać lub otworzyć katalog:

- **Excel (.xlsx)**: jeden arkusz na typ, pogrubiony nagłówek i pierwszy wiersz przypięty.
- **Word (.docx)**: jedna tabela na typ w osobnym akapicie.
- **Word do tłumaczenia (.docx)**: tylko oryginały, jedna pozycja w wierszu, bez innych treści; plik można przekazać tłumaczowi i zaimportować z powrotem (patrz import poniżej).
- **Tekst (.txt)**: zwykły tekst podzielony na sekcje, otwierany bezpośrednio w Notatniku.
- **JSON (.json)**: dane strukturalne do przetwarzania lub ponownego importu.

Strony dialogów i tekstów mają dodatkową opcję **Tylko bieżący filtr**, która eksportuje zgodnie z bieżącym filtrem, postacią lub wyszukiwaniem.

**Importuj** Po wyborze pliku dane są zapisywane bezpośrednio, a program podaje liczbę pozycji zapisanych dla każdego typu, również liczbę niedopasowanych:

- **JSON** (format tego narzędzia): dopasowanie według oryginału, niezależnie od kolejności. Przy wielu wpisach o tym samym oryginale zapisywane są wszystkie; brakujące terminy są dodawane automatycznie.
- **Word do tłumaczenia**: tłumacz zamienia każdy wiersz oryginału na tłumaczenie i plik jest importowany w kolejności wierszy. **Wybrany przy imporcie typ zawartości i zakres muszą być dokładnie takie same jak przy eksporcie**; inna liczba wierszy powoduje błąd. Wiersze identyczne z oryginałem są traktowane jako nieprzetłumaczone i pomijane. ⚠️ Błędny typ lub zakres powoduje nieprawidłowe dopasowanie tłumaczeń, więc potwierdź wybór przed importem.

**Import z innego projektu** (strony dialogów, tekstów i imion): gry z tej samej serii lub wersje remake często zawierają duże bloki powtarzającego się tekstu, więc gotowe tłumaczenia można przenieść z innego projektu. Proces ma trzy kroki: wybierz projekt źródłowy i typ zawartości → podgląd grup → potwierdzenie importu:

- **Można importować bezpośrednio**: pozycje jeszcze nieprzetłumaczone w bieżącym projekcie, domyślnie zaznaczone.
- **Konflikt**: tłumaczenia stron różnią się — porównaj każdą pozycję (oryginał / bieżące tłumaczenie / tłumaczenie projektu źródłowego) i wybierz „Użyj źródłowego” albo „Zachowaj bieżące”; dostępne są przyciski zbiorcze.
- **Podejrzane dopasowanie**: podobne oryginały z większymi różnicami niż tylko nazwy zmiennych lub znaczniki; pokazywana jest podobność. **Zawsze wymaga ręcznego potwierdzenia** i domyślnie nie jest importowane.
- Pozycje o identycznych tłumaczeniach są pomijane. Import przebiega w dwóch krokach: po podglądzie, jeśli dane projektu się zmieniły, podgląd trzeba wykonać ponownie przed potwierdzeniem.

## 9. Mapa rozgałęzień fabuły

![Mapa rozgałęzień fabuły](../screenshots/09-story-graph.png)

> ⚠️ **Funkcja eksperymentalna nie została w pełni zweryfikowana i nie gwarantuje dokładności**: mapa fabuły powstaje ze statycznej analizy skryptów i streszczeń AI. Dynamiczne przejścia w złożonych grach (worki zdarzeń, nawigacja proceduralna) można odtworzyć wyłącznie metodami statycznymi, więc **wynik może odbiegać od faktycznej fabuły gry** (pominięte gałęzie, błędnie dopasowane sceny, mylne zakończenia). Strona służy wyłącznie do orientacji podczas tłumaczenia i nie jest źródłem faktów fabularnych.

Statyczna analiza skryptów porządkuje fabułę w graf scen: każda scena ma kartę (tytuł ze streszczenia AI, miniaturę, obecne postacie i kolor postępu tłumaczenia — zielony=pełne, żółty=częściowe, szary=brak), a połączenia między kartami przedstawiają skoki fabularne.

- **Zbuduj mapę**: statyczna analiza + streszczenie AI każdej sceny + kompozycja miniaturek; pierwsze budowanie może trwać długo. **Przebuduj** wykonuje pełne ponowne analizowanie przez AI, a **Aktualizuj przyrostowo** dodaje tylko nowe elementy bez ponownego wywoływania AI.
- **Rozwijaj poziomami**: kliknij `+` po prawej stronie karty, aby rozwinąć kolejne gałęzie. **Szukaj** w tytułach, streszczeniach lub etykietach; trafienia automatycznie rozwijają najkrótszą ścieżkę. Po wybraniu pozycji w **Skocz do zakończenia** graf ustawia się na niej i rozwija ścieżkę.
- **Filtruj według pliku** (tylko filtrowanie) oraz przełącznik **Nieustalone skoki**, który pokazuje lub ukrywa dynamiczne połączenia niepewne dla analizy statycznej.
- **Zmień miniaturę**: dla każdej sceny dostępne są wieloklatkowi kandydaci; można wybrać je ręcznie na karcie.

**Renderowanie w silniku (eksperymentalne)**: przełącznik na górze strony jest wspólny z mapą relacji; włączenie w jednym miejscu działa w obu.

> ⚠️ **Renderowanie w silniku uruchamia kod gry**, więc włączaj je tylko dla zaufanych gier. Gry z głęboko zmodyfikowaną inicjalizacją mogą renderować się niepoprawnie lub niekompletnie. Niepowodzenie jest **wyraźnie zgłaszane** (bez cichego powrotu); wyłączenie przełącznika przywraca składanie przez Pillow, a pozostałe funkcje działają bez zmian.

## 10. Mapa relacji postaci

![Mapa relacji postaci](../screenshots/10-relations.png)

> ⚠️ **Funkcja eksperymentalna nie została w pełni zweryfikowana i nie gwarantuje dokładności**: relacje są wnioskowane przez AI na podstawie kwestii, więc **mogą odbiegać od faktycznych relacji w grze** (pominięte lub błędne wnioski, przesunięte stanowiska) i służą wyłącznie jako materiał pomocniczy.

- **Wygeneruj mapę relacji AI**: AI analizuje wszystkie kwestie, ustala relacje między postaciami i koloruje je według legendy kategorii. Dostępne są filtrowanie według **frakcji** oraz przełącznik połączeń **wspólne występowanie**.
- **Wygeneruj ponownie** zastępuje ostatni automatyczny wynik, a **relacje dodane ręcznie pozostają zachowane**.
- **Dodaj relację** uzupełnia ją ręcznie. Kliknięcie portretu otwiera kartę postaci (ilustrację, liczbę kwestii i relacje); portret można ręcznie wybrać spośród kandydatów.
- Przełącznik **Renderowanie w silniku (eksperymentalne)** jest wspólny z mapą fabuły. Po włączeniu ilustracje renderuje piaskownica silnika. Używaj tej opcji tylko dla zaufanych gier; w razie niepowodzenia możesz ją wyłączyć.

## 11. Eksport gry

Po wykryciu domyślnego imienia dla pustego pola tłumaczone jest tylko to imię. Imiona wpisane przez gracza pozostają bez zmian. Przetłumacz domyślne imię i ponownie wyeksportuj grę. W starszych zapisach bez informacji o wyborze imię wpisane ręcznie identyczne z domyślnym również może zostać przetłumaczone.

- **ZIP z oryginalną strukturą**　Po udanym eksporcie plik o tej samej nazwie zostanie zastąpiony.
- **Pakiety według platform**　Wybierz co najmniej jedną platformę (PC / macOS / Android). Pakiety są zachowywane dla każdej partii i platformy.
- **Kontrola przed eksportem → Podgląd eksportu**　Automatyczna naprawa może zmienić tłumaczenia i naliczyć opłaty za model.

Podczas eksportu na Androida pobieranie jest wliczane do ogólnego postępu. Ilość przesłanych danych widać nad paskiem. Jeśli rozmiar całkowity jest nieznany, widać tylko wykrytą ilość pobranych danych bez wartości procentowej. Podczas kopiowania, pakowania i sprawdzania zasobów APK nad tym samym paskiem widać ilość przetworzonych danych. Podczas podpisywania i weryfikacji podpisu wyświetla się czas, który upłynął, w sekundach.

Rozpakuj całe archiwum ZIP dla Androida i zainstaluj APK zgodnie z README.txt. Przy pierwszym uruchomieniu wybierz folder lub wszystkie pliki .rtdata naraz. Instrukcja instalacji i komunikaty dotyczące wyboru części w aplikacji są w języku docelowym projektu. Systemowe okno wyboru plików używa języka urządzenia.

![Eksport gry](../screenshots/06-export.png)

**Popraw konflikty nazw** · Zaznaczone → Przetłumacz ponownie przez AI → Potwierdź → Zapisz

Powstanie tylko wersja robocza. Mogą zostać naliczone opłaty.

Popraw uszkodzone zmienne i znaczniki w każdej pozycji; w przeciwnym razie przy eksporcie w tych pozycjach pozostanie oryginał. Jeśli tłumaczenie koliduje z terminem lub imieniem o tej samej nazwie, pierwszeństwo ma tłumaczenie pozycji.

Kontrola tłumaczeń → Nazwy postaci / Ciągi znaków / Dialog → Popraw tłumaczenie → Zapisz

Oryginał: `%dHP` · Błąd `HP` · Popraw tłumaczenie `%d HP`

### Sposób przełączania języka

- **Domyślny język docelowy** sprawia, że gra po raz pierwszy uruchamia się w wybranym języku, bez dodawania przycisku.
- **Domyślny pływający przycisk**: w lewym górnym rogu menu głównego i ustawień pojawia się przeciągalny przycisk wersji oryginalnej i docelowej; interfejs gry pozostaje bez zmian, a po przeciągnięciu pozycja jest zapamiętywana.
- **Przycisk osadzony**: dodaje przycisk do własnego ekranu ustawień gry. Jeśli w grze nie ma miejsca do wstrzyknięcia, opcja jest niedostępna.
- Jeśli gra ma własny przycisk wyboru języka, domyślny język docelowy i pływający przycisk są niedostępne; sprawdź, czy menu gry pozwala przełączyć na nowe tłumaczenie.

Projekty pochodzące z macOS można eksportować z **powłoką aplikacji macOS** (domyślnie włączoną): po rozpakowaniu powstaje gotowe do kliknięcia `.app`. Bez tej opcji pakiet zawiera wyłącznie projekt gry, jak w wersji PC.

### Rozpocznij eksport

1. Uzupełnij tłumaczenia dialogów i tekstów interfejsu.
2. Zapisz bloki nadpisujące imiona `translate python`.
3. Dodaj mapowanie czcionek dla tłumaczenia zgodnie z „Konfiguracją czcionek”.
4. Dodaj wejście do przełączania języka zgodnie z wybranym sposobem.

Podczas eksportu program sprawdza błędy kompilacji. Automatyczna naprawa może wywołać model, zmienić tłumaczenie lub pominąć problematyczny tekst osadzony. Jeśli błąd nadal występuje, sprawdź odpowiedni skrypt według dziennika zadania.

Wygenerowane przez dekompilację pliki `.rpy` są usuwane automatycznie, aby pakiet uruchamiał oryginalne bajty skryptu gry; pliki tłumaczenia są kompilowane przez silnik przy pierwszym uruchomieniu. Projekty utworzone przez starsze wersje nie mają tego backupu, więc pakiet zawiera bajty skompilowane ponownie przez SDK; strona eksportu i dziennik zadania wyświetlają ostrzeżenie.

**ZIP z oryginalną strukturą**　Gotowy ZIP znajduje się w `exports/<nazwa-projektu>/<nazwa-projektu>-translated.zip` i można go rozpakować i uruchomić. Przycisk „Otwórz katalog eksportu” prowadzi bezpośrednio do pliku.

Najpierw obejrzyj przykłady języka docelowego i ostrzeżenia o brakujących znakach. Podgląd sprawdza tylko część znaków; po eksporcie w grze trzeba jeszcze sprawdzić łamanie wierszy, układ od prawej do lewego, łączenia znaków, przycinanie menu i powrót do wersji oryginalnej.

## 12. Aktualizacja wersji / Naprawa projektu

### Aktualizacja wersji

Zapisz zmiany, zamknij kartę projektu i znajdź projekt w bibliotece na stronie głównej.

Wybierz nowszą wersję gry (katalog lub ZIP). Istniejące tłumaczenia, imiona, terminy i przewodnik stylu pozostają zachowane. Przetłumaczone teksty są dziedziczone na podstawie zgodności oryginału; tylko nowe lub zmienione teksty wymagają tłumaczenia. Przed aktualizacją tworzona jest kopia zapasowa, dzięki której można przywrócić poprzedni stan.

Do aktualizacji możesz użyć wersji tej samej gry na inną platformę. Przed udostępnieniem sprawdź pakiet projektu, ponieważ zawiera usunięte teksty i ich tłumaczenia. Tłumaczenie jest przywracane automatycznie tylko wtedy, gdy oryginał wraca do tej samej jednostki skryptu i warstwy językowej i istnieje dokładnie jedno dopasowanie.

Zarządzanie projektami → Raport aktualizacji

### Uaktualnianie i cofanie

Przed uaktualnieniem wyeksportuj pakiet projektu, zatrzymaj usługę działającą w tle i skopiuj cały katalog danych. Oddzielnie zachowaj kopię oryginalnych plików gry. Aby cofnąć się do starszej wersji, otwórz nią kopię sprzed uaktualnienia, a tłumaczenia wykonane w nowszej wersji przechowuj osobno.

Podczas instalacji można ręcznie wybrać język; przy pierwszej instalacji domyślnie używany jest język wyświetlania systemu Windows, a gdy nie pasuje — angielski. Uaktualnianie zachowuje poprzedni wybór, a dezinstalator używa języka instalacji. W systemie Windows dezinstalacja domyślnie zachowuje dane. W trybie interaktywnym można potwierdzić usunięcie danych aplikacji z pokazanego katalogu, w tym projektów i lokalnych kopii zapasowych. Cicha dezinstalacja zawsze zachowuje dane.

**Windows · v0.1.0–v0.5.16** Dezinstalator Windows usuwa cały katalog instalacyjny. Przechowuj dane i kopie zapasowe poza tym katalogiem.

Po uaktualnieniu najpierw sprawdź faktyczny katalog danych w „Konfiguracji ścieżek”, a następnie tłumaczenia, liczbę postaci i pojemność modelu. Jeśli postacie zniknęły albo identyfikatory warstw różnią się wyłącznie wielkością liter, zachowaj oryginalną bazę i kopię po uaktualnieniu, a zapisy zbiorcze wstrzymaj.

Przy pierwszym otwarciu starego projektu sprawdź język docelowy i warstwę zapisu. Potwierdzenie języka nie konwertuje tłumaczeń. Najpierw obejrzyj podgląd zmienianych pozycji, a dopiero potem zdecyduj o migracji, archiwizacji lub przywróceniu.

### Naprawa projektu

Struktura bazy danych jest migrowana automatycznie podczas otwierania projektu; oryginalna gra nie jest potrzebna. Zwykła aktualizacja programu nie wymaga naprawy. Projekty wygenerowane przed v0.5.12 lub bez zapisanej wersji mogą używać starego układu zasobów, więc przegląd zgłasza ostrzeżenie o próbnym uruchomieniu. Jeśli oryginalnej gry nie można znaleźć, można kontynuować tłumaczenie: najpierw wyeksportuj pakiet projektu jako kopię, a następnie wyeksportuj grę do testu. Oryginalnych bajtów i układu paczki nie da się odtworzyć ze starych tłumaczeń. Jeśli wyeksportowana gra działa niepoprawnie, najpierw użyj powiązanej kopii zapasowej albo znajdź oryginalną grę tej samej wersji i dopiero potem napraw projekt.

Naprawę można też uruchomić ręcznie ze strony zarządzania projektami albo z „Operacji projektu” w przeglądzie. Wybierz **katalog lub ZIP oryginalnej gry**; wersja gry może pozostać bez zmian. Nie używaj gry wyeksportowanej przez to narzędzie. Istniejące tłumaczenia, imiona, terminy i przewodnik stylu pozostają zachowane; nie trzeba tworzyć nowego projektu ani tłumaczyć wszystkiego ponownie. Naprawa i aktualizacja wersji korzystają z tych samych mechanizmów kopii zapasowych, dziedziczenia i wycofywania po błędzie.

## 13. Ustawienia promptów

Język interfejsu określa używany zestaw promptów. W warsztacie można podejrzeć szablony innych języków, skopiować je do szkicu, importować i eksportować pojedyncze szablony oraz przeglądać historię według języka. Przed zapisem sprawdź język edycji i zakres projektu. Reguły języka docelowego są wspólne dla wszystkich języków interfejsu. Zmiana języka nie tłumaczy automatycznie ani nie usuwa istniejących szablonów własnych.

`[[target_language]]` jest zastępowany językiem docelowym projektu, a `[[target_language_rules]]` jego odrębnymi regułami. W kategorii „Reguły języka” można wyszukiwać, edytować, porównywać i przywracać reguły danego języka. Zmiana języka podglądu offline wpływa tylko na przykłady, nie na projekt.

Jeśli stary szablon własny nie zawiera wymaganej zmiennej, program najpierw się zatrzymuje i wyświetla brakujące elementy. Można go edytować, użyć kopii wbudowanego szablonu tylko dla tego projektu, potwierdzić dotychczasowe użycie albo anulować. Przy kontynuacji stary tekst pozostaje bez zmian, a brakujące zmienne nie są dodawane automatycznie. Po zapisaniu wyboru uruchom operację ponownie. Zmiana treści lub źródła szablonu może wymagać ponownego potwierdzenia.

Zadania zaplanowane odczytują reguły z projektu, do którego należą. Gdy szablon nie został potwierdzony, żądanie modelu nie jest wysyłane. Sprawdź ostatni stan w centrum zadań, otwórz właściwy projekt, uruchom tę samą operację ręcznie i zweryfikuj szablony.

- **Szablony biznesowe** można edytować bezpośrednio. Najpierw zapisz stałe instrukcje i format odpowiedzi, a na końcu materiały referencyjne i tekst źródłowy.
- **Szablony protokołu** wymagają wcześniejszego kliknięcia „Odblokuj zaawansowaną edycję”. Brakujące zmienne lub stałe znaczniki trzeba poprawić zgodnie z komunikatem.
- **Reguły tylko do odczytu** obejmują narzędzia wysyłania partii, przegląd szczegółowy, ochronę znaczników imion i test połączenia. Nie można ich nadpisać importem i nie są przywracane do wartości domyślnej.

Kliknij „Podgląd żądania”, aby zobaczyć wiadomości i narzędzia na syntetycznych przykładach. Podgląd działa lokalnie, nie używa treści gry i nie wysyła żądań do modelu. Ilość danych oraz ciągły wspólny prefiks są szacowane na dwóch przykładach; rzeczywiste trafienia pamięci podręcznej i koszty sprawdź w statystykach użycia oraz na rachunku dostawcy. W pytaniu uzupełniającym pomijana jest odpowiedź modelu pomiędzy częściami.

Przed zapisem można porównać różnice z tekstem wbudowanym, globalnym lub projektowym. Eksport JSON zawiera bieżący szkic, więc zwróć uwagę na treść własną. Import sprawdza ID i wersję szablonu. Import i przywracanie historii zastępują tylko pole edycji; zmiany zaczynają obowiązywać po kliknięciu „Zapisz”. Dla każdego szablonu przechowywane są na komputerze 10 ostatnich wersji własnych zastąpionych lub wyczyszczonych, osobno globalnie i dla projektu. Jeśli inne okna zmieniły szablon albo zmienił się projekt, najpierw wyeksportuj szkic, a potem odśwież.

- **Globalnie (wszystkie projekty)**: obowiązuje dla wszystkich projektów.
- **W tym projekcie**: obowiązuje tylko dla bieżącego projektu i ma pierwszeństwo nad ustawieniem globalnym; niezmienione pozycje nadal korzystają z wersji globalnej.

### Stałe znaczniki

Zmiana protokołu może wpłynąć na analizowanie i pamięć podręczną. Przed zapisem zachowaj wymagane zmienne i stałe znaczniki.

- `[[x]]` **wstrzyknięcie**: wartość x jest wstawiana bez zmian. Pusta wartość pozostawia puste miejsce, a otaczający tekst jest wysyłany jak zwykle.
- `[[?x]]` **akapit opcjonalny**: gdy wartość jest pusta, cały akapit i pusty wiersz po nim znikają.
- Wiersz `#` to komentarz; jest automatycznie usuwany przed wysłaniem do AI.

Nowe wiersze używają zwykłych podziałów szablonu, a znaczniki nie uczestniczą w formatowaniu. Kliknięcie przycisku znacznika poniżej wstawia go w miejscu kursora. Usunięcie znacznika powoduje, że odpowiednia treść nie będzie już wstrzykiwana; sprawdzaj komunikaty walidacji szkicu.

## 14. Dziennik aplikacji

Strona główna → Ustawienia → Dziennik aplikacji

W „Dzienniku aplikacji” przeszukuj logi z okresu retencji i filtruj według poziomu oraz modułu. Kliknij zdarzenie na osi czasu lub liście, aby zobaczyć szczegóły. Włączenie „Podążaj za najnowszymi” powoduje automatyczne odświeżanie.

Dziennik aplikacji jest zapisywany lokalnie według dni. Domyślnie przechowywany jest przez 30 dni; okres można zmienić w ustawieniach dziennika.

Skrócenie okresu usuwa wygasłe dzienniki aplikacji i nie da się tego cofnąć.

W „Ustawieniach dziennika” można sprawdzić katalog logów, wyeksportować pakiet diagnostyczny z oczyszczonymi danymi albo tymczasowo włączyć szczegółowe logowanie. Po ponownym uruchomieniu usługi szczegółowe logowanie jest automatycznie wyłączone. Przełącznik nie wpływa na rejestr wywołań modeli.

Oś czasu dziennika aplikacji i rejestr żądań obsługuje przewijanie kółkiem, przeciąganie i przewijanie z Shiftem. Strzałki wybierają zdarzenia, a „Przejdź do” wraca do zaznaczonego elementu.

## 15. Zadania zaplanowane

Pozwalają uruchamiać zadania o wyznaczonym czasie. Typowe zastosowanie to zbiorcze tłumaczenie w tańszych godzinach usługi modelowej: ustaw zadanie przed snem i sprawdź wynik następnego dnia. Nowe zadanie dodaje się w „Strona główna → Proces → Zadania zaplanowane”. Parametry są takie same jak przy uruchomieniu ręcznym (zakres tłumaczenia, tryb imion, opcje eksportu itd.), a **projekt docelowy** wskazuje się osobno. Po osiągnięciu czasu zasoby budowane są wyłącznie dla tego projektu, niezależnie od tego, który projekt jest otwarty w interfejsie.

Po zmianie nazwy projektu jego harmonogramy używają nowej nazwy i zostają wstrzymane. Po sprawdzeniu możesz je ponownie włączyć. Usunięcie projektu unieważnia jego harmonogramy. Nowy projekt o tej samej nazwie ich nie dziedziczy.

- **Odliczanie**: opóźnienie w minutach, godzinach lub dniach; po jednym wykonaniu zadanie jest automatycznie dezaktywowane.
- **Punkt czasowy**: jednorazowe uruchomienie o wyznaczonej godzinie albo **pętla codzienna**.
- **Przedział czasowy**: automatyczne uruchomienie w codziennym oknie HH:MM–HH:MM, również przez północ, na przykład 23:00–05:00. **Po zakończeniu okna zadanie w toku jest anulowane**, przy czym bieżąca partia zostaje domknięta. Można wybrać jednorazowość albo pętlę.

- Pominięty punkt lub okno **nie jest uruchamiany ponownie**; jeśli komputer lub usługa były wyłączone, zadanie jest pomijane.
- Uruchomione zadanie trafia do centrum zadań. Postęp, błędy i potwierdzenia obsługuje się tam. Zadania wymagające człowieka, na przykład przegląd tekstu osadzonego, pozostają w centrum w stanie „Oczekuje na potwierdzenie”.
- Można zaplanować 15 typów zadań. Automatyczne wyszukiwanie tekstu osadzonego używa wyłącznie reguł lokalnych, bez wywoływania modelu i bez potwierdzenia. Weryfikacja obejmuje tylko kopię zapasową oryginalnej gry już powiązaną z projektem docelowym.
- Obsługiwane typy: zbiorcze tłumaczenie dialogów/UI, tłumaczenie imion i analiza postaci osobno lub łącznie, eksport gry, wyodrębnianie tekstu osadzonego, odbudowa pochodzenia tekstów interfejsu, budowanie mapy fabuły lub relacji, eksport pakietu projektu oraz ponawianie nieudanych pozycji.

Zadania zaplanowane odczytują reguły z projektu, do którego należą. Gdy szablon nie został potwierdzony, żądanie modelu nie jest wysyłane. Sprawdź ostatni stan w centrum zadań, otwórz właściwy projekt, uruchom tę samą operację ręcznie i zweryfikuj szablony.

## 16. Dostęp MCP

![Dostęp MCP](../screenshots/12-mcp.png)

Włącz go na stronie „Ustawienia → Dostęp MCP”. Adres punktu końcowego ma postać:

```
http://127.0.0.1:7861/mcp/
```

Zmienna środowiskowa `PORT` określa preferowany port usługi lokalnej (domyślnie 7861). MCP korzysta z portu, na którym faktycznie nasłuchuje usługa lokalna. Gdy adres się zmieni, skopiuj nowy adres URL MCP jednym kliknięciem z ustawień i zaktualizuj go w klientach zewnętrznych.

W ogólnym kliencie MCP wybierz transport Streamable HTTP i wpisz aktualny adres URL z ustawień. Jeśli ustawiono token, dodaj nagłówek `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Zakres narzędzi

Domyślny zakres **Wybrane** udostępnia narzędzia wysokopoziomowych przepływów. Zakres **Wszystkie** dodaje narzędzia generowane na podstawie interfejsów API.

Po zmianie zakresu ponownie podłącz klienta i odśwież listę narzędzi.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Przepływ długich zadań

1. Wywołaj narzędzie `start_*`; zwrócony wynik zawiera `{job_id}`.
2. Wywołaj `wait_job(job_id)`, aby czekać; domyślnie maksymalnie 60 sekund, z możliwością kolejnego oczekiwania.
3. Jeśli zwrócono `waiting_input`, na przykład przy potwierdzeniu gotowego tłumaczenia lub przeglądzie tekstu osadzonego, skonstruuj odpowiedź zgodnie z `question.type` i wywołaj `answer_job`, a następnie kontynuuj `wait_job`.
4. Stan `succeeded` prowadzi do `result`, a następnie `path` lub `download_url`.

### Operacje niebezpieczne i bezpieczeństwo

- Usunięcie projektu lub import nadpisujący wymaga jawnego `confirm=true`; w przeciwnym razie narzędzie odmówi działania i opisze skutki.
- Punkt końcowy MCP nasłuchuje wyłącznie na komputerze lokalnym. Opcjonalny token jest sprawdzanym tylko dla `/mcp` i **nie dotyczy `/api`**; interfejs WebUI i inne lokalne procesy mogą nadal łączyć się bezpośrednio z API, z tym samym poziomem zaufania co bez MCP.
- Po ustawieniu tokena żądania bez poprawnego Bearer otrzymują 401. Żądania z nagłówkiem Origin przeglądarki są zawsze odrzucane, aby złośliwe strony nie mogły uzyskać dostępu do lokalnego MCP.

## 17. Czcionki w aplikacji

Program nie zawiera własnych czcionek. Dodaj czcionkę obsługującą znaki tłumaczenia i zezwalającą na jej dystrybucję.

- Lista pokazuje wszystkie czcionki w aplikacji: nazwę, format, rozmiar i położenie. Pod każdą pozycją podgląd czcionki systemowej używa przykładu tekstowego w bieżącym języku interfejsu aplikacji.
- **Dodaj czcionkę**: wybierz pliki `.ttf`, `.otf` lub `.ttc` z komputera; można wskazać kilka naraz. Czcionki są zapisywane w katalogu `fonts` katalogu danych.
- **Usuń**: czcionki z katalogu danych można usuwać. Jeśli projekt używa ich jako zamienników, program najpierw wyświetla listę takich projektów i dopiero po potwierdzeniu usuwa czcionkę. Czcionek z katalogu programu nie można usuwać.
- Dla czcionek, których przeglądarka nie może wyświetlić bezpośrednio, w tym `.ttc`, pode zostać użyty podgląd obrazowy z silnika. Wyświetlenie wszystkich glifów nie jest gwarantowane. Nadal można ich używać do zamiany podczas eksportu.

Podczas eksportu gry w aplikacji musi znajdować się co najmniej jedna czcionka; jeśli jej nie ma, eksport zostaje przerwany z komunikatem.

## 18. Konfiguracja czcionek

Konfiguracja czcionek projektu oraz podglądy eksportu z plikiem czcionki pokazują razem język docelowy i język interfejsu, a przy ich zgodności tylko raz. Jeśli oryginalny język gry jest znany i różni się od obu języków, w ustawieniach czcionek projektu pojawi się też próbka tekstu w tym języku. Podgląd pokazuje tylko część znaków. Najpierw obejrzyj przykłady i ostrzeżenia o brakujących znakach; po eksporcie w grze trzeba jeszcze sprawdzić łamanie wierszy, układ od prawej do lewego, łączenia znaczników, przycinanie menu i powrót do wersji oryginalnej.

Tutaj decydujesz, na jaką czcionkę zostanie zamieniona każda czcionka gry podczas eksportu. Konfiguracja jest zapisywana w projekcie; zmiany działają dopiero po ponownym eksporcie.

- **Domyślna czcionka zamienna**: podczas eksportu każda wykryta czcionka jest domyślnie zamieniana na tę czcionkę.
- **Wykryte czcionki**: pochodzą z trzech miejsc — czcionek wbudowanych w silnik, plików czcionek w katalogu gry oraz czcionek z paczki gry. Każdy wiersz pokazuje podgląd oryginalnej czcionki, wybór zamiennika i podgląd po zamianie.
- Dla każdej czcionki można wybrać jedną z trzech metod:
- **Zgodnie z domyślną czcionką**: zamień na wybraną powyżej czcionkę zamienną.
- **Nie zamieniaj**: zachowaj czcionkę gry; odpowiednie, gdy oryginał już zawiera wymagane glify.
- **Wskaż czcionkę**: zamień na inną czcionkę dostępną w aplikacji.
- Jeśli zapis czcionki w skrypcie różni się od nazwy pliku, na przykład wielkością liter lub wstępnym ukośnikiem, eksport nadal dokonuje poprawnej zamiany.

Jeśli nie ma pliku czcionki do podglądu, strona podaje tę informację. Dla czcionek, których przeglądarka nie może bezpośrednio odczytać, w tym `.ttc`, próbowany jest obraz z silnika, bez gwarancji wszystkich glifów. Sama zamiana pozostaje bez zmian.

## 19. Statystyki użycia

Strona główna → Ustawienia → Statystyki użycia

Automatyczne odświeżanie zachowuje stronę, sortowanie i pozycję przewijania. Raport pokazuje wykryte brakujące stawki oraz liczbę żądań, których dotyczy każda z nich.

Wybierz zakres dat i filtruj według projektu, dostawcy, modelu, zadania lub statusu. Trendy można oglądać co godzinę, dziennie, miesięcznie lub rocznie. Wybierz kolorowanie według modelu, typu tokena lub projektu i najedź kursorem, aby zobaczyć użycie. Kliknięcie słupka pokazuje szczegóły danego okresu.

„Dziennik żądań” zawiera oś czasu wszystkich zachowanych rekordów zgodnych z filtrem. Kliknij oś czasu lub wiersz tabeli, aby w oknie sprawdzić żądanie, odpowiedź, użycie i czas trwania. Włączenie „Podążaj za najnowszymi” powoduje automatyczne odświeżanie; ręczne wybór wstrzymuje podążanie.

Wywołania modeli są zapisywane lokalnie w `app.db`. Szczegóły około 500 najnowszych żądań mogą zawierać tekst gry i tłumaczenia, więc zachowaj ostrożność podczas udostępniania. Wyczyszczenie szczegółów usuwa żądania i odpowiedzi wszystkich projektów, ale podsumowania użycia pozostają.

Wejście jest dzielone na zwykłe wejście, odczyt pamięci podręcznej i zapis pamięci podręcznej. Nieokreślona przynależność jest pokazywana jako wejście nieskategoryzowane, a niewykryte wskaźniki jako nieznane.

W „Konfiguracji cen” wybierz walutę i wpisz cenę za milion tokenów dla zwykłego wejścia, wyjścia, odczytu pamięci podręcznej i zapisu pamięci podręcznej. Puste pole oznacza nieznaną cenę, a zero oznacza usługę bezpłatną. Różne waluty są sumowane osobno.

Po włączeniu rozliczenia według pory dnia można wybrać czas lokalny żądania albo stałe przesunięcie UTC. Przedziały mogą przekraczać północ, obejmują minutę początkową, nie obejmują minuty końcowej i nie mogą się nakładać. Niepokryte godziny używają ceny domyślnej. Jeśli historyczne rekordy nie mają wystarczającej precyzji czasu do ustalenia ceny, zachowywany jest pierwotny koszt.

Domyślnie wyceniane są tylko żądania wysłane po zapisaniu. Po zaznaczeniu „Nadpisz historyczne koszty” i potwierdzeniu rekordy możliwe do dokładnej wyceny w bieżącej konfiguracji, punkcie końcowym i modelu zostaną przeliczone według nowych cen. Niepewne wpisy oraz oryginalny rekord rozliczeń pozostaną bez zmian.

Po zmianie dostawcy lub adresu API ustaw ceny ponownie.

**Strona główna → Ustawienia → Statystyki użycia → Limity i budżety · Tylko lokalnie**

- **Wspólny limit równoczesnych żądań · RPM · TPM** Limity są wspólne dla wszystkich projektów. RPM ogranicza liczbę żądań, a TPM liczbę tokenów na minutę. 0 oznacza brak limitu.
- **Dzienny limit wydatków** Ostrzeżenie budżetowe tylko informuje. Ścisły budżet blokuje żądania, jeśli brakuje środków, cen lub potwierdzonej górnej granicy opłat. Ustal dzienny limit według waluty i przesunięcia UTC. Przed każdą próbą, także ponowną, ścisły budżet rezerwuje maksymalny koszt płatnych danych wejściowych i wyjściowych. Blokuje też żądania przy nieznanym saldzie lub walucie nieobjętej budżetem.
- **Limit płatnych danych wejściowych modelu (Token)** Podaj potwierdzony u dostawcy limit na żądanie obejmujący wiadomości, narzędzia i pamięć podręczną.
- **Do sprawdzenia → Zweryfikuj koszt** Skorzystaj z faktury dostawcy. Nie wpisuj 0, jeśli nie znasz kosztu. Pomiń klucze i treść wiadomości. Po przekroczeniu rezerwacji zweryfikuj koszt w sekcji „Rozliczone” przed wysłaniem kolejnych żądań.

> Po aktualizacji z v0.5.16 zapisane szczegóły wcześniejszych żądań pozostają widoczne, ale nie wliczają się do łącznego użycia. Wcześniejsze opłaty sprawdź na fakturach dostawcy.

## 20. Preferencje

W Preferencjach znajdziesz opcje „O programie” i „Sprawdź aktualizacje”.

**Preferencje → Usługa LAN** · Domyślnie wyłączona. Po włączeniu korzystaj z HTTPS. Włączaj tylko w zaufanej sieci. Zalogowani mogą edytować projekty, uruchamiać zadania i korzystać ze skonfigurowanych płatnych modeli.

Domyślnie usługa lokalna próbuje najpierw użyć portu 7861, a usługa LAN portu 7862. Jeśli preferowany port jest zajęty lub zarezerwowany przez system, usługa automatycznie wybiera wolny port i pokazuje oba adresy, preferowany i faktycznie używany. Ustawienia pozostają bez zmian. Przy następnym uruchomieniu usługa ponownie zacznie od preferowanego portu. Aktualny adres HTTPS znajdziesz w ustawieniach usługi LAN.

Jeśli po zmianie sieci poprzedni adres przestanie działać, potwierdź sugerowany lokalny adres IPv4, a następnie kliknij „Zastosuj ustawienia”. Pozostaw pole hasła puste, aby zachować dotychczasowe hasło.

- Zezwól na dostęp przez LAN → LAN IPv4 → Port (7862) → Hasło dostępu (Co najmniej 12 znaków) → Zastosuj ustawienia
- `https://192.168.1.10:7862` · Użytkownik `rt` · Przed logowaniem sprawdź odcisk SHA-256 certyfikatu z podpisem własnym.
- Sterowanie zmiennymi środowiskowymi · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Co najmniej 12 znaków)
- **Wybierz plik** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Ścieżka → Bezpośredni odczyt bez przesyłania. Możesz wybrać pakiet główny razem z częściami.
  - LAN → HTTPS

Język oprogramowania domyślnie odpowiada językowi systemu. W preferencjach można zmienić język interfejsu, pełnych promptów oraz nowo generowanych opisów analiz. Domyślny cel nowego projektu podąża za językiem oprogramowania i można go zmienić w preferencjach albo podczas tworzenia projektu. Istniejące projekty zachowują stały cel. Zmiana języka interfejsu nie przepisuje tłumaczeń gry, historycznych analiz ani zadań w toku. Przy następnym uruchomieniu zadania zaplanowanego obowiązuje bieżący język oprogramowania.

Preferencje są zapisywane automatycznie. Jeśli zapis się nie powiedzie, kliknij „Zapisz ponownie”. Migracja katalogu danych wymaga osobnego potwierdzenia.

Po uaktualnieniu ze starej wersji na systemie niechińskim najpierw sprawdź język oprogramowania. Własne szablony ze starej wersji chińskiej uproszczonej nadal pozostają pod tym językiem. Aby ich używać, przełącz się z powrotem na chiński uproszczony albo w ustawieniach promptów skopiuj je do szkicu bieżącego języka, sprawdź i zapisz.

Po uaktualnieniu można wybrać „Zachowaj bieżącą konfigurację” albo „Wejdź do kreatora ustawień”. Zachowanie konfiguracji nie włącza automatycznej kopii zapasowej oryginalnej gry.

Liczba dni retencji dziennika jest zmieniana w „Dziennik aplikacji → Ustawienia dziennika”.

## 21. Język projektu

Przy pierwszym otwarciu starego projektu sprawdź język docelowy i warstwę zapisu. Potwierdzenie języka nie konwertuje tłumaczeń. Najpierw obejrzyj podgląd zmienianych pozycji, a dopiero potem zdecyduj o migracji, archiwizacji lub przywróceniu.

Poprawienie wykrytego języka źródłowego nie zmienia języka docelowego projektu. Aktualizacja wersji, naprawa i import pakietu zachowują pierwotny cel projektu. Import między projektami działa tylko dla projektów o tym samym języku docelowym; chiński uproszczony i tradycyjny nie są importowane bezpośrednio między sobą. Jeśli starego projektu nie da się rozpoznać, najpierw zrób kopię zapasową, a potem w panelu języka projektu sprawdź język istniejących tłumaczeń. Potwierdzenie nie konwertuje istniejących przekładów.

### Tryb języka źródłowego

Automatyczne rozpoznawanie → ręczne określenie / nieznany (ostrożny tryb)

Ponowne rozpoznanie aktualizuje tylko wynik analizy offline i dowody; ręcznie zablokowane języki oraz nadpisania przez człowieka pozostają. Przed zmianą trybu lub języka zawsze wyświetlany jest podgląd wpływu.

Pojedynczy wiersz ma pierwszeństwo przed ręcznym nadpisaniem pliku lub sceny, a następnie dziedziczona jest konfiguracja projektu albo automatyczne rozpoznanie lokalne.

### Aktywna warstwa zapisu

Aktywna warstwa rozróżnia wielkość liter. Stare warstwy tylko do odczytu służą do przeglądu i migracji, a nieaktywne warstwy można podejrzeć przed archiwizacją i przywróceniem.

- Uzupełniane są tylko nieprzetłumaczone pozycje aktywnej warstwy; istniejące tłumaczenia i ręczne powiązania nie są nadpisywane. Pozycje dostępne wyłącznie w warstwie źródłowej oraz pliki pochodzące spoza aktywnego celu pozostają tylko do odczytu.
- Archiwizacja usuwa wyłącznie potwierdzone stare wiersze nieaktywnej warstwy z tabeli głównej i zapisuje pełny podgląd przywrócenia. Aktywna warstwa nie jest przepisywana, a zwykły ponowny skan nie uruchamia archiwizacji.
- Przywracanie odtwarza zapisane partie w niezmienionej postaci, w tym oryginalne ID, szablony, tłumaczenia, potwierdzenia ręczne i odwołania powiązań; nie nadpisywanych danych dodanych później.

## 22. Przegląd projektu

Otwórz Centrum zadań z paska bocznego na stronie głównej. Motyw zmienisz na pasku kart, a w Preferencjach sprawdzisz wersję programu i dostępność aktualizacji.

Sprawdź przed tłumaczeniem → Weryfikacja powiązań imion / Przegląd tekstu osadzonego

Najpierw sprawdź imiona, terminy i styl, a dopiero potem tłumacz interfejs i dialogi partiami. Przed eksportem sprawdź czcionki, zmienne i znaczniki. Po rozpakowaniu gotowego pliku przetestuj menu, zapisy gry i gałęzie fabularne.

### Centrum zadań

W projekcie otwórz Centrum zadań z górnego paska. Na pasku bocznym projektu nie ma tej opcji. Po powrocie na stronę główną lub zamknięciu karty projektu zadania w tle są nadal wykonywane.

Starsze zadania, które można jednoznacznie przypisać do projektu, są w nim wyświetlane tylko do odczytu. Wpisy, których nie można przypisać do projektu, znajdziesz w Centrum zadań na stronie głównej.

W mierzalnych krokach nad paskiem całkowitego postępu widać przetworzoną i łączną ilość danych, np. `12/30` lub `80/200 MiB`.

Dziennik pod paskiem postępu pokazuje etapy, partie i wyniki wraz z godziną. Aplikacja odrzuca nowe zadania i zwykłe zmiany, które kolidują z trwającym zadaniem. Gdy model tłumaczy, można ręcznie zapisywać tłumaczenia. Operacje grożące utratą danych, takie jak zbiorcze usunięcie tych tłumaczeń, są wtedy zablokowane. Spróbuj ponownie po zakończeniu bieżącego zadania.

Po zamknięciu przeglądarki zadania nadal działają, dopóki działa usługa w tle. Ponowne otwarcie interfejsu pokazuje postęp. Zatrzymanie usługi przerywa zadanie.

Po niepowodzeniu lub przerwaniu najpierw sprawdź pierwotne zadanie w centrum zadań. Jeśli można je ponowić, uzupełnij tylko nieukończone pozycje z pierwotnego zakresu. Jeśli zakresu nie da się potwierdzić, wróć na pierwotną stronę i wybierz pozycje ponownie. Wysłane żądania mogą nadal zostać naliczone.

### Statystyki użycia

Wywołania modeli są zapisywane lokalnie w `app.db`. Szczegóły około 500 najnowszych żądań mogą zawierać tekst gry i tłumaczenia, więc zachowaj ostrożność podczas udostępniania. Wyczyszczenie szczegółów usuwa żądania i odpowiedzi wszystkich projektów, ale podsumowania użycia pozostają.

### Częste pytania

- **Po uaktualnieniu lista projektów jest pusta.** Najpierw sprawdź katalog danych i dysk zewnętrzny w „Konfiguracji ścieżek”. Zachowaj stary i nowy katalog, a po potwierdzeniu położenia starych projektów wykonaj migrację. Nie nadpisuj pierwotnych danych pustym katalogiem.
- **Tłumaczenia są, ale po eksporcie widać oryginał.** Porównaj w „Języku projektu” identyfikatory języka w warstwie aktywnej i w skrypcie, zwracając uwagę na wielkość liter, a potem sprawdź nieustalone pozycje oraz ostrzeżenia o zmiennych i znacznikach. Najpierw zrób kopię zapasową i podejrzyj objęte pozycje, aby nie płacić dwa razy za to samo tłumaczenie.
- **Stare zadanie nie ma przycisku ponowienia.** Gdy brakuje zakresu pierwotnego zadania, treść projektu się zmieniła albo nie ma już pozycji do uzupełnienia, najpierw sprawdź zapisane wyniki, a potem wróć na pierwotną stronę i wybierz pozycje, które nadal wymagają tłumaczenia.
