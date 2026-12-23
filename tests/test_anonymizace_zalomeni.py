from pipeline.sestav import anonymizuj


def test_anonymizace_pres_zalomeni_radku():
    assert anonymizuj("bytem Sedlákova\n705/22,  Brno, x", ["Sedlákova 705/22, Brno"]) == "bytem [fyzická osoba], x"
