"""Výdaje podobně velkých obcí → `raw/vydaje_obci/obce.json` (Ondřej 24. 12. 2026: Peníze, srovnání s podobnými obcemi).

Zdrojem jsou prosincové výkazy FIN 2-12 M z Monitoru státní pokladny. Pro 6 254 obcí je už zpracoval srovnávač rozpočtů
v repozitáři `trebonaci/web` (`rozpocty-obci/data.json`); součty tam proti výkazům kontrolují `tools/fin_historie.py`
a `tools/fin_2025.py`. Tady se z něj jen vybírají obce s 3 000 až 40 000 obyvateli, nic se nepřepočítává. Podobně velké jsou obce s 5 000 až 9 999
obyvateli; širší výběr je potřeba pro obce s podobnými příjmy (`raw/prijmy_obci`).

Spouští se jednou ročně po doplnění nového roku do srovnávače:
    python -m pipeline.zdroje.vydaje_obci <cesta k repozitáři trebonaci/web>
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ICO = "00247618"
OD_OBYVATEL, DO_OBYVATEL, LET = 5000, 9999, 5
VYBER_OD, VYBER_DO = 3000, 40000
URL_FIN = "https://monitor.statnipokladna.gov.cz/data/extrakty/csv/FinM/{rok}_12_Data_CSUIS_FINM.zip"

URL_OBYVATEL = "https://data.csu.gov.cz/opendata/sady/OBY02A/distribuce/csv"   # stejná sada jako tools/rozpocty_populace.py ve webu


def vyber(data: dict) -> dict:
    """Obce s 3 000 až 40 000 obyvateli: kapitálové výdaje za posledních pět let a běžné výdaje posledního roku, z toho opravy (položka 5171), v Kč."""
    if data["meta"]["format"] != "compact-v2":
        raise ValueError("neznámý formát srovnávače")
    roky, kati = data["meta"]["roky"][-LET:], data["kati"]
    prvni, posledni = data["meta"]["roky"].index(roky[0]), data["meta"]["roky"].index(roky[-1])
    obce = {i: {"ico": o[0], "nazev": o[1], "obyvatel": o[3], "investice": {k: [None] * LET for k in kati},
                "provoz": {k: None for k in kati}, "opravy": {k: None for k in kati}}
            for i, o in enumerate(data["obce"]) if o[3] and VYBER_OD <= o[3] <= VYBER_DO}
    for r in data["rec"]:
        if r[0] in obce and r[1] >= prvni:
            obce[r[0]]["investice"][kati[r[2]]][r[1] - prvni] = r[4]
            if r[1] == posledni:
                obce[r[0]]["provoz"][kati[r[2]]] = r[3]
                obce[r[0]]["opravy"][kati[r[2]]] = r[5]
    seznam = sorted(obce.values(), key=lambda o: o["ico"])
    if ICO not in {o["ico"] for o in seznam}:
        raise ValueError("ve skupině chybí Třeboň")
    neuplne = [o["nazev"] for o in seznam if None in o["investice"]["celkove_bezne"] or o["provoz"]["celkove_bezne"] is None]
    if neuplne:
        raise ValueError(f"obce bez výkazu v některém roce: {neuplne}")
    return {"roky": roky, "obyvatel_k": f"{roky[-1]}-01-01", "od_obyvatel": OD_OBYVATEL, "do_obyvatel": DO_OBYVATEL, "obce": seznam}


def main() -> int:
    zdroj = Path(sys.argv[1]) / "rozpocty-obci" / "data.json"
    obsah = zdroj.read_bytes()
    data = json.loads(obsah)
    vysledek = vyber(data)
    adresar = Path(__file__).resolve().parents[2] / "raw" / "vydaje_obci"
    adresar.mkdir(parents=True, exist_ok=True)
    text = json.dumps(vysledek, ensure_ascii=False, separators=(",", ":")).replace('{"ico"', '\n{"ico"') + "\n"
    (adresar / "obce.json").write_text(text, encoding="utf-8")
    populace = json.loads((zdroj.parent / "populace.json").read_bytes())
    manifest = {"zdroj": "trebonaci/web:rozpocty-obci/data.json", "zdroj_sha256": hashlib.sha256(obsah).hexdigest(),
                "zdroj_vytvoren": data["meta"]["generated"], "vykazy": [URL_FIN.format(rok=r) for r in vysledek["roky"]],
                "obyvatele": URL_OBYVATEL, "obyvatele_sha256": populace["csu_sha256"],
                "obci": len(vysledek["obce"]), "sha256": hashlib.sha256(text.encode()).hexdigest(), "pripraveno": date.today().isoformat()}
    (adresar / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(vysledek['obce'])} obcí, roky {vysledek['roky'][0]}–{vysledek['roky'][-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
