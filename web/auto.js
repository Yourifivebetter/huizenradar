/* Autopagina: filters, kaart en details. De motor staat in app.js. */
'use strict';
{
const bron = bronNaam;
const DEAL = {'toolow-price': ['Opvallend laag', 'w'], 'great-price': ['Topprijs', 'g'], 'top-price': ['Topprijs', 'g'], 'good-price': ['Goede prijs', 'g'], 'fair-price': ['Marktprijs', ''], 'somewhat-expensive': ['Iets duurder', 'w'], 'increased-price': ['Iets duurder', 'w'], 'expensive': ['Duur', 'w'], 'above-price': ['Duur', 'w']};
const FUEL = {'Elektro/Benzine': 'Hybride (benzine)', 'Elektro/Diesel': 'Hybride (diesel)', 'Gecomprimeerd aardgas': 'Aardgas (CNG)'}, fuel = f => FUEL[f] || f;
const BAK = {Handgeschakeld: 'Handgeschakeld', Automatisch: 'Automaat', 'Half/Semi-automaat': 'Semi-automaat'}, bak = t => BAK[t] || t;
const km = n => nf(n) + ' km', reeks = (a, b, s) => { const o = []; for (let n = a; n <= b; n += s) o.push(n); return o };
const MP = {mini: '82', kaart: '83', groot: '85'}, AS = {mini: '250x188', kaart: '400x300', groot: '1280x960'}, VB = {mini: '-320w.jpg', kaart: '-640w.jpg', groot: '-1280w.jpg'};
const JAAR = new Date().getFullYear();

const PAGINA = {
  soort: 'auto', een: 'auto', meer: "auto's", favKey: 'carfavs', bron, sleutel: i => i.ext_id,
  titel: (S, n) => n === 1 ? 'auto' : "auto's",
  hero: `<div class="f wide"><label class="sr" for="q">Merk, model of uitvoering</label>${ic('search')}<input class="inp" id="q" placeholder="Merk, model of uitvoering" autocomplete="off" enterkeyhint="search"></div>`,
  sorteer: [['nieuw', 'Nieuwste eerst'], ['prijs_op', 'Prijs laag naar hoog'], ['prijs_af', 'Prijs hoog naar laag'], ['km_op', 'Laagste kilometerstand'], ['jaar_af', 'Nieuwste bouwjaar'], ['jaar_op', 'Oudste bouwjaar'], ['pk_af', 'Meeste pk']],
  filters: [
    {naam: 'Merk', delen: [{t: 'lijst', k: 'merk', vind: 'Zoek een merk', opties: f => (f.merken || []).map(m => ({v: m.naam, n: m.n})).sort((a, b) => a.v.localeCompare(b.v, 'nl', {sensitivity: 'base'}))}]},
    {naam: 'Model', delen: [{t: 'lijst', k: 'model', vind: 'Zoek een model', opties: (f, S) => S.merk ? (f.modellen || []).map(v => ({v})).sort((a, b) => a.v.localeCompare(b.v, 'nl', {numeric: true, sensitivity: 'base'})) : [], leeg: S => S.merk ? 'Geen modellen bekend bij dit merk.' : 'Kies eerst een merk, dan zie je hier de modellen.'}]},
    {naam: 'Prijs', delen: [{t: 'bereik', min: 'prijs_min', max: 'prijs_max', fmt: eurK, stappen: () => [500, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 7500, ...reeks(10000, 30000, 2500), ...reeks(35000, 60000, 5000), 75000, 100000, 150000, 250000]}, {t: 'vink', k: 'goed', naam: 'Alleen goede prijs en topprijs', kort: 'Goede prijs'}, {t: 'vink', k: 'verlaagd', naam: 'Alleen met verlaagde prijs', kort: 'Prijs verlaagd'}]},
    {naam: 'Bouwjaar', delen: [{t: 'bereik', chip: 'Bouwjaar', min: 'jaar_min', max: 'jaar_max', fmt: String, stappen: () => [1960, 1970, 1980, 1990, 1995, ...reeks(2000, JAAR, 1)]}]},
    {naam: 'Kilometerstand', delen: [{t: 'bereik', max: 'km_max', fmt: km, stappen: () => [5000, 10000, 20000, 30000, 40000, 50000, 60000, 80000, 100000, 125000, 150000, 175000, 200000, 250000, 300000]}]},
    {naam: 'Brandstof', delen: [{t: 'lijst', k: 'brandstof', label: fuel, opties: f => (f.brandstof || []).map(v => ({v, label: fuel(v)}))}]},
    {naam: 'Versnelling', delen: [{t: 'lijst', k: 'transmissie', label: bak, opties: f => (f.transmissie || []).map(v => ({v, label: bak(v)}))}]},
    {naam: 'Vermogen', meer: 1, delen: [{t: 'een', k: 'pk_min', kop: 'Minimaal vermogen', keuzes: [75, 100, 125, 150, 200, 250, 300, 400].map(n => [String(n), n + ' pk']), kort: v => `vanaf ${v} pk`}]},
    {naam: 'Verkoper', meer: 1, delen: [{t: 'lijst', k: 'verkoper', label: cap, opties: f => (f.verkoper || []).map(v => ({v, label: cap(v)}))}]},
    {naam: 'Bron', meer: 1, delen: [{t: 'lijst', k: 'bron', label: bron, opties: f => (f.bron || []).map(v => ({v, label: bron(v)}))}]},
    {naam: 'Geplaatst', meer: 1, delen: [{t: 'een', k: 'dagen', kop: 'Nieuw op Zoekradar', alle: 'Altijd', keuzes: [['1', '24 uur'], ['3', '3 dagen'], ['7', '7 dagen'], ['30', '30 dagen']], kort: v => v === '1' ? 'Laatste 24 uur' : `Laatste ${v} dagen`}]}
  ],
  foto: (u, s) => u.includes('$_#') ? u.replace('#', MP[s]) : u.includes('autoscout24.net') ? u.replace(/\/\d+x\d+\.webp$/, '') + '/' + AS[s] + '.webp' : u.replace(/-\d+w\.jpg$/, VB[s]),
  kaart: i => { const d = DEAL[(i.price_label || '').trim()]; return {
    naam: [i.make, i.model].filter(Boolean).join(' ') || i.title || 'Auto', sub: i.variant || '', status: '',
    feiten: [i.year, i.mileage != null && km(i.mileage), i.fuel && esc(fuel(i.fuel)), i.transmission && esc(bak(i.transmission)), i.power_hp && i.power_hp + ' pk'],
    voet: `<span>${esc([i.city, i.sites > 1 ? 'op meerdere sites' : bron(i.source)].filter(Boolean).join(', '))}</span>${d ? `<span class="deal ${d[1]} end">${d[0]}</span>` : ''}` } },
  detail: i => { const d = DEAL[(i.price_label || '').trim()]; return {
    kern: [['Bouwjaar', i.year && (i.month ? String(i.month).padStart(2, '0') + '-' : '') + i.year], ['Kilometerstand', i.mileage != null && km(i.mileage)], ['Brandstof', fuel(i.fuel)], ['Versnelling', bak(i.transmission)], ['Vermogen', i.power_hp && `${i.power_hp} pk${i.power_kw ? ` (${i.power_kw} kW)` : ''}`], ['Motorinhoud', i.engine_cc && nf(i.engine_cc) + ' cm³'], ['Verkoper', i.seller_name || cap(i.seller_type)], ['Plaats', [i.zip, i.city].filter(Boolean).join(' ')]],
    rijen: Object.entries(i.details || {}).filter(([k, v]) => k !== 'opgehaald' && k !== 'v' && v !== null && typeof v !== 'object' && v !== '' && !(k === 'Motorinhoud' && i.engine_cc)),
    prijsnoot: d ? `<div><span class="deal ${d[1]}">${d[0]} volgens ${esc(bron(i.source))}</span></div>` : '', kaart: i.city ? [i.zip, i.city, 'Nederland'].filter(Boolean).join(' ') : '',
    links: [{source: i.source, url: i.url}, ...(i.ook || [])].map(l => ({url: l.url, tekst: 'Bekijk op ' + bron(l.source)})) } }
};
window.ZR_START ? ZR_START(() => ZR(PAGINA)) : window.ZR_ONLINE || ZR(PAGINA);
}
