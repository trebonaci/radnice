# Automatika: architektura, běh a poruchy

Přesunuto beze změny z `AGENTS.md` (21. 12. 2026). Otevři, když měníš `.github/workflows/`, denní běh nebo hlásíš poruchu.

## Předávání poruch harnessu
- Harness znamená GitHub Actions, CI, pravidla agentů, oprávnění a automatické předávání práce mezi Codexem a Claudem. Když agent zjistí, že tato automatizace nefunguje, založí nebo doplní jedno issue přes formulář „Porucha harnessu“; uvede odkaz na běh/PR, dotčený commit, očekávané a skutečné chování, kroky k reprodukci a pouze očištěné logy. Nikdy nevkládá tokeny, hesla ani neveřejná data.
- Když poruchu zjistí Codex a její oprava patří Claudovi, přidá k issue štítek `agent:claude`. Tím se spustí `.github/workflows/claude.yml`; Claude má issue nejprve přečíst a podle něj opravit problém.
- Když poruchu zjistí Claude, zapíše ji do příslušného issue a připraví opravu v PR označeném `ke-kontrole`.
- Porucha harnessu, která vznikne při řešení běžného úkolu, se hlásí odděleně od obsahové změny; pokud lze bezpečně pokračovat, agent dokončí původní úkol a do incidentu uvede související PR.

## Architektura
Vše běží **nezávisle na počítači Ondřeje** – v GitHub Actions (rozhodnutí 18. 11. 2026). AI se přihlašuje tokenem předplatného uloženým v GitHub Secrets.

```
zdroje (web města, registr smluv, E-ZAK, trebonaci.cz)
   │  pipeline/zdroje/*      stažení + kontrola před zápisem (při chybě zůstanou poslední správná data)
   ▼
raw/   manifest (URL, datum, sha256, verze) + texty po stranách
   │  pipeline/zapisy.py     struktura bez AI (body, usnesení, hlasování)
   │  anotace/*.yaml         AI návrh s doslovnými citacemi
   │  pipeline/sestav.py     anonymizace + kontroly (citace, částky, osoby)
   ▼
data/*.json  ──►  PR  ──►  CI „Kontrola“ (+ posudek, není-li to čistý běh dat)  ──►  Sloučení
                                                               │
                                       „schváleno ke zveřejnění“ (Ondřej)
                                                               ▼
                                         WordPress na trebonaci.cz (Vedos)
```

Hotovo: jeden běh `pipeline/beh.py` se zámkem, kontrolou před zápisem a atomickým zápisem (#16, `python -m pipeline.beh`). Běh v Actions viz oddíl „Automatický běh“. Plánované kroky: štítky věcné relevance (#18), další zdroje (smlouvy, zakázky) jako moduly v `pipeline/zdroje/`.

## Agenti specialisté a jejich předávání (22. 12. 2026)
Proč: od 7. do 22. 12. 2026 se nesloučil žádný denní běh. PR čekaly na Codex, který na žádost automatu nereaguje, a po třech hodinách skončily se štítkem `potrebuje-cloveka`.

```
issue (agent:claude + obor)          denní běh dat
        │ fronta.yml                      │ beh.yml
        ▼                                 ▼
 agent podle oboru ──► PR ke-kontrole ◄── PR jen s daty ──► bez posudku
 claude.yml               │
                          ▼ slouceni.yml: CI zelená?
                   posudek.yml (kontrolor)
          bez P0/P1 │            │ P0/P1
                    ▼            ▼
                sloučení   oprava (2 kola) → rozhodčí → člověk
```

| Co se může zaseknout | Kdo a za jak dlouho to vyřeší |
|---|---|
| Agent úkol nedokončí | Fronta ho po 2 hodinách spustí znovu, po druhém pokusu předá člověku |
| Posudek nedoběhne | Sloučení ho po 75 minutách zadá znovu, třikrát |
| Agent a kontrolor se neshodnou | rozhodčí, teprve po něm člověk |
| Oprava nebo rozhodčí spadne | Sloučení po 2 hodinách zadá rozhodčího znovu, dvakrát, pak člověk |
| Vyčerpané předplatné Claude | úkoly i posudky počkají do obnovení (`ai-limit`), nepočítá se to jako pokus; **data na tom nezávisí** |
| GitHub sloučení odmítne | důvod jde do PR, dorovnání, po třetím odmítnutí člověk |
| PR neprojde Kontrolou | Sloučení ho dorovná s `main`, pak dvakrát zadá opravu, potom člověk |
| Štítek `agent:claude` při založení úkolu, který na něco čeká | `claude.yml` se před spuštěním modelu zeptá stejným kódem jako Fronta (`python -m pipeline.agenti smi`): čeká-li úkol na otevřené issue či PR nebo se nevejde do dvou souběžných, skončí bez modelu a bez zápisu pokusu, spustí ho Fronta; pokusy zapsané před zavřením závislosti se do `MAX_POKUSU` nepočítají |
| Úkol blokuje jiný úkol | agent napíše `Čeká na: #číslo`, Fronta ho po zavření toho druhého spustí znovu |
| PR je v konfliktu s `main` | `dorovnani.yml` vezme stažené zdroje z `main` a data sestaví znovu; jiný konflikt předá člověku |
| Zdroj dat nejde stáhnout | má vlastní časový limit, zůstanou poslední data, vznikne issue „Zdroj nedostupný“ |
| Sloučení jednoho PR způsobí konflikt v jiném | po každém automatickém sloučení hned běží další kolo Sloučení a Fronta; plánované běhy jsou jen pojistka, GitHub jich většinu vynechá |
| Denní běh selže nebo se nespustí | náhradní pokus odpoledne, Fronta ho opakuje po 30 hodinách bez úspěchu |
| Data stojí přes 72 hodin | issue „Data se neaktualizují“, po nápravě se zavře samo |
| Úkol nemá text zápisu | čeká ve frontě, dokud text není v `main` |

Rozhodování je v `pipeline/agenti.py` a `slouceni.yml`, obojí má testy (`tests/test_agenti.py`, `tests/slouceni_workflow.cjs`). Posudek platí jen pro konkrétní commit a jen od `github-actions[bot]`. Kontrolor nemá zápis do repozitáře a jeho skripty i role se berou z `main`.
PR měnící `.github/` nebo pravidla dál slučuje Ondřej nebo Claude v relaci na jeho pokyn.

## Automatický běh (#25)
Workflow `.github/workflows/beh.yml`: denně 05:17 UTC, náhradní pokus 14:47 UTC (přeskočí se, když dnešní běh uspěl) + `workflow_dispatch`:
1. `python -m pipeline.beh`; při chybě (kód 1/2) workflow skončí červeně a `pipeline.oznameni selhani` založí nebo doplní jedno otevřené issue „Běh selhal“ (`potrebuje-cloveka`); data se nemění.
2. Věcná změna = změna v `raw/texty` nebo `data/{jednani,usneseni,hlasovani}.json`. Jen `beh.json` / datum kontroly PR nezakládají. Při věcné změně běh spustí sestavení a testy, založí větev `claude/beh-<datum>` a otevře PR se štítkem `ke-kontrole`; starší otevřený PR z běhu zavře (větev zůstává) a nahradí (7. 12. 2026 – dřív čekající PR s konfliktem blokoval všechny další běhy); čekal-li starý PR na člověka z jiného důvodu než vypršení Codex review, nový převezme `potrebuje-cloveka`.
3. `pipeline.oznameni zapisy`: každý zápis v manifestu bez `anotace/<jednani_id>.yaml` dostane právě jedno issue „Nový zápis: …“ se štítkem `agent:claude` (klíč v těle, hledá se i mezi zavřenými). Agenta spustí Fronta, jakmile je text v `main`.
Nové zápisy bez anotace sestavení nezastaví (jsou jen v `raw/`), do `data/` se dostanou až s anotací.
Akce vytvořené `GITHUB_TOKEN` další workflow nespouští (kromě `workflow_dispatch`), proto (#34) agenty spouští Fronta přes `workflow_dispatch` (v `claude.yml` je bot `github-actions[bot]` povolen jen pro něj) a běh po založení PR spustí `ci.yml` na jeho větvi; `claude.yml` při přímém spuštění po dokončení spustí `ci.yml` na větvi svého PR. V nastavení repozitáře musí být povoleno „Allow GitHub Actions to create and approve pull requests“.

**Hotovo:** zadání a datový model (#4), pilot zápisů RM 4. 11. a ZM 2. 11. 2026 (#5), CI (#7), 25 zastupitelů (#11), ověření zdrojů a IČO (#14, `docs/ZDROJE.md`), AGENTS.md (#19), orchestrace (#13).

**Na řadě:** štítky věcné relevance (#18), AI nezávislá na poskytovateli (#20), nasazení běhu v GitHub Actions.

**Neověřeno / TODO:**
1. Ostrý běh `beh.yml` v Actions (stahování a `pdftotext` ověřeny z runneru Claude, samotné workflow ještě nespuštěno).
2. Tabulky rozpočtových opatření jsou v datech jen jako surový text.
3. Jméno nevolené osoby bez titulu, které není v `config/osoby.yaml`, kontrola nezachytí – nové zápisy vyžadují lidskou kontrolu.
4. Výstup do WordPressu (šablona stránky, JSON) zatím neexistuje.
