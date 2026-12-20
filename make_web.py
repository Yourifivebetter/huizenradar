"""Maakt web/index.html (Supabase-versie met inlog) uit static/index.html (lokale versie).
Gebruik na elke wijziging aan static/index.html:  python make_web.py"""
s = open('static/index.html', encoding='utf8').read()
def sub(old, new):
    global s
    assert old in s, old[:60]; s = s.replace(old, new, 1)
sub('</style>', '''#login{position:fixed;inset:0;background:var(--bg);z-index:50;display:none;align-items:center;justify-content:center;padding:20px}
#login form{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:26px;width:min(360px,100%);display:flex;flex-direction:column;gap:12px}
#login h2{font:600 26px Georgia,serif;margin:0;color:var(--green)}#login h2 span{color:var(--gold)}
#login input{padding:11px;border:1px solid var(--line);border-radius:8px;font-size:16px}#login .err{color:#b8302f;font-size:14px;min-height:18px}
#login .lt{font-weight:600;color:var(--mute)}#login .info{color:var(--green);font-size:14px}#login .lnk{display:flex;justify-content:space-between;gap:10px;font-size:14px}#login .lnk a{color:var(--green)}
body.anon main,body.anon header,body.anon #modal{display:none!important}body.anon #login{display:flex}
</style><script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script><script src="config.js"></script>''')
sub('</head><body>', '</head><body class="anon">\n<div id="login"><form id="lf"><h2>Huizen<span>radar</span></h2><div id="lt" class="lt">Inloggen</div>\n<input id="em" type="email" placeholder="E-mail" autocomplete="username" required>\n<input id="pw" type="password" placeholder="Wachtwoord" autocomplete="current-password" required minlength="8">\n<input id="pw2" type="password" placeholder="Herhaal wachtwoord" autocomplete="new-password" minlength="8">\n<button id="lb">Inloggen</button><div class="err" id="err"></div><div class="info" id="info"></div>\n<div class="lnk"><a href="#" id="l-reg">Account aanmaken</a><a href="#" id="l-forgot">Wachtwoord vergeten?</a><a href="#" id="l-login">Terug naar inloggen</a></div></form></div>')
sub('<button id="ververs">Ververs bronnen</button>', '<button class="ghost" id="uit">Uitloggen</button>')
sub("const $=s=>document.querySelector(s),", "const sb=supabase.createClient(SUPABASE_URL,SUPABASE_ANON_KEY);\nconst MULTI=['type','provincie','label','kenmerk','bron','favs'];\nconst obj=p=>{const o={};for(const [k,v] of p){MULTI.includes(k)?(o[k]=o[k]||[]).push(v):o[k]=v}return o};\nconst $=s=>document.querySelector(s),")
sub("const r=await (await fetch('/api/zoek?'+params())).json();", "const {data:r,error}=await sb.rpc('zoek',{p:obj(params())});if(error){$('#grid').innerHTML='<div class=\"empty\">Fout: '+esc(error.message)+'</div>';return}")
sub("async function fullItem(i){const r=await fetch('/api/woning?k='+encodeURIComponent(i.dkey));return r.ok?await r.json()||i:i}", "async function fullItem(i){const {data}=await sb.rpc('woning',{k:i.dkey});return data||i}")
sub("const fx=await (await fetch('/api/facetten')).json();", "const {data:fx}=await sb.rpc('facetten');")
i = s.index("$('#ververs').onclick=")
s = s[:i] + '''$('#uit').onclick=()=>sb.auth.signOut();
let mode='login',recovering=false,started=false;
const NL={'Invalid login credentials':'E-mail of wachtwoord klopt niet.','Email not confirmed':'Bevestig eerst je e-mail via de link die we je stuurden.','User already registered':'Dit e-mailadres heeft al een account. Log in of gebruik "Wachtwoord vergeten".','Password should be at least 6 characters.':'Kies een wachtwoord van minimaal 8 tekens.'};
const nl=m=>NL[m]||(/rate limit/i.test(m)?'Te veel e-mails in korte tijd. Probeer het over een uur opnieuw.':m);
function setMode(m){mode=m;$('#err').textContent='';$('#info').textContent='';
 $('#lt').textContent={login:'Inloggen',register:'Account aanmaken',forgot:'Wachtwoord vergeten',recovery:'Kies een nieuw wachtwoord'}[m];
 $('#lb').textContent={login:'Inloggen',register:'Account aanmaken',forgot:'Stuur herstellink',recovery:'Wachtwoord opslaan'}[m];
 $('#em').style.display=m=='recovery'?'none':'';$('#em').required=m!='recovery';
 $('#pw').style.display=m=='forgot'?'none':'';$('#pw').required=m!='forgot';$('#pw').autocomplete=m=='login'?'current-password':'new-password';
 $('#pw2').style.display=(m=='register'||m=='recovery')?'':'none';$('#pw2').required=(m=='register'||m=='recovery');
 $('#l-reg').style.display=m=='login'?'':'none';$('#l-forgot').style.display=m=='login'?'':'none';$('#l-login').style.display=(m=='login'||m=='recovery')?'none':''}
$('#l-reg').onclick=e=>{e.preventDefault();setMode('register')};$('#l-forgot').onclick=e=>{e.preventDefault();setMode('forgot')};$('#l-login').onclick=e=>{e.preventDefault();setMode('login')};
setMode('login');
$('#lf').onsubmit=async e=>{e.preventDefault();const err=$('#err'),info=$('#info');err.textContent='';info.textContent='';
 const em=$('#em').value.trim(),pw=$('#pw').value,pw2=$('#pw2').value,here=location.origin+location.pathname;
 if((mode=='register'||mode=='recovery')&&pw!==pw2){err.textContent='De wachtwoorden zijn niet gelijk.';return}
 if(mode=='login'){const {error}=await sb.auth.signInWithPassword({email:em,password:pw});if(error)err.textContent=nl(error.message)}
 else if(mode=='register'){const {data,error}=await sb.auth.signUp({email:em,password:pw,options:{emailRedirectTo:here}});
  if(error)err.textContent=nl(error.message);else if(!data.session){info.textContent='Gelukt! We hebben je een e-mail gestuurd. Klik op de link erin om je account te bevestigen en log daarna in.';}}
 else if(mode=='forgot'){const {error}=await sb.auth.resetPasswordForEmail(em,{redirectTo:here});if(error)err.textContent=nl(error.message);else info.textContent='Als dit e-mailadres bij ons bekend is, ontvang je zo een e-mail met een link om een nieuw wachtwoord te kiezen.'}
 else if(mode=='recovery'){const {error}=await sb.auth.updateUser({password:pw});if(error)err.textContent=nl(error.message);else{recovering=false;history.replaceState(null,'',location.pathname);document.body.classList.remove('anon');if(!started){started=true;init()}}}
};
sb.auth.onAuthStateChange((ev,session)=>{
 if(ev==='PASSWORD_RECOVERY'){recovering=true;document.body.classList.add('anon');setMode('recovery');return}
 if(recovering)return;
 document.body.classList.toggle('anon',!session);if(session&&!started){started=true;init()}if(!session){started=false;setMode('login')}});
sb.auth.getSession().then(({data})=>{if(!data.session)document.body.classList.add('anon')});
</script></body></html>'''
open('web/index.html', 'w', encoding='utf8').write(s)
print('web/index.html gemaakt', len(s))
