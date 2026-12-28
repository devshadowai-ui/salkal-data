"""רשתות נוספות (מעבר לשופרסל ולרשתות שאנחנו מורידים ישירות): מורידים בעזרת הכלי הפתוח
il-supermarket-scraper לתיקייה dumps/, וקוראים משם כמו כל רשת אחרת. רשת שהאתר שלה חסום
מחוץ לישראל פשוט לא תוריד קבצים — ההורדה של השאר ממשיכה.
"""
import shutil, glob, os, subprocess, sys, threading, time, traceback

DUMPS = os.environ.get("SALKAL_DUMPS", "dumps")
IL_DUMPS = "dumps-il"   # files downloaded the same night by the Israeli server (chains blocked outside Israel)
IL_KEYS = "SHUFERSAL,RAMILEVY,OSHERAD,FRESHMARKET,YOHANANOF,TIVTAAM,KESHET,STOPMARKET,POLIZER,CARREFOUR,YAYNO,VICTORY,HAZI,CITYMARKET,MAHSANI,SUPERYUDA,DORALON,NETIV,ZOLVEBEGADOL,BAREKET,SHUKAHIR,KINGSTORE,MAAYAN2000,SHEFABAR,HETCOHEN,SALACHDABACH,SUPERSAPIR"   # 20 בדצמבר: הכל מהשרת בישראל
WANTED = {  # רק רשתות גדולות. מילת מפתח בשם הסקרייפר/התיקייה (בלי קווים תחתונים) -> שם הרשת באפליקציה
    "CARREFOUR": "קרפור", "YAYNO": "קרפור", "VICTORY": "ויקטורי", "HAZI": "חצי חינם", "CITYMARKET": "סיטי מרקט",
    "MAHSANI": "מחסני השוק", "SUPERYUDA": "סופר יודה", "DORALON": "AM:PM", "NETIV": "נתיב החסד",   # סופר-פארם הוצאה (12 בדצמבר)
    "ZOLVEBEGADOL": "זול ובגדול", "BAREKET": "סופר ברקת", "SHUKAHIR": "שוק העיר",   # נוספו 15 בדצמבר, יורדות מהשרת בישראל
    "KINGSTORE": "קינג סטור", "MAAYAN2000": "מעיין 2000", "SHEFABAR": "שפע ברכת השם", "HETCOHEN": "היפר כהן",
    "SALACHDABACH": "סאלח דבאח", "SUPERSAPIR": "סופר ספיר",   # נוספו 16 בדצמבר
    "TIVTAAM": "טיב טעם", "KESHET": "קשת טעמים", "STOPMARKET": "סטופ מרקט", "POLIZER": "פוליצר",
    "YOHANANOF": "יוחננוף",   # נוספו 19 בדצמבר: יורדות מהשרת בישראל (באתר הרגיל לא ירדו)
    "SHUFERSAL": "שופרסל", "RAMILEVY": "רמי לוי", "OSHERAD": "אושר עד", "FRESHMARKET": "פרשמרקט",   # 20 בדצמבר: האתר של סרברוס חוסם עכשיו גם את GitHub
}

def chain_of(name):
    n = str(name).upper().replace("_", "").replace("-", "").replace(" ", "")
    for k, v in WANTED.items():
        if k in n: return v
    return None

# City Market publishes two separate lists (KiryatGat and Shops), each with its own branch 1, 2, 3…: until 28 Dec they
# overwrote each other (53 price files, 43 branches; a Holon branch's prices stood under "אשקלון"). Shops ids get +1000.
ID_OFFSET = {"CITYMARKETSHOPS": 1000}
def id_offset(path):
    for part in str(path).replace("\\", "/").split("/")[:-1]:
        n = part.upper().replace("_", "").replace("-", "").replace(" ", "")
        for k, v in ID_OFFSET.items():
            if k in n: return v
    return 0
class StoresFile(bytes):          # a Stores file that remembers which list it came from
    off = 0
def _read_stores(p):
    b = StoresFile(open(p, "rb").read()); b.off = id_offset(p); return b

# רץ בתהליך נפרד (עם הגבלת זמן) כדי שתקלה בכלי לא תתקע את כל הריצה
RUNNER = r'''
import os, sys, inspect, traceback
from il_supermarket_scarper import ScraperFactory, ScarpingTask
keys = [k for k in os.environ.get("SALKAL_KEYS", "CARREFOUR,YAYNO,VICTORY,HAZI,CITYMARKET,MAHSANI,SUPERYUDA,DORALON,NETIV").split(",") if k]
def wanted(n): n = n.upper().replace("_", ""); return any(k in n for k in keys)
valid = []
for m in ScraperFactory:
    if not wanted(m.name): continue
    try:
        ScraperFactory.get(m.name) if hasattr(ScraperFactory, "get") else m.value
        valid.append(m.name)
    except Exception as e:
        print("skip", m.name, str(e)[:80])
print("VALID", ",".join(valid), flush=True)
types = None
try:
    from il_supermarket_scarper.utils import FileTypesFilters
    allt = [t.name for t in FileTypesFilters]
    print("TYPES", ",".join(allt))
    types = [t for t in allt if "STORE" in t or (("PRICE" in t or "PROMO" in t) and "FULL" in t)]   # stores, full prices, full promos
except Exception as e:
    print("no FileTypesFilters", e)
out = os.environ["STORAGE_PATH"]
params = inspect.signature(ScarpingTask.__init__).parameters
print("PARAMS", ",".join(params), flush=True)
kw = {}
for k, v in {"enabled_scrapers": valid, "files_types": types, "dump_folder_name": out,
             "multiprocessing": int(os.environ.get("NUMBER_OF_PROCESSES", "4")), "suppress_exception": True,
             "output_configuration": {"output_mode": "disk", "base_storage_path": out}}.items():
    if k in params and v is not None: kw[k] = v
print("KW", list(kw), flush=True)
task = ScarpingTask(**kw)
sp = inspect.signature(task.start).parameters
skw = {}
if "limit" in sp: skw["limit"] = None
when = os.environ.get("SALKAL_WHEN", "")
if when in ("today", "yesterday") and "when_date" in sp:
    # only that day's files: without a date the tool takes up to 1000 old files per chain and fills the server's disk
    import datetime, zoneinfo   # Israel's date (the server's clock may be UTC)
    skw["when_date"] = (datetime.datetime.now(zoneinfo.ZoneInfo("Asia/Jerusalem")) - datetime.timedelta(days=1 if when == "yesterday" else 0)).replace(tzinfo=None)
    print("WHEN", skw["when_date"].date(), flush=True)
task.start(**skw)
if hasattr(task, "join"): task.join()
print("DONE", flush=True)
'''

def download(log=print):
    """מוריד קובצי סניפים ומחירים מלאים לתיקייה dumps/. לא מפיל את הריצה אם משהו נכשל."""
    t0 = time.time()
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "il-supermarket-scraper"], check=True, timeout=600)
    except Exception as e:
        log(f"❌ התקנת il-supermarket-scraper נכשלה: {e}"); return
    os.makedirs(DUMPS, exist_ok=True)
    env = dict(os.environ)
    env.update({"OUTPUT_MODE": "disk", "STORAGE_PATH": os.path.abspath(DUMPS),
                "ENABLED_FILE_TYPES": "STORE_FILE,PRICE_FULL_FILE,PROMO_FULL_FILE", "NUMBER_OF_PROCESSES": os.environ.get("SALKAL_PROCS", "4")})
    # 21 Dec (c): 3 chains at a time, each in its own folder (pruned there, then moved into dumps-il), so one stuck chain
    # can't hold up the rest. Each pass is capped at 15 min. Chains try "today's files only" first (fast); a chain whose
    # date filter brings nothing (Carrefour, Victory, Fresh Market, AM:PM — and any other) is tried once without it.
    # The whole download stops starting new chains after 110 min, so the files are always uploaded.
    keys = [k for k in env.get("SALKAL_KEYS", "").split(",") if k] or [""]
    no_date = set(k for k in env.get("SALKAL_NO_DATE", "YAYNO,VICTORY,FRESHMARKET,DORALON").split(",") if k)
    deadline = t0 + float(env.get("SALKAL_BUDGET_MIN", "110")) * 60
    work_root = os.path.abspath(os.path.join(DUMPS, "_w"))
    health, lock = {}, threading.Lock()

    def one_chain(key):
        stage = os.path.join(work_root, key or "all")
        # a SHORT temp folder: the tool's worker processes talk over unix sockets in it, and a deep path breaks them ("AF_UNIX path too long")
        import tempfile; tmp = tempfile.mkdtemp(prefix="sk", dir="/tmp")
        whens = [""] if key in no_date else ["today", ""]
        got = 0
        for when in whens:
            if time.time() > deadline:
                log(f"⏱️ {key}: לא הספיק (נגמר זמן הריצה) — יישארו המחירים הקודמים"); break
            os.makedirs(tmp, exist_ok=True)
            e = dict(env, SALKAL_WHEN=when, STORAGE_PATH=stage, TMPDIR=tmp, TEMP=tmp, TMP=tmp)
            if key: e["SALKAL_KEYS"] = key
            t1 = time.time()
            out = []
            _run_pass(e, out.append, timeout=2400 if key == "RAMILEVY" else 900)   # Rami Levy: 98 branches, several full files a day each; 15 min brought only half (27 Dec)
            shutil.rmtree(tmp, ignore_errors=True)
            try: prune(folder=stage, log=out.append)
            except Exception as x: out.append(f"  ⚠️ prune: {x}")
            got = len(_price_files(stage))
            with lock:
                log(f"⬇️ {key or 'all'} ({'רק קבצי היום' if when else 'בלי סינון תאריך'}) · {time.time() - t1:.0f} שנ׳ · {got} קובצי מחירים")
                for l in out: log(l)
            if got: break
        # move this chain's files into dumps-il (same relative paths)
        for p in glob.glob(os.path.join(stage, "**", "*"), recursive=True):
            if not os.path.isfile(p): continue
            dst = os.path.join(DUMPS, os.path.relpath(p, stage))
            os.makedirs(os.path.dirname(dst), exist_ok=True); os.replace(p, dst)
        shutil.rmtree(stage, ignore_errors=True)
        with lock: health[key] = got

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(env.get("SALKAL_PARALLEL", "3"))) as ex:
        list(ex.map(one_chain, keys))
    shutil.rmtree(work_root, ignore_errors=True)
    try: fetch_cerberus_stores(log)
    except Exception as x: log(f"  ⚠️ קובצי סניפים מ-Cerberus: {str(x)[:150]}")
    _summary(t0, log)
    try:
        import json
        json.dump({"new_price_files": health, "folders": _folder_counts(), "t": time.time()},
                  open(os.path.join(DUMPS, "health.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception as x: log(f"  ⚠️ health: {x}")

def _price_files(folder=None):
    return {p for p in glob.glob(os.path.join(folder or DUMPS, "**", "*"), recursive=True)
            if os.path.isfile(p) and os.path.basename(p).lower().startswith("pricefull")}

def _folder_counts():
    """{top folder: {"chain": app name, "stores": n, "price": n, "promo": n, "sample": [file names]}}"""
    out = {}
    for path in glob.glob(os.path.join(DUMPS, "**", "*"), recursive=True):
        if not os.path.isfile(path): continue
        top = os.path.relpath(path, DUMPS).split(os.sep)[0]
        if top in ("status", "_tmp", "_w") or top.endswith(".json"): continue
        b = os.path.basename(path); low = b.lower()
        d = out.setdefault(top, {"chain": chain_of(top), "stores": 0, "price": 0, "promo": 0, "sample": []})
        if low.startswith("store"): d["stores"] += 1
        elif low.startswith("pricefull"): d["price"] += 1
        elif low.startswith("promofull"): d["promo"] += 1
        if len(d["sample"]) < 3 and low.startswith("pricefull"): d["sample"].append(b)
    return out

# Cerberus (url.retail.publishedprices.co.il): the price files come down, but without the branch list the app shows
# "סניף 12" with no town. Fetch the newest Stores file of each Cerberus chain straight from its FTP (from Israel).
CERB_FTP = {"RamiLevy": ("RamiLevi", ""), "Yohananof": ("yohananof", ""), "Osherad": ("osherad", ""), "TivTaam": ("TivTaam", ""),
            "Keshet": ("Keshet", ""), "StopMarket": ("Stop_Market", ""), "FreshMarketAndSuperDosh": ("freshmarket", ""),
            "Polizer": ("politzer", ""), "DorAlon": ("doralon", ""), "SalachDabach": ("SalachD", "12345"), "SuperYuda": ("yuda_ho", "Yud@147", "/Yuda")}
# (the same public logins the download tool uses — the chains publish them for the price-transparency law)

def fetch_cerberus_stores(log=print):
    import ftplib, re
    for folder, (user, pw, *path) in CERB_FTP.items():
        dest = os.path.join(DUMPS, folder)
        if glob.glob(os.path.join(dest, "**", "[Ss]tore*"), recursive=True): continue   # the tool already brought one
        try:
            ftp = ftplib.FTP_TLS("url.retail.publishedprices.co.il", timeout=180)
            ftp.login(user, pw); ftp.prot_p()
            if path: ftp.cwd(path[0])           # Super Yuda keeps its files in /Yuda
            # ask the server for the Stores files only: listing the whole folder (thousands of files) timed out for Rami Levy / Osher Ad
            names = []
            for pat in ("Stores*", "stores*", "Store*"):
                try: names += ftp.nlst(pat)
                except Exception: pass
            names = sorted({n.split("/")[-1] for n in names if n.split("/")[-1].lower().startswith("store")}, key=lambda n: re.findall(r"20\d{6,}", n)[-1:] or [""], reverse=True)
            if not names: log(f"  ⚠️ {folder}: אין קובץ סניפים בשרת"); ftp.quit(); continue
            os.makedirs(dest, exist_ok=True)
            with open(os.path.join(dest, names[0]), "wb") as f: ftp.retrbinary("RETR " + names[0], f.write)
            ftp.quit(); log(f"  🏪 {folder}: {names[0]}")
        except Exception as x:
            log(f"  ⚠️ {folder}: קובץ סניפים לא ירד ({str(x)[:90]})")

def _run_pass(env, log, timeout=900):
    try:
        p = subprocess.run([sys.executable, "-c", RUNNER], env=env, capture_output=True, text=True, timeout=timeout)   # 15 min per pass at most
        lines = (p.stdout + "\n" + p.stderr).strip().splitlines()
        for ln in [l for l in lines if l.split(" ")[0] in ("VALID", "KW", "DONE", "WHEN", "skip")]:
            log("  " + ln[:300])
        errs = [l for l in lines if any(w in l.lower() for w in ("error", "exception", "failed", "refused", "timeout", "403", "blocked"))]
        for l in errs[:6]: log("  ⚠️ " + l[:220])
        if p.returncode != 0:
            log("  ❌ שגיאה בכלי:"); [log("    " + l[:200]) for l in lines[-12:]]
    except subprocess.TimeoutExpired:
        log(f"  ⚠️ הרשת רצה יותר מ-{timeout // 60} דקות ונעצרה — משתמשים במה שהספיק לרדת")
    except Exception as e:
        log(f"  ❌ {str(e)[:200]}")

def _summary(t0, log):
    # מה ירד בפועל
    counts = {}
    for path in glob.glob(os.path.join(DUMPS, "**", "*"), recursive=True):
        if not os.path.isfile(path): continue
        top = os.path.relpath(path, DUMPS).split(os.sep)[0]
        b = os.path.basename(path).lower()
        c = counts.setdefault(top, [0, 0, 0])
        if b.startswith("store"): c[0] += 1
        elif b.startswith("pricefull"): c[1] += 1
        elif b.startswith("promofull"): c[2] += 1
        else: c[2] += 0
    for top, (s, pf, other) in sorted(counts.items()):
        log(f"  📁 {top} → {chain_of(top) or '?'}: סניפים {s}, מחירים {pf}, מבצעים {other}")
    if not counts: log("  ⚠️ לא ירדו קבצים בכלל")
    # יומני הסטטוס של הכלי – מראים למה רשת לא ירדה
    for path in sorted(glob.glob(os.path.join(DUMPS, "status", "**", "*"), recursive=True)):
        if not os.path.isfile(path): continue
        try: txt = open(path, encoding="utf-8", errors="replace").read()
        except Exception: continue
        log(f"  🧾 {os.path.basename(path)} ({len(txt)} תווים): " + " ".join(txt.split())[:600])
    log(f"הורדת רשתות נוספות: {time.time() - t0:.0f} שנ׳")

def prune(folder=None, log=print):
    """Keeps only what prices.py needs: the newest stores file and the newest full price file of each branch.
    Used on the Israeli server before uploading, so the upload stays small."""
    import re
    folder = folder or DUMPS
    newest, stores, removed = {}, {}, 0
    for path in glob.glob(os.path.join(folder, "**", "*"), recursive=True):
        if not os.path.isfile(path): continue
        base = os.path.basename(path); low = base.lower(); top = os.path.relpath(path, folder).split(os.sep)[0]
        toks = re.split(r"[-_.]", base)
        di = next((i for i, t in enumerate(toks) if t.isdigit() and len(t) >= 8 and t.startswith("20")), None)
        if (low.startswith("pricefull") or low.startswith("promofull")) and di:
            chain_id = re.sub(r"\D", "", toks[0])
            k, d = (top, low[:5], chain_id, toks[di - 1]), "".join(t for t in toks[di:di + 2] if t.isdigit())
            if k not in newest or d > newest[k][0]:
                if k in newest: os.remove(newest[k][1]); removed += 1
                newest[k] = (d, path)
            else: os.remove(path); removed += 1
        elif low.startswith("store"):
            stores.setdefault(top, []).append(path)
        elif top not in ("status", "_tmp", "_w", "health.json"):
            os.remove(path); removed += 1
    for top, ps in stores.items():
        for p in sorted(ps)[:-2]: os.remove(p); removed += 1
    log(f"prune: {len(newest)} price/promo files kept, {removed} removed")

def local_sources():
    """[(chain, stores_file_bytes, [price_file_paths])] מתוך dumps/ וגם dumps-il/ (מהשרת בישראל)"""
    by_chain = {}
    paths = []
    for folder in dict.fromkeys([DUMPS, IL_DUMPS]):
        paths += [(folder, p) for p in glob.glob(os.path.join(folder, "**", "*"), recursive=True)]
    for folder, path in paths:
        if not os.path.isfile(path): continue
        parts = os.path.relpath(path, folder).split(os.sep)
        chain = chain_of(parts[0]) or next((chain_of(p) for p in parts if chain_of(p)), None)
        if not chain: continue
        base = os.path.basename(path).lower()
        d = by_chain.setdefault(chain, {"stores": [], "prices": []})
        if base.startswith("store"): d["stores"].append(path)
        elif base.startswith("pricefull"): d["prices"].append(path)
    out = []
    for chain, d in by_chain.items():
        stores = [_read_stores(p) for p in sorted(d["stores"])[-3:]]
        out.append((chain, stores, ["file:" + p for p in d["prices"]]))
    return out


def local_promo_sources():
    """{chain: ["file:<path>", ...]}: the full promo files (PromoFull) the Israeli server downloaded"""
    out = {}
    for folder in dict.fromkeys([DUMPS, IL_DUMPS]):
        for path in glob.glob(os.path.join(folder, "**", "*"), recursive=True):
            if not os.path.isfile(path) or not os.path.basename(path).lower().startswith("promofull"): continue
            parts = os.path.relpath(path, folder).split(os.sep)
            chain = chain_of(parts[0]) or next((chain_of(p) for p in parts if chain_of(p)), None)
            if chain: out.setdefault(chain, []).append("file:" + path)
    return out
