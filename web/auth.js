/* Alleen online: inloggen via Supabase en de verbinding met de database. De pagina start pas na het inloggen. */
'use strict';
{
window.ZR_ONLINE = true; const root = document.body; root.classList.add('boot', 'anon');
$('#login').innerHTML = `<section class="lart">${RADAR}<div class="logo">${LOGO}Zoekradar</div><h1>Huizen en auto's van achttien sites in één keer</h1><p class="long">Onder meer Huislijn, Pararius, ERA, RE/MAX, ikwilhuren.nu, AutoScout24, Marktplaats, ViaBOVAG en Van Mossel samen doorzoeken. Elke nacht bijgewerkt.</p></section>
<form id="lf"><h2 id="lt"></h2><label id="em-l">E-mailadres<input class="inp" id="em" type="email" autocomplete="username" required></label><label id="pw-l"><span id="pw-t">Wachtwoord</span><input class="inp" id="pw" type="password" required minlength="8"></label><label id="pw2-l">Herhaal wachtwoord<input class="inp" id="pw2" type="password" autocomplete="new-password" minlength="8"></label>
<div id="err" role="alert"></div><div id="info" role="status"></div><button class="btn main" id="lb"></button>
<div class="lnk"><button type="button" class="link" data-m="register">Account aanmaken</button><button type="button" class="link" data-m="forgot">Wachtwoord vergeten?</button><button type="button" class="link" data-m="login">Terug naar inloggen</button></div></form>`;
if (!window.supabase) { root.classList.remove('boot'); $('#lt').textContent = 'Zoekradar laadt niet'; $('#err').textContent = 'De inlogdienst is niet bereikbaar. Controleer je internet en vernieuw de pagina.'; $('#lb').hidden = true }
else {
const HASH = location.hash.slice(1); // lezen voordat Supabase hem opruimt
const sb = supabase.createClient(SUPABASE_URL, SUPABASE_ANON_KEY);
const rpc = async (f, a) => { const {data, error} = await sb.rpc(f, a); if (error) throw error; return data };
window.ZR_API = soort => soort === 'auto'
  ? {zoek: p => rpc('zoek_auto', {p}), facetten: p => rpc('facetten_auto', {p}), een: k => rpc('auto', {k}), bronnen: () => rpc('bron_status'), uit}
  : {zoek: p => rpc('zoek', {p}), facetten: () => rpc('facetten'), een: k => rpc('woning', {k}), bronnen: () => rpc('bron_status'), uit};
async function uit() { await sb.auth.signOut(); location.href = location.pathname }

// Favorieten en bewaarde zoekopdrachten horen bij het account: op elk apparaat hetzelfde.
const SYNC = ['favs', 'carfavs', 'zr_bewaard_huizen', 'zr_bewaard_auto'], lokaal = store.set;
let wie = null;
const bewaar = (naam, waarde) => sb.from('voorkeuren').upsert({user_id: wie, naam, waarde}).then(({error}) => { if (error) console.warn('niet gesynchroniseerd', error.message) });
store.set = (k, v) => { lokaal(k, v); if (wie && SYNC.includes(k)) bewaar(k, v) };
async function haalVoorkeuren(id) {
  const {data, error} = await sb.from('voorkeuren').select('naam, waarde');
  if (error) throw error;
  const op = new Map(data.map(r => [r.naam, r.waarde])), eigenaar = store.get('zr_eigenaar', null);
  wie = id;
  for (const k of SYNC) {
    const hier = store.get(k, []), daar = op.get(k);
    if (daar !== undefined) lokaal(k, daar);                       // de database is leidend
    else if (hier.length && (!eigenaar || eigenaar === id)) bewaar(k, hier); // eerste keer: wat al in deze browser stond meenemen
    else if (eigenaar && eigenaar !== id) lokaal(k, []);           // iemand anders logt in op deze computer
  }
  lokaal('zr_eigenaar', id);
}

const NL = {'Invalid login credentials': 'E-mail of wachtwoord klopt niet.', 'Email not confirmed': 'Bevestig eerst je e-mail via de link die we je stuurden.', 'User already registered': 'Dit e-mailadres heeft al een account. Log in of kies "Wachtwoord vergeten?".', 'Password should be at least 6 characters.': 'Kies een wachtwoord van minimaal 8 tekens.', 'New password should be different from the old password.': 'Kies een ander wachtwoord dan je oude.'};
const nl = m => NL[m] || (/rate limit|security purposes/i.test(m) ? 'Te veel pogingen in korte tijd. Probeer het later opnieuw.' : /fetch/i.test(m) ? 'Geen verbinding. Controleer je internet en probeer het opnieuw.' : m);
const T = {login: ['Inloggen', 'Inloggen'], register: ['Account aanmaken', 'Account aanmaken'], forgot: ['Wachtwoord vergeten', 'Stuur herstellink'], recovery: ['Kies een nieuw wachtwoord', 'Wachtwoord opslaan']};
let mode, herstel = false, gestart = false;
function zetMode(m) {
  mode = m; $('#err').textContent = $('#info').textContent = ''; $('#lt').textContent = T[m][0]; $('#lb').textContent = T[m][1];
  const veld = (id, aan) => { $('#' + id + '-l').hidden = !aan; $('#' + id).required = aan; $('#' + id).disabled = !aan };
  veld('em', m !== 'recovery'); veld('pw', m !== 'forgot'); veld('pw2', m === 'register' || m === 'recovery');
  $('#pw').autocomplete = m === 'login' ? 'current-password' : 'new-password'; $('#pw-t').textContent = m === 'login' ? 'Wachtwoord' : 'Wachtwoord (minimaal 8 tekens)';
  $$('[data-m]').forEach(b => b.hidden = b.dataset.m === 'login' ? m === 'login' || m === 'recovery' : m !== 'login');
}
$$('[data-m]').forEach(b => b.onclick = () => zetMode(b.dataset.m)); zetMode('login');
let start; window.ZR_START = f => { start = f; if (gestart) f() };
let bezig = false;
async function binnen() {
  if (gestart || bezig) { if (gestart) root.classList.remove('boot', 'anon'); return }
  bezig = true;
  try { const {data} = await sb.auth.getSession(); await Promise.race([haalVoorkeuren(data.session.user.id), new Promise(r => setTimeout(r, 4000))]) }
  catch (e) { console.warn('voorkeuren niet geladen', e.message) }
  root.classList.remove('boot', 'anon'); gestart = true; bezig = false; start?.();
}
$('#lf').onsubmit = async e => {
  e.preventDefault(); const err = $('#err'), info = $('#info'), knop = $('#lb'); err.textContent = info.textContent = '';
  const email = $('#em').value.trim(), password = $('#pw').value, here = location.origin + location.pathname;
  if ((mode === 'register' || mode === 'recovery') && password !== $('#pw2').value) return err.textContent = 'De wachtwoorden zijn niet gelijk.';
  knop.disabled = true;
  try {
    if (mode === 'login') { const {error} = await sb.auth.signInWithPassword({email, password}); if (error) throw error }
    else if (mode === 'register') { const {data, error} = await sb.auth.signUp({email, password, options: {emailRedirectTo: here}}); if (error) throw error; if (!data.session) info.textContent = 'Gelukt. We hebben je een e-mail gestuurd. Klik op de link erin en log daarna in.' }
    else if (mode === 'forgot') { const {error} = await sb.auth.resetPasswordForEmail(email, {redirectTo: here}); if (error) throw error; info.textContent = 'Als dit adres bij ons bekend is, krijg je zo een e-mail met een link voor een nieuw wachtwoord.' }
    else { const {error} = await sb.auth.updateUser({password}); if (error) throw error; herstel = false; history.replaceState(null, '', location.pathname); binnen() }
  } catch (x) { err.textContent = nl(x.message || 'Er ging iets mis.') }
  knop.disabled = false;
};
const hash = new URLSearchParams(HASH);
if (hash.get('type') === 'recovery') { herstel = true; root.classList.remove('boot'); zetMode('recovery') }
else if (hash.get('error')) { zetMode('forgot'); $('#err').textContent = 'Deze link is verlopen of al gebruikt. Vraag een nieuwe aan.' }
sb.auth.onAuthStateChange((ev, sessie) => {
  if (ev === 'PASSWORD_RECOVERY') { herstel = true; root.classList.remove('boot'); root.classList.add('anon'); return zetMode('recovery') }
  if (herstel) return;
  if (sessie) setTimeout(() => { if (!herstel) binnen() }, 0);
  else if (gestart) location.reload(); // uitgelogd of sessie verlopen: schone lei
  else root.classList.remove('boot');
});
}
}
