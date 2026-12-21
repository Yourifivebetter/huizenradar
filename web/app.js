/* Zoekradar: gedeelde motor voor huizen en auto's.
   Een pagina (huizen.js / auto.js) levert een configuratie en roept ZR(config) aan.
   Lokaal praat dit met app.py; online zet auth.js window.ZR_API klaar (Supabase met inlog). */
'use strict';
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const url = u => /^https?:\/\//i.test(u || '') ? esc(u) : '#';
const nf = n => Number(n).toLocaleString('nl-NL');
const eur = n => n ? '€ ' + nf(n) : 'Prijs op aanvraag';
const eurK = n => n >= 1e6 ? '€ ' + nf(n / 1e6) + ' mln' : '€ ' + nf(n);
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;
const dag = t => new Date(t * 1000).toLocaleDateString('nl-NL', {day: 'numeric', month: 'long', year: 'numeric'});
const BRONNAMEN = {huislijn: 'Huislijn', makelaarsland: 'Makelaarsland', pararius: 'Pararius', ikwilhuren: 'ikwilhuren.nu', rotsvast: 'Rotsvast', hoekstra: 'Hoekstra en van Eck', remax: 'RE/MAX', vanderlinden: 'Van der Linden', era: 'ERA', '123wonen': '123Wonen',
  autoscout24: 'AutoScout24', marktplaats: 'Marktplaats', viabovag: 'ViaBOVAG', vanmossel: 'Van Mossel', broekhuis: 'Broekhuis', wensink: 'Wensink', poncenter: 'Pon Center', century: 'Century'};
const bronNaam = b => BRONNAMEN[b] || cap(b);
// verschil met vergelijkbare advertenties in hele procenten; uitschieters (vaak een invoerfout) tellen niet
const marktPct = i => { if (!i.marktprijs || !i.price) return null; const p = Math.round((i.price / i.marktprijs - 1) * 100); return p < -45 || p > 80 ? null : p };
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d } catch { return d } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)) } catch {} }
};
const ICONS = {
  heart: '<path d="M12 20.5 4.2 12.8a5 5 0 0 1 7.1-7.1l.7.7.7-.7a5 5 0 0 1 7.1 7.1z"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>', pin: '<path d="M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.800 12 21 12 21z"/><circle cx="12" cy="9.500" r="2.500"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>', down: '<path d="m6 9 6 6 6-6"/>', left: '<path d="m15 5-7 7 7 7"/>', right: '<path d="m9 5 7 7-7 7"/>',
  sliders: '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="3"/><circle cx="8" cy="17" r="3"/>',
  out: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>', map: '<path d="m9 4-6 2.500v13.500l6-2.500 6 2.500 6-2.500V4l-6 2.500zM9 4v13.500M15 6.500V20"/>',
  share: '<path d="M12 15V4M8 7.500 12 3.500l4 4M5 12v7a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-7"/>', cam: '<path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.500"/>',
  home: '<path d="m3 11 9-8 9 8M6 9v11h12V9M10 20v-6h4v6"/>', car: '<path d="M4 16v-4l2-5.500A2 2 0 0 1 8 5h8a2 2 0 0 1 2 1.500L20 12v4M3 12h18v6H3zM6 18v2M18 18v2M7 15h1M16 15h1"/>',
  mark: '<path d="M6 4h12v17l-6-4.500L6 21z"/>', exit: '<path d="M10 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h5M15 8l4 4-4 4M19 12H9"/>', sync: '<path d="M20 11a8 8 0 0 0-14.500-4L3 9.500M3 4v5.500h5.500M4 13a8 8 0 0 0 14.500 4l2.500-2.500M21 20v-5.500h-5.500"/>',
  aim: '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>'
};
const ic = n => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n]}</svg>`;
const RADAR = `<div class="radar" aria-hidden="true"><svg viewBox="-310 -310 620 620"><defs><linearGradient id="zw" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#c9f25c" stop-opacity="0"/><stop offset="1" stop-color="#c9f25c" stop-opacity=".34"/></linearGradient></defs>
<g fill="none" stroke="#2c6a72" stroke-width="1.500"><circle r="75"/><circle r="150"/><circle r="225"/><circle r="300"/><path d="M-300 0H300M0-300V300"/></g>
<path d="M0 0 0-300A300 300 0 0 1 212-212z" fill="url(#zw)"/><path d="M0 0 212-212" stroke="#c9f25c" stroke-width="2.500"/>
<g fill="#c9f25c"><circle cx="92" cy="-150" r="8"/><circle cx="-128" cy="-60" r="5"/><circle cx="64" cy="118" r="6"/><circle cx="-60" cy="190" r="4"/><circle cx="196" cy="56" r="5"/></g><circle cx="92" cy="-150" r="18" fill="none" stroke="#c9f25c" stroke-opacity=".5" stroke-width="2"/></svg></div>`;
const LOGO = '<svg viewBox="0 0 40 40" aria-hidden="true"><g fill="none" stroke="#c9f25c" stroke-width="3" stroke-linecap="round"><path d="M35 20a15 15 0 1 1-15-15"/><path d="M27.500 20a7.500 7.500 0 1 1-7.500-7.500"/><path d="M20 20 32 8"/></g><circle cx="32" cy="8" r="4" fill="#c9f25c"/></svg>';

const LOCAAL = p => {
  const j = async (u, o) => { const r = await fetch(u, o); if (!r.ok) throw Error((await r.json().catch(() => ({}))).error || 'fout ' + r.status); return r.json() };
  const qs = o => { const q = new URLSearchParams(); for (const [k, v] of Object.entries(o)) [].concat(v).forEach(x => q.append(k, x)); return q };
  return p === 'auto'
    ? {zoek: o => j('/api/auto/zoek?' + qs(o)), facetten: o => j('/api/auto/facetten?' + qs(o)), een: k => j('/api/auto/auto?' + qs({id: k})), ververs: () => j('/api/auto/ververs', {method: 'POST'}), status: () => j('/api/auto/status'), bronnen: () => j('/api/bronnen')}
    : {zoek: o => j('/api/zoek?' + qs(o)), facetten: () => j('/api/facetten'), een: k => j('/api/woning?' + qs({k})), ververs: () => j('/api/ververs', {method: 'POST'}), status: () => j('/api/status'), bronnen: () => j('/api/bronnen')};
};

/* ---- locaties (PDOK, dienst van de overheid) ---- */
const ALIAS = {'den bosch': "'s-Hertogenbosch", 'sgravenhage': "'s-Gravenhage", 's gravenhage': "'s-Gravenhage"};
async function plaatsen(q) {
  q = q.trim(); const pc = /^\d{4}/.test(q);
  const u = new URL('https://api.pdok.nl/bzk/locatieserver/search/v3_1/suggest');
  u.search = new URLSearchParams({rows: 6, fq: 'type:' + (pc ? 'postcode' : 'woonplaats'), fl: 'weergavenaam,type,centroide_ll', q: pc ? q.replace(/\s/g, '') : ALIAS[q.toLowerCase()] || q});
  const docs = (await (await fetch(u)).json()).response.docs, seen = new Set(), out = [];
  for (const d of docs) {
    const m = d.centroide_ll.match(/-?[\d.]+/g), w = d.weergavenaam.split(', ');
    let naam, bij;
    if (d.type === 'postcode') { const [, p, pl] = d.weergavenaam.match(/(\d{4}\s?[A-Z]{2}) (.+)$/) || []; if (!p) continue; naam = (q.replace(/\s/g, '').length > 4 ? p : p.slice(0, 4)) + ' ' + pl; bij = '' }
    else { naam = w[0].replace(/^'s-Gravenhage$/, 'Den Haag').replace(/^'s-Hertogenbosch$/, 'Den Bosch'); bij = w[2] || '' }
    if (seen.has(naam + bij)) continue; seen.add(naam + bij);
    out.push({naam, bij, lat: (+m[1]).toFixed(5), lon: (+m[0]).toFixed(5)});
  }
  return out;
}

function toast(t) { $('.toast')?.remove(); const d = document.createElement('div'); d.className = 'toast'; d.setAttribute('role', 'status'); d.textContent = t; ($('dialog[open]') || document.body).append(d); setTimeout(() => d.remove(), 3200) }

function ZR(C) {
  const API = window.ZR_API ? window.ZR_API(C.soort) : LOCAAL(C.soort);
  const auto = C.soort === 'auto', NAAM = n => nf(n) + ' ' + (n === 1 ? C.een : C.meer);
  const STRALEN = [2, 5, 10, 15, 25, 50, 100];
  let S = {}, FX = store.get('zr_fx_' + C.soort, null), ITEMS = [], R = null, seq = 0, open = null, laatsteQ = null, KZ = store.get('zr_meer_' + C.soort, false);
  let favs = new Set(store.get(C.favKey, [])), gezien = new Set(store.get('zr_gezien_' + C.soort, []));
  // "Nieuw" = erbij gekomen sinds het vorige bezoek (bezoeken binnen 6 uur tellen als één bezoek)
  const V = store.get('zr_bezoek_' + C.soort, {vorig: 0, nu: 0}), nu = Date.now() / 1000;
  if (nu - V.nu > 21600) { V.vorig = V.nu; V.nu = nu; store.set('zr_bezoek_' + C.soort, V) }
  const grens = Math.max(V.vorig, nu - 7 * 86400);
  const nieuw = i => V.vorig > 0 && i.first_seen > grens;

  /* ---- pagina-opbouw ---- */
  $('#app').innerHTML = `
  <header class="top"><a class="logo" href="./" aria-label="Zoekradar, naar huizen">${LOGO}Zoekradar</a>
   <nav class="tabs" aria-label="Onderdelen"><a href="./" ${auto ? '' : 'aria-current="page"'}>${ic('home')}Huizen</a><a href="auto.html" ${auto ? 'aria-current="page"' : ''}>${ic('car')}Auto's</a></nav>
   <div class="acts"><button class="tb" id="favb" aria-pressed="false" aria-label="Favorieten">${ic('heart')}<span>Favorieten</span><span class="num" id="favn"></span></button>
    <div class="menu"><button class="tb" id="savb" aria-expanded="false" aria-label="Bewaarde zoekopdrachten">${ic('mark')}<span>Bewaard</span><span class="num" id="savn"></span></button><div class="panel r" id="savp" hidden></div></div>
    ${API.uit ? `<button class="tb" id="uit" aria-label="Uitloggen">${ic('exit')}<span>Uitloggen</span></button>` : `<button class="tb" id="ververs" aria-label="Bronnen verversen">${ic('sync')}<span>Ververs</span></button>`}</div></header>
  <section class="hero">${RADAR}<h1 id="tot" aria-live="polite">${cap(C.meer)} zoeken</h1><p id="waar"></p>
   <form class="search" id="zf" role="search">${C.hero}
    <div class="f wide"><label class="sr" for="loc">Plaats of postcode</label>${ic('pin')}<input class="inp" id="loc" placeholder="Plaats of postcode" autocomplete="off" role="combobox" aria-expanded="false" aria-controls="sug" aria-autocomplete="list"><button type="button" class="x" id="locx" aria-label="Locatie wissen" hidden>${ic('x')}</button><ul class="sug" id="sug" role="listbox" hidden></ul></div>
    <div class="f small rad"><label class="sr" for="straal">Straal</label><select id="straal">${STRALEN.map(k => `<option value="${k}">+ ${k} km</option>`).join('')}</select></div>
    <button class="btn lime">Zoeken</button></form></section>
  <section class="filters" id="filters" aria-label="Filters"><div class="mbar"><button class="btn line" id="fopen">${ic('sliders')}Filters<span class="num" id="fn" hidden></span></button><select id="sort2" aria-label="Sorteren">${C.sorteer.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select></div>
   <div class="fsheet"><div class="fhead">Filters<button class="sq" id="fx" aria-label="Filters sluiten">${ic('x')}</button></div><div class="fbody" id="fb"></div>
   <div class="ffoot"><button class="btn line" data-wis="alles">Wissen</button><button class="btn lime" id="ftoon">Toon resultaten</button></div></div></section>
  <main id="res"><div class="chips" id="chips"></div><div class="bar"><p id="tel"></p>${C.opKaart ? `<button class="btn line" id="kaartb" aria-pressed="false">${ic('map')}Kaart</button>` : ''}<label>Sorteren <select id="sort">${C.sorteer.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select></label></div><div id="kaartvak" hidden><div id="kaart"></div><p class="sub" id="kaartuit" role="status"></p></div><div class="grid" id="grid"></div><nav class="pager" id="pager" aria-label="Pagina's"></nav></main>
  <div class="vbar" id="vbar" hidden><span id="vtel"></span><button class="btn lime" id="vtoon">Vergelijken</button><button class="link" id="vwis">Wissen</button></div>
  <footer><div id="bron"></div><div><button class="link" id="statusb">Status per bron</button></div><div>Niet elke site geeft het volledige aanbod vrij. Controleer prijs en gegevens altijd bij de aanbieder.</div></footer>
  <dialog id="item" aria-label="Details"></dialog><dialog id="extra"></dialog>`;

  /* ---- toestand en adresbalk ---- */
  const DELEN = C.filters.flatMap(f => f.delen.map(d => ({...d, f})));
  const geldig = {}; // sleutel -> controlefunctie
  for (const d of DELEN) {
    if (d.t === 'bereik') for (const k of [d.min, d.max]) k && (geldig[k] = v => /^\d{1,9}$/.test(v));
    if (d.t === 'een') geldig[d.k] = v => /^\d{1,4}$/.test(v);
    if (d.t === 'vink') geldig[d.k] = v => v === (d.uit ? '0' : '1');
    if (d.t === 'tekst') geldig[d.k] = v => v.length < 80;
  }
  const lijsten = DELEN.filter(d => d.t === 'lijst').map(d => d.k), prijs = DELEN.find(d => d.min === 'prijs_min');
  Object.assign(geldig, {sorteer: v => C.sorteer.some(s => s[0] === v), pagina: v => /^[1-9]\d{0,4}$/.test(v), loc: v => v.length < 80, lat: v => v > 50 && v < 54, lon: v => v > 3 && v < 8, straal: v => STRALEN.includes(+v), q: v => v.length < 80, offer: v => v === 'huur', fav: v => v === '1'});
  function lees() {
    const q = new URLSearchParams(location.search), o = {};
    for (const [k, v] of q) { if (lijsten.includes(k)) (o[k] ||= []).push(v); else if (v && Object.hasOwn(geldig, k) && geldig[k](v)) o[k] = v }
    if (!(o.lat && o.lon && o.loc)) { delete o.lat; delete o.lon; delete o.loc; delete o.straal }
    return o;
  }
  function adres(o = S, extra = {}) {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries({...o, ...extra})) if (v != null && v !== '') [].concat(v).forEach(x => q.append(k, x));
    const s = q.toString(); return location.pathname + (s ? '?' + s : '');
  }
  function apiVraag() {
    if (S.fav) return {favs: [...favs], ...(S.sorteer && {sorteer: S.sorteer}), pagina: S.pagina || '1'};
    const o = {...S, pagina: S.pagina || '1'}; delete o.loc;
    for (const d of DELEN) { if (d.t === 'vink' && d.uit) { delete o[d.k]; if (!S[d.k]) o[d.api] = '1' } if (d.t === 'lijst' && d.ruw && o[d.k]) o[d.k] = o[d.k].flatMap(v => opties(d).find(x => x.v === v)?.ruw || []).concat(opties(d).some(x => o[d.k].includes(x.v)) ? [] : ['-']) }
    if (!auto) o.offer = S.offer || 'koop';
    if (o.lat) o.straal ||= '10';
    return o;
  }
  const opties = d => d.opties(FX || {}, S);
  function zet(k, v) {
    if (v == null || v === '' || (Array.isArray(v) && !v.length)) delete S[k]; else S[k] = v;
    delete S.pagina;
  }
  let tm;
  function gewijzigd(direct) {
    history.replaceState(history.state, '', adres()); sync(); clearTimeout(tm); tm = setTimeout(zoek, direct ? 0 : 220);
  }

  /* ---- filterbalk ---- */
  const vat = d => { // korte samenvatting van een deel
    if (d.t === 'bereik') { const a = S[d.min], b = S[d.max], f = d.f2 || d.fmt; return a && b ? f(+a) + ' – ' + f(+b) : a ? 'vanaf ' + f(+a) : b ? 'tot ' + f(+b) : '' }
    if (d.t === 'een') return S[d.k] ? d.kort(S[d.k]) : '';
    if (d.t === 'vink') return S[d.k] ? d.kort : '';
    if (d.t === 'tekst') return S[d.k] ? '“' + S[d.k] + '”' : '';
    const v = S[d.k] || []; return !v.length ? '' : v.length < 3 ? v.map(x => d.label?.(x) || x).join(', ') : v.length + ' gekozen';
  };
  const telt = d => d.t === 'lijst' ? (S[d.k] || []).length : d.t === 'bereik' ? +!!(S[d.min] || S[d.max]) : +!!S[d.k];
  $('#fb').innerHTML = C.filters.map((f, x) => `<div class="dd" data-f="${x}" ${f.meer ? 'data-meer' : ''}><button type="button" aria-expanded="false" aria-controls="p${x}"><b>${f.naam}</b><em></em>${ic('down')}</button><div class="panel" id="p${x}" role="group" aria-label="${f.naam}"></div></div>`).join('') + `<button type="button" class="btn line" id="more"></button>`;
  function deelHtml(d, x) {
    const kop = d.kop ? `<h3>${d.kop}</h3>` : '';
    if (d.t === 'bereik') {
      const st = d.stappen(S), sel = (k, leeg) => { if (!k) return ''; const v = S[k], l = v && !st.includes(+v) ? [...st, +v].sort((a, b) => a - b) : st; return `<label>${leeg}<select data-zet="${k}"><option value="">Geen ${leeg === 'Vanaf' ? 'minimum' : 'maximum'}</option>${l.map(n => `<option value="${n}" ${+v === n ? 'selected' : ''}>${d.fmt(n)}</option>`).join('')}</select></label>` };
      return `<div>${kop}<div class="${d.min && d.max ? 'two' : ''}">${sel(d.min, 'Vanaf')}${sel(d.max, 'Tot')}</div></div>`;
    }
    if (d.t === 'een') return `<div>${kop}<div class="pills">${[['', d.alle || 'Alle'], ...d.keuzes].map(([v, l]) => `<button type="button" data-een="${d.k}" data-v="${v}" aria-pressed="${(S[d.k] || '') === v}">${l}</button>`).join('')}</div></div>`;
    if (d.t === 'vink') return `<label class="opt"><input type="checkbox" data-vink="${d.k}" value="${d.uit ? 0 : 1}" ${S[d.k] ? 'checked' : ''}><span>${d.naam}</span></label>`;
    if (d.t === 'tekst') return `<div>${kop}<input class="inp" data-tekst="${d.k}" value="${esc(S[d.k])}" placeholder="${d.plek}" aria-label="${d.kop}" enterkeyhint="search"></div>`;
    const o = opties(d); if (!o.length) return `<p class="hint">${FX ? d.leeg?.(S) || 'Geen keuzes beschikbaar.' : 'Keuzes laden…'}</p>`;
    let g = null;
    return `${o.length > 14 ? `<div class="find">${ic('search')}<input class="inp" data-vind placeholder="${d.vind || 'Zoek in de lijst'}" aria-label="${d.vind || 'Zoek in de lijst'}" autocomplete="off"></div>` : ''}<div class="opts" data-l="${x}">${o.map(p => (p.g && p.g !== g ? `<h4>${g = p.g}</h4>` : '') + `<label class="opt"><input type="checkbox" data-lijst="${d.k}" value="${esc(p.v)}" ${(S[d.k] || []).includes(p.v) ? 'checked' : ''}><span>${esc(p.label || p.v)}</span>${p.n ? `<small>${nf(p.n)}</small>` : ''}</label>`).join('')}</div>`;
  }
  function paneel(el) {
    const f = C.filters[el.dataset.f];
    $('.panel', el).innerHTML = f.delen.map(deelHtml).join('') + `<div class="pfoot"><button type="button" class="link" data-wis="${el.dataset.f}">Wissen</button><button type="button" class="btn main" data-dicht>Klaar</button></div>`;
  }
  const smal = () => matchMedia('(max-width:860px)').matches;
  function klap(el, aan, focus) {
    if (open && open !== el) klap(open, false);
    const b = $('button', el), p = $('.panel', el);
    if (aan) { paneel(el); el.classList.add('open'); p.classList.remove('r'); if (!smal() && p.getBoundingClientRect().right > innerWidth - 16) p.classList.add('r') }
    else { el.classList.remove('open'); if (focus) b.focus() }
    b.setAttribute('aria-expanded', aan); open = aan ? el : null;
    if (aan && !smal()) $('[data-vind]', p)?.focus();
  }
  function meer() {
    $$('.dd[data-meer]').forEach(d => d.hidden = !KZ); const n = DELEN.filter(d => d.f.meer).reduce((a, d) => a + telt(d), 0);
    $('#more').innerHTML = KZ ? 'Minder filters' : `${ic('sliders')}Meer filters${n ? `<span class="num">${n}</span>` : ''}`; $('#more').setAttribute('aria-expanded', KZ);
  }
  function chips() {
    if (S.fav) return '';
    const c = [];
    if (S.loc) c.push([`${S.loc}, ${S.straal || 10} km`, 'loc']);
    if (S.q) c.push([`“${S.q}”`, 'q']);
    for (const d of DELEN) {
      if (d.t === 'lijst') (S[d.k] || []).forEach(v => c.push([d.label?.(v) || v, d.k, v]));
      else if (telt(d)) c.push([(d.chip ? d.chip + ' ' : '') + vat(d), d.t === 'bereik' ? d.min + ',' + d.max : d.k]);
    }
    return c.map(([l, k, v]) => `<button class="chip" data-chip="${k}" ${v != null ? `data-v="${esc(v)}"` : ''} aria-label="Filter ${esc(l)} verwijderen">${esc(l)}${ic('x')}</button>`).join('') + (c.length ? `<button class="link" data-wis="alles">Alles wissen</button><button class="link" id="bewaar">Zoekopdracht bewaren</button>` : '');
  }
  function sync() {
    $$('.dd').forEach(el => { const t = C.filters[el.dataset.f].delen.map(vat).filter(Boolean).join(', '); $('em', el).textContent = t; el.classList.toggle('set', !!t) });
    meer(); $('#chips').innerHTML = chips();
    const n = DELEN.reduce((a, d) => a + telt(d), 0); $('#fn').hidden = !n; $('#fn').textContent = n;
    $('#sort').value = $('#sort2').value = S.sorteer || C.sorteer[0][0];
    if (document.activeElement !== $('#loc')) $('#loc').value = S.loc || '';
    $('#locx').hidden = !S.loc; $('#straal').value = S.straal || '10';
    const q = $('#q'); if (q && document.activeElement !== q) q.value = S.q || '';
    $$('[name=offer]').forEach(r => r.checked = r.value === (S.offer || 'koop'));
    $('#filters').hidden = !!S.fav; $('#favb').setAttribute('aria-pressed', !!S.fav); telFav(); bewaardN();
  }
  const telFav = () => { $('#favn').textContent = favs.size; $('#favn').hidden = !favs.size };

  /* ---- vergelijken ---- */
  const VGL = new Map(), extra = $('#extra');
  const vbar = () => { $('#vbar').hidden = !VGL.size; document.body.classList.toggle('vgl-aan', !!VGL.size); $('#vtel').textContent = `${VGL.size} van 3 geselecteerd`; $('#vtoon').disabled = VGL.size < 2; $$('[data-vgl]').forEach(b => b.setAttribute('aria-pressed', VGL.has(b.dataset.vgl))) };
  function wisselVgl(k, item) {
    if (VGL.has(k)) VGL.delete(k); else if (VGL.size >= 3) toast('Je kunt er maximaal 3 vergelijken'); else VGL.set(k, item);
    vbar();
  }
  const venster = (titel, inhoud) => { extra.setAttribute('aria-label', titel); extra.innerHTML = `<div class="sheet"><div class="ihead"><b>${titel}</b><button class="sq" data-xsluit aria-label="Sluiten">${ic('x')}</button></div><div class="xb">${inhoud}</div></div>`; if (!extra.open) extra.showModal(); document.body.classList.add('lock') };
  const xdicht = () => { extra.close(); extra.innerHTML = ''; if (!dlg.open) document.body.classList.remove('lock') };
  extra.addEventListener('cancel', e => { e.preventDefault(); xdicht() });
  async function toonVgl() {
    venster('Vergelijken', '<p class="hint">Laden…</p>');
    const l = await Promise.all([...VGL].map(async ([k, i]) => ({k, i: await API.een(k).catch(() => null) || i})));
    if (!extra.open) return;
    const d = l.map(x => ({...x, c: C.kaart(x.i), d: C.detail(x.i)}));
    const namen = [...new Set(d.flatMap(x => x.d.kern.filter(r => r[1]).map(r => r[0])))];
    const waarde = (x, n) => x.d.kern.find(r => r[0] === n)?.[1] || '–';
    const rij = (kop, cel) => `<tr><th scope="row">${kop}</th>${d.map(x => `<td>${cel(x)}</td>`).join('')}</tr>`;
    venster('Vergelijken', `<div class="vtab"><table><thead><tr><td></td>${d.map(x => { const f = x.i.images?.[0] || x.i.image; return `<th scope="col">${f ? `<img src="${url(C.foto(f, 'kaart'))}" alt="">` : ''}<span>${esc(x.c.naam)}</span><small>${esc(x.c.sub)}</small></th>` }).join('')}</tr></thead><tbody>
      ${rij('Prijs', x => `<b>${eur(x.i.price)}</b>`)}${namen.map(n => rij(n, x => esc(waarde(x, n)))).join('')}${rij('', x => x.d.links.slice(0, 1).map(a => `<a class="btn line" href="${url(a.url)}" rel="noreferrer">Bekijk${ic('out')}</a>`).join(''))}</tbody></table></div>`);
  }

  /* ---- status per bron ---- */
  async function toonStatus() {
    venster('Status per bron', '<p class="hint">Laden…</p>');
    let r; try { r = await API.bronnen() } catch { return extra.open && venster('Status per bron', '<p class="hint">Het overzicht ophalen lukt nu niet.</p>') }
    if (!extra.open) return;
    const meld = Object.fromEntries((r.meldingen || []).map(m => [m.bron, m.melding]));
    const oud = Date.now() / 1000 - 48 * 3600, los = Object.keys(meld).filter(b => !r.bronnen.some(x => x.bron === b)), l = r.bronnen.sort((a, b) => a.soort.localeCompare(b.soort) || b.n - a.n);
    venster('Status per bron', `<div class="vtab"><table class="stat"><thead><tr><th>Bron</th><th>Soort</th><th>Aantal</th><th>Laatst gezien</th></tr></thead><tbody>${l.map(b => `<tr><td>${esc(bronNaam(b.bron))}</td><td>${b.soort === 'auto' ? "Auto's" : 'Huizen'}</td><td>${nf(b.n)}</td><td>${b.laatst ? new Date(b.laatst * 1000).toLocaleString('nl-NL', {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'}) : '–'}${b.laatst < oud ? ' <span class="tag sold">Niet recent</span>' : ''}${meld[b.bron] ? ` <span class="tag sold">Let op</span><small class="meld">${esc(meld[b.bron])}. Er is niets gewist.</small>` : ''}</td></tr>`).join('')}</tbody></table></div>${los.map(b => `<p class="hint"><b>${esc(bronNaam(b))}</b>: ${esc(meld[b])}.</p>`).join('')}<p class="hint">Database: ${nf(Math.round(r.db / 1048576))} MB van 500 MB (gratis abonnement).</p>`);
  }

  /* ---- kaartweergave ---- */
  let kaartAan = false, K = null, laag = null, kseq = 0;
  const LEAF = 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet';
  const leaflet = () => window.L ? Promise.resolve() : leaflet.p ||= new Promise((ok, fout) => {
    const c = Object.assign(document.createElement('link'), {rel: 'stylesheet', href: LEAF + '.css', integrity: 'sha384-sHL9NAb7lN7rfvG5lfHpm643Xkcjzp4jFvuavGOndn6pjVqS6ny56CAt3nsEVT4H', crossOrigin: ''});
    const s = Object.assign(document.createElement('script'), {src: LEAF + '.js', integrity: 'sha384-cxOPjt7s7Iz04uaHJceBmS+qpjv2JkIHNVcuOrM+YHwZOmJGBXI00mdUXEq65HTH', crossOrigin: '', onload: ok, onerror: () => { leaflet.p = null; fout() }});
    document.head.append(c, s);
  });
  const GEO = store.get('zr_geo', {});
  const kaal2 = s => String(s || '').toLowerCase().replace(/^'s-gravenhage$/, 'den haag').replace(/^'s-hertogenbosch$/, 'den bosch').replace(/[^a-z0-9]/g, '');
  async function punt(i) {
    const sleutel = [i.address, i.postcode, i.city].join('|');
    if (sleutel in GEO) return GEO[sleutel];
    const u = new URL('https://api.pdok.nl/bzk/locatieserver/search/v3_1/free');
    u.search = new URLSearchParams({q: [i.address, i.postcode, i.city].filter(Boolean).join(' '), fq: 'type:(adres OR weg OR postcode)', rows: 1, fl: 'centroide_ll,woonplaatsnaam'});
    const d = (await (await fetch(u)).json()).response.docs[0];
    const m = d && kaal2(d.woonplaatsnaam) === kaal2(i.city) && d.centroide_ll.match(/-?[\d.]+/g);
    return GEO[sleutel] = m ? [+m[1], +m[0]] : 0;
  }
  async function tekenKaart() {
    const n = ++kseq, vak = $('#kaartvak'); if (!C.opKaart) return;
    vak.hidden = !kaartAan || !ITEMS.length; $('#kaartb').setAttribute('aria-pressed', kaartAan);
    if (vak.hidden) return;
    const uit = $('#kaartuit'); uit.textContent = 'Kaart laden…';
    try { await leaflet() } catch { return uit.textContent = 'De kaart laden lukt nu niet.' }
    if (n !== kseq) return;
    if (!K) { K = window.L.map('kaart', {scrollWheelZoom: false}).setView([52.15, 5.3], 7); window.L.tileLayer('https://service.pdok.nl/brt/achtergrondkaart/wmts/v2_0/standaard/EPSG:3857/{z}/{x}/{y}.png', {maxZoom: 19, attribution: 'Kaart: Kadaster'}).addTo(K); laag = window.L.layerGroup().addTo(K) }
    laag.clearLayers(); K.invalidateSize();
    const lijst = ITEMS.slice(), punten = [];
    const p = await Promise.all(lijst.map(i => punt(i).catch(() => null)));
    if (n !== kseq) return;
    store.set('zr_geo', Object.fromEntries(Object.entries(GEO).slice(-1500)));
    lijst.forEach((i, x) => {
      if (!p[x]) return; punten.push(p[x]);
      const el = document.createElement('button'); el.className = 'pop'; el.innerHTML = `<b>${eur(i.price)}</b><span>${esc(i.address || '')}, ${esc(i.city || '')}</span>`; el.onclick = () => toonItem(C.sleutel(i), i, true);
      window.L.circleMarker(p[x], {radius: 9, color: '#07363c', weight: 2, fillColor: '#c9f25c', fillOpacity: 1}).bindPopup(el).addTo(laag);
    });
    if (punten.length) K.fitBounds(punten, {padding: [30, 30], maxZoom: 15});
    const mis = lijst.length - punten.length;
    uit.textContent = `${punten.length} van de ${lijst.length} woningen op deze pagina staan op de kaart.` + (mis ? ` Van ${mis} is het adres niet gevonden (bijvoorbeeld in het buitenland).` : '');
  }

  /* ---- zoeken ---- */
  const skelet = () => Array(8).fill('<div class="card skel"><div class="pic"></div><div class="cb"><i style="width:50%;height:22px"></i><i style="width:80%"></i><i style="width:60%"></i></div></div>').join('');
  async function facetten() {
    const v = {}; if (auto && S.merk) v.merk = S.merk;
    const f = await API.facetten(v); FX = f;
    if (!v.merk) store.set('zr_fx_' + C.soort, f);
    if (auto && S.model) { const ok = S.model.filter(m => (f.modellen || []).includes(m)); if (ok.length !== S.model.length) { zet('model', ok); gewijzigd() } }
    const h = $('#huur'); if (h) h.hidden = !(f.aanbod || []).includes('huur') && S.offer !== 'huur';
    if (open && !$('.panel [data-l]', open)) paneel(open);
  }
  async function zoek() {
    const n = ++seq; laatsteQ = adres();
    const leeg = (i, h, p, k = '') => { ITEMS = []; kseq++; if (C.opKaart) $('#kaartvak').hidden = true; $('#grid').innerHTML = `<div class="none">${ic(i)}<h2>${h}</h2><p>${p}</p>${k}</div>`; $('#pager').innerHTML = ''; $('#tel').textContent = '' };
    if (S.fav) { $('#waar').textContent = 'Bewaard in deze browser' } else $('#waar').textContent = S.loc ? `Binnen ${S.straal || 10} km van ${S.loc}` : 'In heel Nederland';
    if (S.fav && !favs.size) { $('#tot').textContent = 'Nog geen favorieten'; return leeg('heart', 'Bewaar wat je mooi vindt', `Klik op het hartje bij een ${C.een} en je vindt die hier terug.`, `<button class="btn main" id="terug">Terug naar zoeken</button>`) }
    if (!ITEMS.length) $('#grid').innerHTML = skelet(); $('#grid').classList.add('busy');
    let r;
    try {
      if (!FX && DELEN.some(d => d.ruw && S[d.k])) await facetten();
      r = await API.zoek(apiVraag());
    } catch (e) {
      if (n !== seq) return; $('#grid').classList.remove('busy'); $('#tot').textContent = 'Zoeken lukt nu niet';
      return leeg('sync', 'De verbinding met het aanbod mislukte', 'Controleer je internet en probeer het opnieuw. Blijft het misgaan, vernieuw dan de pagina.', '<button class="btn main" id="opnieuw">Probeer opnieuw</button>');
    }
    if (n !== seq) return; // er is al een nieuwere zoekopdracht
    const pag = Math.ceil(r.totaal / r.per), p = +(S.pagina || 1);
    if (p > pag && pag > 0) { S.pagina = String(pag); history.replaceState(history.state, '', adres()); return zoek() }
    R = r; ITEMS = r.items; $('#grid').classList.remove('busy');
    $('#tot').textContent = S.fav ? nf(r.totaal) + (r.totaal === 1 ? ' favoriet' : ' favorieten') : nf(r.totaal) + ' ' + C.titel(S, r.totaal);
    $('#ftoon').textContent = 'Toon ' + NAAM(r.totaal);
    if (!r.totaal) leeg('search', S.fav ? 'Je favorieten zijn niet meer te koop' : 'Niets gevonden', S.fav ? 'De advertenties zijn van de sites verdwenen.' : 'Maak je zoekgebied groter of haal een filter weg.', S.fav ? '' : '<button class="btn main" data-wis="alles">Alle filters wissen</button>');
    else {
      $('#grid').innerHTML = ITEMS.map(kaart).join('');
      const weg = S.fav ? favs.size - r.totaal : 0;
      $('#tel').textContent = `${nf((p - 1) * r.per + 1)} tot ${nf(Math.min(p * r.per, r.totaal))} van ${nf(r.totaal)}` + (weg > 0 ? `. ${weg} niet meer beschikbaar` : '');
      pager(p, pag); tekenKaart();
    }
    $('#bron').innerHTML = `<b>Bronnen</b> ${Object.entries(r.per_bron || {}).map(([k, v]) => `${esc(C.bron(k))} (${nf(v)})`).join(', ')}` + (r.laatst ? `<br><b>Bijgewerkt</b> ${new Date(r.laatst * 1000).toLocaleString('nl-NL', {weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit'})}` : '');
  }
  function pager(p, n) {
    if (n < 2) return $('#pager').innerHTML = '';
    const set = [...new Set([1, p - 1, p, p + 1, n])].filter(x => x > 0 && x <= n).sort((a, b) => a - b); let v = 0;
    $('#pager').innerHTML = `<button data-p="${p - 1}" ${p < 2 ? 'disabled' : ''} aria-label="Vorige pagina">${ic('left')}</button>` + set.map(x => { const g = x - v > 1 ? '<span>…</span>' : ''; v = x; return g + `<button data-p="${x}" ${x === p ? 'aria-current="page"' : ''} aria-label="Pagina ${x}">${nf(x)}</button>` }).join('') + `<button data-p="${p + 1}" ${p >= n ? 'disabled' : ''} aria-label="Volgende pagina">${ic('right')}</button>`;
  }
  const daling = i => i.prev_price && i.price && i.prev_price > i.price;
  const hart = (k, c) => `<button class="${c}" data-hart="${esc(k)}" aria-pressed="${favs.has(k)}" aria-label="Favoriet">${ic('heart')}</button>`;
  const marktKaart = i => { const p = marktPct(i); return p === null || Math.abs(p) < 5 ? '' : `<span class="markt ${p < 0 ? 'laag' : ''}">${Math.abs(p)}% ${p < 0 ? 'onder' : 'boven'} vergelijkbare</span>` };
  const marktUitleg = i => { const p = marktPct(i); if (p === null) return ''; const wat = auto ? `${nf(i.markt_n)} auto's van hetzelfde model en bouwjaar, met ongeveer dezelfde kilometerstand en motor` : `${nf(i.markt_n)} vergelijkbare woningen in ${esc(i.city)}, gerekend per m²`;
    return `<div class="marktblok"><span class="markt ${p < -4 ? 'laag' : ''}">${Math.abs(p) < 5 ? 'Rond de gebruikelijke prijs' : `${Math.abs(p)}% ${p < 0 ? 'onder' : 'boven'} vergelijkbare`}</span><p class="hint">Gebruikelijk is ongeveer ${eur(i.marktprijs)} (middelste prijs van ${wat}). Staat, uitvoering en ligging zijn niet meegewogen.</p></div>` };
  const prijsHtml = i => `<div class="price">${eur(i.price)}${i.offer === 'huur' && i.price ? ' <small>per maand</small>' : ''}${daling(i) ? `<s>${eur(i.prev_price)}</s>` : ''}</div>`;
  function kaart(i, n) {
    const k = C.sleutel(i), c = C.kaart(i), foto = (i.images && i.images[0]) || i.image;
    const t = [c.status && `<span class="tag sold">${esc(c.status)}</span>`, nieuw(i) && '<span class="tag new">Nieuw</span>', daling(i) && '<span class="tag down">Prijs verlaagd</span>', gezien.has(k) && !nieuw(i) && '<span class="tag">Bekeken</span>'].filter(Boolean).join('');
    return `<article class="card ${c.status ? 'sold' : ''}"><div class="pic">${ic(auto ? 'car' : 'home')}${foto ? `<img src="${url(C.foto(foto, 'kaart'))}" ${n > 3 ? 'loading="lazy"' : ''} alt="">` : ''}<div class="tags">${t}</div>${i.n_images > 1 ? `<span class="cam">${ic('cam')}${i.n_images}</span>` : ''}</div>${hart(k, 'heart')}<button class="vgl" data-vgl="${esc(k)}" data-n="${n}" aria-pressed="${VGL.has(k)}">Vergelijk</button>
    <div class="cb">${prijsHtml(i)}${marktKaart(i)}<h2 class="name"><a href="${esc(adres(S, {id: k}))}" data-n="${n}">${esc(c.naam)}</a></h2><div class="sub clip" title="${esc(c.sub)}">${esc(c.sub)}</div><div class="facts">${c.feiten.filter(Boolean).map(x => `<span>${x}</span>`).join('')}</div><div class="cf">${c.voet}</div></div></article>`;
  }
  // foto die niet laadt: laat het pictogram zien in plaats van een kapot plaatje
  document.addEventListener('error', e => { if (e.target.tagName === 'IMG') e.target.remove() }, true);

  /* ---- detailvenster ---- */
  const dlg = $('#item'); let G = {f: [], k: 0}, IT = null;
  async function toonItem(k, licht, duw) {
    if (duw) history.pushState({zr: 1}, '', adres(S, {id: k}));
    IT = k; gezien.delete(k); gezien.add(k); store.set('zr_gezien_' + C.soort, [...gezien].slice(-600));
    if (licht) teken(licht); else dlg.innerHTML = `<div class="sheet"><div class="ihead"><b>Laden…</b><button class="sq" data-sluit aria-label="Sluiten">${ic('x')}</button></div></div>`;
    if (!dlg.open) dlg.showModal(); document.body.classList.add('lock');
    let vol; try { vol = await API.een(k) } catch {}
    if (IT !== k) return;
    if (vol) teken(vol, true); else if (!licht) dlg.innerHTML = `<div class="sheet"><div class="ihead"><b></b><button class="sq" data-sluit aria-label="Sluiten">${ic('x')}</button></div><div class="none" style="border:0">${ic('search')}<h2>Deze advertentie is er niet meer</h2><p>Waarschijnlijk is die verkocht of door de aanbieder verwijderd.</p></div></div>`;
  }
  function teken(i, vol) {
    const k = C.sleutel(i), c = C.kaart(i), d = C.detail(i), f = i.images && i.images.length ? i.images : i.image ? [i.image] : [], oud = G.k, y = $('.sheet', dlg)?.scrollTop || 0;
    G = {f, k: vol && oud < f.length ? oud : 0}; if (!vol) G.k = 0;
    const links = d.links.map((l, x) => `<a class="btn ${x ? 'line' : 'main'}" href="${url(l.url)}" rel="noreferrer">${esc(l.tekst)}${ic('out')}</a>`).join('');
    const oms = i.description && i.description.trim().length > 30 ? i.description.trim() : '';
    dlg.innerHTML = `<div class="sheet"><div class="ihead"><b class="clip">${esc(c.naam)}</b><button class="sq" data-deel aria-label="Link delen">${ic('share')}</button>${hart(k, 'sq')}<button class="sq" data-sluit aria-label="Sluiten">${ic('x')}</button></div>
    <div class="gal"><div class="stage"></div>${f.length > 1 ? `<button class="nav p" data-foto="-1" aria-label="Vorige foto">${ic('left')}</button><button class="nav n" data-foto="1" aria-label="Volgende foto">${ic('right')}</button><span class="cnt"></span><div class="thumbs">${f.map((u, x) => `<button data-naar="${x}" aria-label="Foto ${x + 1}"><img loading="lazy" src="${url(C.foto(u, 'mini'))}" alt=""></button>`).join('')}</div>` : ''}</div>
    <div class="icols"><div class="imain"><div><h2>${esc(c.naam)}</h2><p class="sub">${esc(c.sub)}</p></div>
     <dl class="kv">${d.kern.filter(x => x[1]).map(([a, b]) => `<div><dt>${a}</dt><dd>${esc(b)}</dd></div>`).join('')}</dl>
     ${d.kenmerken?.length ? `<div><h3>Kenmerken</h3><div class="fl">${d.kenmerken.map(x => `<span>${esc(cap(x))}</span>`).join('')}</div></div>` : ''}
     ${oms ? `<div><h3>Omschrijving</h3><div class="desc ${oms.length > 700 ? 'cut' : ''}">${esc(oms)}</div>${oms.length > 700 ? '<button class="link" data-lees>Lees verder</button>' : ''}</div>` : ''}
     ${i.prijzen?.length ? `<div><h3>Prijsverloop</h3><dl class="rows">${i.prijzen.map(p => `<div><dt>tot ${dag(p.t)}</dt><dd>${eur(p.p)}</dd></div>`).join('')}<div><dt>nu</dt><dd>${eur(i.price)}</dd></div></dl></div>` : ''}
     ${d.rijen.length ? `<div><h3>Overige gegevens</h3><dl class="rows">${d.rijen.map(([a, b]) => `<div><dt>${esc(a)}</dt><dd>${esc(b)}</dd></div>`).join('')}</dl></div>` : ''}</div>
    <aside class="side">${prijsHtml(i)}${d.prijsnoot || ''}${c.status ? '' : marktUitleg(i)}${c.status ? `<div class="gone">Status: ${esc(c.status.toLowerCase())}</div>` : ''}${daling(i) ? `<div class="drop">${eur(i.prev_price - i.price)} lager${i.price_changed ? ' sinds ' + dag(i.price_changed) : ''}</div>` : ''}
     ${links}${d.kaart ? `<a class="btn line" href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(d.kaart)}" rel="noreferrer">${ic('map')}Op de kaart</a>` : ''}
     <p class="sub">${f.length < 2 ? "Meer foto's staan bij de aanbieder. " : ''}Op Zoekradar sinds ${dag(i.first_seen)}.</p></aside></div>
    <div class="buy"><div>${prijsHtml(i).replace(/<s>.*<\/s>/, '')}</div>${links.split('</a>')[0]}</a></div></div>`;
    if (vol) $('.sheet', dlg).scrollTop = y;
    foto(G.k);
  }
  function foto(k) {
    const st = $('.stage', dlg); if (!st) return; if (!G.f.length) { st.innerHTML = ic(auto ? 'car' : 'home'); return }
    G.k = (k + G.f.length) % G.f.length; st.innerHTML = ic(auto ? 'car' : 'home') + `<img src="${url(C.foto(G.f[G.k], 'groot'))}" alt="Foto ${G.k + 1} van ${G.f.length}">`;
    const n = $('.cnt', dlg); if (n) n.textContent = `${G.k + 1} van ${G.f.length}`;
    $$('.thumbs button', dlg).forEach((b, x) => { if (x === G.k) { b.setAttribute('aria-current', 'true'); const s = b.parentElement; s.scrollLeft = b.offsetLeft - s.clientWidth / 2 + 48 } else b.removeAttribute('aria-current') });
  }
  function dicht() { IT = null; if (dlg.open) dlg.close(); dlg.innerHTML = ''; document.body.classList.remove('lock') }
  const sluit = () => { if (history.state?.zr) history.back(); else { history.replaceState(null, '', adres()); dicht() } };
  dlg.addEventListener('cancel', e => { e.preventDefault(); sluit() });
  dlg.addEventListener('keydown', e => { if (G.f.length > 1 && e.key === 'ArrowRight') foto(G.k + 1); if (G.f.length > 1 && e.key === 'ArrowLeft') foto(G.k - 1) });
  let tx = null; dlg.addEventListener('touchstart', e => { tx = e.target.closest('.stage') ? e.touches[0].clientX : null }, {passive: true});
  dlg.addEventListener('touchend', e => { if (tx == null) return; const d = e.changedTouches[0].clientX - tx; tx = null; if (Math.abs(d) > 45 && G.f.length > 1) foto(G.k + (d < 0 ? 1 : -1)) });
  function wisselHart(k) {
    favs.has(k) ? favs.delete(k) : favs.add(k); store.set(C.favKey, [...favs]); telFav();
    $$('[data-hart]').forEach(b => b.dataset.hart === k && b.setAttribute('aria-pressed', favs.has(k)));
    toast(favs.has(k) ? 'Toegevoegd aan favorieten' : 'Verwijderd uit favorieten'); if (S.fav) zoek();
  }

  /* ---- bewaarde zoekopdrachten ---- */
  const SK = 'zr_bewaard_' + C.soort, bewaard = () => store.get(SK, []);
  function bewaardN() { const n = bewaard().length; $('#savn').hidden = !n; $('#savn').textContent = n }
  function bewaardP() { const l = bewaard(); $('#savp').innerHTML = l.length ? `<div class="opts">${l.map((z, x) => `<div class="opt"><a href="${esc(location.pathname + z.q)}" style="flex:1;text-decoration:none;padding:8px 0">${esc(z.naam)}</a><button class="sq" data-zweg="${x}" aria-label="Verwijder ${esc(z.naam)}">${ic('x')}</button></div>`).join('')}</div>` : '<p class="hint">Stel filters in en kies “Zoekopdracht bewaren”. Je vindt de zoekopdracht hier terug.</p>' }
  const savOpen = a => { $('#savp').hidden = !a; $('#savb').setAttribute('aria-expanded', a); if (a) bewaardP() };

  /* ---- wissen ---- */
  function wisDeel(d) { if (d.t === 'bereik') { delete S[d.min]; delete S[d.max] } else delete S[d.k] }
  function wis(w) {
    if (w === 'alles') S = {...(S.offer && {offer: S.offer}), ...(S.sorteer && {sorteer: S.sorteer})}; else C.filters[w].delen.forEach(wisDeel);
    delete S.pagina; if (auto && (w === 'alles' || C.filters[w].delen.some(d => d.k === 'merk'))) { delete S.model; facetten().catch(() => {}) }
    if (open) paneel(open); gewijzigd(true);
  }

  /* ---- gebeurtenissen ---- */
  document.addEventListener('click', e => {
    const t = e.target, b = s => t.closest(s); let x;
    if (!b('.menu')) savOpen(false);
    if (open && !smal() && !b('.dd') && t.isConnected) klap(open, false);
    if (x = b('[data-hart]')) return wisselHart(x.dataset.hart);
    if (x = b('[data-vgl]')) return wisselVgl(x.dataset.vgl, ITEMS[x.dataset.n]);
    if (b('#vwis')) { VGL.clear(); return vbar() }
    if (b('#vtoon')) return toonVgl();
    if (b('#statusb')) return toonStatus();
    if (t === extra || b('[data-xsluit]')) return xdicht();
    if (b('#kaartb')) { kaartAan = !kaartAan; return tekenKaart() }
    if (x = b('.name a')) { if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return; e.preventDefault(); const i = ITEMS[x.dataset.n]; return toonItem(C.sleutel(i), i, true) }
    if (x = b('.dd>button')) return klap(x.parentElement, !x.parentElement.classList.contains('open'));
    if (b('[data-dicht]')) return klap(open, false, true);
    if (x = b('[data-een]')) { zet(x.dataset.een, x.dataset.v); $$('button', x.parentElement).forEach(p => p.setAttribute('aria-pressed', p === x)); return gewijzigd() }
    if (x = b('[data-wis]')) return wis(x.dataset.wis);
    if (x = b('[data-chip]')) {
      const k = x.dataset.chip;
      if (k === 'loc') wisLoc(); else if (x.dataset.v != null) zet(k, S[k].filter(v => v !== x.dataset.v)); else k.split(',').forEach(q => delete S[q]);
      delete S.pagina; if (k === 'merk' && !S.merk) delete S.model; if (k === 'merk') facetten().catch(() => {}); if (open) paneel(open); return gewijzigd(true);
    }
    if (x = b('[data-p]')) { S.pagina = x.dataset.p; if (S.pagina === '1') delete S.pagina; history.pushState(null, '', adres()); sync(); zoek(); return $('#res').scrollIntoView() }
    if (b('#more')) { KZ = !KZ; store.set('zr_meer_' + C.soort, KZ); return meer() }
    if (b('#fopen')) { document.body.classList.add('fopen'); return $('#fx').focus() }
    if (b('#fx') || b('#ftoon')) { document.body.classList.remove('fopen'); if (open) klap(open, false); if (b('#ftoon')) $('#res').scrollIntoView(); return }
    if (b('#favb') || b('#terug')) { S = S.fav ? {} : {fav: '1'}; ITEMS = []; history.pushState(null, '', adres()); sync(); scrollTo(0, 0); return zoek() }
    if (b('#savb')) return savOpen($('#savp').hidden);
    if (x = b('[data-zweg]')) { const l = bewaard(); l.splice(x.dataset.zweg, 1); store.set(SK, l); bewaardP(); return bewaardN() }
    if (b('#bewaar')) {
      const o = {...S}; delete o.pagina; const q = adres(o).slice(location.pathname.length), l = bewaard();
      if (l.some(z => z.q === q)) return toast('Deze zoekopdracht had je al bewaard');
      l.unshift({q, naam: [!auto && (S.offer === 'huur' ? 'Huur' : 'Koop'), ...$$('[data-chip]').map(c => c.textContent)].filter(Boolean).join(', ')}); store.set(SK, l.slice(0, 20)); bewaardN(); return toast('Bewaard. Je vindt hem terug bij Bewaard bovenaan.');
    }
    if (b('#locx')) { wisLoc(); gewijzigd(true); return $('#loc').focus() }
    if (b('#opnieuw')) return zoek();
    if (b('#uit')) return API.uit();
    if (b('#ververs')) return API.ververs().then(peil).catch(() => toast('Verversen lukt nu niet'));
    if (t === dlg || b('[data-sluit]')) return sluit();
    if (x = b('[data-foto]')) return foto(G.k + +x.dataset.foto);
    if (x = b('[data-naar]')) return foto(+x.dataset.naar);
    if (x = b('[data-lees]')) { $('.desc', dlg).classList.remove('cut'); return x.remove() }
    if (b('[data-deel]')) { const u = location.origin + location.pathname + '?id=' + encodeURIComponent(IT); if (navigator.share && smal()) navigator.share({title: $('.ihead b', dlg).textContent, url: u}).catch(() => {}); else if (navigator.clipboard) navigator.clipboard.writeText(u).then(() => toast('Link gekopieerd'), () => toast('Kopiëren lukt niet in deze browser')); else toast('Kopiëren lukt niet in deze browser') }
  });
  document.addEventListener('change', e => {
    const t = e.target, d = t.dataset;
    if (d.zet) { // onder- en bovengrens mogen elkaar niet kruisen
      zet(d.zet, t.value); const p = DELEN.find(x => x.min === d.zet || x.max === d.zet);
      if (S[p.min] && S[p.max] && +S[p.min] > +S[p.max]) { delete S[d.zet === p.min ? p.max : p.min]; paneel(open) }
      return gewijzigd();
    }
    if (d.vink) { zet(d.vink, t.checked ? t.value : ''); return gewijzigd() }
    if (d.lijst) { const s = new Set(S[d.lijst]); t.checked ? s.add(t.value) : s.delete(t.value); zet(d.lijst, [...s]); if (d.lijst === 'merk') { if (!s.size) delete S.model; facetten().catch(() => {}) } return gewijzigd() }
    if (d.tekst) { zet(d.tekst, t.value.trim()); return gewijzigd(true) }
    if (t.id === 'sort' || t.id === 'sort2') { zet('sorteer', t.value === C.sorteer[0][0] ? '' : t.value); return gewijzigd(true) }
    if (t.id === 'straal') { if (S.loc) { zet('straal', t.value === '10' ? '' : t.value); gewijzigd(true) } return }
    if (t.name === 'offer') { zet('offer', t.value === 'huur' ? 'huur' : ''); if (prijs) wisDeel(prijs); delete S.fav; if (open) paneel(open); return gewijzigd(true) }
  });
  document.addEventListener('input', e => {
    if (e.target.matches('[data-vind]')) { const q = kaal(e.target.value), l = $('.opts', e.target.closest('.panel')); $$('.opt', l).forEach(o => o.hidden = !kaal($('span', o).textContent).includes(q)); $$('h4', l).forEach(h => h.hidden = !!q) }
    if (e.target.id === 'q') { zet('q', e.target.value.trim()); delete S.fav; gewijzigd() }
  });
  const kaal = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || dlg.open) return;
    if (open && !smal()) klap(open, false, true); else if (document.body.classList.contains('fopen')) $('#fx').click(); savOpen(false);
  });

  /* ---- locatieveld met suggesties ---- */
  const L = $('#loc'), U = $('#sug'); let sug = [], kies = -1, lt, lseq = 0;
  function wisLoc() { for (const k of ['loc', 'lat', 'lon', 'straal', 'pagina']) delete S[k]; L.value = '' }
  const sugDicht = () => { U.hidden = true; L.setAttribute('aria-expanded', 'false'); L.removeAttribute('aria-activedescendant'); kies = -1 };
  function sugTeken(msg) {
    U.innerHTML = msg ? `<li class="no">${msg}</li>` : sug.map((s, x) => `<li role="option" id="s${x}" data-s="${x}" aria-selected="${x === kies}">${ic(s.hier ? 'aim' : 'pin')}<span>${esc(s.naam)}</span><small>${esc(s.bij)}</small></li>`).join('');
    U.hidden = false; L.setAttribute('aria-expanded', 'true'); kies >= 0 ? L.setAttribute('aria-activedescendant', 's' + kies) : L.removeAttribute('aria-activedescendant');
  }
  const hier = () => navigator.geolocation && isSecureContext ? [{naam: 'Mijn locatie gebruiken', bij: '', hier: 1}] : [];
  async function sugHaal() {
    const v = L.value.trim(), n = ++lseq; kies = -1;
    if (v.length < 2) { sug = hier(); return sug.length ? sugTeken() : sugDicht() }
    try { const r = await plaatsen(v); if (n !== lseq) return; sug = r; sugTeken(r.length ? '' : 'Geen plaats of postcode gevonden') }
    catch { if (n === lseq) { sug = []; sugTeken('Plaatsen opzoeken lukt nu niet') } }
  }
  function zetLoc(s) {
    if (s.hier) { sugDicht(); return navigator.geolocation.getCurrentPosition(p => zetLoc({naam: 'mijn locatie', lat: p.coords.latitude.toFixed(3), lon: p.coords.longitude.toFixed(3)}), () => toast('Je locatie is niet beschikbaar. Vul een plaats in.'), {timeout: 9000}) }
    if (!geldig.lat(s.lat) || !geldig.lon(s.lon)) return toast('Deze locatie ligt buiten Nederland');
    Object.assign(S, {loc: s.naam, lat: s.lat, lon: s.lon}); delete S.fav; const r = $('#straal').value; if (r !== '10') S.straal = r; else delete S.straal;
    delete S.pagina; L.value = s.naam; lseq++; clearTimeout(lt); sugDicht(); gewijzigd(true);
  }
  L.addEventListener('input', () => { clearTimeout(lt); lt = setTimeout(sugHaal, 160) });
  L.addEventListener('focus', () => { L.select(); if (!L.value) sugHaal() });
  L.addEventListener('blur', () => setTimeout(() => { sugDicht(); if (!L.value.trim() && S.loc) { wisLoc(); gewijzigd(true) } else if (S.loc && L.value !== S.loc && !vast) L.value = S.loc }, 120));
  L.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { if (!sug.length || U.hidden) return; e.preventDefault(); kies = (kies + (e.key === 'ArrowDown' ? 1 : -1) + sug.length) % sug.length; sugTeken() }
    if (e.key === 'Escape') sugDicht();
  });
  U.addEventListener('mousedown', e => { e.preventDefault(); const li = e.target.closest('[data-s]'); if (li) { zetLoc(sug[li.dataset.s]); L.blur() } });
  let vast = false; // true zolang het formulier de ingetypte plaats nog opzoekt
  $('#zf').addEventListener('submit', async e => {
    e.preventDefault(); const v = L.value.trim(); let ok = true;
    if (v && v !== S.loc) {
      vast = true; if (kies < 0) { clearTimeout(lt); lseq++; try { sug = v.length > 1 ? await plaatsen(v) : [] } catch { sug = [] } }
      const s = sug[Math.max(kies, 0)]; vast = false;
      if (s) zetLoc(s); else { ok = false; toast('Die plaats of postcode kennen we niet') }
    } else if (!v && S.loc) { wisLoc(); gewijzigd(true) } else zoek();
    if (ok) { document.activeElement?.blur(); $('#filters').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth'}) }
  });

  /* ---- terug/vooruit en start ---- */
  function volgAdres() {
    S = lees(); sync(); const id = new URLSearchParams(location.search).get('id');
    if (id) { if (IT !== id) toonItem(id, ITEMS.find(i => C.sleutel(i) === id)) } else if (dlg.open) dicht();
    if (adres() !== laatsteQ) { if (!!S.fav !== /[?&]fav=1/.test(laatsteQ || '')) ITEMS = []; zoek() }
  }
  addEventListener('popstate', volgAdres);
  let pt; async function peil() { // alleen lokaal: voortgang van het ophalen
    clearTimeout(pt); const s = await API.status().catch(() => null), k = $('#ververs span'); if (!s || !k) return;
    if (s.bezig) { k.textContent = `Bezig, ${nf(s.aantal || 0)}`; peil.was = 1; pt = setTimeout(peil, 6000) } else { k.textContent = 'Ververs'; if (peil.was) { peil.was = 0; facetten().catch(() => {}); zoek() } }
  }
  volgAdres(); facetten().catch(() => {}); if (API.status) peil();
}
