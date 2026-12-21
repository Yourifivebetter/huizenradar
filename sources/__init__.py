import importlib, json, os, time, traceback
import db

HERE = os.path.dirname(__file__)
STATUS = {"bezig": None, "aantal": 0, "klaar": None, "rapport": None}
_lock = __import__("threading").Lock()
import bewaking, markt

def load_config():
    p = os.path.join(HERE, "..", "sources.json")
    with open(p) as f:
        return json.load(f)

def refresh(only=None):
    """Draai alle ingeschakelde bronnen. Eén kapotte bron stopt de rest niet."""
    report = {}
    for name, cfg in load_config().items():
        if only and name != only: continue
        if not cfg.get("enabled", False):
            report[name] = "uitgeschakeld"; continue
        start = time.time()
        try:
            mod = importlib.import_module(f"sources.{cfg['adapter']}")
            n, batch = 0, []
            for l in mod.fetch(name, cfg):          # in blokken wegschrijven: resultaten zijn direct zichtbaar
                batch.append(l); n += 1
                if len(batch) >= 100:
                    db.upsert(batch); batch = []; STATUS.update(bezig=name, aantal=n)
                    if n % 1000 == 0: print(f"[{name}] {n} woningen opgehaald", flush=True)
            db.upsert(batch)
            db.fix_up()
            if bewaking.meting(name, n): db.prune(name, start if cfg.get('complete', True) else time.time() - 86400 * cfg.get('stale_days', 7))                    # alleen bij een volledige run (bij fout slaan we dit over)
            report[name] = f"{n} woningen"
            print(f"[{name}] klaar: {n} woningen", flush=True)
        except Exception as e:
            traceback.print_exc()
            report[name] = f"FOUT: {e}"
            bewaking.meting(name, n if "n" in locals() else 0, fout=e)
            print(f"[{name}] FOUT: {e}", flush=True)
    markt.huizen()
    return report

def refresh_async(only=None):
    """Start refresh op de achtergrond (een volledige run duurt ~30+ min). Returnt False als er al een loopt."""
    import threading
    if not _lock.acquire(blocking=False): return False
    def run():
        try:
            STATUS.update(bezig="start", aantal=0, rapport=None)
            STATUS["rapport"] = refresh(only)
        finally:
            STATUS.update(bezig=None, klaar=time.time()); _lock.release()
    threading.Thread(target=run, daemon=True).start(); return True
