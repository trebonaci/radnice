"""Statický web radnice.trebonaci.cz (#191): web/build.py."""
from web import build


def test_sestaveni_bez_zbylych_znacek():
    html = build.sestav()
    assert "__STITEK__" not in html and "__DATA__" not in html
    assert "neschváleno" not in html
    assert "Nejde o web Města Třeboň" in html


def test_nahled_je_oznaceny():
    assert "neschváleno ke zveřejnění" in build.sestav(nahled=True)


def test_datum_z_behu():
    assert build._datum({"zacatek": "2026-11-21T13:41:17+00:00"}) == "21. 11. 2026"
    assert build._datum({}) == ""


def test_usneseni_pro_web_odkaz_na_stranu_a_razeni():
    from web.build import usneseni_pro_web
    jd = [{"id": "rm-1", "organ": "rada", "cislo": "1", "datum": "2026-11-04", "dokument": {"url": "https://z.pdf"}},
          {"id": "zm-1", "organ": "zastupitelstvo", "cislo": "1", "datum": "2026-11-02", "dokument": {"url": "https://y.pdf"}}]
    us = [{"id": "zm-1-u1", "cislo": "ZM 1/2026-1", "jednani_id": "zm-1", "vysledek_hlasovani": "prijato",
           "shrnuti": "S", "shrnuti_ai": True, "kategorie": ["samosprava"], "citace": {"strany": [4]}},
          {"id": "rm-1-u1", "cislo": "RM 1/2026-1", "jednani_id": "rm-1", "vysledek_hlasovani": "neprijato",
           "pro_obcany": {"text": "P"}, "pro_obcany_ai": True, "kategorie": [], "citace": {"strany": []}}]
    r = usneseni_pro_web(us, jd)
    assert [x["id"] for x in r] == ["rm-1-u1", "zm-1-u1"]
    assert r[1]["url"] == "https://y.pdf#page=4" and r[0]["url"] == "https://z.pdf"
    assert r[0]["shrnuti"] == "P" and r[0]["kategorie"] == ["ostatni"] and r[0]["vysledek"] == "neprijato"


def test_rozhodnuti_ma_sest_okruhu_a_tri_polozky_menu():
    import re
    html = build.sestav()
    okruhy = re.search(r"const OK=(\[.*?\]);\n", html)
    assert okruhy and okruhy.group(1).count('"popis"') == 6
    menu = re.search(r'<nav id="menu"[^>]*>(.*?)</nav>', html).group(1)
    assert re.findall(r'href="([^"]*)"', menu) == ["/", "/projekty", "/penize", "https://trebonaci.cz/"]   # #437, zpět na hlavní web #474
    assert re.findall(r">([^<]+)</a>", menu) == ["Rozhodnutí", "Co se staví", "Peníze", "Hlavní web"]
    # Peníze (#435) jsou i v patičce; /rozpocet a /cisla na ně vedou
    pata = re.search(r"<footer.*?</footer>", html, re.S).group(0)
    assert 'href="/penize"' in pata
    assert "Tailwind" not in html and "fonts.googleapis" not in html and "cdn." not in html


def test_datum_posledniho_dokladu():
    """#283: položka seznamu projektů ukazuje datum posledního dokladu („Naposledy“)."""
    html = build.sestav()
    assert 'class="od-datum"' in html and "Naposledy" in html


def test_ai_je_znacka_ne_opakovana_veta_a_tlacitko_nahoru():
    """#283: místo opakované věty „…napsala AI, závazné je…“ u položky je kompaktní značka AI
    (vysvětlení v patičce) a je tu tlačítko „zpět na začátek“."""
    html = build.sestav()
    assert "napsala AI, závazné je znění" not in html  # dlouhá věta u položky je pryč
    assert 'class="ai-znacka"' in html and 'title="' in html
    assert 'id="nahoru"' in html and "Zpět na začátek" in html
    assert "U položek se značkou" in html  # vysvětlení AI v patičce


def test_hlavicka_ma_podporu_starostu_a_odkaz_na_hlavni_web():
    """Hlavička jako hlavní web: badge „s podporou Starostů“ (→ starostove.cz) a zpětná navigace na
    trebonaci.cz přes logo/název."""
    html = build.sestav()
    assert 'class="podpora"' in html and "s podporou Starostů" in html
    assert "https://www.starostove.cz" in html
    assert 'class="zn-name" href="https://trebonaci.cz"' in html  # zpět na hlavní web


def test_stare_adresy_se_presmeruji():
    html = build.sestav()
    for stara in ("investice", "pripravovane", "dokoncene", "mapa", "stavby", "harmonogram", "zasobnik"):
        assert f'{stara}:"projekty"' in html, stara
    assert '"casova-osa":"projekty"' in html
    assert "const [h0,...hz]=h.split" in html   # okruh za lomítkem zůstává (#stavby/skoly → #investice/skoly)
    assert "#stavby" not in html and "#casova-osa" not in html


def test_pisma_jsou_ve_webu_a_se_kopiruji(tmp_path, monkeypatch):
    import sys
    monkeypatch.setattr(sys, "argv", ["build", "--vystup", str(tmp_path)])
    build.main()
    for f in ("inter-latin.woff2", "inter-latin-ext.woff2", "OFL-Inter.txt"):
        assert (tmp_path / "fonts" / f).stat().st_size > 1000
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "url(/fonts/inter-latin.woff2)" in html  # absolutní cesta kvůli čistým adresám (#283)


def test_datova_json_a_cors_pro_modul_radnice(tmp_path, monkeypatch):
    """Modul /radnice/ na trebonaci.cz (#177): build vystaví prehled/ukazatele/beh.json
    do _site/data/ a _headers je zpřístupní cizí doméně (CORS), aby se denně aktualizovaly
    automaticky bez ručního uploadu do WordPressu."""
    import json
    import sys
    monkeypatch.setattr(sys, "argv", ["build", "--vystup", str(tmp_path)])
    build.main()
    for nazev in ("prehled", "ukazatele", "beh"):
        cesta = tmp_path / "data" / f"{nazev}.json"
        assert cesta.exists(), nazev
        json.loads(cesta.read_text(encoding="utf-8"))  # platné JSON
    hlavicky = (tmp_path / "_headers").read_text(encoding="utf-8")
    assert "/data/*" in hlavicky and "Access-Control-Allow-Origin: *" in hlavicky


def test_ciste_adresy_a_spa_fallback(tmp_path, monkeypatch):
    """Čisté adresy bez # (#283): router čte cestu (pathname), odkazy uvnitř jsou /cesta,
    #kotva zůstává vnitřní odkaz; SPA fallback zajišťuje Cloudflare Pages (bez _redirects)."""
    import re
    import sys
    monkeypatch.setattr(sys, "argv", ["build", "--vystup", str(tmp_path)])
    build.main()
    # SPA fallback dělá Cloudflare Pages sám (bez 404.html); _redirects s „/* /index.html 200“ by přepsal
    # i statické soubory (/data, /feed.xml, /fonts…) – nález Codexu v #307
    assert not (tmp_path / "_redirects").exists() and not (tmp_path / "404.html").exists()
    assert 'href="${r.odkaz}"' not in build.sestav()  # odkazy z dat (#akce) se převádějí na /akce
    assert 'href="#misto-' not in (build.KOREN / "web" / "site" / "mapa.js").read_text(encoding="utf-8")
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    # router podle cesty, ne podle #; reakce na popstate (zpět/vpřed)
    assert "function cesta()" in html and "location.pathname" in html
    assert 'addEventListener("popstate"' in html
    # navigační odkazy jsou /cesta
    assert 'href="/projekty"' in html
    for stara in ("investice", "pripravovane", "dokoncene", "mapa"):
        assert not re.search(rf'href="/{stara}\b', html), stara   # na zaniklé stránky web neodkazuje
    # žádné routovací #odkazy nezůstaly (povolené jsou jen vnitřní kotvy)
    hashe = set(re.findall(r'href="#([a-z-]+)"', html))
    assert hashe <= {"paticka", "k-ceny"}, hashe
    # aktiva absolutně, aby fungovala i na hluboké cestě (/projekty/skoly)
    assert 'src="/obr/' in html and 'href="/feed.xml"' in html
    # pořád bez CDN
    assert "cdn." not in html and "fonts.googleapis" not in html and "Tailwind" not in html


def test_feed_je_soucasti_buildu(tmp_path, monkeypatch):
    """Odběr novinek bez serveru (#283): build vystaví feed.xml a stránka na něj odkazuje
    v hlavičce (autodiscovery) i v patičce."""
    import sys
    from xml.dom.minidom import parse
    monkeypatch.setattr(sys, "argv", ["build", "--vystup", str(tmp_path)])
    build.main()
    feed_cesta = tmp_path / "feed.xml"
    assert feed_cesta.exists()
    d = parse(str(feed_cesta))  # well-formed XML
    assert d.documentElement.tagName == "feed"
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert 'type="application/atom+xml"' in html  # autodiscovery v <head>
    assert 'href="/feed.xml"' in html  # odkaz v patičce


def test_usneseni_pro_web_nese_okruhy():
    from web.build import usneseni_pro_web
    r = usneseni_pro_web([{"id": "u", "jednani_id": "x", "okruh": "skoly", "okruhy": ["skoly", "rozvoj_sprava"]}], [])
    assert r[0]["okruh"] == "skoly" and r[0]["okruhy"] == ["skoly", "rozvoj_sprava"]


def test_mapa_je_zobrazeni_seznamu_projektu():
    """#434: mapa nemá vlastní filtry, dostává přesně výběr seznamu."""
    html = build.sestav()
    assert "gis.ukaz(r," in html and "data-gis-query" not in html and "data-gis-state" not in html
    assert '["deje"' not in html and 'else if(str==="projekty")' in html   # oblast v adrese


def test_stranky_maji_vsechny_pomocne_funkce():
    html = build.sestav()
    for jmeno in ("function projekty(", "function pjFiltr(", "function openGis(", "function rozhodnuti(", "function mistoStranka("):
        assert jmeno in html, jmeno
    # zaniklé pohledy (#434) v šabloně nezůstaly
    for jmeno in ("function prehled(", "function zasobnik(", "function harmonogram(", "function archivProjektu(", "function filtrovane("):
        assert jmeno not in html, jmeno


def test_kpi_investic_jen_z_dat():
    def p(faze, castka, neuplne=()):
        return {"faze": faze, "souhrn": {"celkova_cena_s_dph": {"castka": castka, "neuplne": list(neuplne)}}}
    projekty = [p("probiha", 1000000.5), p("probiha", 2000000.25, ["dodatek"]), p("probiha", None),
                dict(p("probiha", 7.0), stavba_zaplacena=True), p("dokonceno", 9999999.0), p("soutezi_se", 5.0), p("pripravuje_se", None)]
    # sečtou se jen probíhající akce, dokončené a chystané ne
    assert build.kpi_investic(projekty)["cena_probihajicich"] == {
        "castka": 3000000.75, "akci": 3, "akci_s_cenou": 2, "neuplnych": 1, "druh": "smluvni", "s_dph": True}


def test_investice_nema_nedolozene_ukazatele():
    html = build.sestav()
    for zakazane in ("termínová spolehlivost", "Termínová spolehlivost", "z toho dotace", "zpoždění"):
        assert zakazane not in html
    # metoda a výhrady (#436): fáze a propojení nejsou stanovisko města, zásobník není dokument města
    for vyhrada in ("Jak vzniká přehled", "není to stanovisko města", "ne dokument schválený městem", "ne že je hotová"):
        assert vyhrada in html, vyhrada


def test_lhuta_ze_smlouvy_se_v_seznamu_projektu_escapuje():
    """Review #255 (P1): citace lhůty ze smlouvy je text z dokumentu, do HTML se vkládá přes esc()."""
    html = build.sestav()
    radek = html[html.index("function pjRadek(e)"):html.index("function pjPocet(r)")]
    assert "${esc(t.citace)}" in radek and "${t.citace}" not in radek


def test_filtry_jsou_pod_jednim_tlacitkem_a_nic_se_neposouva_do_strany():
    """#437: na mobilu filtry rozbaluje jedno tlačítko s aria-expanded; menu ani filtry nejsou posuvné řady."""
    import re
    html = build.sestav()
    assert 'class="filtry-tl" aria-expanded="${filtryOtevrene}" aria-controls=' in html
    assert ".filtry-tl[aria-expanded=true]+.filtry{display:flex}" in html
    for pravidlo in re.findall(r"(?:nav#menu|\.chips|\.filtry)[^{}]*\{[^}]*\}", html):
        assert "overflow-x" not in pravidlo and "nowrap" not in pravidlo, pravidlo


def test_jak_vznika_prehled_neni_na_strance_dvakrat():
    assert "body[data-str=jak] .pata #paticka{display:none}" in build.sestav()


def test_usneseni_v_okruhu_se_pocita_hlavnim_okruhem_jednou():
    """#282: usnesení se v oblasti počítá jen hlavním okruhem (každé jednou), shodně s „V číslech“ –
    ne přes všechny okruhy (překryv dával u Bydlení a péče 11 vs 14). Od #433 filtr oblasti Rozhodnutí."""
    html = build.sestav()
    assert "(!FO.okruh||x.okruh===FO.okruh)" in html
    assert "u.okruhy.includes(o)" not in html  # dřívější překrývající se počítání je pryč


def test_prehled_dodatky_zmeny():
    """#283: přehled „Dodatky, co zdražují nebo mění termín" – rollup po akcích (navýšení vs. původní
    smlouva, posun termínu)."""
    html = build.sestav()
    assert "function dodatkyZmeny()" in html
    assert "Dodatky, co zdražují nebo mění termín" in html
    assert "oproti původní smlouvě" in html
    assert "s DPH" in html


def test_dodatky_zmeny_pocita_navyseni(tmp_path):
    """#283: navýšení oproti původní smlouvě (s DPH), snížení, neznámé ceny, termíny."""
    import json
    import re
    import shutil
    import subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("node není k dispozici")
    html = build.sestav()
    m = re.search(r"function dodatkyRadky\(projekty\).*?\n\}\n", html, re.S)
    assert m

    def cast(puv, po, dodatky):
        return {"puvodni": {"s_dph": puv} if puv is not None else None,
                "cena_po_dodatcich_s_dph": po, "dodatky": dodatky}
    projekty = [
        {"id": "a", "casti": [cast(1000, 1500, [{}]), cast(1000, 1100, [{}])]},  # +600 z 2000 = 30 %
        {"id": "b", "casti": [cast(1000, 800, [{}])]},                              # snížení
        {"id": "c", "casti": [cast(None, 500, [{}])]},                              # neznámá původní cena
        {"id": "d", "casti": [cast(1000, 1000, [{"jen_termin": True}])]},          # jen posun termínu
        {"id": "e", "casti": [cast(1000, 1200, [])]},                               # bez dodatků
        {"id": "f", "casti": [cast(1000, 1010, [{}])]},                             # +1 %
    ]
    js = (m.group(0) + "console.log(JSON.stringify(dodatkyRadky(" + json.dumps(projekty) + ")"
          ".map(r=>({id:r.p.id,navy:r.navy,pct:r.pct,nd:r.nd,term:r.term}))));")
    f = tmp_path / "t.js"
    f.write_text(js, encoding="utf-8")
    out = json.loads(subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout)
    assert out == [
        {"id": "a", "navy": 600, "pct": 30, "nd": 2, "term": False},
        {"id": "f", "navy": 10, "pct": 1, "nd": 1, "term": False},
        {"id": "d", "navy": 0, "pct": 0, "nd": 1, "term": True},
    ]


def test_karta_ma_nahlasit_chybu():
    """#283: karta akce má odkaz „Našli jste chybu?" – mailto na info@trebonaci.cz s předvyplněným názvem."""
    html = build.sestav()
    assert "mailto:info@trebonaci.cz" in html
    assert "Našli jste chybu" in html


def test_karta_srovnani_vs_plan():
    """#283 (cesta b): karta akce ukazuje u ceny „X % proti plánu" tam, kde je samostatný rozpočet i cena."""
    html = build.sestav()
    assert "% proti plánu" in html
    assert ".vp.pod{color" in html and ".vp.nad{color" in html


def test_karta_procento_vs_plan_vypocet():
    """#283: procento vs plán se skutečně spočítá (znaménko, vynechání při chybějící částce)."""
    import json
    import re
    import shutil
    import subprocess

    import pytest

    if not shutil.which("node"):
        pytest.skip("node není k dispozici")
    html = build.sestav()
    m = re.search(r"const procVsPlan=.*?;\n", html)
    assert m, "funkce procVsPlan v šabloně chybí"
    kod = m.group(0) + "console.log(JSON.stringify([procVsPlan(110,100),procVsPlan(80,100),procVsPlan(100,100),procVsPlan(null,100),procVsPlan(100,null),procVsPlan(100,0)]))"
    out = subprocess.run(["node", "-e", kod], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [10, -20, 0, None, None, None]


def test_filtr_akce_po_terminu():
    """#283, #434: stavby po smluvním termínu jsou štítek a filtr, s poctivým vysvětlením."""
    html = build.sestav()
    assert "Jen akce po termínu" in html and "Po termínu o " in html
    assert "Skutečný postup prací ani den předání v datech nemáme. Akce může být hotová a jen chybí zápis." in html


def test_barvy_okruhu_jsou_v_css_pro_kazdy_okruh():
    """Každý okruh má v CSS svou barvu (.o-<id>) a dva okruhy nemají stejnou."""
    import re

    import yaml

    html = build.SABLONA.read_text(encoding="utf-8")
    okruhy = yaml.safe_load((build.KOREN / "config" / "okruhy.yaml").read_text(encoding="utf-8"))["okruhy"]
    barvy = []
    for o in okruhy:
        css = re.search(r"\.o-%s\{--ok:(#[0-9a-f]{6});--ok-tint:(#[0-9a-f]{6});--ok-ink:(#[0-9a-f]{6});--ok-tma:(#[0-9a-f]{6})\}" % o["id"], html)
        assert css, f"okruh {o['id']} nemá v CSS třídu .o-{o['id']}"
        barvy.append(css.group(1))
    assert len(set(barvy)) == len(okruhy), "dva okruhy mají stejnou barvu"


def test_pripominky_24_11_filtr_a_menu():
    """Připomínky 24. 11.: filtr nemění svislý posun, menu je lepkavé."""
    html = build.sestav()
    assert "yPosun=window.scrollY" in html and "function posun2(pred,nyni)" in html
    # nahoru se jde jen při přechodu na jinou stránku (posun2), na kartu akce a na kartu projektu v zásobníku (#348)
    assert html.count("window.scrollTo(0,0)") == 3
    # menu je samostatný prvek za hlavičkou, aby lepkavost platila pro celou stránku
    assert '</header>\n<nav id="menu"' in html
    assert "nav#menu.skryte{transform:translateY(-100%)}" in html


def test_vyberove_rizeni_je_soutez_na_dodavatele_stavby():
    """Krok „Výběrové řízení“ v pruhu fází bere soutěž na dodavatele stavby (role==="stavba"),
    ne první soutěž bez ohledu na roli – ta u akcí s výběrkem na PD ukazovala datum výběrka na projekt.
    Regrese k #270."""
    import re
    html = build.sestav()
    telo = re.search(r"function pruhFazi\(p\)\{(.*?)\n\}", html, re.S)
    assert telo, "funkce pruhFazi ve webu chybí"
    telo = telo.group(1)
    # „Výběrové řízení“ se počítá z proměnné soutez
    assert '["Výběrové řízení",soutez?.datum' in telo
    # a ta filtruje soutěže na roli stavba a vynechává zrušené
    assert 'const soutez=' in telo
    sout = re.search(r"const soutez=(.*?);", telo).group(1)
    assert 'e.typ==="soutez"' in sout and 'e.role==="stavba"' in sout and '!e.zruseno' in sout
    # původní chyba: první soutěž bez ohledu na roli
    assert 'prvni("soutez")' not in telo



def test_detail_investice_v2_jen_dolozena_data():
    """Nový layout karty investice (návrh 24. 11.): bohatší vzhled, ale jen doložená data –
    skluz termínu a zaplaceno dle E-ZAK (jen když souhlasí s cenou), rozpad nákladů ze skladby,
    místo pro skutečné foto. Žádné odhadované procento postupu."""
    html = build.sestav()
    # doložitelné metriky místo odhadovaného „% postupu"
    assert "function postupVeta(p)" in html
    assert "souhlas_zaplaceno" in html  # zaplaceno se ukáže jen když souhlasí se smluvní cenou
    assert "Skutečný postup prací v datech není" in html  # fyzický postup se netvrdí
    # rozpad nákladů jde ze souhrnu, ne z ručních čísel
    assert "function rozpadNakladu(p)" in html and "skladba_s_dph" in html
    # skutečné foto (p.foto), jinak ilustrační obrázek akce
    assert "p.foto" in html
    # feed s filtrem
    assert "function histFiltr" in html and 'data-kind=' in html
    # pořád bez CDN
    assert "cdn." not in html and "fonts.googleapis" not in html and "Tailwind" not in html


def test_stranka_dodavatele():
    """Proklik z jména dodavatele na stránku dodavatele se součtem jeho zakázek (#283, B4).
    Sčítají se jen smluvní ceny z částí akcí (registr/E-ZAK), odděleně od rozpočtu; fyzické
    osoby bez jména se do odkazu nedávají (zůstávají anonymní)."""
    html = build.sestav()
    # stránka a její směrování
    assert "function strankaDodavatele(" in html
    assert 'str==="dodavatel"' in html  # route v renderObsah
    # agregace z částí akcí, oddělená od rozpočtu
    assert "function DODget(" in html and "cena_po_dodatcich_s_dph" in html
    assert "Dodavatel města" in html
    # proklik z karty i z detailu jde přes dodOdkaz; anonymní FO se nelinkuje
    assert "const dodOdkaz=" in html and "/dodavatel/" in html
    assert 'jm==="fyzická osoba"' in html
    # pořád bez CDN
    assert "cdn." not in html and "fonts.googleapis" not in html and "Tailwind" not in html


def test_dodavatel_soucet_cen(tmp_path):
    """Součet zakázek dodavatele (#283, B4; nález Codexu v #307): cena po dodatcích, jinak původní s DPH;
    části bez ceny se nesčítají; fyzická osoba se nevypisuje; stejný dodavatel napříč akcemi se sloučí."""
    import json, re, shutil, subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("node není k dispozici")
    html = build.sestav()
    kod = "".join(re.search(p, html, re.S).group(0) for p in (
        r"const dodSlug=.*?;\n", r"let _DOD=null;\nfunction DODget\(\).*?return _DOD;\}"))
    P = [{"id": "a", "nazev": "A", "okruh": "x", "casti": [
            {"dodavatel": "Stavby s.r.o.", "role": "stavba", "cena_po_dodatcich_s_dph": 1500, "puvodni": {"s_dph": 1000}},
            {"dodavatel": "Projekt a.s.", "role": "projekt", "cena_po_dodatcich_s_dph": None, "puvodni": {"s_dph": 200}},
            {"dodavatel": "fyzická osoba", "role": "bozp", "puvodni": {"s_dph": 50}}]},
         {"id": "b", "nazev": "B", "okruh": "x", "casti": [
            {"dodavatel": "Stavby s.r.o.", "role": "stavba", "puvodni": {"s_dph": 700}},
            {"dodavatel": "Stavby s.r.o.", "role": "stavba", "puvodni": None}]}]
    js = (f"const P={json.dumps(P, ensure_ascii=False)};const kdo=d=>d;" + kod +
          ";const d=DODget();console.log(JSON.stringify(Object.values(d).map(x=>[x.slug,x.total,x.polozky.length])));")
    f = tmp_path / "t.js"
    f.write_text(js, encoding="utf-8")
    out = json.loads(subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout)
    assert sorted(out) == [["projekt-a-s", 200, 1], ["stavby-s-r-o", 2200, 3]]


def test_vnitrni_odkazy_bez_hash():
    """Po přechodu na čisté adresy (#307) nesmí nová část webu odkazovat na akci přes #id (přehled dodatků #302)."""
    import re
    html = build.sestav()
    assert not re.search(r'href="#\$\{(?:r\.)?p\.id\}"', html)


def test_dodatky_neuplna_cena_a_termin_s_cenou(tmp_path):
    """Nálezy Codexu (P2) v #302: dodatek bez ceny → „nejméně“; termín i u dodatku, který mění cenu."""
    import json, re, shutil, subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("node není k dispozici")
    m = re.search(r"function dodatkyRadky\(projekty\).*?\n\}\n", build.sestav(), re.S)
    projekty = [
        {"id": "a", "casti": [{"puvodni": {"s_dph": 1000}, "cena_po_dodatcich_s_dph": 1200,
                               "neuplne_cena_po_dodatcich_s_dph": ["dodatek č. 1 bez ceny"], "dodatky": [{}, {}]}]},
        {"id": "b", "casti": [{"puvodni": {"s_dph": 1000}, "cena_po_dodatcich_s_dph": 1100,
                               "dodatky": [{"duvod": {"text": "vícepráce (a změna termínu dokončení)"}}]}]},
    ]
    js = m.group(0) + "console.log(JSON.stringify(dodatkyRadky(" + json.dumps(projekty) + ").map(r=>[r.p.id,r.neu,r.term])));"
    f = tmp_path / "t.js"
    f.write_text(js, encoding="utf-8")
    out = json.loads(subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout)
    assert out == [["a", True, False], ["b", False, True]]


def test_karta_projektu_v_zasobniku():
    """#348: připravovaný projekt má vlastní kartu na /priprava-<id>, seznam na ni odkazuje a šablona částky nesčítá."""
    html = build.sestav()
    assert "function kartaPripravy(x)" in html
    assert 'if(h.startsWith("priprava-")){const x=zVse().find(' in html
    assert 'href="/priprava-${esc(p.id)}"' in html
    karta = html[html.index("function kartaPripravy(x)"):html.index("// ---------- Projekty (#434)")]
    assert "sm.s_dph+" not in karta and "sm.bez_dph+" not in karta


def test_karta_pripravy_napady_a_presmerovani():
    """#350: blok nápadů na kartě, odznak v seznamu a přesměrování na kartu investice."""
    html = build.sestav()
    assert 'class="kp-napady"' in html and 'class="zn-napad"' in html
    assert "projekt přešel do investic (#350)" in html


def test_karta_realizovaneho_projektu():
    """#350: realizovaný projekt ze zásobníku má kartu (odkazují na něj nápady), jen ho nevypisuje seznam."""
    html = build.sestav()
    assert 'const zVse=()=>Z.filter(x=>x.typ==="polozka");' in html
    assert 'const x=zVse().find(y=>"priprava-"+y.id===h)' in html
    assert "plnění stavební smlouvy ukončeno" in html and 'const hotovo=x.faze==="realizovano",krok=hotovo?4:1;' in html
    assert '(x.stavby||[]).filter(z=>z.stav==="ukončeno plnění")' in html   # doklad o dokončení (Codex #355)


def test_napady_na_karte_investice():
    """#350: blok nápadů občanů sdílí karta přípravy i karta investice."""
    html = build.sestav()
    assert "function blokNapadu(napady)" in html
    assert "${blokNapadu(p.napady)}" in html and "${blokNapadu(x.napady)}" in html


def test_stupen_pripravy_citace_a_nevime():
    """Stupeň z textu smlouvy má citaci; u obecného „projektu“ karta nepíše „zatím ne“, ale „nevíme“."""
    html = build.sestav()
    assert 'const obecnyProjekt=x.pripravenost.stupen==="projekt";' in html
    assert 'Podle textu smlouvy (${x.pripravenost.citace.strana?"str. "+x.pripravenost.citace.strana:' in html
    # citace ze skenu bez čísla strany (OCR Hlídače státu, 16. 12. 2026) nesmí ukázat „str. null“
    assert '"sken převedený na text Hlídačem státu"' in html
    assert '${t.strana?"strana "+t.strana:"text naskenované smlouvy na Hlídači státu"}' in html


def test_ilustracni_obrazky_akci():
    """#396: každý obrázek má akci, popis pro nevidomé, obě velikosti do 250 kB a na kartě štítek, že jde o AI ilustraci."""
    import json
    slozka = build.SABLONA.parent / "obr" / "akce"
    popisy = json.loads((slozka / "popisy.json").read_text(encoding="utf-8"))
    akce = {p["id"] for p in json.loads((build.KOREN / "data" / "projekty.json").read_text(encoding="utf-8"))}
    assert popisy and set(popisy) <= akce
    ocekavane = {f"{i}-{s}.webp" for i in popisy for s in (640, 1280)}
    assert {f.name for f in slozka.glob("*.webp")} == ocekavane
    for f in slozka.glob("*.webp"):
        assert f.stat().st_size <= 250_000, f.name
    for i, x in popisy.items():
        assert x["popis"].endswith("."), i
        assert set(x.get("faze", [])) <= {"pripravuje_se", "soutezi_se", "probiha", "dokonceno"}, i
    assert len({x["popis"] for x in popisy.values()}) == len(popisy)   # žádný popis zkopírovaný od jiné akce
    html = build.sestav()
    assert "Ilustrační obrázek (AI)" in html and popisy["auto-vz-970"]["popis"] in html


def test_vnitrni_odkazy_vedou_na_stranku_nebo_presmerovani(tmp_path):
    """#438: každý href="/…" v šabloně a mapě má cíl. U skládaných adres se ověřuje pevný začátek."""
    import re

    zdroj = build.SABLONA.read_text(encoding="utf-8") + (build.SABLONA.parent / "mapa.js").read_text(encoding="utf-8")
    alias = re.search(r"const ALIAS=\{(.*?)\};", zdroj).group(1)
    stranky = {"/", "/projekty", "/penize"} | {"/" + a for a in re.findall(r'"?([\w-]+)"?:"', alias)}
    soubory = {"/feed.xml"} | {"/obr/" + p.relative_to(build.SABLONA.parent / "obr").as_posix()
                              for p in (build.SABLONA.parent / "obr").rglob("*") if p.is_file()}
    # začátek skládané adresy → co ji ve směrovači obslouží
    skladane = {"/": "P.find(x=>x.id===h)", "/misto-": 'h.startsWith("misto-")', "/priprava-": 'h.startsWith("priprava-")',
                "/dodavatel/": 'str==="dodavatel"', "/projekty": 'str==="projekty"'}
    odkazy = re.findall(r"""href=\\?["'](/[^"'\\]*)""", zdroj)
    assert odkazy
    for odkaz in odkazy:
        pevne, _, promenne = odkaz.partition("${")
        if promenne:
            assert pevne in skladane and skladane[pevne] in zdroj, odkaz
        elif pevne == "/misto-":   # adresa dokončená spojením řetězců
            assert skladane[pevne] in zdroj, odkaz
        else:
            assert pevne.split("?")[0].split("#")[0] in stranky | soubory, odkaz


def test_vracene_obraty_se_v_sablone_neobjevi():
    """docs/HLAS.md, „Co Ondřej vrátil“: popisek „pro lidi“ a „této zásady“ se do rozhraní nevrací."""
    for soubor in ("sablona.html", "mapa.js"):
        radky = (build.KOREN / "web" / "site" / soubor).read_text(encoding="utf-8").splitlines()
        text = "\n".join(r for r in radky if not r.lstrip().startswith("//")).lower()   # komentáře v kódu návštěvník nevidí
        for obrat in ("pro lidi", "této zásady"):
            assert obrat not in text, (soubor, obrat)


def test_odkazy_zpet_na_trebonaci_cz():
    """#474: patička, karty, strategický plán a Peníze vedou na hlavní web; výpadek webu kartu nerozbije."""
    import json as _json
    html = build.sestav()
    for cesta in ("plan-mesta/", "projekty/", "podnety/", "rozpocty-obci/"):
        assert f'href="https://trebonaci.cz/{cesta}"' in html
    assert "${mistoProjektu(p.id)}" in html and '${mistoProjektu("priprava-"+x.id)}' in html
    assert 'fetch("https://trebonaci.cz/data/propojeni.json")' in html and ".catch(()=>{})" in html
    osy = {x["osa"] for n in ("projekty", "zasobnik")
           for p in _json.loads((build.KOREN / "data" / f"{n}.json").read_text(encoding="utf-8")) for x in p.get("sprm") or []}
    mapa = html.split("const OSA_WEB={", 1)[1].split("}", 1)[0]
    assert osy and all(f'"{o}":' in mapa for o in osy)
