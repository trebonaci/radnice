# Jednodušší Radnice: tři pohledy místo deseti

Návrh ke schválení, 22. 12. 2026. Souvisí s #361 a PR #362. Klikací ukázka se skutečnými daty je v návrhu webu, patička → Otevřená radnice (`trebonaci/web`, `docs/navrhy/2026-12-21/web.html#radnice`).

## Co je špatně
Měřeno na sestavení z `main` 22. 12. 2026.

| Pohled | Projektů | Co opakuje |
|---|---|---|
| Co se děje `/` | 0 | rozcestník na všechny ostatní a tři různé filtry |
| Investice a opravy `/investice` | 67 | celý seznam, stavby jsou i v harmonogramu |
| Projekty `/projekty` | 37 a další v rozbalovacích seznamech | stejné projekty na časové ose |
| Připravované `/pripravovane` | 30 | část předchozích dvou a náměty SPRM |
| Dokončené `/dokoncene` | 29 | část předchozích dvou |
| Mapa `/mapa` | tytéž projekty na mapě | |
| Místa a služby `/mista` | 7 | rozhodnutí z Usnesení |
| Usnesení, Rozpočet, V číslech | 0, 4, 0 | souhrny stejných dat |

- Každý ze 73 projektů je nejméně ve dvou seznamech, 31 ve třech až pěti.
- „Investice“ a „Projekty“ pro čtenáře znamenají totéž.
- Šest položek v menu a čtyři další v patičce, každá má vlastní souhrnná čísla a filtry.

## Návrh
| Nový pohled | Odpovídá na | Nahrazuje |
|---|---|---|
| **Rozhodnutí** `/` | Co se rozhodlo a změnilo? | Co se děje, Usnesení, Místa a služby |
| **Projekty** `/projekty` | Co se staví, připravuje a je hotové? | Investice, Projekty, Připravované, Dokončené, Mapa |
| **Peníze** `/penize` | Kolik to stojí a co zdražilo? | Rozpočet, V číslech, blok dodatků z Investic |

- Projekty mají jeden seznam, jedno hledání, filtr stavu a oblasti a přepínač seznam / mapa. Výchozí řazení: v realizaci, připravuje se, hotovo.
- Časová osa a skladba ceny zůstávají jen na kartě projektu.
- Náměty SPRM z Radnice odejdou. Plán vykládá web Třeboňáků, Radnice drží fakta.
- Vzhled stejný jako nový web: Inter, bílá plocha, bez barevných rámečků okruhů.

## Adresy
Karty `/<id>` a `/priprava-<id>` se nemění. `/investice`, `/pripravovane`, `/dokoncene` a `/mapa` vedou na `/projekty` s nastaveným filtrem nebo mapou, `/usneseni` a `/mista` na `/`, `/rozpocet` a `/cisla` na `/penize`. Soubory `/data/*.json` zůstávají, čte je web Třeboňáků.

## Postup
1. Schválit návrh. 2. Projekty a přesměrování. 3. Peníze. 4. Rozhodnutí. 5. Smazat nepoužité funkce v `web/site/sablona.html` (dnes 1 696 řádků).
Každý krok je samostatné PR. Web se změní až posunem větve `verejne` po „schváleno ke zveřejnění“. Datová část (`pipeline/`) se nemění.

**Hotovo, když:** projekt najdu z úvodu na dvě klepnutí a žádný projekt není ve dvou seznamech.
