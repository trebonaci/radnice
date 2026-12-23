# Jednodušší Radnice: tři pohledy místo deseti

Návrh 22. 12. 2026, revize a zadání agentům 23. 12. 2026 (Ondřej: „je tam moc duplicit, udělej revizi a pusť na to agenty“). Souvisí s #361 a PR #362. Klikací ukázka se skutečnými daty je v návrhu webu, patička → Otevřená radnice (`trebonaci/web`, `docs/navrhy/2026-12-21/web.html#radnice`).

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
- Všech 27 změn na stránce Místa a služby jsou usnesení, která jsou zároveň v Usneseních i v Co se děje. Tentýž text je tedy na třech stránkách.
- Z 335 usnesení má 284 vlastní zprávu v Co se děje a dalších 27 tam nahrazují zprávy o změnách (celkem nejméně 311). Chybí nejvýš 24; čím jsou, zatím neověřeno.
- Stejná kostra (šest okruhů, dvě položky, „Zobrazit další“) se opakuje na čtyřech stránkách: Co se děje, Investice, Usnesení, Místa a služby.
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

### Rozhodnutí podrobně
- Jeden seznam od nejnovějšího. Každé usnesení je v něm právě jednou.
- Věta „co to mění pro lidi“ je součást položky usnesení, ne samostatná zpráva.
- Jedno hledání a tři filtry: druh (rozhodnutí, smlouvy a zakázky, rozpočet), oblast, přepínač „jen co mění něco pro lidi“.
- Procedurální usnesení (program, ověřovatelé, komise) jsou skrytá, zobrazí je přepínač. Hledání je najde vždy.
- Místo má jednu stránku `/misto-<id>`: popis, rozhodnutí o něm a projekty v něm. Vede na ni odkaz z rozhodnutí, projektu a mapy. Samostatný seznam míst zaniká.
- Souhrnné dlaždice s počty a rozcestník „Další přehledy“ zanikají.

## Adresy
Karty `/<id>` a `/priprava-<id>` se nemění. `/investice`, `/pripravovane`, `/dokoncene` a `/mapa` vedou na `/projekty` s nastaveným filtrem nebo mapou, `/usneseni` a `/mista` na `/`, `/rozpocet` a `/cisla` na `/penize`. Soubory `/data/*.json` zůstávají, čte je web Třeboňáků.

Odkazy na jednotlivá usnesení (`/rm-…`, `/zm-…`), místa (`/misto-…`) a dodavatele (`/dodavatel/…`) fungují dál. Okruh v adrese (`/usneseni/skoly`) se převede na filtr oblasti.

## Postup
1. Rozhodnutí. 2. Projekty. 3. Peníze. 4. Texty. 5. Vzhled a menu. 6. Úklid nepoužitého kódu a test proti návratu duplicit.
Všechny kroky mění `web/site/sablona.html`, jdou proto po sobě, každý jako samostatné PR. Web se změní až posunem větve `verejne` po „schváleno ke zveřejnění“. Datová část (`pipeline/`) a soubory `/data/*.json` se nemění.

**Hotovo, když:** projekt najdu z úvodu na dvě klepnutí, žádný projekt není ve dvou seznamech a žádné usnesení na dvou stránkách.
