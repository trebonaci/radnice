# Zdroje a jejich použití

**Stav ověření: 18. 11. 2026.** Dokument zachycuje stav veřejných zdrojů při vstupním ověření pro issue #9. Ověření API není souhlas se zveřejněním žádných dat. Každý veřejný text a každé propojení musí být před vydáním zkontrolováno podle metodiky a schváleno Ondřejem.

## Doporučená hierarchie zdrojů

1. Původní zápis/usnesení, profil zadavatele, záznam v Registru smluv nebo oficiální účetní a strategický dokument.
2. Oficiální městská evidence a WordPress trebonaci.cz jako vlastní redakční evidence.
3. ARES pro ověření právní identity a aktuálního stavu subjektu.
4. Agregátory (např. Hlídač státu, dataobce.cz, statistiku.cz) pouze jako pomůcka pro nalezení dat; výstupy ověřit v primárním zdroji.

U každé importované položky ukládat URL zdroje, datum kontroly a stabilní ID zdroje. Kopie dat musí umět respektovat pozdější znepřístupnění nebo opravu.

## Městské subjekty a IČO

Současná konfigurace už obsahuje město a čtyři uvedené společnosti plus Bertiny lázně. Doplnění níže rozšiřuje monitoring Registru smluv na další právnické osoby, které město uvádí jako své organizace nebo je zahrnuje do společného zadávání. Neznamená to, že všechny mají vlastní profil E‑ZAK nebo že jde ve všech případech o stoprocentní vlastnictví.

| Subjekt | IČO | Vztah / zařazení | Primární ověření |
|---|---:|---|---|
| Město Třeboň | 00247618 | obec | [městský profil E‑ZAK](https://zakazky.mesto-trebon.cz/profile_display_2.html) |
| Městská Vodohospodářská s.r.o. | 28136853 | městská společnost | [profil E‑ZAK](https://zakazky.mesto-trebon.cz/profile_display_354.html) |
| Slatinné lázně Třeboň s.r.o. | 25179896 | městská společnost | [profil E‑ZAK](https://zakazky.mesto-trebon.cz/profile_display_190.html) |
| Technické služby Třeboň, s.r.o. | 62502735 | městská společnost | [profil E‑ZAK](https://zakazky.mesto-trebon.cz/profile_display_132.html) |
| Třeboňské lesy a rybníky s.r.o. | 60838256 | městská společnost | [městské organizace](https://www.mesto-trebon.cz/cz/urady-organizace-a-instituce/mestske-organizace.html), [závěrečný účet](https://www.mesto-trebon.cz/text/uploads/news/id11475/Navrh-zaverecneho-uctu-mesta-Trebone-za-rok-2021.pdf) |
| Autokemp Třeboňský ráj, s.r.o. | 60851422 | městská společnost | [městské organizace](https://www.mesto-trebon.cz/cz/urady-organizace-a-instituce/mestske-organizace.html), [závěrečný účet](https://www.mesto-trebon.cz/text/uploads/news/id11475/Navrh-zaverecneho-uctu-mesta-Trebone-za-rok-2021.pdf) |
| Bertiny lázně Třeboň s. r. o. | 60067837 | historický zaniklý subjekt; nepočítat mezi současné organizace, IČO ponechat pro historické hledání | [historická zakázka E‑ZAK](https://zakazky.mesto-trebon.cz/contract_display_64.html), [záznam fúze v Registru smluv](https://smlouvy.gov.cz/smlouva/soubor/2524730/Pojistn%C3%A1%20smlouva%20%C4%8D.%207721017257%20hosp.%20rizika%20-%20oprava.pdf); současný web města řadí Bertiny pod Slatinné lázně |
| Městská sportovní Třeboň, příspěvková organizace | 06457665 | příspěvková organizace | [oficiální zadávací dokumentace města](https://zakazky.mesto-trebon.cz/document_7130/9276dd4e4fd218ce189f5766c74d5031-zd_ee_nadlimit_pn_trebon_sign_2026-2028-pdf) |
| Městská knihovna Třeboň | 21551464 | příspěvková organizace | [oficiální přehled zadavatelů města](https://zakazky.mesto-trebon.cz/document_2843/bb5fa6615f9dbea324e76f37d9eb7d06-pr7_prehled-zadavatelu-pdf) |
| Základní škola Třeboň, Sokolská 296 | 60818174 | příspěvková organizace | [oficiální zadávací dokumentace města](https://zakazky.mesto-trebon.cz/document_7130/9276dd4e4fd218ce189f5766c74d5031-zd_ee_nadlimit_pn_trebon_sign_2026-2028-pdf) |
| Základní škola Třeboň, Na Sadech 375 | 60816872 | příspěvková organizace | [oficiální zadávací dokumentace města](https://zakazky.mesto-trebon.cz/document_7130/9276dd4e4fd218ce189f5766c74d5031-zd_ee_nadlimit_pn_trebon_sign_2026-2028-pdf) |
| 3. mateřská škola Třeboň, Jeronýmova 183 | 70989907 | příspěvková organizace | [oficiální zadávací dokumentace města](https://zakazky.mesto-trebon.cz/document_7130/9276dd4e4fd218ce189f5766c74d5031-zd_ee_nadlimit_pn_trebon_sign_2026-2028-pdf) |
| Mateřská škola Sluníčko, Třeboň | 63263777 | příspěvková organizace | [oficiální zadávací dokumentace města](https://zakazky.mesto-trebon.cz/document_7130/9276dd4e4fd218ce189f5766c74d5031-zd_ee_nadlimit_pn_trebon_sign_2026-2028-pdf) |

IČO a právní formu jednou ročně znovu ověřovat vůči ARES a aktuálnímu závěrečnému účtu. IČO je stabilní klíč, název nebo právní stav nikoli.

**Rozsah s nejistým nebo historickým vztahem:**

- E‑ZAK eviduje historický profil Bertiných lázní (IČO 60067837). Dokument zveřejněný v Registru smluv popisuje, že Slatinné lázně (IČO 25179896) převzaly jmění zanikající společnosti při fúzi s rozhodným dnem 1. 1. 2017. IČO 60067837 proto ponechat jen pro historické dohledání a nezahrnovat do počtu současných organizací. [Dokument o fúzi](https://smlouvy.gov.cz/smlouva/soubor/2524730/Pojistn%C3%A1%20smlouva%20%C4%8D.%207721017257%20hosp.%20rizika%20-%20oprava.pdf).
- Školní jídelna – CENTRUM Třeboň (IČO 71166599) se podle usnesení města sloučila se ZŠ Na Sadech od 1. 3. 2013. Do aktivní konfigurace ji nezařazovat. [Usnesení města](https://www.mesto-trebon.cz/text/uploads/news/id3488/U-65-12-12.-12..pdf).
- Informační a kulturní středisko města Třeboně (IČO 00365751) je historický zaniklý subjekt; dnešní městské informační centrum je součástí odboru města. Nezařazovat jako současnou samostatnou osobu. [Městský přehled IKS](https://www.mesto-trebon.cz/text/uploads/_mesto/rocenky/rocenka2010.pdf); [městská organizační struktura](https://www.mesto-trebon.cz/cz/mestsky-urad-trebon/odbor-kultury-a-cestovniho-ruchu/o-odboru-2.html).
- Domov pro seniory Třeboňsko (IČO 22032703) je příspěvková organizace Jihočeského kraje, nikoli města. [Zřizovací listina kraje](https://kraj-jihocesky.cz/ku_file/213964/0).
- Stavební bytové družstvo Města Třeboň 2000 (IČO 26019663) a Nadace Jihočeské cyklostezky (IČO 26080320) jsou vazby města, ne běžné městské organizace. Před rozšířením sledování je oddělit podle typu vztahu (vlastnictví, zřizovatelství, zakladatelství, členství) a rozhodnout, zda je uživatel chce zahrnout. [Závěrečný účet](https://www.mesto-trebon.cz/text/uploads/news/id11475/Navrh-zaverecneho-uctu-mesta-Trebone-za-rok-2021.pdf).

IČO v `config/subjekty.yaml` slouží pro vyhledání smluv napříč Registr smluv. Neznamená automaticky, že subjekt má vlastní profil zadavatele.

## E‑ZAK: veřejné zakázky

### Strojový export

Vyhláška č. 345/2023 Sb. předepisuje strukturovaný XML export na adrese:

```text
https://<adresa-profilu>/XMLdataVZ?od=DDMMRRRR&do=DDMMRRRR
```

Parametry `od` a `do` omezují období změn; jeden dotaz smí pokrývat nejvýše 366 dní. Export je GET a zahrnuje zakázky, u nichž v daném období došlo ke změně na profilu. Schéma XML/XSD stanovuje příloha vyhlášky. [§ 11 vyhlášky na e‑Sbírce](https://e-sbirka.gov.cz/sb/2023/345).

Příklad adresy pro profil města, kterou jsem živě ověřil níže:

```text
https://zakazky.mesto-trebon.cz/profile_display_2.html/XMLdataVZ?od=01112026&do=18112026
```

Živý výsledek kontroly jednotlivých profilů, prázdného období a `robots.txt` je uveden v následující části. Pro implementaci ještě zbývá validace XML proti XSD a porovnání výstupu s veřejnou stránkou E‑ZAK.

### Výsledek živého ověření exportu (18. 11. 2026)

Dotaz na změny v období 1.–18. 11. 2026 byl proveden přes uvedenou adresu pro všechny profily v konfiguraci. Ověřil jsem HTTP stav, Content-Type, XML parser, IČO u úspěšné odpovědi a počet vrácených uzlů zakázek. Jde o zakázky změněné v dotazovaném období, nikoli o celkový počet zakázek profilu.

| Profil | Výsledek |
|---|---|
| Město Třeboň (IČO 00247618) | HTTP 200, `text/xml; charset=UTF-8`, XML root `profil`, IČO odpovídá, 4 záznamy zakázek |
| Městská Vodohospodářská (IČO 28136853) | HTTP 200, `text/xml; charset=UTF-8`, IČO odpovídá, 0 záznamů v tomto období |
| Slatinné lázně (IČO 25179896) | HTTP 200, `text/xml; charset=UTF-8`, IČO odpovídá, 5 záznamů zakázek |
| Technické služby (profil 132) | HTTP 212, `text/html`; tělo odpovídá: „Zadavatel nemá vyplněn evidenční číslo profilu ve VVZ, není tudíž možné sestavit validní XML.“ |
| Bertiny lázně (profil 126, historický) | Stejná odpověď HTTP 212; společnost zanikla v důsledku fúze s rozhodným dnem 1. 1. 2017. |

Kontrolní dotaz na prázdné historické období pro profil města (1.–2. 1. 2000) vrátil HTTP 200 a validní prázdný XML dokument (`<profil>`, 0 zakázek). Obsah `https://zakazky.mesto-trebon.cz/robots.txt` vrátil HTTP 200, `text/plain`, prázdné tělo. XML bylo ověřeno jako dobře utvořené a se správným kořenovým elementem; validaci proti XSD přílohy vyhlášky jsem neprovedl.

**Doporučení:** XML použít pro město, MV a Slatinné lázně. U Technických služeb zůstat u HTML profilu, dokud zadavatel nedoplní evidenční číslo profilu ve VVZ nebo správce E‑ZAK nepotvrdí alternativní export. Historický profil Bertiných lázní držet jen kvůli starším záznamům; neplánovat jeho pravidelné sledování jako aktivního zadavatele. Kontrolovat, zda se stav profilu nebo jeho export v budoucnu nezmění.

### Fallback HTML

Profil města uvádí název, IČO a ID profilu VVZ `Z2019-003053`; stránkování přehledu používá parametr `page` (např. `?page=2`). Veřejná stránka obsahuje fázi, režim, datum zahájení a lhůtu pro nabídky; kontrolní vzorek je zadávací řízení [Sdružené služby dodávky elektrické energie pro období 2026–2028](https://zakazky.mesto-trebon.cz/profile_display_2.html?page=2). Detail zakázky doplňuje smlouvu, vybraného dodavatele a případnou skutečně uhrazenou cenu, pokud je zadavatel doplnil. [Profil města](https://zakazky.mesto-trebon.cz/profile_display_2.html).

**Doporučení:** XML export jako primární strukturovaný přísun, HTML detail zakázky jako kontrola a doplnění veřejných dokumentů. Propojení se smlouvami dělat přes ID smlouvy z Registru smluv nebo přes evidenční číslo zakázky, pokud je přímo doložené. Název zakázky sám nestačí.

## Registr smluv

### Formát a aktualizace

Oficiální otevřená data jsou měsíční XML dumpy v [adresáři Registru smluv](https://data.smlouvy.gov.cz/). Jméno dumpu je `dump_<YYYY>_<MM>.xml`, index je `index.xml`. Aktuální měsíc se přegenerovává denně od začátku měsíce; dokončení měsíce se označí v indexu. Dump obsahuje metadata verzí záznamů a odkazy/hash příloh, nikoli binární přílohy. Znepřístupnění nebo oprava může změnit i starší dumpy; databáze proto musí umět zpětnou synchronizaci a vyřazení neplatných/odvolaných záznamů. [Oficiální popis otevřených dat](https://smlouvy.gov.cz/stranka/otevrena-data).

### Kontrolní záznam

[Město Třeboň, záznam 40272565](https://smlouvy.gov.cz/smlouva/40272565) je kontrolní vzorek: stránka ukazuje **ID smlouvy 37878325**, **ID verze 40272565**, číslo verze 1, datum zveřejnění, smluvní strany, datum uzavření, hodnotu bez/včetně DPH a přílohy. Jiný novější záznam se stejným vzorem může mít v roli protistrany městskou organizaci. Pro záznam evidovat alespoň:
- `id_smlouvy` jako identifikátor dlouhodobého záznamu;
- `id_verze` jako identifikátor konkrétního zveřejnění/verze;
- `cislo_verze`, stav platnosti, datum zveřejnění a ID subjektů;
- vazbu na předchozí smlouvu/dodatek pouze tehdy, je-li explicitně přítomna v metadatech nebo textu dokumentu.

Registr udržuje historii verzí a dokumentace popisuje modifikace, přidávání příloh a vazby záznamů. Samotný název „Dodatek č. 1“ ale nestačí k automatickému spárování. [Technické řešení Registru](https://smlouvy.gov.cz/stranka/technicke-reseni), [změny rozhraní](https://smlouvy.gov.cz/stranka/popis-nasazenych-uprav).

**Doporučení:** pro první pilot stáhnout jeden dump XML, ověřit jeho XSD a najít v něm výše uvedený záznam. Pak teprve implementovat parser; při každém běhu porovnávat verze i jejich platnost, ne jen přidávat nová ID.

## Hlídač státu: text příloh smluv (OCR)

[API Hlídače státu](https://api.hlidacstatu.cz/scalar/v2#tag/smlouvy) (hlavička `Authorization: Token <token>`, token v GitHub Secret `HLIDAC_STATU_TOKEN`) přebírá registr smluv a přílohy převádí na text, i naskenované. Id záznamu = id verze z registru (`smlouvy.gov.cz/smlouva/<id>`). Endpointy pro smlouvy:
- `GET /api/v2/smlouvy/<id>` – detail: metadata registru + `Prilohy[]` s `PlainTextContent`, `Pages`, `PlainTextContentQuality`, `odkaz`, `hash`; u znepřístupněných smluv text „anonymizovano serverem“; klasifikace a vazby na politiky jen pro komerční licenci,
- `GET /api/v2/smlouvy/text/<id>` – jen texty příloh (pole řetězců),
- `GET /api/v2/smlouvy/hledat?dotaz=…&strana=…&razeni=…` – fulltext (syntaxe jako na webu, např. `ico:00247618`), stránky po 25, nejvýš 250 stran,
- `GET /api/v2/smlouvy/kategorie` – číselník klasifikace.

Použití (15. 12. 2026): `pipeline/zdroje/hlidac_statu.py` doplní úryvky do `raw/smlouvy/terminy.json` u příloh, kde PDF z registru nemá textovou vrstvu (k 15. 12. 2026 45 z 95 stažených smluv). Stav každého pokusu je u souboru v `ocr`. Z prostředí Clauda API nejde, stahuje běh v Actions. První běh 16. 12. 2026 (PR #373) tvar odpovědi potvrdil: 26 příloh, 9 jednostránkových s textem, 17 vícestránkových s textem **bez zalomení stran**. Úryvky z nich mají `strana: null` (stav `ok_bez_stran`) a citace odkazuje na detail smlouvy u Hlídače státu; web místo čísla strany píše, že jde o sken převedený na text (rozhodnutí Ondřeje 16. 12. 2026).

## WordPress trebonaci.cz: projekty ze strategického plánu

Veřejný endpoint [`/wp-json/trebonaci/v1/projekty`](https://trebonaci.cz/wp-json/trebonaci/v1/projekty) vrací JSON pole. Kontrolní vzorek měl `id: 400`, název aktivity, ID a název osy, opatření, `stav`, komentář a bodovou geometrii. Zaznamenané klíče ve vzorku: `id`, `aktivita`, `osa_id`, `osa_nazev`, `color`, `opatreni`, `stav`, `komentar`, `geometrie`, `geo_sirka`. Endpoint při čtení vracel celý seznam bez stránkování. Klíč `id` je interní ID WordPressu; karty musí používat vlastní stabilní ID a URL zdroje.

Jde o redakční evidenci navázanou na strategický plán a mapu. Záznam projektu v této evidenci nedokládá, že město projekt schválilo, financuje nebo právě realizuje. Význam stavů `Hotovo`, `Plánováno`, `Neřeší se`, `Neznámo` ověřit proti metodice mapy a aktuálnímu strategickému plánu. Použít jako podnět k propojení; rozhodnutí, peníze a průběh potvrzovat úředním zdrojem.

## WordPress trebonaci.cz: občanské podněty

Veřejný endpoint [`/wp-json/trebonaci/v1/podnety`](https://trebonaci.cz/wp-json/trebonaci/v1/podnety) vrací víc než údaje pro mapu: ve vzorcích obsahoval jména nebo přezdívky, celý text, přesné souřadnice, fotografie, komentáře a také interní údaje o předání městu, odboru a způsobu vyřízení. Tento endpoint proto **nepoužít jako veřejný datový feed** pro novou informační stránku.

Navržený oddělený veřejný výstup po redakční kontrole:
- stabilní ID podnětu;
- zobecněná poloha (např. bod zaokrouhlený na 3 desetinná místa, nebo územní oblast);
- kategorie;
- veřejný stav s vysvětlením, co znamená;
- redakčně upravené a anonymizované shrnutí;
- datum poslední redakční aktualizace.

Nevystavovat jméno, e-mail, původní nepročištěný text, diskusi, obrázky, přesné souřadnice, hlasování ani interní názvy odborů, předání městu a workflow. Souřadnice zaokrouhlené na 3 desetinná místa jsou pouze počáteční návrh; před zpřístupněním ověřit, že v kombinaci s textem nejde autora snadno určit. Redakční kontrola má přednost před automatickým přenosem.

## Monitor státní pokladny: rozvaha města (#456)

Státní zdroj účetního výkazu města. Katalog `https://monitor.statnipokladna.gov.cz/api/opendata/monitor`, datová sada `Rozvaha/RRRR_12_Data_CSUIS_ROZV` (stav k 31. 12.), soubor ZIP je v poli `distribuce`. Z celostátního souboru (kolem 6 000 až 18 000 účetních jednotek) se uloží jen řádky města (IČO 00247618, 152 řádků). Výtah `data/majetek.json` za roky 2021 až 2025 má aktiva celkem; stavby (účet 021, netto i brutto), pozemky (031) a nedokončený majetek (042); peníze na účtech (231, 236, 241, 244, 245) a dluh (281, 283, 289, 322, 326, 362, 451, 452, 453, 456, 457), vždy po účtech a se součtem. Jde o zůstatky k 31. 12., ne o rozpočet ani platby; s rozpočtem a smlouvami se nesčítají. Řádek, který výkaz neobsahuje, je `null`; nula je jen tam, kde ji výkaz sám uvádí. Výběr účtů určuje zadání #456. Účet 455 (položka D.II.4.) v něm není, a proto se do dluhu nepočítá, ačkoli měl k 31. 12. 2024 v rozvaze 50 732 880 Kč (k 31. 12. 2025 nulu); zda ho do dluhu zařadit, je věc zadání, ne kódu.

Spuštění: jednou ročně po zveřejnění prosincové rozvahy `python -m pipeline.zdroje.rozvaha` (nebo s rokem), pak `python -m pipeline.sestav`. Denní běh rozvahu nestahuje.

## Monitor státní pokladny: příjmy obcí (#461)

Státní výkaz FIN 2-12 M (plnění rozpočtu obcí, krajů a svazků), prosincový stav za roky 2021 až 2025: katalog `https://monitor.statnipokladna.gov.cz/api/opendata/monitor`, sada `FinM/RRRR_12_Data_CSUIS_FINM`. Adresy souborů jsou v `raw/vydaje_obci/manifest.json`. Výtah `raw/prijmy_obci/obce.json` má pro obce, jejichž příjmy tříd 1 až 3 za rok 2025 jsou aspoň 80 mil. Kč, skutečné příjmy v celých Kč po letech: daňové (třída 1), nedaňové (2), kapitálové (3), přijaté transfery (4), z toho zvlášť příjmy z pronájmu majetku (podseskupení 213, součást třídy 2) a převody mezi vlastními fondy (413, součást třídy 4). Transfery jsou dál rozdělené na neinvestiční (`transfery_bezne`, položky 41xx bez 413) a investiční (`transfery_kapitalove`, položky 42xx). Jde o skutečnost „od počátku roku“, ne o rozpočet. Pronájem je jen část třídy 2 a převody jen část třídy 4, proto se k třídám nepřičítají. Hranice 80 mil. Kč se počítá ze tříd 1 až 3, tedy bez přijatých transferů (dotací). Údaj, který výkaz neobsahuje, je `null`.

Obec je jednotka s druhem `04` v číselníku účetních jednotek (`CIS_UCJED.CSV`); kraje (03), dobrovolné svazky obcí (05) a regionální rady se vynechávají. Kontrola proti závěrečnému účtu: třídy 1 až 4 Třeboně za rok 2025 po odečtení převodů mezi vlastními fondy dávají 530 160 439,80 Kč. Spuštění: `python -m pipeline.zdroje.prijmy_obci` jednou ročně po uzávěrce roku, mimo denní běh.

## Závěrečný účet města: skutečný nájem Slatinných lázní za rok 2025 (#470)

Závěrečný účet města Třeboně za rok 2025, dokument A (stránka odboru: `…/prehled-hospodareni1/zaverecny-ucet-2025.html`). Skutečnost za rok 2025: pevná složka nájmu (do rozpočtu města) 90 160 823 Kč (strana 38) a pohyblivá složka (do Lázeňského investičního fondu) 32 765 205 Kč (strana 40). Pohyblivá složka zahrnuje doplatek za rok 2024 (8 765,21 tis. Kč) a zálohu na rok 2025 (24 000,00 tis. Kč), viz strana 27. Zvlášť jsou nájmy movitých věcí (lavičky) 7 986 Kč (strana 37). Účet neuvádí, zda jde o částky s DPH, nebo bez DPH. Nájem nebytových prostor Beseda (460 533 Kč) je na straně 38, ale účet ho nespojuje se Slatinnými lázněmi, proto není v přehledu. V uložených stranách je příjmení u „cizího vstupného“ začerněno. Částky a citace: `config/najem_lazni.yaml`, hlídá `tests/test_najem_lazni.py`.

## Co ještě ověřit v navazující implementační práci

1. Validovat XML exporty E‑ZAK proti XSD a ověřit, zda se problém s profilem Technických služeb dá vyřešit přes administrátora systému; právní identitu Bertiných lázní ještě křížově ověřit v ARES.
2. Stáhnout měsíční XML Registru smluv, ověřit XSD a nalézt kontrolní vzorek ID smlouvy 37878325 / verze 40272565.
3. Ověřit, zda lze u WordPress endpointů přidat omezený parametrický výstup a verzi schématu bez změny současných map.
4. Jednou ročně porovnat seznam IČO s aktuálním závěrečným účtem, zřizovacími listinami a ARES. Oddělovat městské právnické osoby, příspěvkové organizace, historické subjekty a partnerské organizace.
