"""Maakt web/auto.html (Supabase-versie met inlog) uit static/auto.html. Draai eerst make_web.py (daar komen inlog-onderdelen vandaan).
Gebruik:  python make_web.py && python make_web_auto.py"""
import re
w = open('web/index.html', encoding='utf8').read()
a = open('static/auto.html', encoding='utf8').read()
login_css = w[w.index('#login{position:fixed'):w.index('</style><script src="https://cdn.jsdelivr')]
login_html = w[w.index('<div id="login">'):w.index('<header>')]
tail = w[w.index("$('#uit').onclick="):]
def sub(old, new):
    global a
    assert old in a, old[:60]; a = a.replace(old, new, 1)
sub('</style>', login_css + '</style><script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script><script src="config.js"></script>')
sub('</head><body>', '</head><body class="anon">\n' + login_html)
sub('<button id="ververs">Ververs auto\'s</button>', '<button class="ghost" id="uit">Uitloggen</button>')
sub("const $=s=>document.querySelector(s),", "const sb=supabase.createClient(SUPABASE_URL,SUPABASE_ANON_KEY);\nconst MULTI=['merk','model','brandstof','transmissie','verkoper','favs'];\nconst obj=p=>{const o={};for(const [k,v] of p){MULTI.includes(k)?(o[k]=o[k]||[]).push(v):o[k]=v}return o};\nconst $=s=>document.querySelector(s),")
i, j = a.index('/*API*/'), a.index('/*END API*/')
a = a[:i] + '''async function apiZoek(p){const {data,error}=await sb.rpc('zoek_auto',{p:obj(p)});return error?{error:error.message}:data}
async function apiFacetten(p){const {data}=await sb.rpc('facetten_auto',{p:obj(p)});return data||{}}
async function apiAuto(i){const {data}=await sb.rpc('auto',{k:i.ext_id});return data||i}
''' + a[j:]
k = a.index("$('#ververs').onclick=")
a = a[:k] + tail
a = a.replace("</script></body></html></script></body></html>", "</script></body></html>")
open('web/auto.html', 'w', encoding='utf8').write(a)
print('web/auto.html gemaakt', len(a))
