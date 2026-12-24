# Алат за превођење игара у Ren'Py-ју · Упутство за употребу

[README](README.md) · [Преузми](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Pomoću alata za prevođenje Ren'Py igara uvezite fasciklu igre ili ZIP arhivu u lokalni projekat, pregledajte prevode i izvezite kopiju igre za testiranje.

> Uvozite samo igre kojima verujete i za čiju obradu imate dozvolu. Zahtevi modelu mogu sadržati izvorni tekst, prevode i kontekst i mogu se naplaćivati. Najpre probno prevedite malu količinu teksta.

Подешавање модела → Управљање пројектима → Имена и ликови → Текстови интерфејса → Дијалози → Подешавања фонтова → Извоз игре

## 1. Подешавање модела

![Подешавање модела](../screenshots/07-settings.png)

Izaberite pružaoca usluge ili sopstveni kompatibilni API, unesite ključ i ID modela i proverite veličinu kontekstnog prozora i maksimalnu dužinu izlaza. Proverite vezu, sačuvajte i aktivirajte konfiguraciju.

Активна конфигурација важи за све пројекте. При добављању листе модела упит се шаље само каталогу. Унесите вредности у складу са стварним ограничењима сервиса. Токени за резоновање могу се урачунати у ограничење излаза. Ако је после надоградње поље за максималну дужину излаза празно, поново га попуните.

U naprednim postavkama možete podesiti temperaturu i režim rezonovanja. Eksplicitno keširanje je podrazumevano isključeno i dostupno samo za pojedine kombinacije adrese servisa i modela. Upis u keš ili čuvanje u njemu može se naplaćivati.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Подешавање путања

![Подешавање путања](../screenshots/11-paths.png)

Програм тражи SDK према верзији покретача игре. Ако недостаје, покушаће да га преузме. Ако се користи заменска верзија, погледајте дневник задатка. Пре премештања сачекајте да се задаци заврше и изаберите празну фасциклу. Не затварајте програм док је премештање у току.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Pre nadogradnje programa izvezite paket projekta, zaustavite pozadinski servis i kopirajte celu fasciklu sa podacima. Rezervnu kopiju originalne igre čuvajte odvojeno. Za povratak otvorite kopiju napravljenu pre nadogradnje u staroj verziji programa, a prevode iz nove verzije sačuvajte zasebno.

> Сачувајте потпуну резервну копију изван обе фасцикле и обезбедите простор за копију свих података. Програм копира и проверава датотеке пре преласка, а затим брише само идентичне оригинале. Само ажурирање не захтева премештање.

## 3. Управљање пројектима

![Управљање пројектима](../screenshots/01-projects.png)

Prilikom izrade projekta izaberite jedan od 41 ciljnog jezika. Podrazumevani ciljni jezik prati jezik interfejsa, a možete ga podesiti i u postavkama. Za prevod na drugi jezik napravite zaseban projekat iz originalne igre.

Изаберите фасциклу изворне игре која садржи потфасциклу game, отпремите ZIP или креирајте пројекат из резервне копије. Ако недостају изворне датотеке, можда ће бити потребан unrpyc. Ако се пронађе превод на циљни језик, можете га задржати, обрисати само из радне копије или отказати поступак.

![Управљање пројектима](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Paket projekta čuva prevodilački rad, rezervna kopija originalne igre služi za popravku ili novi projekat, a izvezena igra za probno pokretanje. Ne mogu da zamene jedno drugo.

### Резервне копије игре

Брисање пројекта задржава резервну копију изворне игре. Старијем пројекту можете додати копију исте верзије. Промена спољне фасцикле за резервне копије не премешта старе копије. Пре чишћења проверите повезане пројекте.

`backups/originals/` · SHA-256

## 4. Имена и ликови

![Имена и ликови](../screenshots/02-names.png)

Најпре одредите преводе имена главних ликова. Групне радње попуњавају само празна поља. Опција задржавања изворних имена утиче на већ повезане текстове. Чишћење превода имена уклања ручно унете преводе за изабране ликове, а чишћење анализе уклања само профиле.

### Провера веза имена

Упоредите изворни текст и превод, па потврдите везу, успоставите је ручно или прескочите ставку. Радње над обрађеним ставкама можете поништити. Избор из заглавља листе обухвата све странице филтрираних резултата. Пре слања проверите број ставки.

Najpre potvrdite šta se šalje na pregled i kako ćete postupiti s postojećim rezultatima. Pri proveri imena možete dobiti samo predloge ili automatski primeniti rezultate koji ispunjavaju uslove. Poništavanje grupne obrade zadržava kasnije izmene.

> Uvozite samo igre kojima verujete i za čiju obradu imate dozvolu. Zahtevi modelu mogu sadržati izvorni tekst, prevode i kontekst i mogu se naplaćivati. Najpre probno prevedite malu količinu teksta.

## 5. Текстови интерфејса

![Текстови интерфејса](../screenshots/03-strings.png)

Претражујте изворни текст или превод. Поље у заглављу табеле бира ставке на текућој страници, а преко менија можете изабрати све филтриране резултате. Превођење изабраних ставки попуњава само празнине. Кликните на превод да бисте га изменили и сачувајте га помоћу Ctrl/⌘+Enter. Пре групне замене проверите променљиве и ознаке у прегледу.

### Уграђени текст

Локално скенирање не позива модел. Проверите изворни код да не бисте помешали кључеве логике игре с текстом за приказ. Провера помоћу AI шаље одговарајући код. Примена резултата издвајања обухвата све ставке које чекају примену, без обзира на текући филтер.

Posle greške ili prekida prvo proverite prvobitni zadatak u centru za zadatke. Ako možete ponovo da pokušate, obradite samo nedovršene stavke iz prvobitnog izbora. Ako ne možete da potvrdite obuhvat, vratite se na prvobitnu stranicu i ponovo izaberite stavke. Već poslati zahtevi i dalje mogu biti naplaćeni.

## 6. Дијалози

![Дијалози](../screenshots/04-dialogue.png)

Филтрирајте по лику. У менију с додатним радњама можете написати или генерисати стилски водич. Детаљни режим користи сав референтни материјал, поједностављени задржава термине, имена и предлоге за превод, а искључиво пакетни режим не прилаже референтни материјал.

### Фино подешавање и заустављање

Број референтних ставки може бити 0–200. За сваки пакет узима се само контекст пре прве ставке. Величина пакета прилагођава се аутоматски. Заустављањем после текућег пакета можете сачекати одговоре на послате захтеве и сачувати важеће преводе.

Posle greške ili prekida prvo proverite prvobitni zadatak u centru za zadatke. Ako možete ponovo da pokušate, obradite samo nedovršene stavke iz prvobitnog izbora. Ako ne možete da potvrdite obuhvat, vratite se na prvobitnu stranicu i ponovo izaberite stavke. Već poslati zahtevi i dalje mogu biti naplaćeni.

## 7. Речник термина

![Речник термина](../screenshots/05-glossary.png)

Додајте изворни текст, превод и тип. Филтрирајте по извору и кликните на превод да бисте га исправили. Када су ставке изабране на више страница, чишћење уклања само преводе, а брисање трајно уклања изабране термине.

Kada uključite glosar, odgovarajući termini mogu poslužiti kao referenca pri narednim prevodima. Izmena termina ne prepisuje postojeće prevode.

## 8. Извоз и увоз превода

Можете да извезете преводе у форматима Excel, Word, TXT или JSON. При поновном увозу из JSON датотеке ставке се упарују према изворном тексту. Преводи из припремљене Word датотеке увозе се ред по ред. Задржите тип, опсег, број и редослед редова. При увозу из другог пројекта циљни језик мора бити исти. Прво погледајте сукобе у прегледу.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Paket projekta čuva prevodilački rad, rezervna kopija originalne igre služi za popravku ili novi projekat, a izvezena igra za probno pokretanje. Ne mogu da zamene jedno drugo.

## 9. Мапа гранања радње

![Мапа гранања радње](../screenshots/09-story-graph.png)

Када направите мапу, можете проширивати гране, тражити сцене или прелазити на завршетке. Поновна израда мапе може поново позвати модел. Динамички прелази могу бити изостављени, а сажеци које генерише AI служе за оријентацију. Експериментални приказ преко покретача извршава код игре. Укључујте га само за игре којима верујете.

## 10. Мапа односа међу ликовима

![Мапа односа међу ликовима](../screenshots/10-relations.png)

Филтрирајте по фракцијама или погледајте који се ликови појављују заједно. Процене AI могу бити погрешне. Односе можете додати ручно и они се чувају при поновном генерисању. Подешавање приказа преко покретача заједничко је с мапом радње.

## 11. Извоз игре

![Извоз игре](../screenshots/06-export.png)

Најпре додајте фонтове и проверите непреведене ставке и упозорења при извозу. У зависности од тога шта игра подржава, изаберите подразумевани језик, плутајуће или уграђено дугме. Ако игра већ има мени за избор језика, после извоза тестирајте превод преко тог менија.

Ispravite oštećene promenljive ili oznake u svakoj stavci, inače će se pri izvozu za te stavke zadržati izvorni tekst. Ako se prevod ne slaže sa istoimenim terminom ili ličnim imenom, prednost ima prevod stavke.

Pri izvozu se proveravaju greške pri kompajliranju. Automatska popravka može pozvati model, prepraviti prevode ili preskočiti problematičan umetnuti tekst. Ako greška ostane, u dnevniku zadatka pronađite odgovarajuću skriptu i proverite je.

`exports/<project>/<project>-translated.zip`

Najpre proverite imena likova, termine i stil, pa prevodite interfejs i dijaloge u grupama. Pre izvoza proverite fontove, promenljive i oznake. Raspakujte izvezenu igru i u njoj isprobajte menije, sačuvane pozicije i grane priče.

## 12. Ажурирање верзије игре и поправка пројекта

Када изађе нова верзија игре, изаберите ажурирање верзије, наведите нову верзију изворне игре и прегледајте извештај. При редовном ажурирању програма база пројеката мигрира аутоматски. Ако се стари пројекат не извози исправно, поправите га помоћу изворне игре исте верзије или повезане резервне копије. Избегавајте коришћење већ преведеног извозног пакета.

### Nadogradnja i povratak na prethodnu verziju

Pre nadogradnje programa izvezite paket projekta, zaustavite pozadinski servis i kopirajte celu fasciklu sa podacima. Rezervnu kopiju originalne igre čuvajte odvojeno. Za povratak otvorite kopiju napravljenu pre nadogradnje u staroj verziji programa, a prevode iz nove verzije sačuvajte zasebno.

> Можете да изаберете језик инсталације. Први пут се нуди језик приказа система Windows или енглески ако тај језик није доступан. Ажурирања нуде последњи избор, а деинсталација користи језик инсталације. У оперативном систему Windows подаци се подразумевано чувају при деинсталацији. У интерактивном режиму можете потврдити брисање података апликације из приказане фасцикле, укључујући пројекте и локалне резервне копије. Тиха деинсталација увек чува податке.

**Windows · v0.1.0–v0.5.16**　У Windows-у деинсталација брише целу инсталациону фасциклу. Податке и резервне копије чувајте изван ње.

Kad prvi put otvorite stari projekat, proverite ciljni jezik i sloj u koji se upisuju izmene. Potvrda jezika ne konvertuje prevode. Pregledajte stavke na koje će izmene uticati pre nego što odlučite da li ćete ih migrirati, arhivirati ili vratiti.

## 13. Подешавања упита моделу

Шаблони пројекта имају предност над глобалним. Језик интерфејса одређује скуп шаблона. Старији прилагођени садржај на поједностављеном кинеском остаје доступан за тај језик. Ако недостаје потребна променљива, проверите шаблон па потврдите да желите да га и даље користите или пређите на уграђени. Преглед ван мреже користи синтетичке примере.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Дневник апликације

Филтрирајте по кључној речи, нивоу и модулу. У подешавањима дневника можете да извезете дијагностички пакет без осетљивих података или привремено укључите детаљно евидентирање. Записи се подразумевано чувају 30 дана. Скраћење рока трајно брише старије записе. Евиденцијом захтева моделима управља се засебно.

`logs/` · `app.log`

### Дневник захтева

Детаљи око 500 најновијих захтева могу садржати изворни текст и преводе. Чишћењем детаља бришу се захтеви и одговори свих пројеката, а збирни подаци о потрошњи се чувају.

## 15. Заказани задаци

Изаберите пројекат и опсег, па подесите одбројавање, тачно време или временски интервал. Интервал може обухватити поноћ. Када истекне, задаци у току се отказују. Задаци пропуштени док сервис није радио не покрећу се накнадно. Ако шаблон чека потврду, проверите га ручно пре покретања.

`23:00–05:00`

Posle zatvaranja pregledača zadaci se nastavljaju dok radi pozadinski servis. Ponovo otvorite interfejs da vidite napredak. Zaustavljanje servisa prekida zadatke.

Posle greške ili prekida prvo proverite prvobitni zadatak u centru za zadatke. Ako možete ponovo da pokušate, obradite samo nedovršene stavke iz prvobitnog izbora. Ako ne možete da potvrdite obuhvat, vratite se na prvobitnu stranicu i ponovo izaberite stavke. Već poslati zahtevi i dalje mogu biti naplaćeni.

## 16. Повезивање преко MCP

![Повезивање преко MCP](../screenshots/12-mcp.png)

Кад омогућите повезивање, копирајте стварну адресу крајње тачке и у клијенту изаберите Streamable HTTP. Поново се повежите после преласка између одабраних алатки и пуног скупа. Токен штити само MCP крајњу тачку и не штити локални Web API. Дозволите радње само клијентима којима верујете.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Фонтови у апликацији

Додајте фонтове који садрже знакове циљног језика и чија лиценца дозвољава дистрибуцију. Можете изабрати више датотека одједном. Извоз се зауставља ако нема одговарајућег фонта. Пре брисања проверите који пројекти користе фонт.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Подешавања фонтова

Одредите подразумевани заменски фонт за текући пројекат. За сваки фонт можете и да задржите оригинал или изаберете други фонт. После измена поново извезите игру и у њој проверите знакове који недостају, спајање слова, прелом редова и распоред здесна налево.

Najpre proverite imena likova, termine i stil, pa prevodite interfejs i dijaloge u grupama. Pre izvoza proverite fontove, promenljive i oznake. Raspakujte izvezenu igru i u njoj isprobajte menije, sačuvane pozicije i grane priče.

## 19. Статистика потрошње

Филтрирајте по времену, пројекту, добављачу и моделу. Кликните на захтев да бисте видели детаље. Цена се задаје за милион токена (Token). Празно поље означава непознату цену, а нула бесплатну услугу. Цене се могу задати по периодима. Поновни обрачун ранијих трошкова захтева засебну потврду.

### Дневник захтева

Детаљи око 500 најновијих захтева могу садржати изворни текст и преводе. Чишћењем детаља бришу се захтеви и одговори свих пројеката, а збирни подаци о потрошњи се чувају.

`data/app.db`

> Након надоградње са v0.5.16 сачувани детаљи старих захтева остају видљиви, али се не рачунају у укупну потрошњу. Претходне трошкове проверите на рачунима добављача.

## 20. Поставке

Програм подразумевано користи језик система. Тај језик утиче и на упите моделу и на нове анализе. Промена језика интерфејса не мења постојеће преводе. Поставке се чувају аутоматски, а ако чување не успе, можете покушати поново. Премештање фасцикле с подацима захтева засебну потврду.

Prilikom izrade projekta izaberite jedan od 41 ciljnog jezika. Podrazumevani ciljni jezik prati jezik interfejsa, a možete ga podesiti i u postavkama. Za prevod na drugi jezik napravite zaseban projekat iz originalne igre.

## 21. Језик пројекта

Изворни језик може се препознати аутоматски или задати ручно. Исправка за појединачни ред има предност над подешавањима датотеке и сцене. У називу слоја превода у који се уписују измене разликују се велика и мала слова. Миграција попуњава само празнине и чува ручно успостављене везе. После архивирања неактивног слоја можете прегледати шта ће бити враћено по пакетима.

Kad prvi put otvorite stari projekat, proverite ciljni jezik i sloj u koji se upisuju izmene. Potvrda jezika ne konvertuje prevode. Pregledajte stavke na koje će izmene uticati pre nego što odlučite da li ćete ih migrirati, arhivirati ili vratiti.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Преглед пројекта

Погледајте напредак превода и препоручене следеће кораке. Из провере пре превођења можете прећи на повезивање имена или проверу уграђеног текста. Почетни водич увек можете поново отворити из менија за помоћ.

Najpre proverite imena likova, termine i stil, pa prevodite interfejs i dijaloge u grupama. Pre izvoza proverite fontove, promenljive i oznake. Raspakujte izvezenu igru i u njoj isprobajte menije, sačuvane pozicije i grane priče.

### Центар за задатке

Освежите страницу да бисте поново видели задатке. Ако је потребна потврда, отворите одговарајући задатак и проверите наведено питање пре наставка.

Posle zatvaranja pregledača zadaci se nastavljaju dok radi pozadinski servis. Ponovo otvorite interfejs da vidite napredak. Zaustavljanje servisa prekida zadatke.

Posle greške ili prekida prvo proverite prvobitni zadatak u centru za zadatke. Ako možete ponovo da pokušate, obradite samo nedovršene stavke iz prvobitnog izbora. Ako ne možete da potvrdite obuhvat, vratite se na prvobitnu stranicu i ponovo izaberite stavke. Već poslati zahtevi i dalje mogu biti naplaćeni.
