"""Rozpočtová opatření z textu usnesení (pipeline/rozpocet.py). Texty doslova ze zápisů RM/ZM 2026."""
from pipeline import rozpocet as r

RO_62 = """I. schvaluje
provedení rozpočtového opatření č. 62, které spočívá v:
-navýšení příjmové položky 2131 „Pronájem - pozemky“, § 2141, ORJ 900, ORG 0000000001,
UZ 0 o částku 57.582,00 Kč,
-navýšení výdajové položky 5031 „Povinné poj.“, § 6171, ORJ 770, ORG
9770000000, UZ 0 o částku Kč 6.302,00,
-navýšení položky 8117 „Operace“, § 0, ORJ 800, ORG 9800000000,
UZ 0 o částku Kč 40.000.000,00.
Rozpočtové příjmy (Kč):
62.           0      0000000001          900    2141       2131       300 000      300 000      + 57 582       357 582
Rozpočtové výdaje (Kč):
0      9770000000          770    6171       5031     12 250 000                   + 6 302    13 312 038
"""


def test_castka_kc_pred_cislem_par_0_a_chybejici_sloupec():
    z, chyby = r.polozky_ro({"id": "rm-2026-j3-u70", "cislo": "70/2026-RM", "jednani_id": "x", "text": RO_62})
    assert [p["polozka"] for p in z] == ["2131", "5031", "8117"]
    assert [p["zmena"] for p in z] == [57582.0, 6302.0, 40000000.0]
    assert chyby == []


def test_tvar_rozpoctove_opatreni():
    text = RO_62.replace("rozpočtového opatření č. 62", "rozpočtové opatření č. 63")
    z, _ = r.polozky_ro({"id": "rm-2026-j3-u71", "cislo": "71/2026-RM", "jednani_id": "x", "text": text})
    assert z and z[0]["cislo_ro"] == 63


RO_57 = """I. schvaluje
provedení rozpočtového opatření č. 57, které spočívá v přesunutí finančních prostředků ve výdajové části
rozpočtu
-z položky 6121 „Přístavba tělocvičen“, § 3412, ORJ 750, ORG 6230000000, UZ 0 v částce Kč 253.000,00,
-do položky 5137 „Přístavba tělocvičen - vybavení“, § 3412, ORJ 750, ORG 9750000000, UZ 0 v částce Kč
253.000,00.
Rozpočtové výdaje (Kč):
57.          0    6230000000     750        3412    6121     70 000 000,00   59 245 143,49   - 253 000,00    58 992 143,49
0    9750000000     750        3412    5137              0,00     334 000,00    +253 000,00        587 000,00
II. ukládá
odboru rozvoje a investic a odboru finančnímu a majetkovému provést a evidovat RO v IS GINIS."""

RO_54 = """III. schvaluje
provedení rozpočtového opatření č. 54, které spočívá v přesunutí finančních prostředků ve výdajové části
rozpočtu takto:
-ponížení výdajové položky 5222 Příspěvky v oblasti ostatních činností, § 3429, ORJ 0800, ORG 9800003147,
NZUZ 0 o částku 20 000 Kč,
-navýšení výdajové položky 5331 Příspěvky v oblasti ostatních činností - dar, § 3113, ORJ 0800, ORG
9800003150, NZUZ 0 o částku 20 000 Kč.
Rozpočtové výdaje (Kč):
54.          0     9800003147     0800       3429      5222      300 000       292 000   -   20 000       272 000
0     9800003150     0800       3113      5331            0         8 000   + 20 000          28 000"""

RO_48 = """I. schvaluje
provedení rozpočtového opatření č. 48, které spočívá v:
-navýšení příjmové položky 4134 „Jednotný příděl do lázeňského investičního fondu“, § 6330, ORJ 800, ORG
5040004040, UZ o částku 20.000.000,00 Kč,
-navýšení výdajové položky 6121 „TZ nemovitého majetku v pronájmu společnosti SLT“, § 3613, ORJ 750,
ORG 5040005041, UZ 0 o částku 20.000.000,00 Kč.
Rozpočtové příjmy LIF (Kč):
48.             0       5040005040     800    6330     4134             0               0    + 20 000 000    20 000 000,00
Rozpočtové výdaje LIF (Kč):
48.             0       5040005041     750    3613     6121     54 200 000     54 200 000    + 20 000 000       74 200 000"""


def usn(text, uid="rm-2026-j113-u542", cislo="RM 542/2026-113"):
    return {"id": uid, "cislo": cislo, "jednani_id": "rm-2026-10-21", "vysledek_hlasovani": "prijato",
            "text": text, "citace": {"dokument_id": "zapis-rm-2026-10-21", "strany": [9]}}


def test_na_halere():
    assert r.na_halere("80.000,00") == 8_000_000
    assert r.na_halere("20 000") == 2_000_000
    assert r.na_halere("59 245 143,49") == 5_924_514_349
    assert r.na_halere("1.165.000,00") == 116_500_000


def test_presun_z_do_s_tabulkou():
    zaznamy, chyby = r.polozky_ro(usn(RO_57))
    assert chyby == []
    z, do = zaznamy
    assert (z["cislo_ro"], z["smer"], z["polozka"], z["org"], z["nazev"]) == \
        (57, "z", "6121", "6230000000", "Přístavba tělocvičen")
    assert z["zmena"] == -253000.0 and z["castka"]["hodnota"] == 253000.0
    assert z["rozpocet"] == {"schvaleny": 70000000.0, "pred_ro": 59245143.49, "po_ro": 58992143.49,
                             "fond": None, "citace": z["rozpocet"]["citace"]}
    assert do["smer"] == "do" and do["zmena"] == 253000.0 and do["rozpocet"]["po_ro"] == 587000.0
    assert z["strana"] == "vydaje" and z["organ"] == "rada" and z["rok"] == 2026
    assert r.zkontroluj(zaznamy, [usn(RO_57)]) == []


def test_nazev_bez_uvozovek_a_orj_s_nulou():
    zaznamy, chyby = r.polozky_ro(usn(RO_54))
    assert chyby == []
    assert [z["smer"] for z in zaznamy] == ["snizeni", "navyseni"]
    assert zaznamy[0]["nazev"] == "Příspěvky v oblasti ostatních činností" and zaznamy[0]["orj"] == "800"
    assert zaznamy[0]["rozpocet"]["po_ro"] == 272000.0


def test_fond_a_rozdilne_org_v_tabulce():
    zaznamy, chyby = r.polozky_ro(usn(RO_48, "zm-2026-j31-u77", "ZM 77/2026-31"))
    assert chyby == []
    prijem, vydaj = zaznamy
    assert prijem["organ"] == "zastupitelstvo" and prijem["strana"] == "prijmy" and prijem["uz"] is None
    assert prijem["rozpocet"]["fond"] == "LIF" and "5040005040" in prijem["poznamka"]
    assert vydaj["rozpocet"]["po_ro"] == 74200000.0 and vydaj["poznamka"] is None


RO_65 = """I. schvaluje
provedení rozpočtového opatření č. 65, které spočívá v přesunutí finančních prostředků ve výdajové části
rozpočtu
-z položky 6121 Splašková kanalizace v ulici Sídliště, § 2321, ORJ 0750, ORG 6146000000, UZ 0 v částce ve
výši Kč 70.000,00,
-do položky 6121 Propustky Břilice, § 2321, ORJ 750, ORG 219000000, UZ 0 v částce Kč 70.000,00.
Rozpočtové výdaje (Kč):
65.           0      6146000000      750        2321          6121      5 100 000       5 100 000      - 70 000     5 030 000
0       219000000      750        2321          6121      1 500 000       2 350 000    + 70 000      2 420 000"""


def test_castka_ve_vysi_kc():
    zaznamy, chyby = r.polozky_ro(usn(RO_65, "rm-2026-j3-u73", "RM 73/2026-3"))
    assert chyby == []
    assert [z["zmena"] for z in zaznamy] == [-70000.0, 70000.0]


def test_nesedici_tabulka_je_chyba():
    spatne = RO_57.replace("58 992 143,49", "58 992 143,48")
    _, chyby = r.polozky_ro(usn(spatne))
    assert any("≠ po" in c for c in chyby)


def test_presun_musi_byt_vyrovnany_a_citace_doslova():
    zaznamy, _ = r.polozky_ro(usn(RO_57))
    zaznamy[1]["zmena"] = 250000.0
    zaznamy[0]["citace"]["text"] = "vymyšlená citace"
    chyby = r.zkontroluj(zaznamy, [usn(RO_57)])
    assert any("nesedí" in c for c in chyby) and any("doslova" in c for c in chyby)


def test_usneseni_bez_ro():
    assert r.polozky_ro(usn("I. schvaluje\nprogram jednání.")) == ([], [])


def test_doporuceni_zastupitelstvu_neni_zmena_rozpoctu():
    text = ("I. schvaluje a doporučuje ZM schválit\nrozpočtové opatření č. 63, které spočívá takto:\n"
            "-navýšení příjmové položky 2141 „Úroky“, § 6310, ORJ 800, ORG 0, UZ 0 o částku 2.000.000,00 Kč,")
    assert r.polozky_ro(usn(text)) == ([], [])
