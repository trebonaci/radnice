// Mapa používá stejné karty a doklady jako seznam projektů.
const GIS_STATES = {
  priprava: { label: "Připravuje se", color: "#8a3c00" },
  probiha: { label: "Probíhá", color: "#004bb3" },
  hotovo: { label: "Dokončeno", color: "#14623d" },
};
const GIS_SERVICE = { label: "Změny v místech a službách", color: "#790b88" };
// okruh stejný jako na ostatních stránkách (FO a okruhChips v sablona.html; je v adrese #mapa/<okruh>, 23. 11. 2026)
const gisFilters = { q: "", state: "", view: "map", selected: "" };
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

function gisProjects() {
  const geo = new Map(GIS.map(item => [item.typ + "/" + item.id, item]));
  function entry(p, type, changes = [], okruh = p.okruh) {
    const id = type + "/" + p.id;
    const loc = geo.get(id);
    const state = p.faze === "dokonceno" ? "hotovo" : p.faze === "probiha" ? "probiha" : "priprava";
    const topic = OBLAST[p.oblast] ? p.oblast : "jine";
    const places = (loc?.misto || []).filter(place => place.bod || place.linie?.length);
    return {
      id, p, type, state: type === "misto" ? "sluzby" : state, changes, places, geometry: loc?.geometrie,
      topic,
      topicLabel: OBLAST[topic],
      okruh: OKN[okruh] ? okruh : "rozvoj_sprava",
      approx: places.some(place => place.jistota !== "dolozeno"),
      text: bezDia([p.nazev,p.popis,OBLAST[topic],OKN[okruh]?.nazev,...changes.map(change => change.text),...places.map(place => place.nazev)].filter(Boolean).join(" ")),
    };
  }
  const services = M.flatMap(place => {
    const changes = ZM.filter(change => change.misto_id === place.id);
    return changes.length ? [entry(place,"misto",changes)] : [];
  });
  const unlocated = ZM.filter(change => !M.some(place => place.id === change.misto_id)).map(change =>
    entry({id:change.id,nazev:change.kdo || change.text,oblast:change.oblast},"misto",[change],change.okruh));
  return [...P.map(p => entry(p,"investice")), ...zPol().map(p => entry(p,"zasobnik")), ...services, ...unlocated]
    .sort((a,b) => a.p.nazev.localeCompare(b.p.nazev,"cs"));
}

function gisKpi(projects) {
  const n = t => projects.filter(p => p.type === "investice" && p.state === t).length;
  const karta = (l, v, s) => '<div class="kpi"><span>' + l + '</span><b>' + v + '</b><small>' + s + '</small></div>';
  return '<div class="kpis ak-kpi">' +
    karta("Celkem v mapě", projects.filter(p => p.geometry).length,
          "z " + projects.length + " " + (projects.length === 1 ? "vybrané akce nebo místa" : "vybraných akcí a míst")) +
    karta("Staví se", n("probiha"), "stavba podle dokladů probíhá") +
    karta("V přípravě", n("priprava"), "projektuje se nebo běží výběrové řízení") +
    karta("Dokončeno", n("hotovo"), "stavba podle dokladů skončila") + '</div>';
}
function gisHtml(projects) {
  return '<section><span class="eyebrow">Prostorová data města</span><h1 class="st" tabindex="-1">Mapa staveb, oprav a služeb</h1>' +
    '<p class="gis-intro">Najděte stavby, opravy a změny v místních službách podle ulice nebo okruhu.</p>' +
    '<div data-gis-kpi>' + gisKpi(projects) + '</div>' +
    '<div class="gis-controls">' +
    '<label>Hledat<input data-gis-query type="search" placeholder="Ulice, místo nebo název akce" value="' + esc(gisFilters.q) + '"></label>' +
    '<label>Co zobrazit<select data-gis-state><option value="">Vše</option><option value="stavby"' + (gisFilters.state==="stavby"?' selected':'') + '>Všechny stavby a opravy</option>' +
    Object.entries(GIS_STATES).map(([k,s]) => '<option value="' + k + '"' + (gisFilters.state===k?' selected':'') + '>' + s.label + '</option>').join("") +
    '<option value="sluzby"' + (gisFilters.state==="sluzby"?' selected':'') + '>Změny v místech a službách</option>' +
    '</select></label><div role="group" aria-label="Zobrazení">' +
    '<button type="button" data-gis-view="map">Mapa</button><button type="button" data-gis-view="list">Seznam</button></div></div>' +
    okruhChips("mapa") +
    '<p class="gis-summary" data-gis-summary aria-live="polite"></p>' +
    '<div class="gis-layout"><div class="gis-map-frame"><div class="gis-canvas" role="region" aria-label="Interaktivní mapa Třeboně"></div>' +
    '<p class="gis-status pozn" role="status"></p><div class="gis-tools"><button type="button" class="gis-reset">Ukázat celý výběr</button>' +
    '<ul class="gis-key" aria-label="Legenda mapy">' +
    Object.values(GIS_STATES).map(s => '<li><i aria-hidden="true" style="--gis-color:' + s.color + '"></i>' + s.label + '</li>').join("") +
    '<li><i class="gis-service" aria-hidden="true" style="--gis-color:' + GIS_SERVICE.color + '"></i>' + GIS_SERVICE.label + '</li>' +
    '</ul></div><p class="pozn">Přerušovaná značka označuje přibližnou polohu. Čára ukazuje ulici či trasu, rozsah prací ověřte v dokladech.</p></div>' +
    '<div class="gis-panel"><section class="gis-overlap" tabindex="-1" aria-label="Akce v okolí vybraného bodu"></section>' +
    '<section class="gis-card" tabindex="-1" aria-label="Vybraná akce"></section>' +
    '<section class="gis-results"><h2>Výsledky</h2><div class="gis-list"></div></section></div></div></section>';
}

function gisSymbol(entry) {
  return entry.type === "misto" ? GIS_SERVICE : GIS_STATES[entry.state];
}

function gisRow(entry) {
  const situation = !entry.geometry ? "Poloha není doložena" : entry.approx ? "Přibližná poloha" : "Poloha v mapě";
  return '<li><button type="button" class="gis-row" data-gis-project="' + esc(entry.id) + '" aria-pressed="' +
    (gisFilters.selected===entry.id) + '"><strong>' + esc(rozepis(entry.p.nazev)) + '</strong><small>' +
    gisSymbol(entry).label + ' · ' + situation + '</small></button></li>';
}

function zmRadek(change) {
  const page = stranaPdf(change.url);
  const where = "Usnesení " + (change.organ === "zastupitelstvo" ? "zastupitelstva" : "rady") + " z " + dat(change.datum) + (page ? ", str. " + page : "");
  const source = change.url ? '<a href="' + esc(change.url) + '" target="_blank" rel="noopener">' + esc(where) + '</a>' : esc(where);
  return '<li><span class="d">' + esc(dat(change.datum)) + '</span><div>' + esc(change.text) +
    '<small>' + (change.plati_od ? '<b>Platí od ' + esc(dat(change.plati_od)) + '.</b> ' : "") + source +
    (change.usneseni_cislo ? ' (' + esc(change.usneseni_cislo) + ')' : "") +
    (change.pro_obcany_ai ? ' <span class="ai-znacka" title="Shrnutí píše AI; citaci ověřuje kód, závazné je znění ve zdroji">AI</span>' : "") +
    '</small></div></li>';
}

function gisCard(entry) {
  const { p, type, approx, geometry, places } = entry;
  if (type === "misto") {
    const place = M.find(item => item.id === p.id);
    return '<h2>' + esc(p.nazev) + '</h2><p class="pozn">' + esc(OKN[entry.okruh].nazev) + '</p>' +
      '<ul class="zm">' + entry.changes.map(change => zmRadek(change,false)).join("") + '</ul>' +
      '<p class="pozn">' + (geometry ? 'Značka ukazuje adresu místa nebo sídlo služby.' : 'Změna je dostupná v seznamu bez značky na mapě.') + '</p>' +
      (place ? '<a class="gis-detail" href="/misto-' + esc(place.id) + '">Místo a související akce →</a>' : '');
  }
  let amount, priceLabel, href;
  if (type === "investice") {
    [priceLabel,amount] = hlavni(p);
    href = "/" + p.id;
  } else {
    const preparation = p.cena_pripravy?.smlouvy;
    if (preparation) {
      amount = [
        preparation.s_dph == null ? "" : kc(preparation.s_dph) + " s DPH",
        preparation.bez_dph == null ? "" : kc(preparation.bez_dph) + " bez DPH",
      ].filter(Boolean).join(" + ");
    }
    priceLabel = "smlouvy na přípravu";
    href = "/priprava-" + p.id;
  }
  const sources = [...new Set(places.map(place => place.zdroj).filter(Boolean))].join(" · ");
  return '<h2>' + esc(rozepis(p.nazev)) + '</h2><p class="pozn">' +
    esc((type === "investice" && stavText(p)) || gisSymbol(entry).label) + ' · ' + esc(OKN[entry.okruh].nazev) + '</p>' +
    (amount ? '<p><b>' + esc(amount) + '</b> · ' + esc(priceLabel) + '</p>' : '') +
    '<p class="pozn">' + (!geometry ? "Polohu zatím nemáme doloženou." :
      (approx ? "Přibližná poloha" : "Doložená poloha") + (sources ? " · " + esc(sources) : "") +
      (places.some(place => place.druh === "ulice") ? ". Čára může zahrnovat i úsek ulice mimo stavbu." : ".")) +
    '</p>' + places.filter(place => place.druh === 'usek' && place.zdroj_url?.startsWith('https://')).map(place =>
      '<p><a href="' + esc(place.zdroj_url) + '">' + esc(place.nazev || 'Doklad k rozsahu úseku') + '</a></p>'
    ).join('') + '<a class="gis-detail" href="' + esc(href) + '">' + (type === "investice" ? "Detail a doklady" : "Příprava a doklady") + ' →</a>';
}

// Je vrstva (bod nebo čára) na stejném místě jako kliknutá? Body se porovnávají jen s body a jen na
// stejné adrese (≤ GIS_BOD_M metrů, nezávisle na přiblížení), čáry jen s čárami (≤ GIS_CARA px od kliknutí).
// Dřív okruh v pixelech: v oddálené mapě se pak k domu s pečovatelskou službou přidala i škola o 100 m dál
// (Ondřej 16. 12. 2026). Značky, které se jen vizuálně překrývají, rozliší prohlížeč – klik dostane ta horní.
const GIS_BOD_M = 5, GIS_CARA = 4;
function gisNearPoint(L, map, layer, point, druh, latlng) {
  if (layer.getLatLng) return druh === "bod" && map.distance(layer.getLatLng(),latlng) <= GIS_BOD_M;
  if (layer.getLayers) return layer.getLayers().some(child => gisNearPoint(L,map,child,point,druh,latlng));
  if (druh !== "cara") return false;
  function nearLine(line) {
    if (Array.isArray(line[0])) return line.some(nearLine);
    return line.some((vertex,i) => i > 0 && L.LineUtil.pointToSegmentDistance(
      point, map.latLngToLayerPoint(line[i-1]), map.latLngToLayerPoint(vertex),
    ) <= GIS_CARA);
  }
  return layer.getLatLngs ? nearLine(layer.getLatLngs()) : false;
}

// ?kreslit[=<id>] v adrese zapne kreslení trasy; null = vypnuto
function gisKreslit() {
  const q = new URLSearchParams(location.search);
  return q.has("kreslit") ? q.get("kreslit") || "" : null;
}

function openGis(el) {
  const projects = gisProjects();
  const predchozi = document.body.dataset.str;
  zobraz(el,gisHtml(projects),"mapa","Mapa staveb, oprav a služeb");
  posun2(predchozi,"mapa");
  const layout = el.querySelector(".gis-layout");
  const frame = el.querySelector(".gis-map-frame");
  const canvas = el.querySelector(".gis-canvas");
  const message = el.querySelector(".gis-status");
  const reset = el.querySelector(".gis-reset");
  const result = el.querySelector(".gis-list");
  const card = el.querySelector(".gis-card");
  const overlap = el.querySelector(".gis-overlap");
  const summary = el.querySelector("[data-gis-summary]");
  let map, layers, L, pending, disposed;
  const shapes = new Map();
  let filtered = [];

  closeGis = () => {
    disposed = true;
    if (map) map.remove();
  };

  function showPanel(panel) {
    panel.focus({preventScroll:true});
    if (matchMedia("(max-width:760px)").matches) panel.scrollIntoView({block:"nearest"});
  }

  // Výchozí výřez drží Třeboňsko; vzdálené body (např. rybník mimo území města) do něj nezahrnuje,
  // pokud je v mapě i něco blíž. Na vzdálený bod se mapa přiblíží po jeho výběru.
  const OKOLI = [[48.94,14.68],[49.07,14.87]];
  function fit() {
    const okoli = L.latLngBounds(OKOLI), blizko = L.latLngBounds([]);
    layers.eachLayer(l => { const b = l.getBounds(); if (b.isValid() && okoli.contains(b.getCenter())) blizko.extend(b); });
    const bounds = blizko.isValid() ? blizko : layers.getBounds();
    if (bounds.isValid()) map.fitBounds(bounds,{padding:[28,28],maxZoom:16,animate:false});
    else map.setView([49.004,14.772],13,{animate:false});
  }

  function select(entry, fromList) {
    overlap.innerHTML = "";
    gisFilters.selected = entry.id;
    card.innerHTML = gisCard(entry);
    result.querySelectorAll("[data-gis-project]").forEach(b =>
      b.setAttribute("aria-pressed",String(b.dataset.gisProject === entry.id)));
    emphasize();
    const shape = shapes.get(entry.id);
    if (fromList && map && gisFilters.view === "map" && shape?.getBounds().isValid()) {
      map.fitBounds(shape.getBounds(),{padding:[35,35],maxZoom:17,animate:false});
    }
    showPanel(card);
  }

  function choose(event, entry) {
    // v režimu kreslení klik přidává bod trasy; klik na čáru dojde i do mapy, klik na značku ne (Leaflet ho
    // nepropouští), proto se bod ze značky přidá tady (nález Codexu v #379)
    if (drawing) { if (event.layer?.getLatLng && event.latlng) drawing.pridej(event.latlng); return; }
    if (!event.latlng) return select(entry,false);
    // Kliknutá značka: seznam jen pro body na stejné adrese (porovnává se poloha značky, ne kliknutí).
    // Kliknutá čára: seznam jen pro čáry přímo pod kurzorem. Body nad čárou mají přednost (leží nahoře).
    const bod = Boolean(event.layer?.getLatLng);
    const latlng = bod ? event.layer.getLatLng() : event.latlng;
    const point = map.latLngToLayerPoint(latlng);
    const nearby = filtered.filter(p => p.id === entry.id ||
      (shapes.has(p.id) && gisNearPoint(L,map,shapes.get(p.id),point,bod ? "bod" : "cara",latlng)));
    if (nearby.length === 1) return select(entry,false);
    overlap.innerHTML = '<h2>Akce na tomto místě</h2><ul>' + nearby.map(gisRow).join("") + '</ul>';
    showPanel(overlap);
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
    if (entry) {
      gisFilters.selected = entry.id;
      const shape = shapes.get(entry.id);
      if (shape?.getBounds().isValid()) map.fitBounds(shape.getBounds(),{padding:[35,35],maxZoom:17,animate:false});
    }
    update();
  }

  function emphasize() {
    // Je-li něco vybráno, kontejner dostane třídu; CSS pak ostatní značky a čáry potlačí (sešedí),
    // vybraná vynikne (obrys + zvětšení). Bez výběru se nepotlačuje nic.
    canvas.classList.toggle("gis-has-selection", Boolean(gisFilters.selected));
    for (const [id,shape] of shapes) {
      const current = id === gisFilters.selected;
      shape.setStyle({weight:current ? 9 : 6});
      shape.eachLayer(function mark(layer) {
        const element = layer.getElement?.();
        if (element) {
          if (element.tagName?.toLowerCase() === "path") element.classList.toggle("gis-sel",current);
          element.querySelector?.(".gis-pin")?.classList.toggle("selected",current);
        }
        layer.eachLayer?.(mark);
      });
    }
  }

  function redrawMap() {
    if (!layers) return;
    shapes.clear();
    layers.clearLayers();
    for (const entry of filtered) {
      if (!entry.geometry) continue;
      const color = gisSymbol(entry).color;
      const iconSize = entry.approx ? 22 : 16;
      const shape = L.geoJSON(entry.geometry,{
        style: {color,weight:6,opacity:1,dashArray:entry.approx ? "7 6" : null,className:"gis-path"},
        pointToLayer: (_,latlng) => L.marker(latlng,{
          title:entry.p.nazev + ' · ' + gisSymbol(entry).label,
          alt:entry.p.nazev + ' · ' + gisSymbol(entry).label,
          icon:L.divIcon({
            className:"gis-marker",iconSize:[iconSize,iconSize],
            html:'<span aria-hidden="true" class="gis-pin' + (entry.approx?' approx':'') + (entry.type==="misto"?' gis-service':'') + '" style="--gis-color:' + color + '"></span>',
          }),
        }),
      }).addTo(layers);
      shape.on("click",event => choose(event,entry));
      shapes.set(entry.id,shape);
    }
    emphasize();
  }

  async function ensureMap() {
    if (map || pending) return;
    pending = true;
    message.textContent = "Načítáme mapu…";
    reset.disabled = true;
    try {
      L = await loadLeaflet();
      if (disposed || gisFilters.view !== "map") return;
      // kolečko myši přibližuje (Ondřej 16. 12. 2026)
      map = L.map(canvas,{scrollWheelZoom:true, attributionControl:false,zoomControl:false});
      L.control.zoom({zoomInTitle:'Přiblížit',zoomOutTitle:'Oddálit'}).addTo(map);
      L.control.attribution({prefix:false}).addTo(map);
      // podklad: OpenStreetMap (rozhodnutí Ondřeje 23. 11. 2026 – ČÚZK ZTM byla špatně čitelná), mírně odbarvený
      // (třída gis-osm v mapa.css), aby barevné značky vynikly; letecký snímek dál z ČÚZK.
      // Dlaždice tile.openstreetmap.org: povolené při malém provozu s viditelnou atribucí (Tile Usage Policy).
      const osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom:19, className:"gis-osm",
        attribution:'© <a href="https://www.openstreetmap.org/copyright">přispěvatelé OpenStreetMap</a>',
      });
      const ortofoto = L.tileLayer("https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO_WM/MapServer/tile/{z}/{y}/{x}", {
        maxZoom:19, attribution:'© <a href="https://geoportal.cuzk.gov.cz">ČÚZK</a> – Ortofoto ČR',
      });
      const podklady = {"Mapa": osm, "Letecký snímek": ortofoto};
      const tiles = podklady["Mapa"].addTo(map);
      L.control.layers(podklady, null, {position:"topright", collapsed:false}).addTo(map);
      for (const vrstva of Object.values(podklady))
        vrstva.on("tileerror",() => { message.textContent = "Část podkladové mapy se nepodařilo načíst. Značky a seznam jsou dál k dispozici."; });
      layers = L.featureGroup().addTo(map);
      redrawMap();
      if (gisFilters.q || gisFilters.state || FO.okruh) fit();
      else map.setView([49.004,14.772],14,{animate:false});
      emphasize();
      if (gisKreslit() !== null) { startDrawing(); emphasize(); }
      message.textContent = "";
      reset.disabled = false;
    } catch {
      if (disposed) return;
      if (map) map.remove();
      map = layers = null;
      canvas.hidden = true;
      message.textContent = "Mapu se nepodařilo načíst. Akce a doklady najdete v seznamu níže.";
    } finally {
      pending = false;
    }
  }

  function refresh() {
    const words = koreny(gisFilters.q);
    const state = gisFilters.state;
    filtered = projects.filter(p => (!state || p.state === state || (state === "stavby" && p.type !== "misto")) &&
      (!FO.okruh || p.okruh === FO.okruh) && words.every(word => p.text.includes(word)));
    const mapped = filtered.filter(p => p.geometry);
    const missing = filtered.filter(p => !p.geometry);
    // dlaždice počítají stejný výběr jako mapa a seznam (okruh, hledání, stav – nález Codexu v #258)
    const kpi = el.querySelector("[data-gis-kpi]");
    if (kpi) kpi.innerHTML = gisKpi(filtered);
    summary.textContent = filtered.length ?
      pl(filtered.length,"výsledek","výsledky","výsledků") + " · v mapě " + mapped.length + " · bez polohy " + missing.length :
      "Výběru neodpovídá žádný záznam.";
    // výsledky po okruzích ve stejném pořadí jako na ostatních stránkách; v okruhu nejdřív akce se značkou
    result.innerHTML = OK.map(o => {
      const v = filtered.filter(p => p.okruh === o.id);
      if (!v.length) return "";
      const bez = v.filter(p => !p.geometry).length;
      return '<details class="gis-okruh o-' + o.id + '"><summary>' + esc(o.nazev) + ' <small>' +
        v.length + (bez ? ' · bez polohy ' + bez : '') + '</small></summary><ul>' +
        [...v.filter(p => p.geometry), ...v.filter(p => !p.geometry)].map(gisRow).join("") + '</ul></details>';
    }).join("");
    if (!filtered.some(p => p.id === gisFilters.selected)) {
      gisFilters.selected = "";
      card.innerHTML = "";
    } else card.innerHTML = gisCard(filtered.find(p => p.id === gisFilters.selected));
    overlap.innerHTML = "";
    redrawMap();
  }

  el.querySelector("[data-gis-query]").oninput = e => { gisFilters.q = e.target.value; refresh(); };
  el.querySelector("[data-gis-state]").onchange = e => { gisFilters.state = e.target.value; refresh(); if (map) fit(); };
  for (const panel of [result,overlap]) {
    panel.onclick = e => {
      const button = e.target.closest("[data-gis-project]");
      if (button) select(filtered.find(p => p.id === button.dataset.gisProject),panel === result);
    };
  }
  reset.onclick = fit;

  const views = el.querySelectorAll("[data-gis-view]");
  function setView(view) {
    gisFilters.view = view;
    frame.hidden = view === "list";
    layout.classList.toggle("is-list",frame.hidden);
    views.forEach(b => b.setAttribute("aria-pressed",String(b.dataset.gisView === view)));
    if (frame.hidden) {
      overlap.innerHTML = "";
    } else {
      canvas.hidden = false;
      if (map) map.invalidateSize();
      else ensureMap();
    }
  }
  views.forEach(b => b.onclick = () => setView(b.dataset.gisView));
  refresh();
  setView(gisFilters.view);
}
