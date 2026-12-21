"""Smlouvy z registru, od kterých město odstoupilo (`anotace/ukoncene_smlouvy.yaml`) → `smlouvy[].ukonceni`.

Registr smluv ukazuje jen podepsanou smlouvu. Když ji pozdější usnesení zruší, záznam to doplní větou se zdrojem.
Kód ověří, že každá citace je doslova na uvedené straně zápisu; jinak sestavení skončí chybou.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from pipeline.ai import overit_citace


def dopln(koren: Path, smlouvy: list[dict], manifest: dict[str, dict]) -> list[str]:
    """Doplní `ukonceni` ke smlouvám (všem verzím téže smlouvy). Vrací chyby."""
    cesta = koren / "anotace" / "ukoncene_smlouvy.yaml"
    if not cesta.exists():
        return []
    from pipeline.sestav import adresar_textu      # sestav importuje tento modul
    chyby = []
    for id_smlouvy, z in (yaml.safe_load(cesta.read_text(encoding="utf-8")) or {}).items():
        kde = f"ukončené smlouvy: {id_smlouvy}"
        cile = [s for s in smlouvy if s.get("id_smlouvy") == str(id_smlouvy)]
        dok = manifest.get(z["jednani_id"])
        if not cile:                               # smlouva není stažená: není co doplnit (překlep v id hlídá test)
            continue
        if not dok:
            chyby.append(f"{kde}: zápis {z['jednani_id']} v manifestu není")
            continue
        strana = adresar_textu(koren, dok) / f"strana-{z['strana']}.txt"
        text = strana.read_text(encoding="utf-8") if strana.exists() else ""
        chybi = [c for c in z.get("citace") or [""] if not overit_citace(c, text)]
        if chybi:
            chyby.append(f"{kde}: citace nenalezena na straně {z['strana']}: {chybi!r}")
            continue
        for s in cile:
            s["ukonceni"] = {"stitek": z["stitek"], "text": " ".join(z["text"].split()), "datum": z["datum"],
                             "usneseni": z["usneseni"], "url": f"{dok['url']}#page={z['strana']}",
                             "citace": z["citace"], "jistota": "dolozeno",
                             "text_ai": bool(z.get("text_ai", True))}   # věta je AI návrh, dokud anotace neřekne jinak
    return chyby
