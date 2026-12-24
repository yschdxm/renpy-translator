# Narzędzie do tłumaczenia gier Ren'Py · Podręcznik użytkownika

[README](README.md) · [Pobierz](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Za pomocą tłumacza Ren'Py zaimportuj folder gry lub archiwum ZIP do lokalnego projektu, sprawdź tłumaczenia i wyeksportuj kopię gry do testów.

> Importuj tylko gry z zaufanych źródeł, które możesz przetwarzać za zgodą. Żądania do modelu mogą zawierać tekst źródłowy, tłumaczenia i kontekst oraz wiązać się z opłatami. Zacznij od próbnego tłumaczenia krótkiego fragmentu.

Konfiguracja modelu → Zarządzanie projektami → Imiona i postacie → Teksty interfejsu → Dialogi → Konfiguracja czcionek → Eksport gry

## 1. Konfiguracja modelu

![Konfiguracja modelu](../screenshots/07-settings.png)

Wybierz dostawcę lub skonfiguruj własny zgodny interfejs API, wpisz klucz i ID modelu, a następnie sprawdź rozmiar okna kontekstu i maksymalną długość odpowiedzi. Przetestuj połączenie, zapisz i aktywuj konfigurację.

Aktywna konfiguracja obowiązuje we wszystkich projektach. Pobranie listy modeli odpytuje wyłącznie katalog. Limity ustaw zgodnie z ograniczeniami usługi. Tokeny rozumowania mogą wliczać się do limitu wyjściowego. Jeśli po aktualizacji pole maksymalnej długości wyjścia jest puste, uzupełnij je ponownie.

W ustawieniach zaawansowanych możesz zmienić temperaturę i tryb rozumowania. Jawne buforowanie jest domyślnie wyłączone i dostępne tylko w przypadku niektórych połączeń adresu usługi i modelu. Zapis lub przechowywanie danych w pamięci podręcznej mogą być płatne.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Konfiguracja ścieżek

![Konfiguracja ścieżek](../screenshots/11-paths.png)

Program szuka SDK zgodnego z wersją silnika. Jeśli go brakuje, próbuje go pobrać. Przy użyciu wersji zastępczej sprawdź dziennik zadania. Przed migracją poczekaj na zakończenie zadań i wybierz pusty katalog. Podczas migracji nie zamykaj programu.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Przed aktualizacją programu wyeksportuj pakiet projektu, zatrzymaj usługę działającą w tle i skopiuj cały katalog danych. Kopię zapasową oryginalnej gry przechowuj osobno. Aby wrócić do starszej wersji, otwórz w niej kopię sprzed aktualizacji, a tłumaczenia wykonane w nowszej wersji zachowaj oddzielnie.

> Zapisz pełną kopię zapasową poza obydwoma folderami i zapewnij miejsce na kopię wszystkich danych. Aplikacja kopiuje i sprawdza pliki przed zmianą folderu, a następnie usuwa wyłącznie identyczne oryginały. Sama aktualizacja nie wymaga przenoszenia danych.

## 3. Zarządzanie projektami

![Zarządzanie projektami](../screenshots/01-projects.png)

Tworząc projekt, wybierz jeden z 41 języków docelowych. Domyślnie jest to język interfejsu, ale możesz go określić w preferencjach. Aby przetłumaczyć grę na inny język, utwórz osobny projekt z oryginalnej gry.

Wybierz katalog oryginalnej gry zawierający podkatalog game, prześlij ZIP lub utwórz projekt z kopii zapasowej. Jeśli brakuje źródeł, może być potrzebny unrpyc. Jeśli wykryto tłumaczenie na język docelowy, możesz je zachować, usunąć tylko z kopii roboczej albo anulować operację.

![Zarządzanie projektami](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Pakiet projektu przechowuje wyniki pracy nad tłumaczeniem, kopia zapasowa oryginalnej gry służy do naprawy lub utworzenia nowego projektu, a wyeksportowana gra do próbnego uruchomienia. Nie zastępują się nawzajem.

### Kopie zapasowe gry

Usunięcie projektu zachowuje kopię oryginalnej gry. Do starszego projektu możesz dodać kopię tej samej wersji. Zmiana zewnętrznego katalogu kopii nie przenosi starych kopii. Przed porządkowaniem sprawdź powiązane projekty.

`backups/originals/` · SHA-256

## 4. Imiona i postacie

![Imiona i postacie](../screenshots/02-names.png)

Najpierw ustal tłumaczenia imion głównych postaci. Operacje zbiorcze uzupełniają tylko braki. Opcja zachowania oryginalnych imion wpływa na powiązane już teksty. Wyczyszczenie tłumaczeń imion usuwa ręcznie wpisane formy wybranych postaci, a wyczyszczenie analizy usuwa jedynie profile.

### Weryfikacja powiązań imion

Porównaj oryginał z tłumaczeniem i potwierdź powiązanie, ustaw je ręcznie lub pomiń pozycję. Decyzje dotyczące rozpatrzonych pozycji można cofnąć. Zaznaczenie w nagłówku tabeli obejmuje wszystkie strony filtrowanych wyników. Przed zatwierdzeniem sprawdź liczbę pozycji.

Najpierw potwierdź zakres weryfikacji i sposób postępowania z istniejącymi wynikami. Weryfikacja imion może tylko generować sugestie lub automatycznie stosować wyniki spełniające warunki. Cofnięcie operacji zbiorczej zachowuje późniejsze zmiany.

> Importuj tylko gry z zaufanych źródeł, które możesz przetwarzać za zgodą. Żądania do modelu mogą zawierać tekst źródłowy, tłumaczenia i kontekst oraz wiązać się z opłatami. Zacznij od próbnego tłumaczenia krótkiego fragmentu.

## 5. Teksty interfejsu

![Teksty interfejsu](../screenshots/03-strings.png)

Szukaj w oryginale lub tłumaczeniu. Pole w nagłówku tabeli zaznacza bieżącą stronę, a menu pozwala zaznaczyć wszystkie wyniki filtrowania. Tłumaczenie zaznaczonych pozycji uzupełnia tylko braki. Kliknij tłumaczenie, aby je edytować, i zapisz przez Ctrl/⌘+Enter. Przed zbiorczą zamianą sprawdź zmienne i znaczniki w podglądzie.

### Tekst osadzony

Skanowanie lokalne nie wywołuje modelu. Sprawdź kod źródłowy, aby nie pomylić kluczy używanych przez logikę gry z wyświetlanym tekstem. Weryfikacja AI wysyła odpowiednie fragmenty kodu. Zastosowanie wyników ekstrakcji obejmuje wszystkie oczekujące pozycje, niezależnie od bieżącego filtra.

Po niepowodzeniu lub przerwaniu najpierw sprawdź pierwotne zadanie w centrum zadań. Jeśli można je ponowić, przetwórz tylko nieukończone pozycje z pierwotnego zakresu. Jeśli nie można potwierdzić zakresu, wróć na stronę, z której uruchomiono zadanie, i dokonaj wyboru ponownie. Wysłane już żądania nadal mogą zostać naliczone.

## 6. Dialogi

![Dialogi](../screenshots/04-dialogue.png)

Filtruj według postaci. W menu dodatkowych opcji napisz lub wygeneruj przewodnik stylistyczny. Tryb szczegółowy korzysta ze wszystkich materiałów referencyjnych, uproszczony zachowuje terminy, imiona i sugestie tłumaczenia, a tryb wyłącznie wsadowy nie dołącza materiałów referencyjnych.

### Dostrajanie i zatrzymywanie

Liczbę pozycji referencyjnych można ustawić w zakresie 0–200. Dla każdej partii kontekst pochodzi wyłącznie z tekstu poprzedzającego jej pierwszą pozycję. Rozmiar partii jest dobierany automatycznie. Zatrzymanie po bieżącej partii pozwala zaczekać na odpowiedzi na wysłane żądania i zapisać prawidłowe tłumaczenia.

Po niepowodzeniu lub przerwaniu najpierw sprawdź pierwotne zadanie w centrum zadań. Jeśli można je ponowić, przetwórz tylko nieukończone pozycje z pierwotnego zakresu. Jeśli nie można potwierdzić zakresu, wróć na stronę, z której uruchomiono zadanie, i dokonaj wyboru ponownie. Wysłane już żądania nadal mogą zostać naliczone.

## 7. Glosariusz

![Glosariusz](../screenshots/05-glossary.png)

Dodaj oryginał, tłumaczenie i typ. Filtruj według źródła i kliknij tłumaczenie, aby je poprawić. Po zaznaczeniu pozycji na wielu stronach wyczyszczenie usuwa tylko tłumaczenia, a usunięcie trwale usuwa wybrane terminy.

Po włączeniu glosariusza można korzystać z odpowiednich terminów przy kolejnych tłumaczeniach. Zmiana terminów nie nadpisuje istniejących tłumaczeń.

## 8. Eksport i import tłumaczeń

Eksportuj do formatów Excel, Word, TXT lub JSON. Przy ponownym imporcie JSON pozycje są dopasowywane według oryginału. Plik Word do tłumaczenia jest wczytywany wiersz po wierszu. Zachowaj typ, zakres, liczbę i kolejność wierszy. Przy imporcie między projektami język docelowy musi być zgodny. Najpierw sprawdź konflikty w podglądzie.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Pakiet projektu przechowuje wyniki pracy nad tłumaczeniem, kopia zapasowa oryginalnej gry służy do naprawy lub utworzenia nowego projektu, a wyeksportowana gra do próbnego uruchomienia. Nie zastępują się nawzajem.

## 9. Mapa rozgałęzień fabuły

![Mapa rozgałęzień fabuły](../screenshots/09-story-graph.png)

Po zbudowaniu mapy możesz rozwijać gałęzie, wyszukiwać sceny lub przechodzić do zakończeń. Odbudowanie mapy może ponownie wywołać model. Dynamiczne przejścia mogą zostać pominięte, a streszczenia AI mają charakter pomocniczy. Eksperymentalne renderowanie w silniku wykonuje kod gry. Włączaj je tylko dla zaufanych gier.

## 10. Mapa relacji postaci

![Mapa relacji postaci](../screenshots/10-relations.png)

Filtruj według frakcji lub sprawdzaj, które postacie występują razem. Wnioski AI mogą być błędne. Możesz ręcznie dodawać relacje, które zostaną zachowane przy ponownym generowaniu. Ustawienie renderowania w silniku jest wspólne z mapą fabuły.

## 11. Eksport gry

![Eksport gry](../screenshots/06-export.png)

Najpierw dodaj czcionki i sprawdź nieprzetłumaczone pozycje oraz ostrzeżenia eksportu. Zależnie od tego, co obsługuje gra, wybierz język domyślny, pływający lub osadzony przycisk. Jeśli gra ma menu wyboru języka, po eksporcie przetestuj tłumaczenie z tego menu.

Napraw uszkodzone zmienne lub znaczniki w każdej pozycji. W przeciwnym razie w tych pozycjach po eksporcie pozostanie tekst źródłowy. W razie konfliktu z terminem lub imieniem o tej samej nazwie pierwszeństwo ma tłumaczenie pozycji.

Podczas eksportu program sprawdza błędy kompilacji. Automatyczna naprawa może użyć modelu, zmienić tłumaczenia lub pominąć problematyczny osadzony tekst. Jeśli błąd nadal występuje, odszukaj odpowiedni skrypt na podstawie dziennika zadania i sprawdź go.

`exports/<project>/<project>-translated.zip`

Najpierw sprawdź imiona postaci, terminologię i styl, a potem tłumacz interfejs i dialogi partiami. Przed eksportem sprawdź czcionki, zmienne i znaczniki. Rozpakuj gotową grę i przetestuj w niej menu, zapisy gry i gałęzie fabuły.

## 12. Aktualizacja wersji gry i naprawa projektu

Gdy ukaże się nowa wersja gry, wybierz aktualizację wersji, wskaż nowszą wersję oryginalnej gry i sprawdź raport. Zwykła aktualizacja programu automatycznie migruje bazę projektów. Problemy z eksportem starszego projektu napraw przy użyciu oryginalnej gry w tej samej wersji lub powiązanej kopii zapasowej. Unikaj korzystania z wyeksportowanego pakietu z tłumaczeniem.

### Aktualizacja i powrót do starszej wersji

Przed aktualizacją programu wyeksportuj pakiet projektu, zatrzymaj usługę działającą w tle i skopiuj cały katalog danych. Kopię zapasową oryginalnej gry przechowuj osobno. Aby wrócić do starszej wersji, otwórz w niej kopię sprzed aktualizacji, a tłumaczenia wykonane w nowszej wersji zachowaj oddzielnie.

> Możesz wybrać język instalatora. Przy pierwszej instalacji domyślny jest język wyświetlania systemu Windows lub angielski, jeśli ten język jest niedostępny. Aktualizacja proponuje poprzedni wybór, a dezinstalator używa języka instalacji. W systemie Windows dezinstalacja domyślnie zachowuje dane. W trybie interaktywnym można potwierdzić usunięcie danych aplikacji ze wskazanego folderu, w tym projektów i lokalnych kopii zapasowych. Cicha dezinstalacja zawsze zachowuje dane.

**Windows · v0.1.0–v0.5.16**　W systemie Windows deinstalator usuwa cały folder instalacyjny. Dane i kopie zapasowe przechowuj poza nim.

Przy pierwszym otwarciu starszego projektu sprawdź język docelowy i warstwę, do której są zapisywane zmiany. Potwierdzenie języka nie przekształca tłumaczeń. Obejrzyj podgląd pozycji objętych zmianami, zanim zdecydujesz o migracji, archiwizacji lub przywróceniu.

## 13. Ustawienia promptów

Szablony projektu mają pierwszeństwo przed globalnymi. Język interfejsu decyduje o używanym zestawie szablonów. Starsze własne treści w chińskim uproszczonym pozostają dostępne pod tym językiem. Jeśli brakuje wymaganej zmiennej, sprawdź szablon i potwierdź dalsze użycie lub wybierz wbudowany. Podgląd offline korzysta z syntetycznych przykładów.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Dziennik aplikacji

Filtruj według słowa kluczowego, poziomu i modułu. W ustawieniach dziennika możesz wyeksportować pakiet diagnostyczny oczyszczony z danych wrażliwych lub tymczasowo włączyć szczegółowe logowanie. Domyślny okres przechowywania to 30 dni. Skrócenie go trwale usuwa starsze wpisy. Rejestr żądań do modeli jest zarządzany osobno.

`logs/` · `app.log`

### Dziennik żądań

Szczegóły około 500 najnowszych żądań mogą zawierać oryginały i tłumaczenia. Wyczyszczenie szczegółów usuwa żądania i odpowiedzi ze wszystkich projektów, zachowując podsumowania użycia.

## 15. Zadania zaplanowane

Wybierz projekt i zakres, następnie ustaw odliczanie, konkretną godzinę lub przedział czasowy. Przedział może obejmować północ. Po jego zakończeniu zadania w toku zostaną anulowane. Zadania pominięte podczas postoju usługi nie są uruchamiane później. Jeśli szablon wymaga potwierdzenia, sprawdź go ręcznie przed uruchomieniem.

`23:00–05:00`

Po zamknięciu przeglądarki zadania są nadal wykonywane, dopóki działa usługa w tle. Otwórz ponownie interfejs, aby sprawdzić postęp. Zatrzymanie usługi przerywa zadania.

Po niepowodzeniu lub przerwaniu najpierw sprawdź pierwotne zadanie w centrum zadań. Jeśli można je ponowić, przetwórz tylko nieukończone pozycje z pierwotnego zakresu. Jeśli nie można potwierdzić zakresu, wróć na stronę, z której uruchomiono zadanie, i dokonaj wyboru ponownie. Wysłane już żądania nadal mogą zostać naliczone.

## 16. Integracja MCP

![Integracja MCP](../screenshots/12-mcp.png)

Po włączeniu skopiuj rzeczywisty adres punktu końcowego i wybierz w kliencie Streamable HTTP. Po przełączeniu między wybranymi narzędziami a pełnym zestawem połącz się ponownie. Token chroni wyłącznie punkt końcowy MCP i nie zabezpiecza lokalnego Web API. Zezwalaj na operacje tylko zaufanym klientom.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Czcionki w aplikacji

Dodaj czcionki zawierające znaki języka docelowego i dopuszczone do dystrybucji. Możesz wybrać kilka plików naraz. Bez dostępnej czcionki eksport zostanie zatrzymany. Przed usunięciem czcionki sprawdź, które projekty jej używają.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Konfiguracja czcionek

Ustaw domyślną czcionkę zastępczą dla bieżącego projektu. Dla każdej czcionki możesz zachować oryginał lub wskazać inną. Po zmianach wyeksportuj grę ponownie i sprawdź brakujące znaki, łączenie znaków, łamanie wierszy i układ od prawej do lewej.

Najpierw sprawdź imiona postaci, terminologię i styl, a potem tłumacz interfejs i dialogi partiami. Przed eksportem sprawdź czcionki, zmienne i znaczniki. Rozpakuj gotową grę i przetestuj w niej menu, zapisy gry i gałęzie fabuły.

## 19. Statystyki użycia

Filtruj według czasu, projektu, dostawcy i modelu. Kliknij żądanie, aby zobaczyć szczegóły. Cenę podawaj za milion tokenów (Token). Puste pole oznacza nieznaną stawkę, a zero oznacza brak opłat. Stawki można ustalać według okresu. Przeliczenie wcześniejszych kosztów wymaga osobnego potwierdzenia.

### Dziennik żądań

Szczegóły około 500 najnowszych żądań mogą zawierać oryginały i tłumaczenia. Wyczyszczenie szczegółów usuwa żądania i odpowiedzi ze wszystkich projektów, zachowując podsumowania użycia.

`data/app.db`

> Po aktualizacji z v0.5.16 zapisane szczegóły wcześniejszych żądań pozostają widoczne, ale nie wliczają się do łącznego użycia. Wcześniejsze opłaty sprawdź na fakturach dostawcy.

## 20. Preferencje

Domyślnie język programu odpowiada językowi systemu. Wpływa także na prompty i nowe analizy. Zmiana języka interfejsu nie modyfikuje istniejących tłumaczeń. Preferencje zapisują się automatycznie. W razie błędu możesz ponowić zapis. Migracja katalogu danych wymaga osobnego potwierdzenia.

Tworząc projekt, wybierz jeden z 41 języków docelowych. Domyślnie jest to język interfejsu, ale możesz go określić w preferencjach. Aby przetłumaczyć grę na inny język, utwórz osobny projekt z oryginalnej gry.

## 21. Język projektu

Język źródłowy można rozpoznać automatycznie lub wybrać ręcznie. Korekta pojedynczego wiersza ma pierwszeństwo przed ustawieniami pliku i sceny. W nazwie warstwy tłumaczenia, do której trafiają zapisy, wielkość liter ma znaczenie. Migracja tylko uzupełnia braki i zachowuje ręczne powiązania. Po zarchiwizowaniu nieaktywnej warstwy można przejrzeć partie przed przywróceniem.

Przy pierwszym otwarciu starszego projektu sprawdź język docelowy i warstwę, do której są zapisywane zmiany. Potwierdzenie języka nie przekształca tłumaczeń. Obejrzyj podgląd pozycji objętych zmianami, zanim zdecydujesz o migracji, archiwizacji lub przywróceniu.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Przegląd projektu

Sprawdź postępy tłumaczenia i sugerowane kolejne kroki. Z kontroli przed tłumaczeniem przejdź do powiązań imion lub weryfikacji osadzonego tekstu. Przewodnik dla początkujących można w każdej chwili otworzyć ponownie z menu pomocy.

Najpierw sprawdź imiona postaci, terminologię i styl, a potem tłumacz interfejs i dialogi partiami. Przed eksportem sprawdź czcionki, zmienne i znaczniki. Rozpakuj gotową grę i przetestuj w niej menu, zapisy gry i gałęzie fabuły.

### Centrum zadań

Odśwież stronę, aby ponownie wyświetlić zadania. Jeśli konieczne jest potwierdzenie, otwórz odpowiednie zadanie i sprawdź zgłoszony problem przed kontynuowaniem.

Po zamknięciu przeglądarki zadania są nadal wykonywane, dopóki działa usługa w tle. Otwórz ponownie interfejs, aby sprawdzić postęp. Zatrzymanie usługi przerywa zadania.

Po niepowodzeniu lub przerwaniu najpierw sprawdź pierwotne zadanie w centrum zadań. Jeśli można je ponowić, przetwórz tylko nieukończone pozycje z pierwotnego zakresu. Jeśli nie można potwierdzić zakresu, wróć na stronę, z której uruchomiono zadanie, i dokonaj wyboru ponownie. Wysłane już żądania nadal mogą zostać naliczone.
