# Automatika: architektura, běh a poruchy

Přesunuto beze změny z `AGENTS.md` (21. 12. 2026). Otevři, když měníš `.github/workflows/`, denní běh nebo hlásíš poruchu.

## Předávání poruch harnessu
- Harness znamená GitHub Actions, CI, pravidla agentů, oprávnění a automatické předávání práce mezi Codexem a Claudem. Když agent zjistí, že tato automatizace nefunguje, založí nebo doplní jedno issue přes formulář „Porucha harnessu“; uvede odkaz na běh/PR, dotčený commit, očekávané a skutečné chování, kroky k reprodukci a pouze očištěné logy. Nikdy nevkládá tokeny, hesla ani neveřejná data.
- Když poruchu zjistí Codex a její oprava patří Claudovi, přidá k issue štítek `agent:claude`. Tím se spustí `.github/workflows/claude.yml`; Claude má issue nejprve přečíst a podle něj opravit problém.
- Když poruchu zjistí Claude, zapíše ji do příslušného issue a připraví opravu v PR označeném `ke-kontrole`. Jediným koordinátorem žádostí o Codex review je `.github/workflows/slouceni.yml`: po ověření CI přepne PR na „draft“ a zpět na „ready for review“; tím se předchází souběhu více workflow. Codexovy připomínky spouštějí opravu Claudem; každý nový commit se vrací do stejné fronty kontroly.
- Žádosti o review se evidují pro konkrétní SHA, aby se neopakovaly; `.github/workflows/slouceni.yml` používá stejnou značku. Pro nové žádosti je jediným tříhodinovým hlídačem `.github/workflows/codex-review-watchdog.yml`. Pokud Codex do 3 hodin nezkontroluje aktuální commit, `.github/workflows/codex-review-watchdog.yml` přidá `potrebuje-cloveka` a předá PR Ondřejovi. Smyčka oprav zůstává omezená na dvě kola.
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
data/*.json  ──►  PR  ──►  CI „Kontrola“ + Codex review  ──►  merge (Ondřej / Claude v relaci)
                                                               │
                                       „schváleno ke zveřejnění“ (Ondřej)
                                                               ▼
                                         WordPress na trebonaci.cz (Vedos)
```

Hotovo: jeden běh `pipeline/beh.py` se zámkem, kontrolou před zápisem a atomickým zápisem (#16, `python -m pipeline.beh`). Běh v Actions viz oddíl „Automatický běh“. Plánované kroky: štítky věcné relevance (#18), další zdroje (smlouvy, zakázky) jako moduly v `pipeline/zdroje/`.

## Automatický běh (#25)
Workflow `.github/workflows/beh.yml`: denně 05:17 UTC + `workflow_dispatch`:
1. `python -m pipeline.beh`; při chybě (kód 1/2) workflow skončí červeně a `pipeline.oznameni selhani` založí nebo doplní jedno otevřené issue „Běh selhal“ (`potrebuje-cloveka`); data se nemění.
2. Věcná změna = změna v `raw/texty` nebo `data/{jednani,usneseni,hlasovani}.json`. Jen `beh.json` / datum kontroly PR nezakládají. Při věcné změně běh spustí sestavení a testy, založí větev `claude/beh-<datum>` a otevře PR se štítkem `ke-kontrole`; starší otevřený PR z běhu zavře (větev zůstává) a nahradí (7. 12. 2026 – dřív čekající PR s konfliktem blokoval všechny další běhy); čekal-li starý PR na člověka z jiného důvodu než vypršení Codex review, nový převezme `potrebuje-cloveka`.
3. `pipeline.oznameni zapisy`: každý zápis v manifestu bez `anotace/<jednani_id>.yaml` dostane právě jedno issue „Nový zápis: …“ se štítkem `agent:claude` (klíč v těle, hledá se i mezi zavřenými).
Nové zápisy bez anotace sestavení nezastaví (jsou jen v `raw/`), do `data/` se dostanou až s anotací.
Akce vytvořené `GITHUB_TOKEN` další workflow nespouští (kromě `workflow_dispatch`), proto (#34): běh po založení issue „Nový zápis“ spustí `claude.yml` přímo (`gh workflow run claude.yml -f issue=N`) a úspěšné spuštění označí štítkem `claude-spusten` (issue bez něj zkusí znovu příští běh; v `claude.yml` je bot `github-actions[bot]` povolen jen pro `workflow_dispatch`) a po založení PR spustí `ci.yml` na jeho větvi; `claude.yml` při přímém spuštění po dokončení spustí `ci.yml` na větvi svého PR. V nastavení repozitáře musí být povoleno „Allow GitHub Actions to create and approve pull requests“.

**Hotovo:** zadání a datový model (#4), pilot zápisů RM 4. 11. a ZM 2. 11. 2026 (#5), CI (#7), 25 zastupitelů (#11), ověření zdrojů a IČO (#14, `docs/ZDROJE.md`), AGENTS.md (#19), orchestrace (#13).

**Na řadě:** štítky věcné relevance (#18), AI nezávislá na poskytovateli (#20), nasazení běhu v GitHub Actions.

**Neověřeno / TODO:**
1. Ostrý běh `beh.yml` v Actions (stahování a `pdftotext` ověřeny z runneru Claude, samotné workflow ještě nespuštěno).
2. Tabulky rozpočtových opatření jsou v datech jen jako surový text.
3. Jméno nevolené osoby bez titulu, které není v `config/osoby.yaml`, kontrola nezachytí – nové zápisy vyžadují lidskou kontrolu.
4. Výstup do WordPressu (šablona stránky, JSON) zatím neexistuje.
