# Automatické žádosti o Codex review

Souvislost: #127. Přepnutí draft → ready nevedlo u PR #332 a #334 k potvrzení
zahájení Codexem. Ruční komentář `@codex review` od účtu `trebonaci` spustil
kontrolu #332 a ta dokončila kontrolu SHA
`46e45c0a3d1ccc35500029f32f039215d2f90261`.

## Nastavení

V GitHub účtu `trebonaci` vytvoř fine-grained personal access token:

- Resource owner: `trebonaci`.
- Repository access: Only select repositories → `radnice`.
- Repository permissions: Pull requests → Read and write (Metadata → Read je implicitní).
- Nastav datum expirace podle toho, jak často můžeš token obnovovat.

Token ulož přímo na GitHubu do repozitáře `trebonaci/radnice`:
Settings → Secrets and variables → Actions → New repository secret,
název `CODEX_REVIEW_REQUEST_TOKEN`. Hodnota patří pouze do tohoto secretu,
nikoli do issue, PR, logu nebo chatu.

Token je přihlašovací údaj pro GitHub, nikoli OpenAI API klíč. Žádost je
odeslaná pod účtem `trebonaci` a Codex review používá jeho připojený účet
a dostupné limity. Přijetí komentáře GitHubem ještě nepotvrzuje spuštění Codexu.
Funkčnost automatické žádosti přes token se musí ověřit pilotním během.

## Chování

Koordinátor zůstává `.github/workflows/slouceni.yml`. Prochází stejné PR,
ověřuje CI a respektuje chráněné soubory i `potrebuje-cloveka`.
Pokud aktuální SHA ještě nemá dokončenou nebo běžící kontrolu ani žádost,
ověří vlastníka tokenu, znovu načte aktuální PR a odešle jeden komentář:

```text
@codex review

<!-- codex-review-requested:<SHA>:<čas> -->
<!-- codex-review-request-method:user-comment:v1 -->
```

Stejná žádost se pro stejné SHA neopakuje, ani když HTTP odpověď z prvního
odeslání nedorazila, ale komentář byl vytvořen. Starý marker žádosti bota
z přepnutí draft/ready neblokuje novou žádost pod uživatelským účtem.

Token se používá pouze pro ověření identity a vytvoření tohoto komentáře.
Čtení stavu PR a všechny ostatní operace workflow používají původní
`GITHUB_TOKEN`. Chybějící, neplatný nebo jinému účtu patřící token způsobí
viditelnou chybu workflow a žádost se neoznačí jako úspěšně odeslaná.
Token se nepředává do checkoutu ani do kódu z PR.

Tříhodinový watchdog přijímá nové markery od `trebonaci` i starší markery
od `github-actions[bot]`. Za potvrzení považuje až stavový komentář Codexu
`running` nebo `completed` pro stejné SHA. Při chybějícím potvrzení předává PR
člověku. Čas eskalace závisí také na tom, kdy GitHub skutečně spustí watchdog.

## Ověření a nasazení

1. Spusť `python -m pipeline.sestav` a `python -m pytest`.
   Test `test_codex_review_workflows.py` spouští skutečné JavaScriptové skripty
   z YAML proti mockům. Na počítači bez Node.js je tento test přeskočen;
   GitHub-hosted Ubuntu runner Node.js obsahuje.
2. Oprava workflow se zavádí přes PR do `main`; tento PR musí nezávisle
   zkontrolovat Claude, protože změnu napsal Codex. Secret sám změnu nenasadí.
3. Při pilotu zvol schválený PR z větve `claude/*` se zelenou CI a novým SHA,
   který vyžaduje review. Ověř autora a marker žádosti, pak stav Codexu pro
   stejné SHA a dokončení kontroly. Bez tohoto ověření nepovažuj incident za vyřešený.
4. Workflow samo neodstraňuje `potrebuje-cloveka`. Existující eskalované PR
   je nutné řešit zvlášť po kontrole důvodu předání člověku.

Pokud i uživatelský komentář zůstane bez potvrzení, zachovej eskalaci
a ověř připojení účtu, limity a nastavení Codexu. Neodstraňuj podmínku review
ze slučování. Po expiraci obnov hodnotu stejného secretu.
