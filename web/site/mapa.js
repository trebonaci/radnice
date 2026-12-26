// Mapa používá stejné karty a doklady jako seznam projektů.
// barva = oblast (stejná jako karty a filtr), stav = vzhled značky, aby šel poznat i bez barvy
const GIS_STATES = {
  priprava: { label: "Studie a příprava" },
  probiha: { label: "Probíhá" },
  zaplaceno: { label: "Zaplaceno, konec nezapsán" },
  hotovo: { label: "Dokončeno" },
};
// výběr určuje seznam Projekty (#434) – mapa nemá vlastní filtry a ukazuje totéž
const gisFilters = { selected: "" };
let closeGis;
let leafletAssets;

function loadLeaflet() {
  if (leafletAssets) return leafletAssets;
  // Leaflet 1.9.4 přibalený k webu (web/site/leaflet, licence BSD-2) – bez načítání z cizího CDN
  const base = "/leaflet/leaflet.";
  const css = document.createElement("link");
  css.rel = "stylesheet";
  css.href = base + "css";
  css.integrity = "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=";
  const script = document.createElement("script");
  script.src = base + "js";
  script.integrity = "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=";
  leafletAssets = Promise.all([css,script].map(tag => new Promise((resolve,reject) => {
    tag.crossOrigin = "anonymous";
    tag.onload = resolve;
    tag.onerror = reject;
    document.head.append(tag);
  }))).then(() => window.L).catch(error => {
    css.remove();
    script.remove();
    leafletAssets = null;
    throw error;
  });
  return leafletAssets;
}

// položky seznamu Projekty (pjFiltr v sablona.html) doplněné o polohu
function gisEntries(items) {
  const geo = new Map(GIS.map(item => [item.typ + "/" + item.id, item]));
  return items.map(({ typ, id: pid, p, stav, okruh }) => {
    const id = typ + "/" + pid;
    const loc = geo.get(id);
    const places = (loc?.misto || []).filter(place => place.bod || place.linie?.length);
    return {
      id, p, type: typ, okruh, places, geometry: loc?.geometrie,
      state: stav === "hotovo" || stav === "zaplaceno" ? stav : stav === "realizace" ? "probiha" : "priprava",
      approx: places.some(place => place.jistota !== "dolozeno"),
    };
  });
}
function gisHtml() {
  const tl = (akce, text, popis) => '<button type="button" data-gis-akce="' + akce + '"' + (popis ? ' aria-label="' + popis + '" title="' + popis + '"' : '') + '>' + text + '</button>';
  return '<p class="gis-summary" data-gis-summary aria-live="polite"></p>' +
    '<div class="gis-layout"><div class="gis-map-frame"><div class="gis-plocha">' +
    '<div class="gis-canvas" role="region" aria-label="Interaktivní mapa Třeboně"></div>' +
    '<div class="gis-podklad" role="group" aria-label="Podklad mapy"><button type="button" data-gis-podklad="mapa" aria-pressed="true">Mapa</button>' +
    '<button type="button" data-gis-podklad="letecky" aria-pressed="false">Letecký snímek</button></div>' +
    '<div class="gis-ovladani">' + tl("plus","+","Přiblížit") + tl("minus","−","Oddálit") + tl("vse","Vše","Ukázat celý výběr") + tl("cela","Zvětšit") + '</div>' +
    '<p class="gis-prsty" aria-hidden="true">Mapu posunete dvěma prsty</p>' +
    '<section class="gis-card" tabindex="-1" aria-label="Vybraný projekt" hidden></section></div>' +
    '<p class="gis-status pozn" role="status"></p>' +
    '<ul class="gis-key" aria-label="Legenda mapy">' +
    Object.entries(GIS_STATES).map(([id,s]) => '<li><i aria-hidden="true" class="gis-znak s-' + id + '"></i>' + s.label + '</li>').join("") +
    '<li><i aria-hidden="true" class="gis-shluk">3</i>Víc projektů u sebe</li></ul>' +
    '<p class="pozn">Barva značí oblast. Čára ukazuje ulici či trasu, rozsah prací ověřte v dokladech. Zda je poloha doložená, nebo přibližná, uvádí karta projektu.</p></div>' +
    '<section class="gis-results" aria-label="Projekty na mapě"><div class="gis-list"></div></section></div>';
}

function gisSymbol(entry) {
  return GIS_STATES[entry.state];
}

function gisRow(entry) {
  return '<li><button type="button" class="gis-row o-' + esc(entry.okruh) + '" data-gis-project="' + esc(entry.id) + '" aria-pressed="' +
    (gisFilters.selected===entry.id) + '"><i aria-hidden="true" class="gis-znak s-' + entry.state + '"></i><span><strong>' + esc(rozepis(entry.p.nazev)) + '</strong><small>' +
    gisSymbol(entry).label + (entry.geometry ? '' : ' · poloha není doložená') + '</small></span></button></li>';
}

function gisCard(entry) {
  const { p, type, approx, geometry, places } = entry;
  let amount, priceLabel, href, linkLabel;
  if (type === "investice") {
    [priceLabel,amount] = hlavni(p);
    href = "/" + p.id;
    linkLabel = "Průběh, ceny a doklady";
  } else if (type === "zasobnik") {
    const preparation = p.cena_pripravy?.smlouvy;
    if (preparation) {
      amount = [
        preparation.s_dph == null ? "" : kc(preparation.s_dph) + " s DPH",
        preparation.bez_dph == null ? "" : kc(preparation.bez_dph) + " bez DPH",
      ].filter(Boolean).join(" + ");
    }
    priceLabel = "cena přípravy";
    href = "/priprava-" + p.id;
    linkLabel = "Příprava a doklady";
  } else {
    href = posledniMilnik(p)?.url;
    linkLabel = "Doklad";
  }
  const sources = [...new Set(places.map(place => place.zdroj).filter(Boolean))].join(" · ");
  const inPlaces = M.filter(place => (type === "zasobnik" ? place.zasobnik : place.investice).some(item => item.id === p.id));
  return '<button type="button" class="gis-zavrit" data-gis-akce="zavrit" aria-label="Zavřít kartu">×</button>' +
    '<p class="gis-stitky"><span class="gis-stav">' + esc((type === "investice" && stavText(p)) || gisSymbol(entry).label) + '</span><span class="obl">' + esc(OKN[entry.okruh].nazev) + '</span></p>' +
    '<h2>' + esc(rozepis(p.nazev)) + '</h2>' +
    (amount ? '<p class="gis-cena"><b>' + esc(amount) + '</b> <span>' + esc(priceLabel) + '</span></p>' : '') +
    '<p class="pozn">' + (!geometry ? "Polohu zatím nemáme doloženou." :
      (approx ? "Přibližná poloha" : "Doložená poloha") + (sources ? " · " + esc(sources) : "") +
      (places.some(place => place.druh === "ulice") ? ". Čára může zahrnovat i úsek ulice mimo stavbu." : ".")) +
    '</p>' + places.filter(place => place.druh === 'usek' && place.zdroj_url?.startsWith('https://')).map(place =>
      '<p><a href="' + esc(place.zdroj_url) + '">' + esc(place.nazev || 'Doklad k rozsahu úseku') + '</a></p>'
    ).join('') + inPlaces.map(place => '<p>Místo: <a href="/misto-' + esc(place.id) + '">' + esc(rozepis(place.nazev)) + '</a></p>').join("") +
    (href ? '<a class="gis-detail" href="' + esc(href) + '">' + linkLabel + ' →</a>' : '');
}

// Leží čára do GIS_CARA px od kliknutí? Ulici sdílí i víc projektů, pak se nabídne výběr.
const GIS_CARA = 8, GIS_SHLUK = 40, GIS_ZOOM = 18;
function gisNearLine(L, map, layer, point) {
  if (layer.getLayers) return layer.getLayers().some(child => gisNearLine(L,map,child,point));
  const nearLine = line => Array.isArray(line[0]) ? line.some(nearLine) : line.some((vertex,i) => i > 0 &&
    L.LineUtil.pointToSegmentDistance(point,map.latLngToLayerPoint(line[i-1]),map.latLngToLayerPoint(vertex)) <= GIS_CARA);
  return layer.getLatLngs ? nearLine(layer.getLatLngs()) : false;
}

// místo značky: bod, u čáry polovina délky nejdelšího úseku; [lat, lng]
function gisKotva(g) {
  // poloha může mít i víc bodů nebo body a ulice dohromady (pipeline/mapa.py): přednost má čára, pak první bod
  const casti = g.type === "GeometryCollection" ? g.geometries : [g];
  const cary = casti.flatMap(c => c.type === "MultiLineString" ? c.coordinates : c.type === "LineString" ? [c.coordinates] : []);
  const body = casti.flatMap(c => c.type === "MultiPoint" ? c.coordinates : c.type === "Point" ? [c.coordinates] : []);
  const k = Math.cos(49 * Math.PI / 180), d = (a,b) => Math.hypot((a[0]-b[0])*k,a[1]-b[1]);
  const delka = c => c.reduce((s,b,i) => i ? s + d(c[i-1],b) : 0,0);
  const c = cary.slice().sort((a,b) => delka(b)-delka(a))[0];
  if (!c) return body.length ? [body[0][1],body[0][0]] : null;
  let zbyva = delka(c)/2;
  for (let i = 1; i < c.length; i++) {
    const u = d(c[i-1],c[i]);
    if (u >= zbyva && u) { const t = zbyva/u; return [c[i-1][1]+(c[i][1]-c[i-1][1])*t,c[i-1][0]+(c[i][0]-c[i-1][0])*t]; }
    zbyva -= u;
  }
  return [c[0][1],c[0][0]];
}

// Značky blíž než GIS_SHLUK px se spojí do jedné s počtem. Spojuje se, dokud jsou si dvě skupiny blízko,
// takže střed každé značky zůstane volný a jde na něj klepnout.
function gisShluky(polozky, naBod) {
  const s = polozky.map(p => { const b = naBod(p.kotva); return {x:b.x,y:b.y,clenove:[p]}; });
  for (let zmena = true; zmena;) {
    zmena = false;
    for (let i = 0; i < s.length; i++) for (let j = s.length-1; j > i; j--) {
      const a = s[i], b = s[j];
      if (Math.hypot(a.x-b.x,a.y-b.y) >= GIS_SHLUK) continue;
      const n = a.clenove.length, m = b.clenove.length;
      a.x = (a.x*n+b.x*m)/(n+m); a.y = (a.y*n+b.y*m)/(n+m); a.clenove.push(...b.clenove);
      s.splice(j,1); zmena = true;
    }
  }
  return s;
}

// ?kreslit[=<id>] v adrese zapne kreslení trasy; null = vypnuto
function gisKreslit() {
  const q = new URLSearchParams(location.search);
  return q.has("kreslit") ? q.get("kreslit") || "" : null;
}

function openGis(el) {
  el.innerHTML = gisHtml();
  const frame = el.querySelector(".gis-map-frame");
  const plocha = el.querySelector(".gis-plocha");
  const canvas = el.querySelector(".gis-canvas");
  const message = el.querySelector(".gis-status");
  const result = el.querySelector(".gis-list");
  const card = el.querySelector(".gis-card");
  const summary = el.querySelector("[data-gis-summary]");
  const mobil = matchMedia("(max-width:900px)"), dotyk = matchMedia("(pointer:coarse)");
  let map, L, cary, znacky, vybrana, podklady, pending, disposed, narrowed, cela = false;
  const shapes = new Map();       // id → viditelná čára projektu
  let projects = [], filtered = [];

  function zavri() {
    disposed = true;
    document.removeEventListener("keydown",klavesa);
    document.body.classList.remove("gis-bez-posunu");
    if (map) map.remove();
  }

  // Výchozí výřez drží Třeboňsko; vzdálené body (např. rybník mimo území města) do něj nezahrnuje,
  // pokud je v mapě i něco blíž. Na vzdálený bod se mapa přiblíží po jeho výběru.
  const OKOLI = [[48.94,14.68],[49.07,14.87]];
  // karta leží přes mapu: na počítači vlevo, na mobilu dole – vybrané místo má zůstat vedle ní
  const okraje = () => card.hidden ? {padding:[40,40]} : mobil.matches ?
    {paddingTopLeft:[40,70],paddingBottomRight:[70,card.offsetHeight+30]} :
    {paddingTopLeft:[card.offsetWidth+50,70],paddingBottomRight:[90,40]};
  function hranice(items) {
    const b = L.latLngBounds([]);
    for (const e of items) { b.extend(e.kotva); if (shapes.has(e.id)) b.extend(shapes.get(e.id).getBounds()); }
    return b;
  }
  function fit() {
    const okoli = L.latLngBounds(OKOLI), sPolohou = filtered.filter(e => e.kotva);
    const blizko = sPolohou.filter(e => okoli.contains(e.kotva)), b = hranice(blizko.length ? blizko : sPolohou);
    if (b.isValid()) map.fitBounds(b,{...okraje(),maxZoom:16,animate:false});
    else map.setView([49.004,14.772],13,{animate:false});
  }
  function vyrez() {
    if (narrowed) fit();
    else {
      // střed podle prostředního projektu, aby na telefonu bylo vidět město, ne okolní pole
      const k = filtered.filter(e => e.kotva).map(e => e.kotva), stred = i => k.map(b => b[i]).sort((a,b) => a-b)[k.length >> 1];
      map.setView(k.length ? [stred(0),stred(1)] : [49.004,14.772],14,{animate:false});
    }
  }

  function ukazKartu(html, okruh) {
    card.className = "gis-card" + (okruh ? " o-" + okruh : "");
    card.innerHTML = html;
    card.hidden = !html;
    card.scrollTop = 0;
  }
  function oznacRadek() {
    result.querySelectorAll("[data-gis-project]").forEach(b =>
      b.setAttribute("aria-pressed",String(b.dataset.gisProject === gisFilters.selected)));
  }
  function odznac() {
    gisFilters.selected = "";
    ukazKartu("");
    oznacRadek();
    if (map) nakresli();
  }

  function select(entry, zeSeznamu) {
    gisFilters.selected = entry.id;
    ukazKartu(gisCard(entry),entry.okruh);
    oznacRadek();
    if (map) {
      nakresli();
      if (entry.kotva) {
        const b = hranice([entry]);
        if (zeSeznamu || !map.getBounds().contains(entry.kotva)) map.fitBounds(b,{...okraje(),maxZoom:17,animate:false});
        else map.panInside(entry.kotva,{...okraje(),animate:false});
      }
    }
    if (zeSeznamu && (mobil.matches || !map)) (map ? plocha : card).scrollIntoView({block:map ? "start" : "nearest"});
    else if (!zeSeznamu && !mobil.matches) {   // posouvá se jen seznam, stránka stojí
      const r = result.querySelector('[aria-pressed="true"]');
      if (r) result.scrollTop += r.getBoundingClientRect().top - result.getBoundingClientRect().top - result.clientHeight/3;
    }
    card.focus({preventScroll:true});
  }

  // víc projektů na jedné adrese nebo v jedné ulici: výběr se nabídne přímo v mapě
  function nabidni(items, nadpis) {
    gisFilters.selected = "";
    oznacRadek();
    ukazKartu('<button type="button" class="gis-zavrit" data-gis-akce="zavrit" aria-label="Zavřít výběr">×</button><h2>' + nadpis +
      '</h2><ul>' + items.map(gisRow).join("") + '</ul>');
    nakresli();
    if (items[0].kotva) map.panInside(items[0].kotva,{...okraje(),animate:false});
    card.focus({preventScroll:true});
  }

  // Kreslení přibližné trasy (Ondřej 16. 12. 2026): adresa mapy s ?kreslit=<id akce> ukáže pod mapou
  // nástroj; klikání do mapy přidává body čáry a text pro `misto: - trasa:` v data/projekty/<id>.yaml
  // nebo v položce data/zasobnik.yaml se dá zkopírovat a poslat. Web sám nic neukládá.
  let drawing = null;
  function startDrawing() {
    const id = gisKreslit();
    // id v adrese je id akce (p.p.id); položky mapy mají id ve tvaru „<typ>/<id>“ (nález Codexu v #379)
    const entry = projects.find(p => p.p.id === id || p.id === id);
    const box = document.createElement("div");
    box.className = "gis-kresleni";
    box.innerHTML = '<h2>Zakreslit přibližnou trasu</h2><p class="pozn">' +
      (entry ? 'Akce: <b>' + esc(entry.p.nazev) + '</b>. ' : 'Do adresy doplňte id akce, např. <code>?kreslit=stezka-jatecni-nadrazni</code>. ') +
      'Klikáním do mapy přidávejte body trasy po sobě. Pak text zkopírujte a pošlete.</p>' +
      '<div class="gis-tools"><button type="button" data-kr="zpet">Zpět o bod</button>' +
      '<button type="button" data-kr="smazat">Smazat trasu</button><button type="button" data-kr="kopirovat">Kopírovat text</button></div>' +
      '<textarea readonly rows="8" aria-label="Text trasy pro data"></textarea>';
    frame.append(box);
    const text = box.querySelector("textarea");
    const body = [];
    const line = L.polyline([],{color:"#c00000",weight:4,dashArray:"6 5",interactive:false}).addTo(map);
    const vrcholy = L.layerGroup().addTo(map);
    function update() {
      line.setLatLngs(body);
      vrcholy.clearLayers();
      body.forEach(b => L.circleMarker(b,{radius:4,color:"#c00000",weight:2,fillOpacity:1,interactive:false}).addTo(vrcholy));
      text.value = (id ? "# " + id + (entry ? " – " + entry.p.nazev : "") + "\n" : "") +
        "misto:\n  - trasa:\n" + body.map(b => "      - [" + b[0].toFixed(6) + ", " + b[1].toFixed(6) + "]").join("\n") +
        "\n    popis: přibližná trasa zakreslená ručně\n";
    }
    const pridej = latlng => { body.push([latlng.lat,latlng.lng]); update(); };
    drawing = {pridej};
    map.doubleClickZoom.disable();
    map.on("click", e => pridej(e.latlng));
    box.onclick = e => {
      const b = e.target.closest("[data-kr]");
      if (!b) return;
      if (b.dataset.kr === "zpet") body.pop();
      if (b.dataset.kr === "smazat") body.length = 0;
      if (b.dataset.kr === "kopirovat") { text.select(); navigator.clipboard?.writeText(text.value); }
      update();
    };
    if (entry?.kotva) map.fitBounds(hranice([entry]),{padding:[35,35],maxZoom:17,animate:false});
    update();
  }

  const popisek = entry => entry.p.nazev + ' · ' + gisSymbol(entry).label;
  function znacka(latlng, html, velikost, popis, klik, okruh) {
    const m = L.marker(latlng,{keyboard:true,icon:L.divIcon({
      className:"gis-marker" + (okruh ? " o-" + okruh : ""),iconSize:[velikost,velikost],html})}).addTo(znacky);
    const e = m.getElement();
    e.setAttribute("role","button");
    e.setAttribute("aria-label",popis);
    if (!dotyk.matches) m.bindTooltip(esc(popis),{direction:"top",offset:[0,-16],className:"gis-napoveda"});
    // v režimu kreslení klik přidává bod trasy; klik na značku do mapy nedojde, proto se bod přidá tady (#379)
    m.on("click",ev => drawing ? drawing.pridej(ev.latlng) : klik());
    return e;
  }

  // Kreslí se znovu po každém přiblížení: co se překrývá, spojí se do jedné značky s počtem.
  // Vybraný projekt je mimo skupiny jako špendlík, který kliknutí propouští, takže sousedy nezakryje.
  function nakresli() {
    znacky.clearLayers();
    vybrana.clearLayers();
    const z = map.getZoom(), sel = filtered.find(e => e.id === gisFilters.selected);
    const ostatni = filtered.filter(e => e.kotva && e !== sel);
    for (const s of gisShluky(ostatni,k => map.project(k,z))) {
      const [e] = s.clenove;
      if (s.clenove.length === 1) {
        znacka(e.kotva,'<span aria-hidden="true" class="gis-znak s-' + e.state + '"></span>',40,popisek(e),() => select(e),e.okruh)
          .dataset.gisId = e.id;
        continue;
      }
      const okruhy = new Set(s.clenove.map(c => c.okruh));
      znacka(map.unproject([s.x,s.y],z),'<span aria-hidden="true" class="gis-shluk">' + s.clenove.length + '</span>',44,
        s.clenove.length + " projektů u sebe, klepnutím je rozdělíte",() => {
          const body = s.clenove.map(c => map.project(c.kotva,GIS_ZOOM));
          const rozptyl = Math.max(...body.map(a => Math.hypot(a.x-body[0].x,a.y-body[0].y)));
          if (rozptyl < GIS_SHLUK || z >= GIS_ZOOM) nabidni(s.clenove,"Projekty na tomto místě");
          else map.fitBounds(L.latLngBounds(s.clenove.map(c => c.kotva)),{...okraje(),maxZoom:GIS_ZOOM,animate:false});
        },okruhy.size === 1 ? e.okruh : "").dataset.gisId = s.clenove.map(c => c.id).join(" ");
    }
    for (const [id,shape] of shapes) shape.setStyle({weight:id === sel?.id ? 9 : 5,opacity:sel && id !== sel.id ? .45 : .95});
    if (sel?.kotva) {
      shapes.get(sel.id)?.bringToFront();
      L.marker(sel.kotva,{interactive:false,keyboard:false,zIndexOffset:1000,icon:L.divIcon({
        className:"gis-vybrany o-" + sel.okruh,iconSize:[40,52],iconAnchor:[20,52],
        html:'<svg viewBox="0 0 40 52" aria-hidden="true"><path d="M20 51C20 51 38 32 38 19a18 18 0 1 0-36 0c0 13 18 32 18 32z"/><circle cx="20" cy="19" r="7"/></svg>'})}).addTo(vybrana);
    }
  }

  function nakresliCary() {
    cary.clearLayers();
    shapes.clear();
    const barva = document.createElement("i");
    el.append(barva);
    for (const entry of filtered) {
      if (!entry.geometry || entry.geometry.type === "Point") continue;
      barva.className = "o-" + entry.okruh;
      const color = getComputedStyle(barva).getPropertyValue("--ok").trim() || "#00607d";
      const pointToLayer = (_, bod) => L.circleMarker(bod,{radius:5});   // další body téhož projektu
      const cara = styl => L.geoJSON(entry.geometry,{pointToLayer,style:{lineCap:"round",interactive:false,...styl}}).addTo(cary);
      cara({color:"#fff",weight:10,opacity:.9});
      shapes.set(entry.id,cara({color,weight:5,opacity:.95,dashArray:entry.state === "priprava" ? "2 9" : null}));
      // neviditelný široký pruh, aby šla čára trefit prstem
      const pruh = L.geoJSON(entry.geometry,{pointToLayer,style:{weight:28,opacity:0,className:"gis-pruh",bubblingMouseEvents:false}}).addTo(cary);
      pruh.on("click",ev => {
        if (drawing) return drawing.pridej(ev.latlng);
        const bod = map.latLngToLayerPoint(ev.latlng);
        const tady = filtered.filter(e => e.id === entry.id || (shapes.has(e.id) && gisNearLine(L,map,shapes.get(e.id),bod)));
        if (tady.length === 1) select(entry); else nabidni(tady,"Projekty v této ulici");
      });
      if (!dotyk.matches) {
        pruh.bindTooltip(esc(popisek(entry)),{sticky:true,className:"gis-napoveda"});
        pruh.on("tooltipopen",() => { if (gisFilters.selected === entry.id) pruh.closeTooltip(); });   // jméno už je na kartě
      }
    }
    barva.remove();
  }

  // celá obrazovka: na mobilu se v ní mapa posouvá jedním prstem, ve stránce dvěma (jeden posouvá stránku)
  function zvetsi(ano) {
    cela = ano;
    plocha.classList.toggle("gis-cela",ano);
    document.body.classList.toggle("gis-bez-posunu",ano);
    const b = plocha.querySelector('[data-gis-akce="cela"]');
    b.textContent = ano ? "Zmenšit" : "Zvětšit";
    if (!map) return;
    if (dotyk.matches) map.dragging[ano ? "enable" : "disable"]();
    map.invalidateSize({animate:false});
  }
  function klavesa(e) {
    if (e.key !== "Escape") return;
    if (!card.hidden) odznac();
    else if (cela) zvetsi(false);
  }
  document.addEventListener("keydown",klavesa);

  let prstyCas;
  canvas.addEventListener("touchmove",e => {
    if (cela || e.touches.length > 1) return;
    plocha.classList.add("gis-ukaz-prsty");
    clearTimeout(prstyCas);
    prstyCas = setTimeout(() => plocha.classList.remove("gis-ukaz-prsty"),1200);
  },{passive:true});

  frame.addEventListener("click",e => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.gisProject) return select(filtered.find(p => p.id === b.dataset.gisProject));
    const akce = b.dataset.gisAkce;
    if (akce === "zavrit") { odznac(); canvas.focus({preventScroll:true}); }
    if (akce === "cela") zvetsi(!cela);
    if (!map) return;
    if (akce === "plus") map.zoomIn();
    if (akce === "minus") map.zoomOut();
    if (akce === "vse") { odznac(); fit(); }
    if (b.dataset.gisPodklad) {
      for (const [id,vrstva] of Object.entries(podklady)) id === b.dataset.gisPodklad ? vrstva.addTo(map) : vrstva.remove();
      plocha.querySelectorAll("[data-gis-podklad]").forEach(x => x.setAttribute("aria-pressed",String(x === b)));
    }
  });

  async function ensureMap() {
    if (map || pending) return;
    pending = true;
    message.textContent = "Načítáme mapu…";
    try {
      L = await loadLeaflet();
      if (disposed) return;
      // kolečko myši přibližuje (Ondřej 16. 12. 2026)
      map = L.map(canvas,{scrollWheelZoom:true,attributionControl:false,zoomControl:false,dragging:!dotyk.matches,maxZoom:19});
      L.control.attribution({prefix:false}).addTo(map);
      // podklad: OpenStreetMap (rozhodnutí Ondřeje 23. 11. 2026 – ČÚZK ZTM byla špatně čitelná), zesvětlený
      // (třída gis-osm v mapa.css), aby značky vynikly; letecký snímek dál z ČÚZK.
      // Dlaždice tile.openstreetmap.org: povolené při malém provozu s viditelnou atribucí (Tile Usage Policy).
      podklady = {
        mapa: L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,className:"gis-osm",
          attribution:'© <a href="https://www.openstreetmap.org/copyright">přispěvatelé OpenStreetMap</a>'}),
        letecky: L.tileLayer("https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO_WM/MapServer/tile/{z}/{y}/{x}",{maxZoom:19,
          attribution:'© <a href="https://geoportal.cuzk.gov.cz">ČÚZK</a> – Ortofoto ČR'}),
      };
      for (const vrstva of Object.values(podklady))
        vrstva.on("tileerror",() => { message.textContent = "Část podkladové mapy se nepodařilo načíst. Značky a seznam fungují dál."; });
      podklady.mapa.addTo(map);
      cary = L.featureGroup().addTo(map);
      znacky = L.layerGroup().addTo(map);
      vybrana = L.layerGroup().addTo(map);
      nakresliCary();
      vyrez();
      nakresli();
      map.on("zoomend",nakresli);
      map.on("click",() => { if (!drawing && !card.hidden) odznac(); });
      if (gisKreslit() !== null) startDrawing();
      message.textContent = "";
    } catch {
      if (disposed) return;
      if (map) map.remove();
      map = null;
      plocha.hidden = true;
      frame.append(card);   // karta s odkazem na doklady musí fungovat i bez mapy
      message.textContent = "Mapu se nepodařilo načíst. Projekty a doklady najdete v seznamu.";
    } finally {
      pending = false;
    }
  }

  // items = výběr seznamu Projekty; zuzeny = něco je filtrované, mapa se přiblíží na výběr
  function ukaz(items, zuzeny) {
    projects = gisEntries(items);
    for (const e of projects) e.kotva = e.geometry ? gisKotva(e.geometry) : null;
    filtered = projects;
    narrowed = zuzeny;
    const mapped = filtered.filter(p => p.geometry);
    summary.textContent = filtered.length ?
      "V mapě " + mapped.length + " z " + filtered.length + " · bez doložené polohy " + (filtered.length - mapped.length) :
      "Mezi projekty, které sledujeme, takový není. Neznamená to, že neexistuje.";
    result.innerHTML = filtered.length ? '<ul>' + [...mapped,...filtered.filter(p => !p.geometry)].map(gisRow).join("") + '</ul>' : "";
    const sel = filtered.find(p => p.id === gisFilters.selected);
    if (!sel) gisFilters.selected = "";
    ukazKartu(sel ? gisCard(sel) : "",sel?.okruh);
    if (map) { nakresliCary(); vyrez(); nakresli(); }
    else ensureMap();
  }

  result.onclick = e => {
    const b = e.target.closest("[data-gis-project]");
    if (b) select(filtered.find(p => p.id === b.dataset.gisProject),true);
  };
  // najetí na řádek ukáže, kde projekt v mapě je
  const zvyrazni = (e, ano) => {
    const id = e.target.closest?.("[data-gis-project]")?.dataset.gisProject;
    if (id) for (const m of canvas.querySelectorAll(".gis-marker")) m.classList.toggle("gis-najeti",ano && m.dataset.gisId.split(" ").includes(id));
  };
  for (const [udalost,ano] of [["mouseover",true],["mouseout",false],["focusin",true],["focusout",false]])
    result.addEventListener(udalost,e => zvyrazni(e,ano));
  return { ukaz, zavri };
}
