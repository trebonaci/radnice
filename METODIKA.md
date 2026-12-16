# Metodika práce se zdroji

## Pořadí zdrojů

1. Původní dokument města, registru, E-ZAK nebo poskytovatele dat.
2. Oficiální metodika či otevřená data stejného poskytovatele.
3. Sekundární přehled pro orientaci a kontrolu úplnosti.
4. Redakční shrnutí, které samo není primárním zdrojem tvrzení.

Dataobce.cz a Statistiku.cz mohou pomoci najít kontext. Veřejný výstup má přednostně odkazovat na původní zdroj, například ČSÚ, Monitor státní pokladny, Registr smluv, E-ZAK nebo dokument města.

## Postup při zpracování zápisu

### 1. Evidence

Zaznamenat orgán, číslo a datum jednání, datum zveřejnění, URL a datum kontroly. Ověřit, zda jde o úplný zápis, usnesení nebo přílohu. Poznamenat, zda je PDF textové nebo skenované/OCR a zda něco chybí.

### 2. Návrh témat

Analytik připraví pro každé téma:
- krátký neutrální název;
- přesnou citaci a číslo strany/bodu;
- co bylo předloženo;
- co orgán skutečně rozhodl;
- praktický význam, pokud ho lze doložit;
- částky a termíny přesně podle zdroje;
- případnou vazbu na projekt jako návrh k ověření;
- nejasnosti a omezení.

Nedoplňovat důvody, výsledek hlasování, odpovědnost, částku ani další krok, který zdroj neuvádí.

### 3. Nezávislá kontrola

Druhý kontrolor porovná každé tvrzení s originálem, nikoli pouze se shrnutím prvního modelu. Ověří citaci i její kontext, typ rozhodnutí, data, čísla, DPH, termíny, jména a vazby na projekty. U skenů kontroluje obraz stránky, ne pouze OCR.

Citace musí mít URL a přesný lokátor. Automatické ověření textového úryvku může pomoct, ale nenahrazuje kontrolu kontextu ani OCR originálu.

Před nezávislou kontrolou se spouští automatická kontrola (`python -m pipeline.sestav`): každá citace musí doslova existovat ve zdroji, každá částka se musí vyskytovat ve své citaci a anonymizované údaje nesmí být v citacích. Záznamy, které neprojdou, zůstávají ve stavu `navrh`.

### 4. Redakční výběr a schválení

Ondřej vybírá témata, která mají informační hodnotu, a doplňuje místní kontext. Modely nepřisuzují motivace ani nevydávají svůj výběr za úřední důležitost. Ondřej schvaluje text před zveřejněním.

### 5. Opravy

U opravy zaznamenat datum, změněný údaj a zdroj opravy. Podnět čtenáře nejprve prověřit; neměnit obsah bez ověření.

## Jistota a stav ověření

- **Doloženo:** primární zdroj výslovně potvrzuje tvrzení.
- **Naše propojení:** vazba mezi dvěma dokumenty je redakčně odvozena a musí být tak označena.
- **Nevíme:** zdroj chybí, je neúplný nebo tvrzení neumožňuje ověřit.

Tyto značky nejsou pravděpodobností a nejsou automatickým povolením k publikaci.

## Částky a časové údaje

- U částky uvést typ, období a základ DPH, jsou-li k dispozici.
- Rozlišit odhad, předpokládanou hodnotu zakázky, vysoutěženou cenu, cenu smlouvy, dodatky, rozpočet, dotaci a skutečný výdaj.
- U časového údaje rozlišit plánovaný, smluvní a skutečný termín.
- Dokončení stavby a uzavření smlouvy v E-ZAK jsou dvě různé události (připomínka Ondřeje 16. 12. 2026). Ukončení plnění se v E-ZAK zapisuje až po zaplacení konečné faktury (fakturace po předání, splatnost obvykle 30 dnů) a na zveřejnění má město podle zákona o zadávání veřejných zakázek další 3 měsíce. Datum z E-ZAK proto nepoužíváme jako den dokončení ani k hodnocení, zda stavba stihla termín. Do 155 dnů od smluvního termínu (`LHUTA_UZAVRENI` v `web/site/sablona.html`) se chybějící zápis v E-ZAK nevykládá jako skluz: stavba má stav „Čeká na uzavření smlouvy“ a mezi „Akce po termínu“ se nedostane. Teprve potom ji web opatrně uvede jako po termínu bez uzavření, s poznámkou, že důvod z veřejných dat nepoznáme. Den předání stavby je v interním zápisu a nevymýšlíme ho; pokud ho město zveřejní, zapíše se do YAML karty jako `dokonceni` s dokladem.
- Výpočty dělat reprodukovatelným postupem a uchovat vstupní hodnoty; jazykový model nemá být kalkulačkou.
- Neúplné nebo nesrovnatelné hodnoty nesčítat.

## Osobní údaje a hlasování

Jména volených zástupců uvádět jen v souvislosti s doloženou veřejnou rolí. Jmenovité hlasování zveřejnit pouze, pokud je přímo doložené. Nezveřejňovat zbytečné osobní či citlivé údaje jiných fyzických osob z příloh. Členy komisí neuvádět; podnikatele (fyzické osoby) anonymizovat vždy, i když je zdroj neanonymizoval. Body bez usnesení (Různé) ukazovat v detailu bez jmen občanů.

Neveřejné interní podklady a přístupy do interních systémů neukládat do repozitáře ani nepředávat modelům. Zpracovávat pouze veřejné dokumenty nebo podklady, jejichž použití je výslovně schválené.

## Zveřejňování s pomocí AI

AI může pomoci s OCR, tříděním a návrhem shrnutí. Každé publikované tvrzení musí projít kontrolou podle této metodiky a lidským schválením. Metodika na webu vysvětlí použití AI; samotná jistota modelu nikdy nenahrazuje důkaz ve zdroji.
