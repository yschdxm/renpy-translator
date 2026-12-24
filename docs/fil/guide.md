# Tagasalin para sa Ren'Py · Gabay sa paggamit

[README](README.md) · [I-download](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Gamitin ang tool sa pagsasalin ng Ren'Py para mag-import ng folder ng laro o ZIP file sa isang lokal na proyekto. Suriin ang salin at mag-export ng kopya ng laro para sa pagsubok.

> Mag-import lamang ng mapagkakatiwalaang mga laro na may pahintulot kang iproseso. Maaaring kasama sa mga request sa modelo ang orihinal na teksto, salin, at konteksto. Maaari ring masingil ang mga request na ito. Magsalin muna ng kaunting teksto bilang pagsubok.

Configuration ng modelo → Pamamahala ng proyekto → Mga pangalan at tauhan → Mga string ng interface → Diyalogo → Configuration ng font → Pag-export ng laro

## 1. Configuration ng modelo

![Configuration ng modelo](../screenshots/07-settings.png)

Pumili ng provider o ng katugmang custom na interface. Ilagay ang key at model ID, at tiyakin ang laki ng context window at ang maximum na haba ng output. Subukan ang koneksyon, i-save ang configuration, at i-activate ito.

Ang aktibong configuration ay ginagamit sa lahat ng proyekto. Catalog lang ang kinokonsulta kapag kinukuha ang listahan ng mga modelo. Ilagay ang aktuwal na limitasyon ng serbisyo. Maaaring mabawas sa limitasyon ng output ang mga token na ginagamit sa pangangatwiran. Kung blangko ang maximum na haba ng output pagkatapos mag-upgrade, ilagay itong muli.

Sa mga advanced na setting, maaaring baguhin ang temperature at thinking mode ng modelo. Naka-off bilang default ang explicit caching at magagamit lamang ito sa ilang kombinasyon ng address ng serbisyo at modelo. Maaaring may bayad ang pagsusulat o pag-iimbak sa cache.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Configuration ng mga path

![Configuration ng mga path](../screenshots/11-paths.png)

Hinahanap ng programa ang SDK ayon sa bersyon ng engine at sinusubukang i-download ito kung wala pa. Kung gumamit ito ng kapalit na bersyon, tingnan ang log ng gawain. Hintaying matapos ang mga gawain bago maglipat ng data at pumili ng walang lamang folder. Huwag isara ang programa habang naglilipat.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Bago i-upgrade ang software, i-export ang package ng proyekto, isara ang serbisyo sa background, at kopyahin ang buong folder ng data. Magtabi ng hiwalay na backup ng orihinal na laro. Kapag bumalik sa dating bersyon, gamitin ang lumang programa upang buksan ang kopyang ginawa bago mag-upgrade. Itabi nang hiwalay ang mga saling ginawa sa bagong bersyon.

> Magtabi ng buong backup sa labas ng dalawang folder at maglaan ng espasyo para sa kumpletong kopya. Kinokopya at sinusuri ng app ang mga file bago lumipat, saka binubura ang mga orihinal na kapareho ng kopya. Hindi kailangang ilipat ang data para lang mag-update.

## 3. Pamamahala ng proyekto

![Pamamahala ng proyekto](../screenshots/01-projects.png)

Kapag gumagawa ng bagong proyekto, pumili ng isa sa 41 target na wika. Bilang default, sinusunod nito ang wika ng interface. Maaari mo rin itong itakda sa mga preference. Para magsalin sa ibang wika, gumawa ng hiwalay na proyekto mula sa orihinal na laro.

Piliin ang orihinal na folder ng laro na may subfolder na game, mag-upload ng ZIP, o gumawa ng proyekto mula sa backup. Kung kulang ang source code, maaaring kailanganin ang unrpyc. Kapag may nakitang salin sa target na wika, puwede mong panatilihin ito, alisin ang lumang salin sa kinokopyang bersyon na ginagamit sa trabaho, o kanselahin ang operasyon.

![Pamamahala ng proyekto](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Nakaimbak sa package ng proyekto ang gawaing pagsasalin. Ginagamit ang backup ng orihinal na laro sa pagkukumpuni o paggawa ng hiwalay na proyekto. Ginagamit sa pagsubok ang na-export na laro. May kanya-kanyang gamit ang tatlo at hindi maaaring ipagpalit ang mga ito.

### Mga backup ng laro

Mananatili ang backup ng orihinal na laro kapag dinelete ang proyekto. Puwedeng magdagdag ng backup na kapareho ang bersyon para sa mga lumang proyekto. Kapag binago ang panlabas na folder ng backup, mananatili ang mga lumang backup sa dating lokasyon. Tingnan ang mga nauugnay na proyekto bago maglinis.

`backups/originals/` · SHA-256

## 4. Mga pangalan at tauhan

![Mga pangalan at tauhan](../screenshots/02-names.png)

Unahing itakda ang mga salin ng pangalan ng pangunahing tauhan. Pinupunan lang ng mga sabayang operasyon ang mga kulang. Apektado ng opsyong panatilihin ang orihinal na pangalan ang tekstong naiuugnay na sa tauhan. Kapag nilinis ang mga salin ng pangalan, aalisin ang mga saling manu-manong inilagay para sa mga napiling tauhan. Kapag nilinis ang pagsusuri, mga profile lang ang aalisin.

### Pagsusuri ng mga ugnayan ng pangalan

Ihambing ang orihinal na teksto at salin upang kumpirmahin, manu-manong iugnay o balewalain ang item. Puwedeng bawiin ang ginawa sa mga naprosesong item. Pinipili ng checkbox sa header ng listahan ang lahat ng pahina ng resulta ng filter. Suriin ang bilang bago isumite.

Kumpirmahin muna ang saklaw ng rerepasuhin at kung paano hahawakan ang mga dati nang resulta. Sa pagrepaso ng mga pangalan, maaaring bumuo lamang ng mga mungkahi o awtomatikong ilapat ang mga resultang pasok sa mga kondisyon. Kapag binawi ang isang batch, mananatili ang mga pagbabagong ginawa pagkatapos nito.

> Mag-import lamang ng mapagkakatiwalaang mga laro na may pahintulot kang iproseso. Maaaring kasama sa mga request sa modelo ang orihinal na teksto, salin, at konteksto. Maaari ring masingil ang mga request na ito. Magsalin muna ng kaunting teksto bilang pagsubok.

## 5. Mga string ng interface

![Mga string ng interface](../screenshots/03-strings.png)

Maghanap sa orihinal na teksto o sa salin. Gamitin ang checkbox sa header upang piliin ang kasalukuyang pahina, o ang menu upang piliin ang lahat ng resulta ng filter. Pinupunan lang ng pagsasalin sa mga napiling item ang mga blangko. I-click ang salin para i-edit at pindutin ang Ctrl/⌘+Enter para i-save. Suriin ang mga variable at tag sa preview bago magsagawa ng sabayang pagpapalit.

### Nakapaloob na teksto

Walang request sa modelo sa lokal na pag-scan. Suriin ang source code upang maiwasang mapagkamalang tekstong ipinapakita sa laro ang mga key na ginagamit sa logic. Ipapadala ng pagsusuri gamit ang AI ang kaugnay na code. Kapag inilapat ang resulta ng pagkuha ng teksto, sakop ang lahat ng item na naghihintay na mailapat, anuman ang kasalukuyang filter.

Kung mabigo o maputol ang isang gawain, suriin muna ang orihinal na gawain sa sentro ng mga gawain. Kung maaari itong ulitin, iproseso lamang ang mga hindi pa tapos na entry sa orihinal na saklaw. Kung hindi matiyak ang saklaw, bumalik sa orihinal na pahina at muling pumili. Maaari pa ring masingil ang mga request na naipadala na.

## 6. Diyalogo

![Diyalogo](../screenshots/04-dialogue.png)

Mag-filter ayon sa tauhan. Sa menu ng iba pang opsyon, maaari kang sumulat o bumuo ng gabay sa estilo. Ginagamit ng masusing mode ang lahat ng sanggunian. Pinapanatili ng magaan na mode ang mga termino, pangalan at mungkahi sa pagsasalin. Walang kalakip na sanggunian ang purong batch mode.

### Pag-aayos at paghinto

Maaaring itakda sa 0–200 ang bilang ng mga sanggunian. Sa bawat batch, kinukuha lang ang kontekstong nauuna sa unang item. Awtomatikong inaayos ang bilang ng mga item sa bawat batch. Piliing huminto pagkatapos ng kasalukuyang batch upang mahintay ang sagot sa mga naipadala nang request at ma-save ang mga wastong salin.

Kung mabigo o maputol ang isang gawain, suriin muna ang orihinal na gawain sa sentro ng mga gawain. Kung maaari itong ulitin, iproseso lamang ang mga hindi pa tapos na entry sa orihinal na saklaw. Kung hindi matiyak ang saklaw, bumalik sa orihinal na pahina at muling pumili. Maaari pa ring masingil ang mga request na naipadala na.

## 7. Glosaryo

![Glosaryo](../screenshots/05-glossary.png)

Idagdag ang orihinal na teksto, salin at uri ng termino. Mag-filter ayon sa pinagmulan at i-click ang salin para baguhin ito. Kapag pumili ka sa maraming pahina, salin lang ang inaalis ng pag-clear. Permanenteng inaalis ng pag-delete ang mga napiling termino.

Kapag pinagana ang glosaryo, maaaring sangguniin ang mga kaugnay na termino sa mga susunod na pagsasalin. Ang pagbabago ng termino ay hindi magbabago sa mga dati nang salin.

## 8. Pag-export at pag-import ng mga salin

Maaaring mag-export sa Excel, Word, TXT o JSON. Sa muling pag-import ng JSON, itinutugma ang mga entry ayon sa orihinal na teksto. Sa Word na ginagamit sa pagsasalin, ilagay ang salin sa bawat linya at panatilihin ang uri, saklaw, bilang ng mga linya at pagkakasunod-sunod. Dapat magkapareho ang target na wika kapag nag-i-import mula sa ibang proyekto. Tingnan muna sa preview ang mga salungatan.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Nakaimbak sa package ng proyekto ang gawaing pagsasalin. Ginagamit ang backup ng orihinal na laro sa pagkukumpuni o paggawa ng hiwalay na proyekto. Ginagamit sa pagsubok ang na-export na laro. May kanya-kanyang gamit ang tatlo at hindi maaaring ipagpalit ang mga ito.

## 9. Mapa ng mga sangay ng kuwento

![Mapa ng mga sangay ng kuwento](../screenshots/09-story-graph.png)

Kapag nabuo na ang mapa, puwede mong palawakin ang mga sangay, maghanap ng eksena o lumipat sa isang wakas. Maaaring tumawag muli sa modelo kapag binuo ulit ang mapa. Maaaring hindi lumitaw ang ilang dinamikong pagtalon. Sanggunian lang ang mga buod ng AI. Nagpapatakbo ng code ng laro ang eksperimental na pag-render gamit ang engine, kaya i-enable lang ito para sa mga larong pinagkakatiwalaan mo.

## 10. Mapa ng ugnayan ng mga tauhan

![Mapa ng ugnayan ng mga tauhan](../screenshots/10-relations.png)

Mag-filter ayon sa pangkat o tingnan kung sino ang magkasamang lumalabas. Maaaring magkamali ang AI sa pagtukoy ng ugnayan, at maaari kang manu-manong magdagdag ng mga ugnayan. Mananatili ang mga manu-manong idinagdag kapag binuo muli ang mapa. Iisa ang setting ng pag-render gamit ang engine para rito at sa mapa ng kuwento.

## 11. Pag-export ng laro

![Pag-export ng laro](../screenshots/06-export.png)

Magdagdag muna ng mga font at suriin ang mga entry na wala pang salin at mga babala sa pag-export. Depende sa sinusuportahan ng laro, piliin ang default na wika, lumulutang na button o nakapaloob na button. Kung may menu na ng wika ang laro, gamitin ang orihinal na menu sa pagsubok pagkatapos mag-export.

Isa-isang ayusin ang mga sirang variable o tag. Kung hindi maaayos ang mga ito, mananatili ang orihinal na teksto sa mga entry na iyon sa pag-export. Kapag salungat ang salin sa isang terminong kapangalan o sa pangalan ng isang tao, mananaig ang salin ng mismong entry.

Sinusuri kung may mga error sa compilation habang nag-e-export. Maaaring tumawag sa modelo, baguhin ang salin, o laktawan ang naka-embed na tekstong may problema ang awtomatikong pag-aayos. Kung mabigo pa rin, tingnan ang kaukulang script ayon sa log ng gawain.

`exports/<project>/<project>-translated.zip`

Suriin muna ang mga pangalan ng tao, mga termino, at estilo. Pagkatapos, isalin nang pakonti-konti ang interface at mga dayalogo. Tingnan ang mga font, variable, at tag bago mag-export. Kapag na-extract na ang na-export na laro, patakbuhin ito at subukan ang mga menu, save file, at sangay ng kuwento.

## 12. Pag-update ng bersyon at pagkumpuni ng proyekto

Kapag may bagong bersyon ng laro, piliing mag-update ng bersyon, ibigay ang bagong bersyon ng orihinal na laro at tingnan ang ulat ng pag-update. Awtomatikong inililipat sa bagong format ang database ng proyekto sa karaniwang pag-upgrade ng software. Kung pumalya ang pag-export ng lumang proyekto, kumpunihin ito gamit ang orihinal na laro na kapareho ang bersyon o ang nauugnay na backup. Iwasang gumamit ng na-export na package na may salin.

### Pag-upgrade at pagbabalik sa dating bersyon

Bago i-upgrade ang software, i-export ang package ng proyekto, isara ang serbisyo sa background, at kopyahin ang buong folder ng data. Magtabi ng hiwalay na backup ng orihinal na laro. Kapag bumalik sa dating bersyon, gamitin ang lumang programa upang buksan ang kopyang ginawa bago mag-upgrade. Itabi nang hiwalay ang mga saling ginawa sa bagong bersyon.

> Maaari mong piliin ang wika ng installer. Sa unang pag-install, ang default ay ang wika ng Windows o Ingles kung hindi ito available. Iminumungkahi sa pag-update ang huling pinili at ginagamit sa pag-uninstall ang wika ng pag-install. Sa Windows, pinapanatili ang data bilang default kapag nag-uninstall. Sa interactive na pag-uninstall, maaari mong kumpirmahin ang pagbura ng data ng app sa ipinapakitang folder, kasama ang mga proyekto at lokal na backup. Palaging pinapanatili ang data sa silent na pag-uninstall.

**Windows · v0.1.0–v0.5.16**　Sa Windows, nabubura ang buong folder ng pag-install kapag inalis ang programa. Itago ang data at mga backup sa labas ng folder na ito.

Sa unang pagbukas ng lumang proyekto, suriin muna ang target na wika at ang layer na pagsusulatan. Hindi binabago ng pagkumpirma ng wika ang mga salin. I-preview muna ang mga apektadong entry bago magpasyang ilipat, i-archive, o ibalik ang mga ito.

## 13. Mga setting ng prompt

Nangingibabaw ang template ng proyekto sa pangkalahatang template. Ang wika ng interface ang nagtatakda kung aling hanay ng template ang gagamitin. Nananatili sa Simplified Chinese ang mga lumang pasadyang nilalaman para sa wikang iyon. Kung kulang ang target na variable, suriin muna ang template bago kumpirmahing gagamitin pa rin ito o lumipat sa built-in na template. Sintetikong halimbawa ang ginagamit sa offline na preview.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Mga log ng application

Mag-filter ayon sa keyword, antas at module. Sa mga setting ng log, puwede kang mag-export ng diagnostic package na inalisan ng sensitibong impormasyon o pansamantalang gumamit ng detalyadong pag-log. Ang default na panahon ng pagpapanatili ay 30 araw. Permanenteng mabubura ang mga nag-expire na log kapag pinaikli ito. Hiwalay na pinamamahalaan ang mga tala ng request sa modelo.

`logs/` · `app.log`

### Log ng mga request

Maaaring kasama ang orihinal na teksto at mga salin sa detalye ng humigit-kumulang 500 pinakahuling request. Ang pag-clear ng mga detalye ay nagbubura ng mga request at sagot ng lahat ng proyekto habang pinapanatili ang buod ng paggamit.

## 15. Mga naka-iskedyul na gawain

Piliin ang proyekto at saklaw, saka magtakda ng countdown, oras ng pagsisimula o takdang pagitan ng oras. Puwedeng lumampas ng hatinggabi ang pagitan. Kakanselahin ang mga tumatakbong gawain sa pagtatapos nito. Hindi hahabulin ang mga iskedyul na lumipas habang nakahinto ang serbisyo. Kung may template na naghihintay ng kumpirmasyon, suriin ito nang manu-mano bago magsimula.

`23:00–05:00`

Magpapatuloy ang mga gawain kahit isara ang browser, basta tumatakbo pa ang serbisyo sa background. Buksang muli ang interface upang makita ang progreso. Kapag itinigil ang serbisyo, maaantala ang mga gawain.

Kung mabigo o maputol ang isang gawain, suriin muna ang orihinal na gawain sa sentro ng mga gawain. Kung maaari itong ulitin, iproseso lamang ang mga hindi pa tapos na entry sa orihinal na saklaw. Kung hindi matiyak ang saklaw, bumalik sa orihinal na pahina at muling pumili. Maaari pa ring masingil ang mga request na naipadala na.

## 16. Koneksyon sa MCP

![Koneksyon sa MCP](../screenshots/12-mcp.png)

Pagkatapos i-enable, kopyahin ang aktuwal na endpoint at piliin ang Streamable HTTP sa client. Kumonekta muli kapag lumipat sa piling tool o sa buong hanay. Ang token ay para lang sa proteksyon ng endpoint ng MCP. Hindi nito pinoprotektahan ang lokal na Web API. Pahintulutan lang ang mga pinagkakatiwalaang client.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Mga font sa application

Magdagdag ng mga font na may mga karakter ng target na wika at pinapayagang ipamahagi. Puwedeng pumili ng maraming file nang sabay. Hihinto ang pag-export kapag walang magagamit na font. Bago mag-delete, tingnan kung aling mga proyekto ang gumagamit ng font.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Configuration ng font

Magtakda ng default na pamalit na font para sa kasalukuyang proyekto. Maaari ding panatilihin ang bawat orihinal na font o pumili ng ibang pamalit para rito. Pagkatapos magbago, mag-export muli at suriin sa laro kung may nawawalang karakter o problema sa pagdurugtong ng mga letra, paghahati ng linya at ayos mula kanan pakaliwa.

Suriin muna ang mga pangalan ng tao, mga termino, at estilo. Pagkatapos, isalin nang pakonti-konti ang interface at mga dayalogo. Tingnan ang mga font, variable, at tag bago mag-export. Kapag na-extract na ang na-export na laro, patakbuhin ito at subukan ang mga menu, save file, at sangay ng kuwento.

## 19. Mga istatistika ng paggamit

Mag-filter ayon sa oras, proyekto, provider at modelo. I-click ang request para sa mga detalye. Itakda ang presyo kada milyong Token. Ang blangko ay nangangahulugang hindi alam ang presyo, at ang zero ay libre. Puwedeng magtakda ng presyo ayon sa oras. Kailangan ng hiwalay na kumpirmasyon para muling kalkulahin ang mga dating gastos.

### Log ng mga request

Maaaring kasama ang orihinal na teksto at mga salin sa detalye ng humigit-kumulang 500 pinakahuling request. Ang pag-clear ng mga detalye ay nagbubura ng mga request at sagot ng lahat ng proyekto habang pinapanatili ang buod ng paggamit.

`data/app.db`

> Pagkatapos mag-upgrade mula sa v0.5.16, makikita pa rin ang mga nakaimbak na detalye ng dating kahilingan pero hindi kasama ang mga ito sa kabuuang paggamit. Tingnan ang mga dating singil sa mga invoice ng provider.

## 20. Mga kagustuhan

Bilang default, sinusunod ng app ang wika ng system. Nakaaapekto rin ang wikang ito sa mga prompt at sa mga bagong pagsusuri. Hindi binabago ng pagpapalit ng wika ng interface ang mga dati nang salin. Awtomatikong nase-save ang mga kagustuhan. Kung pumalya ang pag-save, puwedeng subukan muli. May hiwalay na kumpirmasyon ang paglilipat ng folder ng data.

Kapag gumagawa ng bagong proyekto, pumili ng isa sa 41 target na wika. Bilang default, sinusunod nito ang wika ng interface. Maaari mo rin itong itakda sa mga preference. Para magsalin sa ibang wika, gumawa ng hiwalay na proyekto mula sa orihinal na laro.

## 21. Wika ng proyekto

Puwedeng awtomatikong tukuyin o manu-manong itakda ang pinagmulang wika. Masusunod ang pagwawasto sa isang linya bago ang setting ng file o eksena. Mahalaga ang laki o liit ng mga letra sa pangalan ng translation layer na sinusulatan. Pinupunan lang ng paglipat ang mga blangko at pinapanatili nito ang mga manu-manong ugnayan. Pagkatapos i-archive ang di-aktibong layer, puwedeng i-preview ang pagpapanumbalik nito ayon sa batch.

Sa unang pagbukas ng lumang proyekto, suriin muna ang target na wika at ang layer na pagsusulatan. Hindi binabago ng pagkumpirma ng wika ang mga salin. I-preview muna ang mga apektadong entry bago magpasyang ilipat, i-archive, o ibalik ang mga ito.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Pangkalahatang-ideya ng proyekto

Tingnan ang progreso ng pagsasalin at mga iminumungkahing susunod na hakbang. Mula sa pagsusuri bago magsalin, buksan ang pag-uugnay ng mga pangalan o pagsusuri ng nakapaloob na teksto. Puwedeng buksan muli ang gabay sa pagsisimula mula sa menu ng tulong anumang oras.

Suriin muna ang mga pangalan ng tao, mga termino, at estilo. Pagkatapos, isalin nang pakonti-konti ang interface at mga dayalogo. Tingnan ang mga font, variable, at tag bago mag-export. Kapag na-extract na ang na-export na laro, patakbuhin ito at subukan ang mga menu, save file, at sangay ng kuwento.

### Sentro ng mga gawain

I-refresh ang pahina upang makita muli ang mga gawain. Kung kailangan ng kumpirmasyon, buksan ang kaukulang gawain at suriin ang isyu bago magpatuloy.

Magpapatuloy ang mga gawain kahit isara ang browser, basta tumatakbo pa ang serbisyo sa background. Buksang muli ang interface upang makita ang progreso. Kapag itinigil ang serbisyo, maaantala ang mga gawain.

Kung mabigo o maputol ang isang gawain, suriin muna ang orihinal na gawain sa sentro ng mga gawain. Kung maaari itong ulitin, iproseso lamang ang mga hindi pa tapos na entry sa orihinal na saklaw. Kung hindi matiyak ang saklaw, bumalik sa orihinal na pahina at muling pumili. Maaari pa ring masingil ang mga request na naipadala na.
