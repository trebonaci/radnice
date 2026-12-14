"""Zveřejněné nápady občanů z mapy na trebonaci.cz → `raw/napady/napady.json` (#350).

Endpoint `https://trebonaci.cz/wp-json/trebonaci/v1/podnety` vrací jen nápady, které prošly moderací
(`post_status` publish, #46). Odpověď obsahuje i nepovinné jméno podatele, celý popis a diskusi – ty se
**neukládají** (DATOVY_MODEL `podnet`: jen omezený veřejný výstup). Ukládá se: `id`, `nazev` (téma),
`stav` + `stav_nazev`, `oblast_nazev`, `datum` (zveřejnění), `podpora` (počet hlasů), `diskuse` (počet
schválených příspěvků), `bod` [délka, šířka]. Závady (`kategorie` naprava) se vynechají.

Kontrola před zápisem: JSON pole, každá položka s číselným `id` a tématem, aspoň `MIN_POLOZEK` nápadů.
Při chybě zůstanou předchozí data. Zapisuje se jen při změně obsahu (sha256).
"""
from __future__ import annotations

import hashlib
import html
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from pipeline.zdroje.zapisy_mesta import ChybaZdroje, ziskej_url

URL = "https://trebonaci.cz/wp-json/trebonaci/v1/podnety"
MIN_POLOZEK = 10


def _text(v) -> str:
    return " ".join(html.unescape(str(v or "")).split())


def vycisti(data) -> list[dict]:
    if not isinstance(data, list):
        raise ChybaZdroje("Nápady: odpověď není JSON pole")
    vysledek = []
    for x in data:
        if not isinstance(x, dict) or not str(x.get("id") or "").isdigit() or not _text(x.get("tema")):
            raise ChybaZdroje(f"Nápady: položka bez id nebo tématu: {str(x)[:80]}")
        if x.get("kategorie", "napad") != "napad":
            continue
        ts = x.get("created_ts")
        lat, lng = x.get("lat"), x.get("lng")
        vysledek.append({
            "id": int(x["id"]),
            "nazev": _text(x["tema"]),
            "stav": _text(x.get("stav")) or "bez_stavu",
            "stav_nazev": _text(x.get("stav_label")) or None,
            "oblast_nazev": _text(x.get("oblast_label")) or None,
            "datum": datetime.fromtimestamp(int(ts), timezone.utc).date().isoformat() if ts else None,
            "podpora": int(x.get("votes") or 0),
            "diskuse": int(x.get("discussion_count") or 0),
            "bod": [round(float(lng), 6), round(float(lat), 6)] if lat is not None and lng is not None else None,
        })
    if len(vysledek) < MIN_POLOZEK:
        raise ChybaZdroje(f"Nápady: jen {len(vysledek)} nápadů (čekáno aspoň {MIN_POLOZEK})")
    return sorted(vysledek, key=lambda x: x["id"])


def stahni(koren: Path, ziskej=ziskej_url, dnes: date | None = None) -> list[str]:
    """Vrací seznam upozornění (prázdný = v pořádku)."""
    try:
        polozky = vycisti(json.loads(ziskej(URL).decode("utf-8")))
    except (ChybaZdroje, OSError, ValueError) as e:
        return [f"Nápady: {e} – ponechána předchozí data"]
    obsah = json.dumps(polozky, ensure_ascii=False, indent=1) + "\n"
    sha = hashlib.sha256(obsah.encode("utf-8")).hexdigest()
    adresar = koren / "raw" / "napady"
    manifest_cesta = adresar / "manifest.json"
    manifest = json.loads(manifest_cesta.read_text(encoding="utf-8")) if manifest_cesta.exists() else {}
    if manifest.get("sha256") == sha:
        return []
    adresar.mkdir(parents=True, exist_ok=True)
    docasny = adresar / "napady.json.nove"
    docasny.write_text(obsah, encoding="utf-8")
    docasny.replace(adresar / "napady.json")
    manifest = {"url": URL, "sha256": sha, "polozek": len(polozky), "stazeno": (dnes or date.today()).isoformat()}
    manifest_cesta.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return []


if __name__ == "__main__":
    chyby = stahni(Path(__file__).resolve().parents[2])
    for c in chyby:
        print("UPOZORNĚNÍ:", c)
    sys.exit(1 if chyby else 0)
