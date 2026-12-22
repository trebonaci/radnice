"""Příprava ilustračních obrázků akcí (#396) z podkladů ve složce → `web/site/obr/akce/`.

    python -m web.obrazky SLOZKA_S_ORIGINALY

Originál se jmenuje podle id akce (`auto-vz-970.png`). Vznikne WebP 640 a 1280 px bez metadat, nejvýš 250 kB.
Popis pro nevidomé se doplní ručně do `web/site/obr/akce/popisy.json`; bez něj obrázek na kartu nepustí test.
Spouští se jen místně (potřebuje Pillow), sestavení webu používá hotové soubory."""
import io
import sys
from pathlib import Path

CIL = Path(__file__).resolve().parent / "site" / "obr" / "akce"
SIRKY, LIMIT = (640, 1280), 250_000


def zmensi(zdroj: Path, cil: Path = CIL) -> list[Path]:
    from PIL import Image
    cil.mkdir(parents=True, exist_ok=True)
    vysledek = []
    with Image.open(zdroj) as original:
        obraz = original.convert("RGB")
    for sirka in SIRKY:
        maly = obraz.resize((sirka, round(obraz.height * sirka / obraz.width)), Image.LANCZOS)
        for kvalita in range(80, 30, -5):
            data = io.BytesIO()
            maly.save(data, "WEBP", quality=kvalita, method=6)
            if data.tell() <= LIMIT:
                break
        soubor = cil / f"{zdroj.stem}-{sirka}.webp"
        soubor.write_bytes(data.getvalue())
        vysledek.append(soubor)
    return vysledek


if __name__ == "__main__":
    for z in sorted(p for p in Path(sys.argv[1]).iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")):
        print(*(f"{s.name} {s.stat().st_size // 1000} kB" for s in zmensi(z)))
