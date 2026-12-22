# Zadání: Přehled radnice Třeboň (pracovní název)

Verze 0.5 · 18. 11. 2026 · sjednoceno s Codexem (PR #1) a rozhodnutím Ondřeje

## 0. Rozhodnutí

| Téma | Rozhodnutí |
|---|---|
| Veřejný výstup | nová sekce na **trebonaci.cz** (WordPress, hosting Vedos). Repozitář `trebonaci/radnice` = zadání, metodika, data, kód. |
| Mapa podnětů | součást rozhraní jako samostatná vrstva vedle projektů. Pro přehled vznikne omezený veřejný výstup podnětů (poloha, kategorie, stav, upravený popis), současný endpoint se přímo nepoužije. Občanský návrh se odlišuje od projektu, který město připravuje. |
| Značka | otevřeně projekt Třeboňáků; nesmí působit jako oficiální web města |
| Základ | datový model; první veřejný výstup = datový přehled |
| První pracovní úloha | zpracování zápisů rady a zastupitelstva podle metodiky |
| Období | plošně se zpracovávají zápisy volebního období 2026–2030. Starší zápisy (až do 2012) se doplňují **jen výběrově**, když vysvětlují vývoj konkrétního projektu (např. předchozí rozhodnutí, změny ceny, termínů). Plošné zpětné zpracování se neplánuje. Výjimka (rozhodnutí 19. 11. 2026, #38): plošně i zápisy RM a ZM období 2022–2026 **od 1. 9. 2026** (konec období; rozhodnutí před volbami). |
| Subjekty | Město Třeboň, městské obchodní společnosti (Městská Vodohospodářská, Slatinné lázně, Technické služby, Třeboňské lesy a rybníky, Autokemp Třeboňský ráj) a příspěvkové organizace města. Bertiny lázně jsou od 1. 1. 2017 součástí SLT. Seznam IČO v `config/subjekty.yaml`. |
| Zakázky | profily E-ZAK města a společností (XML export, u Technických služeb HTML); historický profil Bertiných lázní jen pro starší záznamy |
| Hlasování | jmenovitě jen to, co je doložené zdrojem. Video se přepisuje, pokud se to ukáže nákladově výhodné; jinak se vychází ze zápisů ZM |
| Automatizace | až podle skutečné časové náročnosti ručního postupu; zatím žádný noční běh ani nový generátor webu |
| Merge vs. zveřejnění | merge do `main` = schválený pracovní stav; zveřejnění na webu je samostatný krok, který schvaluje Ondřej |
| Etapizace oken | námět v backlogu, ne slíbený výstup |

## 1. Cíl

Srozumitelně ukázat, co se na radnici v Třeboni děje:
- o čem rozhoduje rada a zastupitelstvo,
- jaké projekty a aktivity město připravuje, soutěží a realizuje (investice i měkké aktivity: sport, kultura, sociál, školství),
- kolik věci stojí a jak se cena vyvíjí,
- kde se věci dějí (mapa) a kdy (termínový plán).

Osou je **Strategický plán rozvoje města 2021–2030**. Každý projekt ukazuje, ke kterému opatření patří (nebo že k žádnému).

Signál navenek: autoři věcem rozumí a informují přesně. Správnost má přednost před rychlostí a rozsahem.

**Značka:** stránka nese značku Třeboňáků (tiráž, kontakt). Nepoužívá znak města a v patičce uvádí: „Nejde o web Města Třeboň. Data pocházejí z veřejných zdrojů uvedených u každého údaje.“

## 2. Rozsah

### Subjekty
| Subjekt | IČO | Smlouvy | Zakázky (E-ZAK) |
|---|---|---|---|
| Město Třeboň | 00247618 | ano | ano |
| Městská Vodohospodářská s.r.o. | 28136853 | ano | ano |
| Slatinné lázně Třeboň s.r.o. (vč. lázeňských domů Bertiny lázně a Aurora) | 25179896 | ano | ano |
| Technické služby Třeboň, s.r.o. | 62502735 | ano | ano (HTML) |
| Třeboňské lesy a rybníky s.r.o. | viz `config/subjekty.yaml` | ano | dle profilu |
| Autokemp Třeboňský ráj, s.r.o. | viz `config/subjekty.yaml` | ano | dle profilu |
| Městská sportovní Třeboň, p. o., školy a školky zřizované městem | viz `config/subjekty.yaml` | ano | dle profilu |
| Bertiny lázně Třeboň s. r. o. – **zaniklá** fúzí se SLT k 1. 1. 2017 | 60067837 | jen historické smlouvy | historický profil |

Výčet vychází ze stránek města (městské organizace, základní a mateřské školy) a ověření v PR #14.

Seznam subjektů žije v jednom konfiguračním souboru (`config/subjekty.yaml`); přidání IČO nesmí vyžadovat změnu kódu.

### Zdroje
| Zdroj | Od kdy | Poznámka |
|---|---|---|
| Zápisy ZM a rady (web města) | ověřit pro každé období | starší PDF pravděpodobně skeny → OCR |
| Registr smluv | 7/2016 | smlouvy nad 50 000 Kč bez DPH |
| Profil zadavatele E-ZAK | ověřit | na stránce profilu není vidět XML export; ověřit export dle vyhl. 345/2023 Sb., jinak HTML |
| Otevřená data ISVZ | 2/2024 (nová) | doplněk pro zakázky ve Věstníku |
| Hlídač státu API | 2016 | křížová kontrola registru smluv |
| Monitor státní pokladny | 2010 | už zpracováno v dashboardu rozpočtů |
| trebonaci.cz REST: `/podnety`, `/projekty` | živě | mapa podnětů a 128 položek Strategického plánu; ověřit dostupnost a strukturu |

Mezery se na webu uvádějí výslovně, nedoplňují se odhadem.

## 3. Sekce veřejné stránky

1. **Datový přehled** (první výstup): kolik jednání, usnesení, smluv a zakázek, podle oblastí a subjektů, s odkazem na zdroje.
2. **Rozhodnutí**: témata z jednání rady a ZM, kategorie, výsledek, datum, odkaz na místo v zápisu.
3. **Projekty a aktivity**: projektové karty (kap. 5).
4. **Zakázky a smlouvy**.
5. **Mapa**: projekty, pozemkové záležitosti a podněty občanů na jedné mapě.
6. **Metodika** a **Opravy**.

## 4. Pravidla obsahu (závazná)

1. **Každý údaj má zdroj**: odkaz, datum, u PDF strana nebo bod.
2. **Úrovně jistoty**, viditelně označené: *doloženo* / *naše propojení* / *nevíme*.
3. **Částky se nesčítají napříč druhy**: odhad, schválený a upravený rozpočet, předpokládaná hodnota, vysoutěžená cena, smluvní cena, dodatky, zaplaceno, dotace (přislíbená/přijatá). Vždy s DPH / bez DPH / neuvedeno.
4. **AI nepočítá čísla.** Opisuje je s citací; výpočty dělá testovaný kód.
5. **Kontrola AI výstupů**: model A navrhne s citací → skript ověří doslovnou shodu citace se zdrojem → model B (jiný výrobce) nezávisle posoudí → Ondřej schválí zveřejnění. AI výstupy jsou označené.
6. **Osobní údaje**: fyzické osoby anonymizovat. Volení zástupci jménem, úředníci funkcí. Výjimka (rozhodnutí 20. 11. 2026, #93): podnikající fyzická osoba (s IČO), která je dodavatelem města (příjemce plnění ve smlouvě v registru, vítěz zakázky v E-ZAK), se uvádí jménem tak, jak je ve zdroji – bez IČO a adresy. Má být vidět, kdo akci projektoval, dozoroval a co dodal. Ostatní fyzické osoby (nájemci, dárci, osoby bez IČO) zůstávají anonymní. Totéž platí pro podněty z mapy (bez jmen a kontaktů podatelů).
7. **Interní zdroje** (GINIS, neveřejné podklady) se do repozitáře ani do AI nástrojů nevkládají; nejvýš slouží k ručnímu ověření. Zveřejňuje se jen to, co je veřejně dostupné nebo zákonně zveřejnitelné.
8. **Neutrální jazyk** v datových sekcích; hodnocení jen v podepsaných analýzách.
9. **Anotace usnesení rady a zastupitelstva** (nové i upravované; rozhodnutí z #343): piš pro člověka, který zápis nečetl. Hned v první větě řekni, kdo co skutečně rozhodl. Ve druhé doplň, koho se to týká, od kdy nebo co má čtenář udělat, pokud to lze doložit. Obvykle stačí jedna až dvě krátké věty. Používej běžná slova a činný rod; zkratky a úřední obraty rozepiš nebo vynech, pokud nejsou pro význam důležité. Zachovej druh rozhodnutí a důležité podmínky, termíny a částky: „vzala na vědomí“ není „schválila“, „schválila záměr“ není „prodala“. Pokud praktický dopad ze zdrojů neplyne, neodhaduj ho. Uveď odkaz na originální zápis a u praktických informací ověřený přímý odkaz na příslušný podklad, pokud existuje. Doslovná citace zůstává oddělená od parafráze, anonymizace beze změny. Kontrolní otázka: *Pochopí člověk bez znalosti radnice po prvním přečtení, co se skutečně rozhodlo? Sedí shrnutí i jeho důsledky se zdrojem?* Příklady a technické mezní hodnoty: `docs/ANOTACE.md`. Toto je jediný závazný zdroj pravidla, ostatní soubory na něj jen odkazují.

## 5. Projektová karta

Seznam: stav, název, oblast, opatření SPRM, jedno klíčové číslo s druhem částky, poslední událost.

Detail: popis · časová osa (záměr → rozhodnutí → soutěž → smlouva → realizace → dodatky → dokončení) · peníze podle druhů · navázaná usnesení a hlasování · zakázky a smlouvy · související podněty z mapy · mapa · plán vs. skutečnost.

Projekty v přípravě zadává Ondřej ručně. Výchozí seznam = položky SPRM z endpointu `/projekty`.

## 6. Architektura (verze 1)

```
repozitář trebonaci/radnice              trebonaci.cz (WordPress, Vedos)
───────────────────────────              ───────────────────────────────
zdroje → ruční/poloautomatické    JSON   šablona stránky v trebonaci-theme
zpracování → data/*.json  ───────────▶   čte JSON a vykreslí přehled
                    ▲                          │
                    └──── /podnety, /projekty ─┘  (REST z WordPressu)
```

- **Zpracování** běží lokálně nebo v Claude/Codex nad repozitářem; skripty v Pythonu, výsledky v `data/`.
- **Publikace**: schválené JSON soubory se nahrají na Vedos (FTP, jako dnes šablona) a vykreslí je nová šablona stránky v `trebonaci-theme`. Mapa podnětů i přehled jsou ve stejném WordPressu, takže propojení podnět ↔ projekt je jen vazba ID.
- **Cache**: data načítat v prohlížeči z JSON souboru (nezávisle na WP Super Cache), nebo po každém nahrání cache vyprázdnit.
- **Automatizace** (GitHub Actions, nasazení přes FTPS, noční aktualizace) se přidá až po vyhodnocení ručního postupu.
- Před prvním kódem ověřit: současnou šablonu (`Trebonaci-web`), živou dostupnost a strukturu `/podnety` a `/projekty`.

## 7. Hlasování

- Zdrojem jsou zápisy ZM. Zveřejňuje se jen jmenovité hlasování, které zápis přímo obsahuje.
- Přepis videa: ověřit náklady na hodinu záznamu a přínos (průběh diskuse, případně jmenovité hlasování). Přepisovat, pokud je to nákladově výhodné.
- Systémově: navrhnout městu zveřejňování usnesení a jmenovitých hlasování jako otevřených dat.

## 8. Spolupráce Claude ↔ Codex

- Repozitář je jediný zdroj pravdy. `AGENTS.md` (Codex) a `CLAUDE.md` (Claude) mají stejná pravidla.
- Postup práce se zdroji: `METODIKA.md`; opakovatelné prompty pro analytika a kontrolora: `PROMPTY.md`.
- Úkoly = GitHub issues; každá změna přes PR; kdo napsal, ten nereviewuje; merguje Ondřej.
- **Merge ≠ zveřejnění.** Zveřejnění je samostatný krok s výslovným souhlasem Ondřeje (komentář „schváleno ke zveřejnění“ v PR nebo issue). Pro radnice.trebonaci.cz (rozhodnutí 22. 11. 2026): Ondřej schvaluje vzhled a typy obsahu, denní data z ověřené pipeline se pak zveřejňují automaticky.
- Dělba se určuje u každého issue; výchozí: Claude zpracování a kód, Codex kontrola faktů a review.

## 9. Fáze

| Fáze | Obsah | Hotovo, když |
|---|---|---|
| 0 | Zadání, datový model, ověření šablony a endpointů | sjednoceno, endpointy popsané v `docs/ZDROJE.md` |
| 1 | Metodika zpracování zápisu na **jednom** nejnovějším zápisu rady a ustavujícím ZM | usnesení v `data/` podle modelu, ověřené citace, změřený čas |
| 2 | Všechny zápisy 2026–2030 + smlouvy a zakázky všech subjektů | data kompletní pro období |
| 3 | **Datový přehled** na trebonaci.cz (první veřejný výstup) | schváleno Ondřejem a zveřejněno |
| 4 | Projektové karty: SPRM + ruční projekty + vazby + podněty | 10 pilotních karet |
| 5 | Výběrové doplnění starších zápisů k projektovým kartám | u každé pilotní karty jsou dohledána klíčová starší rozhodnutí, na která navazuje |
| 6 | Mapy, termínové plány, automatizace podle potřeby | |

Backlog námětů: analýza etapizace oken, přepis videa ZM.

## 10. Otevřené otázky

1. Název a URL sekce na trebonaci.cz.
2. Kompletní seznam městských organizací a IČO (první zdrojový úkol).
3. Zda zápisy ZM obsahují jmenovité hlasování a od kterého roku.
