# Hospodaření | Návrh datového rozhraní a podklad pro finanční odbor

Rozšířit existující ukazatele v DATOVY_MODEL.md. Radnice spravuje veřejné doklady a ověřené výpočty. Web přebírá datovanou verzi, odkazy na projekty a nejistoty. Celostátní srovnání má samostatný zdroj FIN a ČSÚ. Propojit přes IČO, rok, fázi a rozsah. Projekt a rozpočtový oddíl jsou odlišná třídění.

Každý údaj má stabilní ID, subjekt, období a datum platnosti, druh (schváleno, po změnách, skutečnost), částku v haléřích, měnu, DPH, fondy, konsolidaci, dokument, stranu, otisk, verzi metodiky a jistotu. Chybějící hodnota je null s důvodem. Změna navíc nese číslo opatření, stav před a po, změnu a vazbu na položku. Pro výpočet na osobu uvést kód obce, populaci a datum. Kontroly nad každým vydáním ověří jednotky, návaznost, součty a shodu typů. Při chybě zachovat poslední ověřený stav s datem a upozorněním.

## K ověření ve finančním odboru

[Rozpočet a přehled změn města](https://www.mesto-trebon.cz/cz/mestsky-urad-trebon/rozpocty.html), do 4. 11. 2026, bez fondů včetně rezervy. Schváleno 292 735 000 Kč. Po přičtení 29 řádků KV vychází 279 493 850 Kč. Poslední stavy položek v investice.json dávají 278 663 980 Kč. Rozdíl 829 870 Kč není doložená škoda ani částka k automatické opravě.

| Položka | Co doložit | Rozdíl v Kč |
|---|---|---:|
| Přístavba tělocvičen | Přechod mezi RO 28 a 57 z 60 mil. na 59 245 140, PDF s. 1 a 3 | 754 860 |
| Sportoviště | Úprava před RO 39 z 1,20 na 1,15 mil., rozpočet s. 14 a změny s. 2 | 50 000 |
| Majetek městské policie | Zatřídění KV v RO 33 oproti BV v rozpočtu s. 9 a pozdějších změnách | 25 000 |
| Rezerva | Přesnost mezi RO 30 a 34, s. 2 | 10 |

U každého řádku vyžádat veřejný doklad nebo potvrzení rozsahu a data. Odpověď zkontrolovat proti zdroji, zaznamenat důvod a zopakovat obě kontroly. Na měsíční poradě porovnat čerpání s upraveným plánem stejného období. U občanské verze uvádět zvlášť skutečnost, původní plán a změny.
