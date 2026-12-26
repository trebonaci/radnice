// ---------- Časová osa projektů (Ondřej 24. 12. 2026): třetí zobrazení stránky Projekty ----------
// Barva = oblast jako na kartách a v mapě, výplň = fáze: příprava světlá, výběr dodavatele šrafovaný, stavba plná.
// Úseky a termíny počítá pipeline/harmonogram.py z datovaných dokladů, tady se jen kreslí do zvoleného období.
const OSA_FAZE = { priprava: "Příprava", soutez: "Výběr dodavatele", stavba: "Stavba", prubeh: "Průběh" };
const OSA_SKUPINY = [["realizace","Probíhá"],["zaplaceno","Zaplaceno, konec nezapsán"],["pripravuje","Studie a příprava"],["hotovo","Hotovo"]];
const OSA_KROK = 10;
const OSA = { vse: false, cele: new Set() };
const osaDen = d => Date.parse(d + "T00:00:00Z") / 864e5;
const osaMesic = (rok, mesic) => new Date(Date.UTC(rok,mesic,1)).toISOString().slice(0,10);

// jen celé uplynulé kalendářní měsíce, protože se píše „nejméně“
function osaDelka(od, doKdy) {
  const [r1,m1,d1] = od.split("-").map(Number), [r2,m2,d2] = doKdy.split("-").map(Number);
  const m = (r2-r1)*12 + m2-m1 - (d2 < d1 ? 1 : 0);
  if (m < 1) return pl(Math.max(1,osaDen(doKdy)-osaDen(od)),"den","dny","dní");
  const r = Math.floor(m/12), z = m % 12;
  return [r ? pl(r,"rok","roky","let") : "",z ? pl(z,"měsíc","měsíce","měsíců") : ""].filter(Boolean).join(" ");
}

// projekt ze seznamu + jeho úseky; termín se kreslí jen u rozestavěné akce a jen když ho smlouva uvádí datem
let _OSA_ID = null;
function osaRadek(e) {
  _OSA_ID ??= new Map(HARM.map(h => [h.typ + "/" + h.id,h]));
  const h = _OSA_ID.get(e.typ + "/" + e.id);
  if (!h?.useky.length) return { e, useky: [] };
  const hotovo = e.stav === "hotovo", puvodni = h.useky[h.useky.length-1], od = h.useky[0].od;
  // konec hotové akce jen z doloženého dokončení nebo ukončení plnění, nikdy z data posledního dokladu
  const konec = !hotovo ? null : (e.typ === "investice" && dokladHotovo(e.p)?.datum) || (puvodni.konec_jistota !== "posledni_doklad" && puvodni.do) || null;
  const useky = hotovo ? h.useky.map(u => u.otevreno ? { ...u,do: konec && konec > u.od ? konec : u.od,otevreno: false,neznamy: !konec } : { ...u,neznamy: !konec && u === puvodni }) :
    // zaplacená stavba bez zapsaného konce: pruh končí posledním dokladem, ne dneškem
    e.stav === "zaplaceno" ? h.useky.map(u => u.otevreno ? { ...u,do: [u.od,e.p.posledni_udalost?.datum || ""].sort()[1],otevreno: false,neznamy: true } : u) : h.useky;
  const posledni = useky[useky.length-1], plan = posledni.otevreno ? posledni.planovany_konec : null;
  // data fází jsou data dokladů: podpis smlouvy na stavbu nedokládá, kdy se začalo stavět
  const popis = hotovo ? (posledni.faze === "stavba" ? "Smlouva " + dat(posledni.od) + ", hotovo" : "Hotovo") + (konec ? " " + dat(konec) : ", datum neznáme") :
    e.typ === "zasobnik" && jenStudie(e.p) ? "Studie zadaná " + dat(od) :
    e.stav === "pripravuje" ? "V přípravě nejméně " + osaDelka(od,DNES) :
    e.stav === "zaplaceno" ? "Smlouva " + dat(posledni.od) + ", stavba zaplacená, " + nezapsano(e.p) :
    posledni.faze !== "stavba" ? "Běží nejméně od " + dat(od) :
    plan?.datum && plan.datum < DNES ? "Termín " + dat(plan.datum) + " uplynul, ukončení nezapsané" :
    "Smlouva " + dat(posledni.od) + (plan?.datum ? ", termín " + dat(plan.datum) : plan ? ", termín určen lhůtou" : ", termín neznáme");
  return { e, useky, od, konec, popis, plan: plan?.datum || null,
    doklady: e.typ === "zasobnik" && e.stav === "pripravuje" ? [...new Set(h.milniky.map(m => m.datum).filter(Boolean))] : [] };
}

function osaObdobi(radky) {
  const rok = +DNES.slice(0,4), mesic = +DNES.slice(5,7) - 1;
  const od = OSA.vse ? radky.map(r => r.od).sort()[0].slice(0,4) + "-01-01" : (rok-1) + "-01-01";
  const plany = radky.map(r => r.plan).filter(Boolean).sort(), posledni = plany[plany.length-1] || "";
  let konec = osaMesic(rok,mesic + 5);
  if (posledni >= konec) konec = osaMesic(+posledni.slice(0,4),+posledni.slice(5,7) + 1);
  return { od, konec };
}

function osaPruhy(r, x) {
  const usek = (trida, a, b) => '<i class="osa-u ' + trida + '" style="left:' + x(a).toFixed(2) + '%;width:' + Math.max(0,x(b)-x(a)).toFixed(2) + '%"></i>';
  let html = r.useky.map(u => {
    const b = u.do || DNES;
    if (x(b) <= 0) return "";
    return usek("u-" + u.faze + (x(u.od) < 0 ? " zleva" : "") + (u.otevreno || u.neznamy ? " otevreny" : ""),u.od,b).replace(/left:-[\d.]+%;width:[\d.]+%/,'left:0;width:' + x(b).toFixed(2) + '%');
  }).join("");
  html += r.doklady.filter(d => x(d) >= 0).map(d => '<i class="osa-d" style="left:' + x(d).toFixed(2) + '%"></i>').join("");
  if (r.plan) {
    if (r.plan > DNES) html += usek("u-plan",DNES,r.plan);
    html += '<i class="osa-t" style="left:' + x(r.plan).toFixed(2) + '%"></i>';
  }
  if (r.konec) html += '<i class="osa-h" style="left:' + x(r.konec).toFixed(2) + '%"></i>';
  return html;
}

function osaOdkaz(e) { return e.typ === "investice" ? "/" + e.id : e.typ === "zasobnik" ? "/priprava-" + e.id : ""; }

// projekt bez vlastní stránky (aktivita) odkazuje na zdroj posledního dokladu
function osaZdroj(e) {
  if (osaOdkaz(e)) return "";
  const m = posledniMilnik(e.p);
  return m?.url ? '<a class="osa-zdroj" href="' + esc(m.url) + '" target="_blank" rel="noopener">Zdroj: ' + esc(m.cislo || "doklad") + ' ↗</a>' : "";
}

function osaPrehled(r) {      // obsah bubliny a popis pro čtečku
  return r.useky.map(u => OSA_FAZE[u.faze] + (u.zacatek_pred_daty ? ": první doklad " : ": ") + dat(u.od) + (u.neznamy ? ", konec neznáme" : u.do ? " až " + dat(u.do) : ", trvá"))
    .concat(r.plan ? ["Termín podle smlouvy: " + dat(r.plan)] : []);
}

// hotové položky zásobníku harmonogram nekreslí, ale doklady mají
const osaHotovyZasobnik = r => r.e.typ === "zasobnik" && r.e.stav === "hotovo";

function osaHtml(items) {
  const vsechny = items.map(osaRadek), radky = vsechny.filter(r => r.useky.length);
  if (!items.length) return pjSeznam(items);
  const { od, konec } = radky.length ? osaObdobi(radky) : { od: DNES.slice(0,4) + "-01-01", konec: osaMesic(+DNES.slice(0,4)+1,0) }, a = osaDen(od), sirka = osaDen(konec) - a;
  const x = d => 100 * (osaDen(d) - a) / sirka;
  const carky = [];
  for (let rok = +od.slice(0,4); rok <= +konec.slice(0,4); rok++) for (const m of [0,3,6,9]) {
    const d = osaMesic(rok,m);
    if (d >= od && d < konec) carky.push({ x: x(d), rok: m ? 0 : rok, m });
  }
  const cara = (p, barva, w) => 'linear-gradient(' + barva + ',' + barva + ') ' + p.toFixed(2) + '% 0/' + w + 'px 100% no-repeat';
  const mrizka = [cara(x(DNES),"var(--cihla)",2),...carky.filter(c => c.rok || !OSA.vse).map(c => cara(c.x,c.rok ? "#a9b8bd" : "#e6ebec",1))].join(",");
  const MES = { 3: "duben", 6: "červenec", 9: "říjen" };
  const hlava = '<div class="osa-hlava" aria-hidden="true"><span class="osa-n"></span><span class="osa-p">' +
    carky.filter(c => c.x < 93).map(c => c.rok ? '<span class="rok" style="left:' + c.x.toFixed(2) + '%">' + c.rok + '</span>' :
      OSA.vse ? "" : '<span class="m m' + c.m + '" style="left:' + c.x.toFixed(2) + '%">' + MES[c.m] + '</span>').join("") +
    '<span class="dnes" style="left:' + x(DNES).toFixed(2) + '%">dnes</span></span></div>';

  const drive = radky.filter(r => r.konec && r.konec < od);
  const poradi = {
    realizace: (p,q) => (p.plan || "9999").localeCompare(q.plan || "9999") || p.od.localeCompare(q.od),
    zaplaceno: (p,q) => p.od.localeCompare(q.od),
    pripravuje: (p,q) => p.od.localeCompare(q.od),
    hotovo: (p,q) => (q.konec || "").localeCompare(p.konec || ""),
  };
  const radek = r => {
    const odkaz = osaOdkaz(r.e), z = odkaz ? "a" : "div";
    return '<li class="osa-r o-' + esc(r.e.okruh) + '" data-osa="' + r.e.typ + "/" + esc(r.e.id) + '"><' + z + (odkaz ? ' href="' + esc(odkaz) + '"' : ' tabindex="0"') +
      ' data-tip="' + esc(osaPrehled(r).join("|")) + '"><span class="osa-n"><b>' + esc(rozepis(r.e.p.nazev)) + '</b><small>' + esc(r.popis) + '</small><span class="sr">' + esc(osaPrehled(r).join(". ")) + '.</span>' + osaZdroj(r.e) + '</span>' +
      '<span class="osa-p" aria-hidden="true">' + osaPruhy(r,x) + '</span></' + z + '></li>';
  };
  const skupiny = OSA_SKUPINY.map(([stav,nazev]) => {
    const vse = vsechny.filter(r => r.e.stav === stav);
    const s = vse.filter(r => r.useky.length && !drive.includes(r)).sort(poradi[stav]), bez = vse.filter(r => !r.useky.length);
    if (!vse.length) return "";
    const n = OSA.cele.has(stav) ? s.length : Math.min(OSA_KROK,s.length), d = drive.filter(r => r.e.stav === stav).length;
    return '<section class="osa-s"><h2>' + nazev + ' <span>' + vse.length + '</span></h2>' + (s.length ? '<ul>' + s.slice(0,n).map(radek).join("") + '</ul>' : '') +
      (s.length > n ? '<p class="vic"><button type="button" class="tl" data-osa-cele="' + stav + '">Zobrazit všech ' + s.length + '</button></p>' : '') +
      (d ? '<p class="pozn">' + (d === 1 ? "1 projekt skončil" : d < 5 ? d + " projekty skončily" : d + " projektů skončilo") + ' před rokem ' + od.slice(0,4) + (d === 1 ? '. Ukáže ho' : '. Ukáže je') + ' volba Celé období.</p>' : '') +
      [[bez.filter(r => !osaHotovyZasobnik(r)), "Bez doloženého začátku"], [bez.filter(osaHotovyZasobnik), "Hotovo, na ose je nezobrazujeme"]].filter(([l]) => l.length).map(([l, nadpis]) =>
        '<p class="pozn">' + nadpis + ': ' + l.map(r => { const o = osaOdkaz(r.e), t = esc(rozepis(r.e.p.nazev));
        return '<span data-osa="' + r.e.typ + "/" + esc(r.e.id) + '">' + (o ? '<a href="' + esc(o) + '">' + t + '</a>' : t) + '</span>'; }).join(", ") + '.</p>').join("") + '</section>';
  }).join("");
  if (!radky.length) return '<div class="osa">' + skupiny + '</div>';
  const volba = (v, t) => '<button type="button" data-osa-obdobi="' + v + '" class="' + (OSA.vse === Boolean(v) ? "on" : "") + '" aria-pressed="' + (OSA.vse === Boolean(v)) + '">' + t + '</button>';
  return '<div class="osa" style="--mrizka:' + mrizka + '"><div class="osa-ovl"><div class="chips" role="group" aria-label="Období">' + volba("","Od roku " + (+DNES.slice(0,4)-1)) + volba("1","Celé období") + '</div>' +
    '<ul class="osa-legenda" aria-label="Legenda"><li><i class="osa-u u-priprava"></i>Příprava</li><li><i class="osa-u u-soutez"></i>Výběr dodavatele</li><li><i class="osa-u u-stavba"></i>Stavba</li><li><i class="osa-u u-prubeh"></i>Jiný průběh</li>' +
    '<li><i class="osa-t"></i>Termín podle smlouvy</li><li><i class="osa-h"></i>Hotovo</li><li><i class="osa-d"></i>Doklad o přípravě</li></ul></div>' +
    hlava + skupiny + '<p class="pozn osa-vys">Barva značí oblast. Fáze určují data dokladů: příprava začíná prvním, který máme, stavba podpisem smlouvy. Skutečné práce mohly začít jindy. Hotovo je většinou den, kdy E-ZAK uvádí ukončení stavební smlouvy. Rozmazaný konec znamená, že termín s datem neznáme.</p>' +
    '<div class="osa-tip" role="presentation" hidden></div></div>';
}

// bublina s daty fází u myši a při ovládání klávesnicí; na dotyku ji nahrazuje popis pod názvem a detail projektu
function osaUkaz(box, items) {
  box.innerHTML = osaHtml(items);
  const tip = box.querySelector(".osa-tip");
  if (!tip) return;
  const skryj = () => { tip.hidden = true; };
  const ukaz = (el, cx, cy) => {
    tip.innerHTML = el.dataset.tip.split("|").map(t => '<span>' + esc(t) + '</span>').join("");
    tip.hidden = false;
    tip.style.left = Math.max(8,Math.min(cx + 14,innerWidth - tip.offsetWidth - 8)) + "px";
    tip.style.top = (cy + tip.offsetHeight + 24 > innerHeight ? cy - tip.offsetHeight - 12 : cy + 18) + "px";
  };
  const osa = box.querySelector(".osa");
  osa.addEventListener("pointermove",e => {
    const el = e.pointerType === "mouse" && e.target.closest("[data-tip]");
    if (el) ukaz(el,e.clientX,e.clientY); else skryj();
  });
  osa.addEventListener("pointerleave",skryj);
  osa.addEventListener("focusin",e => {
    const el = e.target.closest("[data-tip]");
    if (!el || !el.matches(":focus-visible")) return skryj();
    const r = el.querySelector(".osa-p").getBoundingClientRect();
    ukaz(el,r.left,r.bottom - 14);
  });
  osa.addEventListener("focusout",skryj);
}
