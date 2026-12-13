# Spolupráce mezi projekty

## Co má každý znát při zahájení práce

Třeboňáci vysvětlují dění v Třeboni, sbírají podněty a publikují vlastní podepsané názory. Občan má poznat, kdo mluví, co se stalo, kdy, koho se to týká a kde je doklad. Projekt má vlastní identitu. Odkaz na oficiální výstup města patří k údaji.

| Oblast | Kde se udržuje | Autorita pro další práci |
|---|---|---|
| Web, redakce, odkazy, rozpočtové srovnání | [web](https://github.com/trebonaci/web) | `AGENTS.md`, `docs/STRUKTURA-2026-11.md`, `docs/NASAZENI-TEST.md`, aktuální šablona. Menu a obsah jsou ve WordPressu. |
| Podněty, priority a strategický plán města | web, plugin `trebonaci-obcane` | Jeden katalog projektů. Radnice odebírá veřejný výstup. Nápad, připravovaný projekt a rozhodnutí mají různé stavy. U podnětů respektovat platná omezení fáze 1. |
| Doklady a výpočty Radnice | [radnice](https://github.com/trebonaci/radnice) | `ZADANI.md` kap. 4, `DATOVY_MODEL.md`, `METODIKA.md`, `PROMPTY.md`, `docs/ANOTACE.md`, `AGENTS.md`, `SECURITY.md`. Claude zde již používá odkaz na AGENTS. |
| Rozpočty všech obcí | web, `rozpocty-obci/` | Dnes jsou zde výstupy a aplikace. Dohledat původní generátor, vlastníka, verzi a zdrojové výběry. Do té doby nelze zaručit nové sestavení z dat Ministerstva financí. |

1. **STAV.md** má zůstat na jednu obrazovku. Uvést účel, aktivní úkoly, poslední doložená rozhodnutí a pro každou aplikaci ověřený stav kódu, testu, produkce a zdrojů s datem. Za změnu odpovídá autor příslušného úkolu. Správnost ověří druhý agent.
2. **Rozhodnutí** vést v `docs/spoluprace/rozhodnuti/`. Jedno rozhodnutí má datum, vlastníka, stav návrh / přijato / nahrazeno, důvod, důsledky pro oba projekty, odkaz na výslovný pokyn a případně nahrazované rozhodnutí. Starý záznam zůstane dohledatelný. Při rozporu označit, co je třeba rozhodnout.
3. **Ukazatele** rozšířit v existujícím datovém modelu o verzované definice. Každý ukazatel má stabilní ID, název pro čtenáře, vzorec, jednotku, druh částky, čas, rozsah, fondy, konsolidaci, DPH, zdroj, doklad, kód a test. Pro srovnání navíc definovat jmenovatel, vyloučení a jejich důvody. Web čte shodnou verzi definice.
4. **Práce** zůstává v Issues, kontrola v PR a přesná změna v Gitu. Do paměti stačí odkaz a důsledek. Pro zásah do obou repozitářů použít dvě provázané úlohy s jedním odpovědným člověkem a pořadím vydání. Nejprve kompatibilní data, potom jejich čtenář.
5. **Přístup** se ověřuje pro každou relaci. Má-li ChatGPT nebo jiný nástroj přístup jen k jednomu repozitáři, použít datovaný výtah STAV a potřebnou definici s revizí. Při změně revize výtah obnovit. Bez přístupu uvést, co chybí. Nepředpokládat sdílení historie chatů, lokálního disku ani oprávnění mezi nástroji.

## Jak od zadání dojít ke zveřejnění

| Kdo | Odpovědnost | Co předává |
|---|---|---|
| Ondřej | Rozsah, priority, sporné výklady, vzhled a zveřejnění | Rozhodnutí s rozsahem a odkazem na konkrétní verzi |
| ChatGPT | Zformuluje otázku občana, kritéria hotové práce, redakční návrh a přehled otevřených rozhodnutí | Krátké zadání, použité veřejné zdroje, otázky a návrh textu |
| Claude | Výchozí autor v Radnici. Zpracuje zdroje, implementaci a testy, navrhne citace. Při autorství Codexu přebírá nezávislou kontrolu. | Jedno issue, větev, PR, doklady, postup ověření |
| Codex | Nezávisle zkontroluje zdroj, výpočty, hraniční stavy, mobil a konkrétní revizi. Může být autorem po dohodě. | Reprodukce, závažnost, výsledky testů a zbývající nejistota |
| Finanční odbor nebo věcný garant | Pokud má být podklad využit městem, ověří definice a nejasné vazby ve svém prostředí. | Potvrzení s odkazem na veřejný doklad nebo označená nejasnost |

ChatGPT a Codex jsou nástroje stejného výrobce. U výstupu AI požadujícího nezávislé ověření výrobcem zapojit Claude proti OpenAI nebo naopak. Strojově ověřit doslovnou citaci, kontrolor zvlášť posoudí význam a kontext. Částky počítá ověřený kód. Výstup označit podle datového modelu. Do paměti patří pouze veřejné podklady a provozní metadata bez osobních údajů, tajných hodnot a interních materiálů města.

V Radnici zachovat dvě kola oprav, kontrolu poslední revize, oddělené drobné nálezy a eskalaci podle AGENTS. U běžné změny z větve Claude platí podmínky automatického sloučení včetně CI a kontroly Codexu. Výjimka u čistě strojových denních dat nezahrnuje nové AI anotace. U PR od Codexu nebo u webu výslovně určit kontrolora a způsob sloučení, současná automatizace Radnice není univerzální. Nezavádět druhého koordinátora review.

**Vydání.** Web má samostatný krok na větev test a ruční produkční nasazení po souhlasu Ondřeje. Radnice kombinuje schválenou šablonu z větve verejne s denními daty z main. Nový typ údajů nebo vzhled vyžaduje souhlas. Schválení zapsat s rozsahem a po vydání doplnit skutečně ověřenou URL, čas a verzi dat.

## Šablona předání práce

```text
Datum, autor, kontrolor, repozitář a issue
Co potřebuje uživatel zjistit
Rozsah a cílové publikum
Výchozí revize, verze dat, stav produkce
Ověřené skutečnosti a přímé citace s umístěním
Co je naše propojení a co nevíme
Výsledky kontrol a způsob zopakování
Rozhodnutí, kdo je přijal a odkaz
Příští krok, vlastník a podmínka dokončení
Stav schválení a stav skutečného zveřejnění
```

**Pilotní předání pro web #6.** Otázka občana zní „Kolik město doplatilo na odpady v roce 2010 na jednoho obyvatele?“ Ověřené vstupy jsou 9 701 260 Kč běžných výdajů a 6 330 770 Kč příjmů podle dat webu. ČSÚ uvádí 8 709 obyvatel k 1. 1. 2010. Kontrolní výsledek je 387 Kč, web ukazuje 408 Kč. Autor dohledá generátor a připraví roční počty obyvatel. Kontrolor ověří všech 16 let, nedostupnou populaci, filtry a zachování záporných hodnot. Historický výsledek nelze bezpečně odvozovat zpětně ze zaokrouhlených částek na osobu. Stav je návrh k řešení, bez schválení vydání.
