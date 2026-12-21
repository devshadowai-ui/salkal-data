"""Diagnosis of the chains that don't arrive — runs on the Israeli server (sites block abroad).
For each chain: can we log in, how many files are there, and how new are the newest price / promo / stores files.
Writes the results to the log and to diag.txt. Doesn't change any data."""
import ftplib, json, re, subprocess, sys, time
from datetime import datetime

OUT = []
def say(s=""):
    print(s, flush=True); OUT.append(s)

# Cerberus (url.retail.publishedprices.co.il): name, user, password, folder — the public logins the chains publish
CERB = [("סטופ מרקט", "Stop_Market", "", "/"), ("סופר יודה", "yuda_ho", "Yud@147", "/Yuda"), ("פוליצר", "politzer", "", "/"),
        ("סאלח דבאח", "SalachD", "12345", "/"), ("רמי לוי", "RamiLevi", "", "/"), ("אושר עד", "osherad", "", "/"),
        ("יוחננוף", "yohananof", "", "/"), ("טיב טעם", "TivTaam", "", "/"), ("קשת", "Keshet", "", "/"),
        ("פרשמרקט", "freshmarket", "", "/"), ("דור אלון AM:PM", "doralon", "", "/")]

def newest(names, prefix):
    hits = [n for n in names if n.lower().startswith(prefix)]
    def d(n):
        m = re.findall(r"20\d{6,10}", n); return m[-1] if m else ""
    hits.sort(key=d)
    return len(hits), (hits[-1] if hits else "-")

def cerberus():
    say("=== Cerberus (FTP) ===")
    for name, user, pw, path in CERB:
        t = time.time()
        try:
            ftp = ftplib.FTP_TLS("url.retail.publishedprices.co.il", timeout=60)
            ftp.login(user, pw); ftp.prot_p()
            if path != "/": ftp.cwd(path)
            names = ftp.nlst(); ftp.quit()
            pf, pfn = newest(names, "pricefull"); pr, prn = newest(names, "promofull"); st, stn = newest(names, "store")
            p, pn = newest(names, "price"); 
            say(f"✅ {name} ({user}{path if path != '/' else ''}): {len(names)} קבצים · מחירים מלאים {pf} (אחרון {pfn}) · מבצעים מלאים {pr} (אחרון {prn}) · סניפים {st} (אחרון {stn}) · {time.time()-t:.0f} שנ׳")
            if not pf: say(f"   דוגמאות שמות: {names[:8]}")
        except Exception as e:
            say(f"❌ {name} ({user}): {type(e).__name__}: {str(e)[:160]}")
    # a wrong folder or a renamed user: try the root and a few spellings for the ones that failed
    say("--- ניסיונות נוספים ---")
    for user, pw in [("Stop_Market", ""), ("StopMarket", ""), ("stop_market", ""), ("yuda_ho", "Yud@147"), ("Yuda", ""), ("politzer", ""), ("Polizer", ""), ("polizer", "")]:
        try:
            ftp = ftplib.FTP_TLS("url.retail.publishedprices.co.il", timeout=40); ftp.login(user, pw); ftp.prot_p()
            root = ftp.nlst(); ftp.quit(); say(f"  {user}: כניסה הצליחה · {len(root)} פריטים בתיקייה הראשית · {root[:6]}")
        except Exception as e:
            say(f"  {user}: {str(e)[:100]}")

def laib():
    import requests
    say("=== laibcatalog (ויקטורי, ח. כהן) ===")
    for name, edi in [("ויקטורי", "7290696200003"), ("ויקטורי 2", "7290058103393"), ("ח. כהן", "7290455000004")]:
        try:
            b = requests.get("https://laibcatalog.co.il/webapi/api/getbranches", params={"edi": edi}, timeout=60)
            f = requests.get("https://laibcatalog.co.il/webapi/api/getfiles", params={"edi": edi}, timeout=120)
            bj = b.json() if b.ok else None; fj = f.json() if f.ok else None
            nb = len(bj) if isinstance(bj, list) else "?"
            files = fj if isinstance(fj, list) else (fj or {}).get("files", []) if isinstance(fj, dict) else []
            names = [str(x.get("FileNm") or x.get("fileName") or x.get("name") or x) if isinstance(x, dict) else str(x) for x in files]
            pf, pfn = newest(names, "pricefull")
            say(f"{'✅' if b.ok and f.ok else '❌'} {name}: סניפים {nb} (HTTP {b.status_code}) · קבצים {len(names)} (HTTP {f.status_code}) · מחירים מלאים {pf} (אחרון {pfn})")
            if names and not pf: say(f"   דוגמה: {str(files[:2])[:300]}")
            if not f.ok: say(f"   {f.text[:200]}")
        except Exception as e:
            say(f"❌ {name}: {type(e).__name__}: {str(e)[:160]}")

def library():
    say("=== הכלי (il-supermarket-scraper) — 5 דק׳ לכל רשת, קבצי היום בלבד ===")
    import extras, os, shutil, glob
    for key in ["STOPMARKET", "SUPERYUDA", "POLIZER", "SALACHDABACH", "HETCOHEN", "VICTORY"]:
        stage = os.path.abspath(f"diag_{key}"); shutil.rmtree(stage, ignore_errors=True); os.makedirs(stage)
        env = dict(os.environ, SALKAL_KEYS=key, SALKAL_WHEN="", STORAGE_PATH=stage, OUTPUT_MODE="disk",
                   ENABLED_FILE_TYPES="STORE_FILE,PRICE_FULL_FILE", NUMBER_OF_PROCESSES="2")
        t = time.time()
        try:
            p = subprocess.run([sys.executable, "-c", extras.RUNNER], env=env, capture_output=True, text=True, timeout=300)
            lines = (p.stdout + p.stderr).splitlines()
        except subprocess.TimeoutExpired as e:
            lines = ((e.stdout or b"").decode(errors="replace") + (e.stderr or b"").decode(errors="replace")).splitlines() + ["(עצר אחרי 5 דקות)"]
        files = [f for f in glob.glob(os.path.join(stage, "**", "*"), recursive=True) if os.path.isfile(f)]
        say(f"--- {key}: {len(files)} קבצים ב-{time.time()-t:.0f} שנ׳ · {[os.path.basename(f) for f in files[:4]]}")
        interesting = [l for l in lines if re.search(r"error|exception|fail|refus|denied|530|403|404|timeout|VALID|DONE|no files|0 files", l, re.I)]
        for l in (interesting or lines)[-15:]: say("   " + l[:240])
        shutil.rmtree(stage, ignore_errors=True)

if __name__ == "__main__":
    say(f"אבחון רשתות · {datetime.now():%Y-%m-%d %H:%M}")
    for f in (cerberus, laib, library):
        try: f()
        except Exception as e: say(f"❌ {f.__name__}: {e}")
        say()
    open("diag.txt", "w", encoding="utf-8").write("\n".join(OUT))
