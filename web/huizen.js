/* Huizenpagina: filters, kaart en details. De motor staat in app.js. */
'use strict';
{
const BRON = {huislijn: 'Huislijn', makelaarsland: 'Makelaarsland', pararius: 'Pararius', ikwilhuren: 'ikwilhuren.nu', rotsvast: 'Rotsvast', hoekstra: 'Hoekstra en van Eck', remax: 'RE/MAX', vanderlinden: 'Van der Linden', era: 'ERA', '123wonen': '123Wonen'}, bron = b => BRON[b] || cap(b);
// De bronnen schrijven hetzelfde type op veel manieren; hier wordt dat één nette lijst.
const TYPES = [
  ['Huizen', 'Eengezinswoning', /^(eengezinswoning|woonhuis|woning|dubbel woonhuis)$/], ['Huizen', 'Tussenwoning', /tussenwoning|geschakeld|schakelwoning/], ['Huizen', 'Hoekwoning', /hoekwoning|eindwoning/],
  ['Huizen', 'Twee-onder-een-kap', /onder.*kap|half vrijstaand|helft van dubbel/], ['Huizen', 'Vrijstaande woning', /^vrijstaand/], ['Huizen', 'Bungalow', /bungalow/], ['Huizen', 'Villa of landhuis', /villa|landhuis|landgoed/],
  ['Huizen', 'Herenhuis of grachtenpand', /herenhuis|grachtenpand/], ['Huizen', 'Woonboerderij', /boerderij/], ['Huizen', 'Woonboot', /woonboot/], ['Huizen', 'Stacaravan of chalet', /stacaravan|chalet/],
  ['Appartementen', 'Appartement of flat', /appartement|flat|portiekwoning|tussenverdieping|studentenkamer|studio/], ['Appartementen', 'Boven- of benedenwoning', /bovenwoning|benedenwoning|benedenhuis/], ['Appartementen', 'Maisonnette', /maisonnette/], ['Appartementen', 'Penthouse', /penthouse/],
  ['Overig', 'Garage of parkeerplaats', /garage|parkeer/], ['Overig', 'Bouwgrond', /bouwgrond/], ['Overig', 'Bedrijfspand', /bedrijf|kantoor|winkel|horeca/], ['Overig', 'Anders', /./]];
const soort = t => TYPES.find(x => x[2].test(String(t).toLowerCase()));
const typeNaam = t => { const s = String(t || '').replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase(); return !s || /^null$|maak een keuze|^overige?$/.test(s) ? '' : cap(s) };
const LBL = e => { e = String(e || '').toUpperCase(); const m = e.match(/^([A-G])(?:_(P+)|(\++))?$/); return m ? m[1] + '+'.repeat((m[2] || m[3] || '').length) : '' };
const LK = {A: '#1b7a3d', B: '#4c8a22', C: '#737d12', D: '#94700a', E: '#b0600f', F: '#b9461a', G: '#a82a1c'};
const groep = (ruw, naam) => { const m = new Map(); for (const r of ruw || []) { const v = naam(r); if (v) m.set(v, [...(m.get(v) || []), r]) } return m };
const STATUS = ['verkocht', 'verkocht onder voorbehoud', 'onder bod', 'onder optie'];
const status = i => cap(STATUS.find(s => (i.features || []).includes(s)) || '');
const reeks = (...d) => d.flatMap(([a, b, s]) => { const o = []; for (let n = a; n <= b; n += s) o.push(n); return o });
const m2 = n => nf(n) + ' m²', plus = [['1', '1+'], ['2', '2+'], ['3', '3+'], ['4', '4+'], ['5', '5+'], ['6', '6+']];
const OVER = /^(WoonOpp|PerceelOpp|TotAantalKamers|AantalSlaapkamers|AantalBadkamers|Bouwjaar|EPAAdvies|HoofdType|Woontype|VON)$/;

const PAGINA = {
  soort: 'huizen', een: 'woning', meer: 'woningen', favKey: 'favs', bron, sleutel: i => i.dkey,
  titel: (S, n) => (S.offer === 'huur' ? 'huurwoning' : 'koopwoning') + (n === 1 ? '' : 'en'),
  hero: `<div class="seg" role="radiogroup" aria-label="Aanbod"><label><input type="radio" name="offer" value="koop" checked>Koop</label><label id="huur"><input type="radio" name="offer" value="huur">Huur</label></div>`,
  sorteer: [['nieuw', 'Nieuwste eerst'], ['prijs_op', 'Prijs laag naar hoog'], ['prijs_af', 'Prijs hoog naar laag'], ['ppm2', 'Laagste prijs per m²'], ['m2_af', 'Grootste eerst']],
  filters: [
    {naam: 'Prijs', delen: [{t: 'bereik', min: 'prijs_min', max: 'prijs_max', fmt: eurK, stappen: S => S.offer === 'huur' ? reeks([500, 2500, 250], [3000, 5000, 500]) : reeks([50000, 475000, 25000], [500000, 950000, 50000], [1000000, 2000000, 250000], [2500000, 5000000, 500000])}, {t: 'vink', k: 'verlaagd', naam: 'Alleen met verlaagde prijs', kort: 'Prijs verlaagd'}]},
    {naam: 'Soort woning', delen: [{t: 'lijst', k: 'type', ruw: true, opties: f => { const g = groep(f.type, r => soort(r)[1]); return TYPES.filter(x => g.has(x[1])).map(x => ({v: x[1], g: x[0], ruw: g.get(x[1])})) }}]},
    {naam: 'Kamers', delen: [{t: 'een', k: 'slaap_min', kop: 'Slaapkamers', keuzes: plus.slice(0, 5), kort: v => v + '+ slaapkamers'}, {t: 'een', k: 'kamers_min', kop: 'Kamers in totaal', keuzes: plus, kort: v => v + '+ kamers'}, {t: 'een', k: 'bad_min', kop: 'Badkamers', keuzes: plus.slice(0, 3), kort: v => v + '+ badkamers'}]},
    {naam: 'Oppervlakte', delen: [{t: 'bereik', kop: 'Wonen', chip: 'Wonen', min: 'm2_min', max: 'm2_max', fmt: m2, stappen: () => reeks([40, 200, 20], [250, 500, 50])}, {t: 'bereik', kop: 'Perceel', chip: 'Perceel', min: 'perceel_min', max: 'perceel_max', fmt: m2, stappen: () => [100, 150, 200, 300, 400, 500, 750, 1000, 2000, 5000, 10000]}]},
    {naam: 'Energielabel', delen: [{t: 'lijst', k: 'label', ruw: true, opties: f => [...groep(f.label, LBL)].map(([v, ruw]) => ({v, ruw})).sort((a, b) => a.v[0].localeCompare(b.v[0]) || b.v.length - a.v.length)}]},
    {naam: 'Beschikbaarheid', delen: [{t: 'vink', k: 'verkocht', uit: true, api: 'beschikbaar', naam: 'Toon ook verkocht en onder bod', kort: 'Ook verkocht'}, {t: 'een', k: 'dagen', kop: 'Nieuw op Zoekradar', alle: 'Altijd', keuzes: [['1', '24 uur'], ['3', '3 dagen'], ['7', '7 dagen'], ['30', '30 dagen']], kort: v => v === '1' ? 'Laatste 24 uur' : `Laatste ${v} dagen`}]},
    {naam: 'Kenmerken', meer: 1, delen: [{t: 'lijst', k: 'kenmerk', label: cap, opties: f => (f.kenmerk || []).filter(x => !STATUS.includes(x)).map(v => ({v, label: cap(v)}))}]},
    {naam: 'Bouwjaar', meer: 1, delen: [{t: 'bereik', chip: 'Bouwjaar', min: 'bouw_min', max: 'bouw_max', fmt: String, stappen: () => [1900, ...reeks([1920, 2000, 10], [2005, 2025, 5])]}]},
    {naam: 'Provincie', meer: 1, delen: [{t: 'lijst', k: 'provincie', opties: f => (f.provincie || []).map(v => ({v}))}]},
    {naam: 'Straat', meer: 1, delen: [{t: 'tekst', k: 'plaats', kop: 'Straat of adres', plek: 'Bijvoorbeeld Dorpsstraat'}]},
    {naam: 'Bron', meer: 1, delen: [{t: 'lijst', k: 'bron', label: bron, opties: f => (f.bron || []).map(v => ({v, label: bron(v)}))}]}
  ],
  foto: (u, s) => u.includes('cdn-v4.huislijn.nl') ? u.replace(/\/[a-z]+\.webp$/, s === 'groot' ? '/m.webp' : '/s.webp') : u.includes('media.nvm.nl') ? u.replace(/\/\d+x\//, {kaart: '/640x/', mini: '/360x/', groot: '/1440x/'}[s]) : u,
  kaart: i => { const l = LBL(i.energy), pm = i.offer === 'koop' && i.price && i.living_area ? Math.round(i.price / i.living_area) : 0; return {
    naam: i.address || typeNaam(i.ptype) || 'Woning', sub: [[(i.postcode || '').replace(/^(\d{4})\s?([A-Z]{2})$/, '$1 $2'), i.city].filter(Boolean).join(' '), i.province].filter(Boolean).join(', '), status: status(i),
    feiten: [i.living_area && m2(i.living_area), i.plot_area && `perceel ${m2(i.plot_area)}`, i.bedrooms ? `${i.bedrooms} ${i.bedrooms === 1 ? 'slaapkamer' : 'slaapkamers'}` : i.rooms && `${i.rooms} ${i.rooms === 1 ? 'kamer' : 'kamers'}`, l && `<span class="lab" style="background:${LK[l[0]]}" title="Energielabel ${l}">${l}</span>`],
    voet: `<span>${esc(typeNaam(i.ptype))}</span><span class="end">${i.bronnen?.length > 1 ? `Op ${i.bronnen.length} sites` : esc(bron(i.source))}</span>`, pm } },
  detail: i => { const pm = i.offer === 'koop' && i.price && i.living_area ? Math.round(i.price / i.living_area) : 0, br = i.bronnen || [{bron: i.source, url: i.url}], verschil = new Set(br.map(b => b.prijs)).size > 1; return {
    kern: [['Woonoppervlakte', i.living_area && m2(i.living_area)], ['Perceel', i.plot_area && m2(i.plot_area)], ['Kamers', i.rooms], ['Slaapkamers', i.bedrooms], ['Badkamers', i.bathrooms], ['Bouwjaar', i.year_built], ['Energielabel', LBL(i.energy)], ['Soort', typeNaam(i.ptype)]],
    kenmerken: (i.features || []).filter(x => !STATUS.includes(x)),
    rijen: Object.entries(i.details || {}).filter(([k, v]) => k !== 'opgehaald' && !OVER.test(k) && v !== null && typeof v !== 'object' && !/^((null|anders|n\.v\.t\.?|maak een keuze)\s*)*$/i.test(String(v))).map(([k, v]) => [cap(k.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/_/g, ' ').toLowerCase()).replace(/\bcv/gi, 'cv'), v === true || v === 'true' ? 'Ja' : v === false || v === 'false' ? 'Nee' : v]),
    prijsnoot: pm ? `<p class="sub">€ ${nf(pm)} per m²</p>` : '', kaart: [i.address, i.postcode, i.city].filter(Boolean).join(' '),
    links: br.map(b => ({url: b.url, tekst: `Bekijk op ${bron(b.bron)}${verschil && b.prijs ? ', ' + eur(b.prijs) : ''}`})) } }
};
window.ZR_START ? ZR_START(() => ZR(PAGINA)) : window.ZR_ONLINE || ZR(PAGINA);
}
