"""Maakt de online versie (map web/) uit static/: dezelfde bestanden, plus inloggen via Supabase (auth.js + config.js).
Gebruik na elke wijziging in static/:  python make_web.py"""
import hashlib, os, re, shutil
SB = "2.121.0"      # vaste versie, zodat een update van buitenaf de site niet kan breken
os.makedirs("web", exist_ok=True)
for f in ("app.css", "app.js", "huizen.js", "auto.js", "auth.js", "icon.svg", "manifest.webmanifest"):
    shutil.copyfile(f"static/{f}", f"web/{f}")
def versie(m):      # ?v=<inhoud> zorgt dat browsers na een update meteen de nieuwe bestanden pakken
    f = m.group(2); return f'{m.group(1)}="{f}?v={hashlib.sha256(open(f"web/{f}", "rb").read()).hexdigest()[:8]}"'
for f in ("index.html", "auto.html"):
    s = open(f"static/{f}", encoding="utf8").read()
    assert "<!--WEB-->" in s
    s = s.replace("<!--WEB-->", f'<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@{SB}/dist/umd/supabase.js"></script>\n<script src="config.js"></script>\n<script src="auth.js"></script>')
    s = s.replace("<body>", '<body class="boot">')
    s = re.sub(r'(src|href)="((?:app|huizen|auto|auth|config)\.(?:js|css))"', versie, s)
    open(f"web/{f}", "w", encoding="utf8", newline="\n").write(s)
print("web/ gemaakt")
