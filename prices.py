"""סל קל פלוס — מחירים ממוצעים לכל מוצר פשוט, לכל רשת ולכל סניף.

לכל מוצר פשוט שמופיע ברשימות ("חלב 3%", "חיתולים", "קנלוני") מחשבים בכל סניף את המחיר הממוצע
של כל המוצרים מהסוג הזה (בלי הקצוות הקיצוניים), ומזה האפליקציה מרכיבה את מחיר הסל.

שומר:
  prices/index.json      — רשתות, ממוצע ארצי לכל רשת, ורשימת ערים
  prices/c/<n>.json      — כל הסניפים בעיר אחת עם המחירים שלהם (האפליקציה טוענת רק את העיר שנבחרה)
  prices/names.json      — כל השמות לחיפוש: שמות פשוטים (g) ומוצרים מדויקים (x, רמה 4)
  prices/x/<n>.json      — מחיר כל מוצר מדויק בכל סניף (אותו סדר סניפים כמו c/<n>.json)
  prices/xc.json         — מחיר כל מוצר מדויק לכל מותג-רשת
"""
import html, json, os, re, sys, time
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, date

import requests
from collect import (get, parse_xml, ci_all, ci_text, file_info, CERB, CERB_CHAINS, UA, _tok, key, tidy, CATS, classify, DEPTS, JUNK_RE)

MAX_STORES = int(os.environ.get("MAX_STORES", "700"))   # תקרת סניפים לרשת (ביטחון לזמן ריצה)

# ---------- שמות ערים לפי סמל יישוב (חלק מהרשתות כותבות מספר במקום שם) ----------
CITY_CODES = {
    "3000": "ירושלים", "5000": "תל אביב-יפו", "4000": "חיפה", "8300": "ראשון לציון", "7900": "פתח תקווה", "70": "אשדוד",
    "7400": "נתניה", "9000": "באר שבע", "6100": "בני ברק", "6600": "חולון", "8600": "רמת גן", "7100": "אשקלון",
    "8400": "רחובות", "6200": "בת ים", "2610": "בית שמש", "6900": "כפר סבא", "6400": "הרצליה", "6500": "חדרה",
    "1200": "מודיעין-מכבים-רעות", "7300": "נצרת", "7000": "לוד", "8500": "רמלה", "8700": "רעננה", "2530": "באר יעקב",
    "7200": "נס ציונה", "2640": "ראש העין", "9700": "הוד השרון", "2630": "קריית גת", "2600": "אילת", "7700": "עפולה",
    "2660": "יבנה", "2400": "אור יהודה", "6800": "קריית אתא", "8200": "קריית מוצקין", "9500": "קריית ביאליק",
    "9600": "קריית ים", "9100": "נהריה", "6700": "טבריה", "2200": "דימונה", "2560": "ערד", "6300": "גבעתיים",
    "2620": "קריית אונו", "681": "גבעת שמואל", "9400": "יהוד-מונוסון", "3570": "אריאל", "3616": "מעלה אדומים",
    "31": "אופקים", "1031": "שדרות", "246": "נתיבות", "2800": "קריית שמונה", "8000": "צפת", "1139": "כרמיאל",
    "874": "מגדל העמק", "2500": "נשר", "2100": "טירת כרמל", "7600": "עכו", "1309": "אלעד", "3780": "ביתר עילית",
    "3797": "מודיעין עילית", "2550": "גדרה", "1034": "קריית מלאכי", "9300": "זכרון יעקב", "7800": "פרדס חנה-כרכור",
    "168": "כפר יונה", "1304": "שוהם", "229": "גני תקווה", "1020": "אור עקיבא", "9200": "בית שאן",
}
UNKNOWN_CODES = Counter()
# All of Israel's towns by code (Central Bureau of Statistics). Fetched once a month, kept in city-codes.json.
CODES_FILE = "city-codes.json"
CODES_SRC = ""
def _clean_town(n):
    n = re.sub(r"\s+", " ", str(n or "")).strip()
    n = re.sub(r"\s*-\s*", "-", n)
    m = re.match(r"^\((.+?)\)\s*(.+)$", n)              # "(שבט) אבו..." → "אבו... (שבט)"
    if m: n = f"{m.group(2)} ({m.group(1)})"
    return n
def load_city_codes():
    global CODES_SRC
    got = {}
    try:
        d = json.load(open(CODES_FILE, encoding="utf-8"))
        if time.time() - d.get("t", 0) < 30 * 864e2 and len(d.get("codes", {})) > 500: got = d["codes"]; CODES_SRC = "cache"
    except Exception: d = {}
    if not got:
        try:      # data.gov.il — "רשימת יישובים"
            r = requests.get("https://data.gov.il/api/3/action/datastore_search",
                             params={"resource_id": "5c78e9fa-c2e2-4771-93ff-7f400a12f7ba", "limit": 5000}, headers={"User-Agent": UA}, timeout=60)
            for rec in r.json()["result"]["records"]:
                code = next((str(v).strip() for k, v in rec.items() if "סמל" in k and "ישוב" in k), "")
                name = next((v for k, v in rec.items() if k.strip() in ("שם_ישוב", "שם ישוב")), "")
                if code.strip("0") and name: got[code.lstrip("0")] = _clean_town(name)
            if len(got) > 500: CODES_SRC = "data.gov.il"
            else: got = {}
        except Exception as e: print("city codes (data.gov.il):", str(e)[:100])
    if not got:
        try:      # CBS API — the same list
            for page in range(1, 20):
                r = requests.get("https://api.cbs.gov.il/dictionary/geo/localities", params={"page": page, "page_size": 250, "format": "json"},
                                 headers={"User-Agent": UA}, timeout=60).json()
                items = next((v for v in (r.values() if isinstance(r, dict) else []) if isinstance(v, dict) and "localities" in v), {}).get("localities") \
                        or (r.get("localities", {}) or {}).get("localities") or []
                if not items: break
                for it in items:
                    if it.get("id") and it.get("name_heb"): got[str(it["id"]).lstrip("0")] = _clean_town(it["name_heb"])
            if len(got) > 500: CODES_SRC = "api.cbs.gov.il"
            else: got = {}
        except Exception as e: print("city codes (cbs):", str(e)[:100])
    if got and CODES_SRC != "cache":
        try: json.dump({"t": time.time(), "codes": got}, open(CODES_FILE, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception: pass
    if not got and d.get("codes"): got = d["codes"]; CODES_SRC = "cache (old)"
    for c, n in got.items(): CITY_CODES.setdefault(c, n)       # our own spelling wins ("תל אביב-יפו", "פתח תקווה")
OWN_TOWNS = set(CITY_CODES.values())
load_city_codes()

# One spelling per town: "פתח תקוה"/"פתח תקווה", "קרית"/"קריית", "תל אביב"/"תל אביב-יפו"
def town_key(n):
    n = re.sub(r"[\s\-'\"״׳.]", "", n or "")
    return n.replace("קרית", "קריית").replace("וו", "ו").replace("יי", "י")
TOWN_ALIAS = {"תלאביב": "תל אביב-יפו", 'ת"א': "תל אביב-יפו", "תא": "תל אביב-יפו", "יפו": "תל אביב-יפו", 'ראשל"צ': "ראשון לציון",
              "ראשלצ": "ראשון לציון", 'ב"ש': "באר שבע", 'פ"ת': "פתח תקווה", "פת": "פתח תקווה", "מודיעין": "מודיעין-מכבים-רעות",
              "יהוד": "יהוד-מונוסון", "פרדסחנה": "פרדס חנה-כרכור", "כרכור": "פרדס חנה-כרכור", "קדימה": "קדימה-צורן", "יקנעם": "יקנעם עילית",
              "יוקנעם": "יקנעם עילית", "יוקנעםעילית": "יקנעם עילית", "נוףהגליל": "נוף הגליל", "נצרתעילית": "נוף הגליל"}
TOWN_CANON = {}
def canon_town(n):
    if not n: return n
    if not TOWN_CANON:
        for v in CITY_CODES.values(): TOWN_CANON.setdefault(town_key(v), v)
        for v in OWN_TOWNS: TOWN_CANON[town_key(v)] = v                             # our own spelling first
        for k, v in TOWN_ALIAS.items(): TOWN_CANON[town_key(k)] = TOWN_CANON.get(town_key(v), v)
    return TOWN_CANON.get(town_key(n), n)
def city_name(raw):
    raw = (raw or "").strip()
    if raw.isdigit():
        c = CITY_CODES.get(raw.lstrip("0") or "0")
        if not c and raw.strip("0"): UNKNOWN_CODES[raw.lstrip("0")] += 1
        return c
    raw = re.sub(r"\s+", " ", raw.replace("-", " - ")).replace(" - ", "-").strip()
    return canon_town(raw) or None



# ---------- מוצר פשוט לכל שם מוצר ----------
GENERIC = sorted({(key(t), t) for d in CATS["departments"].values() for t in d}, key=lambda x: -len(x[0]))
_GIDX = {}
def _reindex():
    _GIDX.clear()
    for kk, t in GENERIC: _GIDX.setdefault(kk.split()[0], []).append((kk, t))   # כבר ממוין מהארוך לקצר
def match_generic(k):
    """השם הפשוט הארוך ביותר שהשם מתחיל בו (k = key(...))"""
    w = k.split()
    if not w: return None
    return next((t for kk, t in _GIDX.get(w[0], ()) if k.startswith(kk)), None)
_reindex()

# ---------- שמות פשוטים חדשים — אוטומטית מתוך כל המוצרים בסופרים ----------
# מוצרים שלא נכנסו תחת אף שם פשוט: מחפשים תחילת-שם (מילה או שתיים) שחוזרת בהרבה מוצרים
# של אותה מחלקה ("רוטב פסטו", "חטיף אנרגיה"), ומוסיפים אותה כשם פשוט. מותגים (מילה שמופיעה
# בכמה מחלקות שונות, כמו "אסם") לא הופכים לשם.
UNIT_WORDS = {"גרם", "גר", "מל", "ליטר", "יח", "יחידות", "קג", "ק", "ג", "מ", "ל", "של", "עם", "ללא", "בטעם", "במבצע", "חדש", "חדשה"}
PACK_WORDS = {"מארז", "שלישיית", "שלישייה", "שלישית", "רביעיית", "רביעייה", "שישיית", "שישייה", "חמישיית", "זוג", "צמד", "מגש", "חבילת", "ענק", "משפחתי", "משפחתית"}
def _brands():
    try: return {key(w).strip() for line in open("brands.txt", encoding="utf-8") if not line.startswith("#") for w in line.split()}
    except Exception: return set()
BRANDS = _brands()
AUTO, COVERAGE = {}, {}
def discover():
    """שם פשוט = סוג המוצר בתחילת השם, בלי מותג/אריזה/כמות: "מילקה שוקולד חלב 100 גרם" -> "שוקולד חלב".
    שתי מילים כשיש מספיק מוצרים כאלה ("גבינת עיזים"), ואחרת מילה אחת ("חטיף")."""
    try: cat = json.load(open("catalog.json", encoding="utf-8"))["products"]
    except Exception: return
    gen = match_generic
    brand = BRANDS
    rows, shown = [], defaultdict(Counter)
    for name, d in cat:
        n = tidy(name)
        toks = []
        for w in n.split():
            kw = key(w).strip()
            if len(kw) >= 2 and not re.search(r"[\da-z]", kw) and kw not in UNIT_WORDS: toks.append((kw, w.strip("-,.()'\"")))
            elif toks and re.search(r"\d", kw): break           # אחרי מספר (כמות/משקל) בא בדרך כלל המותג — עוצרים
        while toks and (toks[0][0] in PACK_WORDS or toks[0][0] in brand): toks.pop(0)
        rows.append((key(n), toks, d))
    c2, c1 = defaultdict(Counter), defaultdict(Counter)
    matched = 0
    for k, toks, d in rows:
        if gen(k): matched += 1; continue
        if d == -1 or not toks: continue
        t1 = toks[0][0]; c1[t1][d] += 1; shown[t1][toks[0][1]] += 1
        if len(toks) > 1 and toks[1][0] not in brand:
            t2 = t1 + " " + toks[1][0]; c2[t2][d] += 1; shown[t2][toks[0][1] + " " + toks[1][1]] += 1
    def ok(c, need):
        d, n = c.most_common(1)[0]; return d if n >= need and n / sum(c.values()) >= 0.6 else None
    for t, c in c2.items():
        d = ok(c, 4)
        if d is not None: AUTO[shown[t].most_common(1)[0][0]] = DEPTS[d]
    for t, c in c1.items():
        d = ok(c, 5)
        if d is not None and len(t) >= 3: AUTO.setdefault(shown[t].most_common(1)[0][0], DEPTS[d])
    COVERAGE["before"] = sum(1 for k, _, d in rows if d != -1 and gen(k)) / max(1, sum(1 for r in rows if r[2] != -1))
    global GENERIC
    known = {kk.strip() for kk, _ in GENERIC}
    for t in list(AUTO):
        if key(t).strip() in known: del AUTO[t]
    GENERIC = sorted(set(GENERIC) | {(key(t), t) for t in AUTO}, key=lambda x: -len(x[0]))
    _reindex()
    # כיסוי: מוצר נחשב מכוסה אם השם שלו, או השם בלי המותג בהתחלה, מתחיל בשם פשוט
    def covered(k, toks): return gen(k) or (toks and gen(" " + " ".join(t for t, _ in toks) + " "))
    food = [(k, t) for k, t, d in rows if d != -1]            # מזון ומוצרי בית (בלי "לא מסווג")
    COVERAGE["after"] = sum(1 for k, t in food if covered(k, t)) / max(1, len(food))
    COVERAGE["total"] = len(food)
def auto_brands():
    """מותג = מילה שבאה לפני סוג מוצר: "טוסו חטיף", "טוסו עוגיות", "הוואי שמפו" -> טוסו, הוואי.
    סוג מוצר = מילה ראשונה של שם במילון המקורי, או של כמה שמות חדשים ("חטיף ...", "גבינת ...")"""
    orig_first = {key(t).split()[0] for d in CATS["departments"].values() for t in d}
    heads = Counter(key(t).split()[0] for t in AUTO if len(key(t).split()) == 2)
    types = orig_first | {w for w, n in heads.items() if n >= 3}
    dict_words = {w for d in CATS["departments"].values() for t in d for w in key(t).split()}
    pairs = defaultdict(lambda: [0, 0])          # מילה -> [לפני סוג מוצר, סה"כ]
    for t in AUTO:
        w = key(t).split()
        if len(w) != 2 or w[0] in dict_words: continue
        pairs[w[0]][1] += 1
        if w[1] in types and len(w[1]) >= 3: pairs[w[0]][0] += 1
    return {w for w, (a, n) in pairs.items() if a >= 2 and a / n >= 0.6 or (a == 1 and n == 1 and w + " " not in heads)}

discover()
_gcache = {}
# מילים בתחילת השם שאינן המוצר: גודל ("L", "M"; לא "XL" — זה גם מותג משקה אנרגיה) ו"מוצר בפיקוח". לפני ביצים גם כמות ואריזה
# ("12 ביצים L", "תריסר ביצים", "תבנית 30 ביצים") — במוצרים אחרים מספר בהתחלה = מארז, ולא מערבבים אותו במחיר.
LEAD_RE = re.compile(r"^ (?:(?:xs|s|m|l|xxl|מוצר בפיקוח|פריט בפיקוח|בפיקוח) )+")
EGG_LEAD_RE = re.compile(r"^ (?:(?:\d+|יח|יחידות|תריסר|תבנית|קרטון|l|m|xl) )+(?=ביצ(?:ים|י) )")
def lead_strip(k):
    for _ in range(3):
        k2 = EGG_LEAD_RE.sub(" ", LEAD_RE.sub(" ", k))
        if k2 == k: break
        k = k2
    return k if k.strip() else " "

def generic_of(name):
    """("חלב טרי 3% תנובה 1 ליטר") -> ("חלב 3%"?, "חלב") : מוצר פשוט מהמילון + המילה הראשונה"""
    if name in _gcache: return _gcache[name]
    k0 = key(tidy(name))
    k = lead_strip(k0)                          # "12 ביצים L", "תבנית ביצים", "מוצר בפיקוח ביצים" -> "ביצים ..."
    g = match_generic(k)
    if not g:                                   # "מילקה שוקולד חלב" -> "שוקולד חלב"
        k = k0
        ws = k.split()
        while ws and (ws[0] in BRANDS or ws[0] in PACK_WORDS): ws.pop(0)
        if ws: g = match_generic(" " + " ".join(ws) + " ")
    toks = [t for t in k.split() if not re.search(r"\d", t) and len(t) >= 2]
    w = toks[0] if toks else None
    _gcache[name] = (g, w); return g, w

def median(xs):
    xs = sorted(xs); n = len(xs)
    if not n: return None
    return round(xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2, 2)

def trimmed_mean(xs):
    xs = sorted(xs)
    if len(xs) >= 5: cut = max(1, len(xs) // 10); xs = xs[cut:-cut]
    return round(sum(xs) / len(xs), 2)


# ---------- רשימות קבצים ----------
def shufersal_lists():
    def pages(cat):
        links = []
        for page in range(1, 120):
            r = get(f"https://prices.shufersal.co.il/FileObject/UpdateCategory?catID={cat}&storeId=0&page={page}")
            found = re.findall(r'href="(https://[^"]+?\.(?:gz|xml|zip)[^"]*)"', r.text)
            if not found: break
            links += [html.unescape(u) for u in found]
        return links
    stores_xml = get(pages(5)[0]).content
    return stores_xml, pages(2), None

def cerberus_lists(user, pw, tries=4):
    # האתר המשותף (אושר עד, טיב טעם...) לפעמים לא עונה רגע — מנסים שוב אחרי הפסקה
    for k in range(tries):
        try: return _cerberus_lists(user, pw)
        except Exception:
            if k == tries - 1: raise
            time.sleep(30 * (k + 1))

def _cerberus_lists(user, pw):
    s = requests.Session(); s.headers["User-Agent"] = UA; s.verify = False
    t = _tok(s.get(CERB + "/login", timeout=60).text)
    s.post(CERB + "/login/user", data={"r": "", "username": user, "password": pw, "Submit": "Sign in", "csrftoken": t}, timeout=60)
    t = _tok(s.get(CERB + "/file", timeout=60).text)
    r = s.post(CERB + "/file/json/dir", data={"sEcho": 1, "iColumns": 5, "sColumns": ",,,,", "iDisplayStart": 0,
               "iDisplayLength": 100000, "mDataProp_0": "fname", "mDataProp_1": "type", "mDataProp_2": "size",
               "mDataProp_3": "ftime", "mDataProp_4": "", "sSearch": "", "bRegex": "false", "iSortingCols": 0,
               "cd": "/", "csrftoken": t}, timeout=120)
    names = [f["fname"] for f in r.json().get("aaData", [])]
    st = sorted([n for n in names if n.lower().startswith("stores")], reverse=True)
    stores_xml = s.get(CERB + "/file/d/" + st[0], timeout=120).content if st else b""
    return stores_xml, [CERB + "/file/d/" + n for n in names if n.lower().startswith("pricefull")], s

# branches whose chain publishes no Stores file: "chain|id" -> {name, addr, city, lat, lon}, checked by hand (see CLAUDE.md)
try: MANUAL_STORES = json.load(open("stores-manual.json", encoding="utf-8"))
except FileNotFoundError: MANUAL_STORES = {}

def stores_of(xml):
    out = {}
    if not xml: return out
    for e in ci_all(parse_xml(xml), "store"):
        sid = ci_text(e, "storeid").lstrip("0")
        if not sid: continue
        out[int(sid)] = {"name": ci_text(e, "storename"), "city": city_name(ci_text(e, "city")) or "", "addr": ci_text(e, "address")}
    return out

def latest_by_store(links):
    best = {}
    for u in links:
        inf = file_info(u.split("/")[-1].split("?")[0])
        if inf and (inf[0] not in best or inf[1] > best[inf[0]][0]): best[inf[0]] = (inf[1], u)
    return {sid: u for sid, (d, u) in best.items()}


# A branch whose newest price file is STALE_DAYS older than the newest file of its own chain is treated as closed:
# the chain stopped updating it (closed branches leave the chain's files; old files can stay on the server for weeks).
# Compared with the same chain, so a chain that publishes rarely loses nothing. Only from the file names (official data).
STALE_DAYS = 7
STALE_IDS = set()      # (chain, branch id) removed tonight as closed — not brought back by the 3-day grace
def stale_stores(links):
    best = {}
    for u in links:
        inf = file_info(u.split("/")[-1].split("?")[0])
        if inf and (inf[0] not in best or inf[1] > best[inf[0]]): best[inf[0]] = inf[1]
    def day(d):
        try: return date(int(d[:4]), int(d[4:6]), int(d[6:8]))
        except Exception: return None
    days = {sid: day(d) for sid, d in best.items()}
    newest = max((d for d in days.values() if d), default=None)
    if not newest: return {}
    return {sid: (newest - d).days for sid, d in days.items() if d and (newest - d).days >= STALE_DAYS}


# ---------- מחירים לסניף ----------
# מחיר מוצר פשוט = ממוצע כל המוצרים שתחת אותו שם (כל החברות), למשל "קוטג׳ 3%".
# מוצרים שנמכרים במשקל (מחיר לק״ג) לא מתערבבים עם מוצרים ארוזים: אם רוב המוצרים
# תחת השם במשקל (ירקות, בשר) — ממוצע לק״ג; אחרת — ממוצע הארוזים בלבד.
WEIGHT_RE = re.compile(r"במשקל|לק[\"״']?ג|לקילו")
import threading
ALIAS, ALIAS_LOCK, KG_VOTES = Counter(), threading.Lock(), Counter()   # (מילה/שתי מילים ראשונות, מוצר פשוט) -> כמה מוצרים
def build_alias():
    """שם שמשתמש כותב ("במבה", "טונה סטארקיסט") -> המוצר הפשוט שרוב המוצרים שמתחילים כך שייכים אליו"""
    by_tok = defaultdict(Counter)
    for (t, g), n in ALIAS.items(): by_tok[t][g] += n
    gkeys = {key(t).strip() for _, t in GENERIC}
    out = {}
    for t, c in by_tok.items():
        if t in gkeys: continue
        g, n = c.most_common(1)[0]; tot = sum(c.values())
        if n >= 5 and n / tot >= 0.6: out[t] = g
    return out

def is_weighted(it, name):
    if (ci_text(it, "bisweighted") or "").strip().lower() in ("1", "true"): return True
    return bool(WEIGHT_RE.search(name))

# שם כללי ("חלב") כולל גם את הסוגים הרגילים שלו ("חלב 3%", "חלב טרי", "חלב בשקית"),
# אבל לא סוגים שהם בעצם מוצר אחר ("חלב שוקו", "חלב שקדים", "טונה טרייה")
DIFF_WORDS = {"שוקו", "שקדים", "סויה", "שיבולת", "אורז", "קוקוס", "עיזים", "עזים", "כבשים", "לקטוז", "טבעוני", "טבעונית",
              "צמחי", "צמחית", "הצומח", "טרייה", "טריה", "קלויה", "מעושן", "מעושנת", "דיאט", "זירו", "לייט"}
GDEPT = {t: i for i, d in enumerate(DEPTS) for t in CATS["departments"][d]}
for _t, _d in AUTO.items(): GDEPT.setdefault(_t, DEPTS.index(_d))
# שם כללי שלא קיים במילון אבל יש לו כמה סוגים באותה מחלקה ("טונה" ← "טונה בשמן", "טונה במים")
_fw = defaultdict(Counter)
for t, i in list(GDEPT.items()):
    w = t.split()
    if len(w) > 1 and len(w[0]) >= 3: _fw[w[0]][i] += 1
for w0, ds in _fw.items():
    d, n = ds.most_common(1)[0]
    if w0 not in GDEPT and n >= 2 and n / sum(ds.values()) >= 0.5: GDEPT[w0] = d
_terms = sorted(GDEPT, key=len)
ANCESTORS = {}
for t in _terms:
    kt = key(t)
    ANCESTORS[t] = [a for a in _terms if a != t and kt.startswith(key(a)) and GDEPT[a] == GDEPT[t]
                    and not (set(kt[len(key(a)) - 1:].split()) & DIFF_WORDS)]

# ---------- רמה 3: מוצר ספציפי / מותג ("נוטלה", "סוויטנגו", "קפסולות נספרסו") ----------
# כל מילה בשם המוצר שאינה סוג מוצר/כמות (מותג, סדרה, דגם) ומופיעה בלפחות 2 מוצרים.
# המחיר נשמר לכל רשת (prices/tokens.json), לפי הסוג הכללי של המוצרים: "נוטלה" -> רוב המוצרים ממרח.
def token_set():
    try: cat = json.load(open("catalog.json", encoding="utf-8"))["products"]
    except Exception: return set(BRANDS)
    dict_words = {w for d in CATS["departments"].values() for t in d for w in key(t).split()}
    type_first = {kk.split()[0] for kk, _ in GENERIC}
    c = Counter()
    for name, d in cat:
        for w in set(key(tidy(name)).split()):
            if len(w) >= 3 and not re.search(r"\d", w) and w not in dict_words and w not in type_first and w not in UNIT_WORDS and w not in PACK_WORDS: c[w] += 1
    return {w for w, n in c.items() if n >= 2} | set(BRANDS)
TOKENS = token_set()
NOT_KIND = {"תפוחי אדמה", "פתיתי טונה", "שיפודי פרגית", "שיפודי אנטריקוט", "שיפודי עוף", "ביצי דג", "ביצי שוקולד", "שימורי מעדן", "פתיתי כוסמת"}
# צורת סמיכות: "ביצי חופש" הוא סוג של "ביצים", "שקדי מרק" לא — רק כשהשניים באותה מחלקה
for t in _terms:
    w = t.split()
    if len(w) > 1 and len(w[0]) >= 3 and w[0].endswith("י") and t not in NOT_KIND:
        a = w[0][:-1] + "ים"
        if a in GDEPT and GDEPT[a] == GDEPT[t] and a not in ANCESTORS[t] and not (set(w[1:]) & DIFF_WORDS):
            ANCESTORS[t] = [x for x in ANCESTORS[t] if x != w[0]] + [a]   # "ביצים" במקום הקבוצה "ביצי"
L1 = {g: (sorted(a, key=len)[0] if a else g) for g, a in ANCESTORS.items()}     # הסוג הכללי ביותר: "חלב 3%" -> "חלב"
TOK_ACC = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))      # רשת -> (מילה, סוג כללי) -> [סכום, מספר סניפים]
TOK_CNT = Counter()                                              # (מילה, סוג כללי) -> מוצרים
TOK_LOCK = threading.Lock()
# ברקודים (סריקת ברקוד באפליקציה): ברקוד -> השם שהרשתות נותנות לו -> כמה פעמים; וגם הסוג הפשוט
BC_NAMES = defaultdict(Counter)
BC_TYPE = {}
BC_LOCK = threading.Lock()
BC_RE = re.compile(r"^\d{8,14}$")
# מחיר רגיל למוצרים שבמבצע (בשביל "חוסכים ₪X" במבצעים): רק לברקודים שב-promos/codes.json מהלילה הקודם, ממוצע לכל רשת
try: PROMO_CODES = set(json.load(open("promos/codes.json", encoding="utf-8")))
except Exception: PROMO_CODES = set()
BCP_ACC = defaultdict(dict)
# שמות פשוטים ספציפיים (simple.json): "סוויטנגו חום" -> הברקודים של המוצר המדויק. כל סניף מקבל את המחיר של המוצר עצמו,
# תחת המפתח "~סוויטנגו חום" (באפליקציה: מוצר ספציפי מתומחר רק לפי המוצר המדויק; סניף שאין בו את המוצר = חסר)
try: SIMPLE = {n: v for n, v in json.load(open("simple.json", encoding="utf-8")).items() if not n.startswith("_")}
except Exception: SIMPLE = {}
CODE2SIMPLE = defaultdict(list)
for _n, _codes in SIMPLE.items():
    for _c in _codes: CODE2SIMPLE[str(_c).lstrip("0")].append(_n)

# ---------- רמה 4: מוצר מדויק — כל מוצר שלא נכנס לאף שם פשוט ("קולגייט טוטל", "ראמפ סטייק") ----------
# השם = המותג והמוצר מתחילת השם, בלי כמות/משקל/אריזה (עד 5 מילים). המחיר נשמר לכל סניף (prices/x/<n>.json),
# לכל מותג-רשת (prices/xc.json), והשמות לחיפוש ב-prices/names.json — כך שכל מוצר שנמכר בסופרים מופיע בחיפוש ויש לו מחיר.
X_NAMES = defaultdict(Counter)          # מפתח -> איך הרשתות כותבות אותו -> כמה
X_DEPT = defaultdict(Counter)           # מפתח -> מחלקה -> כמה
X_KG = Counter()                        # מפתח -> קולות "לק״ג"
X_LOCK = threading.Lock()
X_PACK = PACK_WORDS | {"סט", "ערכה", "ערכת", "זוג"}
X_DROP = UNIT_WORDS - {"עם", "ללא", "בטעם", "של"}     # "ללא תוספת סוכר" / "עם שמן זית" נשארים — בלעדיהם השם הופך למשהו אחר
def exact_of(name):
    """"קולגייט טוטל 100 מל" -> קולגייט טוטל; "סט 4 כוסות קרמיקה" -> סט כוסות קרמיקה (מילת אריזה נשארת, הכמות לא)"""
    toks = []
    content = lambda: sum(len(key(t).strip()) for t in toks if key(t).strip() not in X_PACK)
    for w in tidy(name).split():
        kw = key(w).strip()
        if re.search(r"\d", kw):
            if content() >= 3: break      # אחרי כמות/משקל — סוף השם
            continue
        if len(kw) >= 2 and kw not in X_DROP: toks.append(w.strip("-,.()'\"*"))
    while toks and key(toks[-1]).strip() in {"עם", "ללא", "בטעם", "של"}: toks.pop()
    toks = [t for t in toks if t][:8]
    if not toks or content() < 3: return None
    disp = " ".join(toks); return key(disp).strip(), disp

# שמות פשוטים למוצרים מדויקים (simple-map.json, נכתב ידנית): מפתח -> [כללי, סוג, מותג] או "-" (לא מוצר).
# מוצר ממופה נכנס למחיר של השם הכללי ושל הסוג (כמו כל קבוצה), והמחיר המדויק שלו נשמר תחת שם המותג.
try: SMAP = {k: v for k, v in json.load(open("simple-map.json", encoding="utf-8")).items() if not k.startswith("_")}
except Exception: SMAP = {}
SMAP_DEPT = defaultdict(Counter)        # שם כללי/סוג מהמיפוי -> מחלקה
SMAP_HIT = Counter()
SMAP_MISS = set()                       # exact products with no simple name yet (for the report)
X_TODO = defaultdict(Counter)           # key -> raw name -> count (simple-todo.json, for mapping later)
X_TODO_D = defaultdict(Counter)
# "not a product" in simple-map.json ("-": deposit, bag, delivery fee…): left out of everything — prices, brands, barcodes, promos.
# Their barcodes go to not-products.json, which collect.py and promos.py read too.
NP_CODES = set()
from functools import lru_cache
@lru_cache(maxsize=None)
def not_product(name):
    ex = exact_of(name)
    return bool(ex) and SMAP.get(ex[0]) == "-"

def store_prices(url, session, chain=None, top=None):
    root = parse_xml(get(url, session=session, timeout=240).content)
    kg, unit = defaultdict(list), defaultdict(list)
    bkg, bunit = defaultdict(list), defaultdict(list)
    simple = defaultdict(list)
    xkg, xunit = defaultdict(list), defaultdict(list)
    gb = defaultdict(dict)
    def exact(name, p, weighted):
        ex = exact_of(name)
        if not ex: return
        k, disp = ex
        m = SMAP.get(k)
        if m == "-": return                                     # not a product
        d = classify(tidy(name))
        if m:                                                   # a simple name was written for it: general + type join the groups
            for t in [m[0], m[1]]:
                if t: (kg if weighted else unit)[t].append(p)
            with X_LOCK:
                SMAP_HIT[k] += 1
                for t in [m[0], m[1]]:
                    if t: SMAP_DEPT[t][d] += 1
            if not m[2]: return
            k, disp = key(m[2]).strip(), m[2]                    # its own price, under the brand name
        if not m:                                               # no simple name yet: not shown in the app, kept for the mapping list only
            with X_LOCK:
                SMAP_MISS.add(k); X_TODO[k][disp] += 1; X_TODO_D[k][d] += 1
            return
        (xkg if weighted else xunit)[k].append(p)
        with X_LOCK:
            X_NAMES[k][disp] += 1; X_DEPT[k][d] += 1
            if weighted: X_KG[k] += 1
    for it in ci_all(root, "item"):
        name, price = ci_text(it, "itemname"), ci_text(it, "itemprice")
        try: p = float(price)
        except (TypeError, ValueError): continue
        if not name or p <= 0 or p > 2000: continue
        name = html.unescape(name)
        if JUNK_RE.search(name): continue          # טבק/סיגריות/וייפים ומנויי תחבורה
        if not_product(name):                      # mapped as "not a product": out of the system altogether
            c0 = ci_text(it, "itemcode").strip().lstrip("0")
            if c0:
                with X_LOCK: NP_CODES.add(c0)
            continue
        g, _ = generic_of(name)
        weighted = is_weighted(it, name)
        code = ci_text(it, "itemcode").strip()
        bcode = None
        # רק ברקוד אמיתי של מוצר ארוז: לא במשקל, ולא קוד פנימי של הסניף (13 ספרות שמתחיל ב-2)
        if not weighted and BC_RE.match(code) and not (len(code) == 13 and code[0] == "2"):
            code = code.lstrip("0"); bcode = code
            for sn in CODE2SIMPLE.get(code, ()): simple[sn].append(p)
            if len(code) >= 7:
                with BC_LOCK:
                    BC_NAMES[code][re.sub(r"\s+", " ", name).strip()] += 1
                    if g: BC_TYPE.setdefault(code, g)
                    if top and code in PROMO_CODES:
                        e = BCP_ACC[top].get(code, (0.0, 0)); BCP_ACC[top][code] = (e[0] + p, e[1] + 1)
        kn = key(tidy(name)).split()
        bb = bkg if weighted else bunit             # רמה 3: לפי מילה ספציפית + הסוג הכללי ("נוטלה|ממרח")
        for w in [w for w in kn if w in TOKENS][:3]:
            bb[(w, L1.get(g, g) if g else "")].append(p)
        if not g: exact(name, p, weighted); continue
        d = classify(tidy(name))
        if d != -1 and d != GDEPT.get(g, d): exact(name, p, weighted); continue          # "חלב גוף" (פארם) לא נכנס ל"חלב" — מוצר מדויק משלו
        bucket = kg if weighted else unit
        for t in [g] + ANCESTORS.get(g, []):
            bucket[t].append(p)
            if bcode: gb[t][bcode] = p                  # same-product pricing (uniform_prices): the barcodes behind each name
        toks = [t for t in key(tidy(name)).split() if len(t) >= 2 and not re.search(r"\d", t)]
        if toks:
            with ALIAS_LOCK:
                ALIAS[(toks[0], g)] += 1
                if len(toks) > 1: ALIAS[(toks[0] + " " + toks[1], g)] += 1
    out = {}
    for g in set(kg) | set(unit):
        by_kg = len(kg[g]) > len(unit[g])
        out[g] = trimmed_mean(kg[g] if by_kg else unit[g])
        with ALIAS_LOCK: KG_VOTES[g] += 1 if by_kg else -1
    for sn, v in simple.items(): out["~" + sn] = round(median(v), 2)
    with TOK_LOCK:
        acc = TOK_ACC[chain]
        for k in set(bkg) | set(bunit):
            v = bkg[k] if len(bkg[k]) > len(bunit[k]) else bunit[k]
            e = acc[k]; e[0] += median(v); e[1] += 1
            TOK_CNT[k] += len(v)
    xout = {k: round(median(xkg[k] if len(xkg[k]) > len(xunit[k]) else xunit[k]), 2) for k in set(xkg) | set(xunit)}
    gk = {g: (trimmed_mean(kg[g]) if kg[g] else None, len(kg[g]), trimmed_mean(unit[g]) if unit[g] else None, len(unit[g])) for g in set(kg) | set(unit)}
    return out, xout, {"gb": dict(gb), "gk": gk}


# ---------- אחידות (23 Dec): משווים אותם מוצרים בדיוק, באותה יחידה, בלי חריגים ----------
# A general name ("חלב", "לחם") used to be the average of whatever that branch sells under it, so a big branch with
# goat milk and 2 L cartons looked dearer, and some branches were priced per kg while others per pack.
# 1. One unit per name for the whole country (per kg or per item, by where most items are); a branch without it = missing.
# 2. Packaged names: a price index over the barcodes sold in many branches of several chains — each branch's price for those
#    same barcodes against their national median — times one reference price. A branch with none of them is scaled the same
#    way from its own average, so every branch is on one scale.
# 3. A value more than 3× above or below the national median of that name is dropped (reported).
COMMON_MIN_STORES, COMMON_MIN_CHAINS, COMMON_MAX = 15, 3, 12
def uniform_prices(stores, report):
    raw = [s for s in stores if s.get("_raw")]
    if not raw: return
    n_st = len(raw)
    # 1. unit per name
    votes = Counter()
    for s in raw:
        for g, (mk, nk, mu, nu) in s["_raw"]["gk"].items(): votes[g] += nk - nu
    by_kg = {g for g, v in votes.items() if v > 0}
    for g in votes: KG_VOTES[g] = 1 if g in by_kg else -1
    unit_drop = 0
    for s in raw:
        g_out = s["g"]
        for g, (mk, nk, mu, nu) in s["_raw"]["gk"].items():
            v = mk if g in by_kg else mu
            if v is None:
                if g in g_out: del g_out[g]; unit_drop += 1
            else: g_out[g] = v
    # 2. same barcodes
    seen, chains_of = defaultdict(Counter), defaultdict(lambda: defaultdict(set))
    for s in raw:
        b = s.get("brand") or s["chain"]
        for g, codes in s["_raw"]["gb"].items():
            if g in by_kg: continue
            for c in codes: seen[g][c] += 1; chains_of[g][c].add(b)
    need = max(COMMON_MIN_STORES, int(n_st * .03))
    common = {}
    for g, cnt in seen.items():
        cs = [c for c, n in cnt.most_common() if n >= need and len(chains_of[g][c]) >= COMMON_MIN_CHAINS][:COMMON_MAX]
        if cs: common[g] = cs
    nat = {g: {c: median([s["_raw"]["gb"][g][c] for s in raw if c in s["_raw"]["gb"].get(g, {})]) for c in cs} for g, cs in common.items()}
    ref = {g: median(list(m.values())) for g, m in nat.items()}
    idx = defaultdict(dict)
    for s in raw:
        for g, cs in common.items():
            have = s["_raw"]["gb"].get(g, {})
            r = [have[c] / nat[g][c] for c in cs if c in have and nat[g][c]]
            if r: idx[g][id(s)] = median(r)
    by_idx = fallback = 0
    for g, cs in common.items():
        if g not in ref or not ref[g]: continue
        own = [s["g"][g] for s in raw if id(s) in idx[g] and g in s["g"]]
        # a branch with none of the common barcodes: its own average, against the average of branches that have them
        base = median(own) / median(list(idx[g].values())) if own and idx[g] else None
        for s in raw:
            if g not in s["g"]: continue
            if id(s) in idx[g]: s["g"][g] = round(ref[g] * idx[g][id(s)], 2); by_idx += 1
            elif base: s["g"][g] = round(ref[g] * s["g"][g] / base, 2); fallback += 1
    # 3. outliers
    vals = defaultdict(list)
    for s in raw:
        for g, v in s["g"].items():
            if not g.startswith("~"): vals[g].append(v)
    med = {g: median(v) for g, v in vals.items() if len(v) >= 10}
    out_drop, out_ex = Counter(), []
    for s in raw:
        for g in [g for g, v in s["g"].items() if g in med and med[g] and (v > 3 * med[g] or v < med[g] / 3)]:
            if len(out_ex) < 25: out_ex.append(f"{s.get('brand') or s['chain']} {s.get('name', '')[:20]}: {g} {s['g'][g]} (חציון {med[g]})")
            del s["g"][g]; out_drop[s["chain"]] += 1
    for s in raw: del s["_raw"]
    report.append(f"⚖️ אחידות: {len(by_kg)} שמות לפי ק״ג, {unit_drop} מחירים ביחידה אחרת הוצאו · {len(common)} שמות לפי ברקודים משותפים ({by_idx:,} מחירים; {fallback:,} לפי הממוצע של הסניף) · חריגים (פי 3 מהחציון) שהוצאו: {sum(out_drop.values()):,} " + ", ".join(f"{c} {n}" for c, n in out_drop.most_common(8)))
    if out_ex: report.append("   דוגמאות לחריגים: " + " ; ".join(out_ex[:12]))


# ---------- מיקום סניפים (פעם אחת לכל כתובת; נשמר ב-geo-cache.json) ----------
# Only "address, town" is looked up — an address without its town can land on the same street in another town.
# Not found: tried again after 10 days. A network error / blocked request isn't saved, so it's tried again tomorrow.
GEO_FILE = "geo-cache.json"
def clean_addr(a):
    a = re.sub(r"\bunknown\b", "", a or "", flags=re.I).replace("|", " ")
    a = re.sub(r"^\s*(רח['׳]?|רחוב)\s+", "", a); a = re.sub(r"^\s*שד['׳]\s*", "שדרות ", a)
    a = re.sub(r"\s+", " ", a).strip(" ,.-")
    return "" if re.fullmatch(r"\d*", a) else a
# ---- Glued street names ("הרב מסעודאשר20א" → "הרב מסעוד אשר 20א") ----
# The chains' stores files sometimes drop spaces. A number glued to a word is split by itself; a glued street name is
# matched (without spaces) against the official street list of the town (data.gov.il, "רשימת רחובות", kept a month in streets.json).
STREETS_FILE = "streets.json"
STREETS = {}
_TITLE = re.compile(r"^(הרב|הרבי|רבי|ר'|ד\"ר|דוקטור|שדרות|שד'|דרך|רחוב|רח')\s*")
def _nos(t): return re.sub(r"[\s\-'\"׳״.]", "", t or "")
def load_streets():
    global STREETS
    try:
        d = json.load(open(STREETS_FILE, encoding="utf-8"))
        if time.time() - d.get("t", 0) < 30 * 86400 and d.get("s"): STREETS = d["s"]; return
    except Exception: d = {}
    got = {}
    try:
        api = "https://data.gov.il/api/3/action/"
        res = None
        for q in ("רחובות", "streets"):
            r = requests.get(api + "package_search", params={"q": q, "rows": 20}, headers={"User-Agent": UA}, timeout=60).json()
            for p in r.get("result", {}).get("results", []):
                for rs in p.get("resources", []):
                    if not rs.get("datastore_active"): continue
                    t = requests.get(api + "datastore_search", params={"resource_id": rs["id"], "limit": 1}, headers={"User-Agent": UA}, timeout=60).json()
                    f = [x["id"] for x in t.get("result", {}).get("fields", [])]
                    if "שם_רחוב" in f and "שם_ישוב" in f: res = rs["id"]; break
                if res: break
            if res: break
        off = 0
        while res:
            r = requests.get(api + "datastore_search", params={"resource_id": res, "limit": 32000, "offset": off}, headers={"User-Agent": UA}, timeout=120).json()
            recs = r.get("result", {}).get("records", [])
            for x in recs:
                town, st = canon_town(str(x.get("שם_ישוב", "")).strip()), re.sub(r"\s+", " ", str(x.get("שם_רחוב", "")).strip())
                if town and st and not st.isdigit(): got.setdefault(town, []).append(st)
            off += len(recs)
            if len(recs) < 32000: break
    except Exception as e: print("streets (data.gov.il):", str(e)[:120])
    if sum(len(v) for v in got.values()) > 20000:
        STREETS = got
        try: json.dump({"t": time.time(), "s": got}, open(STREETS_FILE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        except Exception: pass
    else: STREETS = d.get("s", {})
_SMAP = {}
def _street_map(town):
    if town not in _SMAP:
        m = {}
        for st in STREETS.get(town, []):
            m.setdefault(_nos(st), st); m.setdefault(_nos(_TITLE.sub("", st)), st)
        _SMAP[town] = m
    return _SMAP[town]
def fix_addr(a, town):
    a = a or ""
    a = re.sub(r"([א-ת'\"׳״])(\d)", r"\1 \2", a)                 # "אשר20א" → "אשר 20א"
    a = re.sub(r"(\d)\s*([א-ת]{2,})", r"\1 \2", a)                # "1ניון" → "1 ניון" (not "20א")
    a = re.sub(r"^(שדרות|דרך|רחוב|סמטת|כיכר)(?=[א-ת]{3})", r"\1 ", a)  # "שדרותרבין" → "שדרות רבין"
    m = re.match(r"^([^\d,/]+?)\s*(?=\d|,|/|$)", a)
    if not m or not STREETS: return re.sub(r"\s+", " ", a).strip()
    street = m.group(1).strip()
    sm = _street_map(canon_town(town)) if town else {}
    if street in STREETS.get(canon_town(town) if town else "", []): return re.sub(r"\s+", " ", a).strip()
    pre = (_TITLE.match(street).group(1) + " ") if _TITLE.match(street) else ""
    hit = sm.get(_nos(street)) or sm.get(_nos(_TITLE.sub("", street)))
    if hit:
        if pre and not hit.startswith(pre.strip()): hit = pre + hit
        a = hit + a[m.end(1):]
    return re.sub(r"\s+", " ", a).strip()

def short_addr(a):              # "הנשיא 1 צ.פרדסיה" / "19 אריאל שרון" → "הנשיא 1" / "אריאל שרון 19"
    m = re.match(r"^(\D{2,30}?)\s*(\d+[א-ת]?)(?=\s|,|$)", a)
    if m: return f"{m.group(1).strip(' ,')} {m.group(2)}"
    m = re.match(r"^(\d+[א-ת]?)\s+([^\d,|]{2,30})", a)
    if m: return " ".join(m.group(2).split()[:3]) + " " + m.group(1)
    return ""
def geocode_all(stores, budget_sec=1200):
    try: cache = json.load(open(GEO_FILE, encoding="utf-8"))
    except Exception: cache = {}
    miss = cache.pop("_miss", {}) if isinstance(cache.get("_miss"), dict) else {}
    today = int(time.time() // 86400)
    sess = requests.Session(); sess.headers["User-Agent"] = "salkal-prices/1.0 (github.com/devshadowai-ui/salkal-data)"
    t_end = time.time() + budget_sec; state = {"err": 0, "asked": 0}
    def look(q):
        if cache.get(q): return cache[q]
        if q in cache and q in miss and today - miss[q] < 10: return None       # not found lately
        if time.time() > t_end or state["err"] >= 5: return None              # out of time / the service refuses us today
        try:
            r = sess.get("https://nominatim.openstreetmap.org/search", params={"q": q, "format": "json", "limit": 1, "countrycodes": "il"}, timeout=30)
            state["asked"] += 1
            if r.status_code != 200: state["err"] += 1; time.sleep(5); return None
            j = r.json(); state["err"] = 0
            cache[q] = [round(float(j[0]["lat"]), 5), round(float(j[0]["lon"]), 5)] if j else None
            if not j: miss[q] = today
        except Exception: state["err"] += 1; return None
        finally: time.sleep(1.1)              # OpenStreetMap's rule: one request a second
        return cache.get(q)
    for s in stores:
        s.pop("lat", None); s.pop("lon", None); s.pop("approx", None)
        a, town = clean_addr(s["addr"]), s["city"]
        ll = None
        if town:
            if a: ll = look(f"{a}, {town}")
            sa = short_addr(a) if a else ""
            if not ll and sa and sa != a: ll = look(f"{sa}, {town}")
            if not ll: ll = look(town); s["approx"] = 1 if ll else 0      # at least the town
        if ll: s["lat"], s["lon"] = ll
    # hand-checked locations (stores-manual.json) for branches the chain publishes no address for
    for s in stores:
        v = MANUAL_STORES.get(f"{s['chain']}|{int(s['id'])}") if "id" in s else None
        if v and "lat" in v: s["lat"], s["lon"], s["approx"] = v["lat"], v["lon"], 0
    # Google's location (places/google.json, from places_check.py) wins while it is at most 30 days old (Google's terms)
    try:
        g = json.load(open("places/google.json", encoding="utf-8"))
        for s in stores:
            v = g.get(f"{s['chain']}|{int(s['id'])}") if "id" in s else None
            if v and v.get("t") and today - int(datetime.fromisoformat(v["t"]).replace(tzinfo=timezone.utc).timestamp() // 86400) <= 30:
                s["lat"], s["lon"], s["approx"] = v["lat"], v["lon"], 0
    except FileNotFoundError: pass
    except Exception as e: print("  ⚠️ places/google.json:", e)
    cache["_miss"] = miss
    json.dump(cache, open(GEO_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    return sum(1 for s in stores if "lat" in s), sum(1 for s in stores if s.get("approx")), state["asked"]

# A branch's town from its name/address: "יש חסד שדרות" → שדרות, "הנדיב 71 הרצליה" → הרצליה.
# The name first; in the address only a town at the end (a street can carry a town's name: "אריאל שרון 19").
def town_in_text(name, addr):
    towns = sorted({v for v in CITY_CODES.values() if len(town_key(v)) >= 3} | {k for k in TOWN_ALIAS if len(k) >= 3}, key=len, reverse=True)
    def find(txt, at_end):
        txt = " " + re.sub(r"[\-,.|()]", " ", txt or "").replace("קרית", "קריית") + " "
        txt = re.sub(r"\s+", " ", txt)
        for t in towns:
            tt = " " + re.sub(r"[\-,.|()]", " ", t).replace("קרית", "קריית") + " "; tt = re.sub(r"\s+", " ", tt)
            i = txt.rfind(tt)
            if i >= 0 and (not at_end or i + len(tt) >= len(txt) - 1): return canon_town(t)
        return None
    return find(name, False) or find(addr, True)

# ---------- the name on the store's sign (12 Dec) ----------
# Chains publish their sub-brands under the parent's name (Shufersal Deal/Express, Fresh Market's Mahsanei Lahav…).
# Each sub-brand gets its own national average; stores that aren't a shop open to the public, and brands left out
# of the comparison, aren't downloaded at all. The app has the same list (app.js: storeBrand / isStore).
def _w(word): return re.compile(r"(^|[\s\-–(])" + word + r"($|[\s\-–)])", re.I)
SUB_BRANDS = {
    "שופרסל": [(re.compile(r"^\s*be\b|\bbe\s", re.I), "Be"), (re.compile(r"גוד מרקט|good market", re.I), "גוד מרקט"), (_w("יש חסד"), "יש חסד"),
               (_w("יש"), "יש בשכונה"), (_w("דיל"), "שופרסל דיל"), (_w("שלי"), "שופרסל שלי"), (re.compile(r"אקספרס|אקפסרס"), "שופרסל אקספרס"),
               (re.compile(r"יוניברס"), "יוניברס"), (re.compile(r"המפיץ"), "המפיץ סיטונאות")],
    "פרשמרקט": [(re.compile(r"מחסני להב"), "מחסני להב"), (re.compile(r"מחסני מזון"), "מחסני מזון"), (re.compile(r"סופר דוש"), "סופר דוש"),
                (_w("חביב"), "חביב"), (re.compile(r"טיפ טו[בפ]"), "טיפ טוב"), (re.compile(r"היפר דודו"), "היפר דודו"), (re.compile(r"סופר כרמים"), "סופר כרמים")],
    "AM:PM": [(re.compile(r"am\W*pm", re.I), "AM:PM"), (re.compile(r"."), "דור אלון")],
    "רמי לוי": [(re.compile(r"בית הפירות|ב\.הפירות"), "בית הפירות")],
    "טיב טעם": [(re.compile(r"ליקוט"), "ליקוט טיב טעם"), (_w("דלי"), "טיב טעם דלי")],
    # 21 Dec: Carrefour's file also holds Yeinot Bitan's formats; each branch shows the sign on its door
    "קרפור": [(re.compile(r"יינות ביתן|ביתן"), "יינות ביתן"), (re.compile(r"קוויק|quik", re.I), "קוויק"), (re.compile(r"שוק מהדרין"), "שוק מהדרין"),
             (re.compile(r"^\s*בעיר\b"), "יינות ביתן"), (re.compile(r"סיטי(?!.*סינמה)|^(?!.*סינמה).*\bcity\b", re.I), "קרפור סיטי"),
             (re.compile(r"מרקט"), "קרפור מרקט"), (re.compile(r"היפר"), "קרפור היפר")],
    "קשת טעמים": [(re.compile(r"קולינריק"), "קולינריק")],
    # 20 Dec: brands published inside other chains' files
    "נתיב החסד": [(re.compile(r"ברכלית"), "ברכלית"), (re.compile(r"ברכל טוב"), "ברכל טוב"), (re.compile(r"ברכל"), "ברכל"), (re.compile(r"שירה"), "שירה מרקט")],
    "סופר ספיר": [(re.compile(r"סופר ספיר"), "סופר ספיר"), (re.compile(r"סופר זול"), "סופר זול"), (re.compile(r"פארם פלוס"), "פארם פלוס"),
                  (re.compile(r"המכולת"), "המכולת"), (_w("נטו"), "נטו חיסכון")],
    "קינג סטור": [(re.compile(r"מיני קינג"), "מיני קינג")],
}
NOT_STORE = re.compile(r"@|קוויק|quik|online|אונליין|און ?ליין|אינטרנט|וולט|wolt|תוצרת חקלאית|מרלוג|איפוס|תפעול|משלוח|סיטונ|רב מכר|בזק מחסני מזון|ממ\"?ר", re.I)   # 20 Dec: + Wolt, produce stands
HIDDEN_BRANDS = {"Be", "סופר כרמים", "בית הפירות", "ליקוט טיב טעם", "קולינריק", "דור אלון", "המפיץ סיטונאות", "פארם פלוס", "קוויק"}
def brand_of(chain, name):
    """The brand to show for a store, or None when it's left out (not a shop open to the public / a hidden brand)."""
    name = str(name or "")
    if NOT_STORE.search(name): return None
    b = next((b for r, b in SUB_BRANDS.get(chain, []) if r.search(name)), chain)
    return None if b in HIDDEN_BRANDS else b

def quality_gate(stores_all, chains, report):
    # QUALITY GATE — nothing broken reaches the app.
    # Each chain is checked against its previous update. A chain that fails any check keeps its previous branches and prices
    # (marked "kept"), the report gets a ♻️ line with the reason, and the alert step emails Tal.
    #   1. branches: at least 60% of last time
    #   2. products per branch: at least half of last time (a cut or half-read file)
    #   3. prices: the typical price of the same products is 0.6–1.6× last time, and almost none are 0 or negative
    #   4. towns: the share of branches with a town did not drop by more than 25 points
    # A single branch missing tonight (its file was late) also stays for up to 3 days, so it doesn't flicker on and off;
    # after 3 days without a file it disappears (closed branches leave the app by themselves).
    today = datetime.now(timezone.utc).date().isoformat()
    def _days(a, b):
        try: return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).days
        except Exception: return 0
    def _median(xs):
        xs = sorted(xs); n = len(xs)
        return 0 if not n else (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2)
    def _has_town(st):
        return bool(st.get("city")) or bool(town_in_text(st.get("name", ""), clean_addr(st.get("addr", ""))))
    def quality_problem(ch, new, old, old_idx):
        if len(new) < 0.6 * len(old):
            return f"ירדו רק {len(new)} סניפים (בפעם הקודמת {len(old)})"
        n_items, o_items = _median([len(s["g"]) for s in new]), _median([len(s.get("g", {})) for s in old])
        if o_items >= 20 and n_items < 0.5 * o_items:
            return f"רק {n_items:.0f} מוצרים לסניף (בפעם הקודמת {o_items:.0f})"
        vals = [p for s in new for p in s["g"].values()]
        bad = sum(1 for p in vals if not isinstance(p, (int, float)) or p <= 0)
        if vals and bad > 0.02 * len(vals):
            return f"{bad} מחירים של 0 או פחות"
        og = old_idx.get(ch, {}).get("g", {})
        if og:
            ng = defaultdict(list)
            for s in new:
                for g, p in s["g"].items():
                    if g in og and og[g] > 0 and isinstance(p, (int, float)) and p > 0: ng[g].append(p)
            ratios = [_median(v) / og[g] for g, v in ng.items()]
            if len(ratios) >= 30:
                r = _median(ratios)
                if not 0.6 <= r <= 1.6: return f"המחירים פי {r:.2f} מהפעם הקודמת"
        nt, ot = sum(map(_has_town, new)) / len(new), sum(map(_has_town, old)) / len(old)
        if ot - nt > 0.25:
            return f"רק {nt:.0%} מהסניפים עם עיר (בפעם הקודמת {ot:.0%})"
        return ""
    try:
        prev, prev_idx = defaultdict(list), {}
        try: px = json.load(open("prices/names.json", encoding="utf-8")).get("x", [])     # level 4 from the previous update
        except Exception: px = []
        for fn in os.listdir("prices/c") if os.path.isdir("prices/c") else []:
            try: d = json.load(open(os.path.join("prices/c", fn), encoding="utf-8"))
            except Exception: continue
            try: xs = json.load(open(os.path.join("prices/x", fn), encoding="utf-8")).get("stores", [])
            except Exception: xs = []
            for i, st in enumerate(d.get("stores", [])):
                if i < len(xs) and px:          # a kept branch keeps its exact products too
                    st["x"] = {}
                    for j, v in xs[i].items():
                        if int(j) >= len(px): continue
                        disp, dep, kg = (px[int(j)] + [0, 0])[:3]; k = key(disp).strip()
                        st["x"][k] = v
                        if not X_NAMES[k]: X_NAMES[k][disp] += 1; X_DEPT[k][dep] += 1; X_KG[k] += 2 if kg else 0
                st = dict(st, city="" if d.get("city") == "לא ידוע" else d.get("city", ""))
                if not st.get("kept"): st["ks"] = today          # the day it was first kept from an older update
                st["kept"] = 1
                prev[st["chain"]].append(st)
        try: prev_idx = json.load(open("prices/index.json", encoding="utf-8")).get("chains", {})
        except Exception: pass
        by_chain = defaultdict(list)
        for st in stores_all: by_chain[st["chain"]].append(st)
        for ch, old in prev.items():
            new = by_chain.get(ch, [])
            why = quality_problem(ch, new, old, prev_idx) if new else "לא ירדו קבצים"
            if why:
                stores_all = [st for st in stores_all if st["chain"] != ch] + old
                for b in [b for b, v in chains.items() if b == ch or v.get("of") == ch]: del chains[b]
                for b, v in prev_idx.items():
                    if b == ch or v.get("of") == ch: chains[b] = v
                since = min((st.get("ks", today) for st in old), default=today)
                report.append(f"♻️ {ch}: {why} — נשארו המחירים מהעדכון הקודם" + (f" (כבר {_days(since, today)} ימים)" if _days(since, today) else ""))
                print(report[-1], flush=True)
                continue
            # the chain passed: branches that only missed tonight stay up to 3 days
            have = {int(st["id"]) for st in new if "id" in st}
            back = sorted(have - {int(st["id"]) for st in old if "id" in st})
            if back:      # nothing remembers a removal: a branch that publishes again is simply back tonight
                report.append(f"↩️ {ch}: {len(back)} סניפים חדשים או שחזרו לפרסם — חזרו למערכת: " + ", ".join(map(str, back[:30])))
                print(report[-1], flush=True)
            late = [st for st in old if "id" in st and int(st["id"]) not in have and (ch, int(st["id"])) not in STALE_IDS and _days(st.get("ks", today), today) <= 3]
            if late:
                stores_all += late
                report.append(f"⏳ {ch}: {len(late)} סניפים בלי קובץ הלילה — מוצגים עם המחירים הקודמים (עד 3 ימים)")
                print(report[-1], flush=True)
    except Exception as e:
        report.append(f"⚠️ שער איכות: {str(e)[:150]}")

    return stores_all


def main():
    t0 = time.time(); report = []
    chains, stores_all = {}, []          # chain -> {"g":..., "w":...} ; stores_all: list of store dicts
    local = []
    try:   # רשתות שהורדו לתיקייה dumps/ ומהשרת בישראל (קרפור, ויקטורי, חצי חינם, סיטי מרקט, טיב טעם...)
        import extras
        if not os.path.isdir(extras.DUMPS) and not os.path.isdir(extras.IL_DUMPS): extras.download()   # the Israeli server's files are enough; downloading here only if they're missing
        for chain, stores_list, files in extras.local_sources():
            if files: local.append((chain, lambda st=stores_list, f=files: (st, f, None)))
    except Exception as e:
        report.append(f"❌ רשתות נוספות: {str(e)[:150]}")
    have = {c for c, _ in local}   # a chain that came from the Israeli server isn't fetched again from the shared site (no doubles)
    sources = ([("שופרסל", shufersal_lists)] if "שופרסל" not in have else []) + [(c, (lambda u=u, p=p: cerberus_lists(u, p))) for c, (u, p) in CERB_CHAINS.items() if c not in have] + local   # abroad only as a fallback
    for chain, fn in sources:
        try:
            stores_xml, links, sess = fn()
            stores = {}
            for x in (stores_xml if isinstance(stores_xml, list) else [stores_xml]): stores.update(stores_of(x))
            files = latest_by_store(links)
            stale = stale_stores(links)
            if stale:
                files = {sid: u for sid, u in files.items() if sid not in stale}
                STALE_IDS.update((chain, int(sid)) for sid in stale)
                report.append(f"🗑️ {chain}: {len(stale)} סניפים הוסרו — הרשת לא מעדכנת אותם כבר {min(stale.values())}+ ימים (כנראה נסגרו): " + ", ".join(str(x) for x in sorted(stale)[:30]))
                print(report[-1], flush=True)
            # a chain that publishes no Stores file (Rami Levy): name / address / town from stores-manual.json (hand-checked), else "סניף N"
            info_of = lambda sid, chain=chain: stores.get(sid) or {k: v for k, v in MANUAL_STORES.get(f"{chain}|{int(sid)}", {}).items() if k in ("name", "city", "addr")} or {"name": f"סניף {sid}", "city": "", "addr": ""}
            left_out = [sid for sid in files if brand_of(chain, info_of(sid)["name"]) is None]
            files = {sid: u for sid, u in files.items() if sid not in left_out}      # not a public shop / a hidden brand: not downloaded
            files = dict(list(files.items())[:MAX_STORES])
            got = []
            def work(item):
                sid, url = item
                b = brand_of(chain, info_of(sid)["name"])
                try: return sid, store_prices(url, sess, b, chain)                # level-3 prices are kept per brand too
                except Exception as e: print("  failed", chain, sid, str(e)[:100]); return sid, None
            with ThreadPoolExecutor(6) as ex:
                for sid, res in ex.map(work, files.items()):
                    if not res: continue
                    info = info_of(sid)
                    got.append({"chain": chain, "brand": brand_of(chain, info["name"]), "id": sid, "name": info["name"], "city": info["city"], "addr": info["addr"], "g": res[0], "x": res[1], "_raw": res[2]})
            # ממוצע ארצי לכל מותג (השם שעל השלט): ממוצע של הסניפים שלו
            cg, by_brand = defaultdict(list), defaultdict(list)
            for s in got:
                by_brand[s["brand"]].append(s)
                for g, p in s["g"].items(): cg[g].append(p)
            for b, sts in by_brand.items():
                bg = defaultdict(list)
                for s in sts:
                    for g, p in s["g"].items(): bg[g].append(p)
                chains[b] = {"stores": len(sts), "g": {g: trimmed_mean(v) for g, v in bg.items()}, **({"of": chain} if b != chain else {})}
            if left_out: print(f"  {chain}: {len(left_out)} left out (not a public shop / hidden brand)")
            stores_all += got
            report.append(f"✅ {chain}: {len(got)} סניפים עם מחירים, {len(cg)} מוצרים פשוטים" if got else f"⚠️ {chain}: לא ירדו קבצים (כנראה חסום מחוץ לישראל)")
        except Exception as e:
            report.append(f"❌ {chain}: {str(e)[:150]}")
        print(report[-1], flush=True)

    try: uniform_prices(stores_all, report)
    except Exception as e:
        report.append(f"❌ אחידות מחירים: {str(e)[:150]}")
        for s in stores_all: s.pop("_raw", None)
    by_b = defaultdict(list)
    for s in stores_all: by_b[s.get("brand") or s["chain"]].append(s)
    for b, sts in by_b.items():                 # the brands' national averages again, from the uniform prices
        bg = defaultdict(list)
        for s in sts:
            for g, p in s["g"].items(): bg[g].append(p)
        if b in chains: chains[b]["g"] = {g: trimmed_mean(v) for g, v in bg.items()}
    print(report[-1], flush=True)

    stores_all = quality_gate(stores_all, chains, report)

    if len(stores_all) < 50:
        print("מעט מדי סניפים — לא מעדכן"); sys.exit(1)

    try: load_streets()
    except Exception as e: print("streets:", e)
    fixed = 0
    for s in stores_all:                     # a town from the name / address when the chain didn't give one
        if not s["city"]: s["city"] = town_in_text(s["name"], clean_addr(s["addr"])) or ""
        else: s["city"] = canon_town(s["city"])
        a2 = fix_addr(s.get("addr", ""), s["city"])
        if a2 != (s.get("addr") or "").strip(): fixed += 1; s["addr"] = a2
    report.append(f"✏️ כתובות שתוקנו (מילים או מספרים דבוקים): {fixed} · רשימת רחובות: {sum(len(v) for v in STREETS.values()):,}")
    located, approx, asked = geocode_all(stores_all)
    report.append(f"📍 סניפים עם מיקום: {located} מתוך {len(stores_all)} (מתוכם {approx} לפי מרכז העיר; {asked} חיפושי מיקום הלילה)")
    report.append(f"🏙️ רשימת יישובים: {len(CITY_CODES)} ({CODES_SRC or 'לא נטענה — רק הרשימה הקבועה'})")
    by_city = defaultdict(list)
    for s in stores_all: by_city[s["city"] or "לא ידוע"].append(s)
    nocity = [f"{s['chain']}: {s['name']} / {s['addr']}" for s in stores_all if not s["city"]]
    if nocity: report.append(f"❓ סניפים בלי עיר ({len(nocity)}): " + " ; ".join(nocity[:40]))
    cities = sorted(by_city.items(), key=lambda kv: (kv[0] == "לא ידוע", kv[0]))
    os.makedirs("prices/c", exist_ok=True)
    for f in os.listdir("prices/c"): os.remove(os.path.join("prices/c", f))
    city_index = []
    for n, (city, sts) in enumerate(cities):
        with open(f"prices/c/{n}.json", "w", encoding="utf-8") as f:
            json.dump({"city": city, "stores": [{k: s[k] for k in ("chain", "name", "addr", "g", "lat", "lon", "approx", "id", "kept", "ks") if k in s and (k != "approx" or s[k])} for s in sts]},
                      f, ensure_ascii=False, separators=(",", ":"))
        pts = [(s["lat"], s["lon"]) for s in sts if "lat" in s]
        entry = {"name": city, "file": n, "stores": len(sts)}
        if pts: entry["lat"], entry["lon"] = round(sum(p[0] for p in pts) / len(pts), 4), round(sum(p[1] for p in pts) / len(pts), 4)
        city_index.append(entry)
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    # רמה 4: מוצרים מדויקים — שמות (prices/names.json), מחיר לכל סניף (prices/x/<n>.json, אותו סדר סניפים כמו c), ולכל מותג-רשת (prices/xc.json)
    xkeys = sorted({k for s in stores_all for k in (s.get("x") or {})})
    xidx = {k: i for i, k in enumerate(xkeys)}
    os.makedirs("prices/x", exist_ok=True)
    for f in os.listdir("prices/x"): os.remove(os.path.join("prices/x", f))
    xbytes = 0
    for n, (city, sts) in enumerate(cities):
        body = json.dumps({"stores": [{str(xidx[k]): v for k, v in (s.get("x") or {}).items()} for s in sts]}, ensure_ascii=False, separators=(",", ":"))
        xbytes += len(body.encode()); open(f"prices/x/{n}.json", "w", encoding="utf-8").write(body)
    xb = defaultdict(lambda: defaultdict(list))
    for s in stores_all:
        for k, v in (s.get("x") or {}).items(): xb[s.get("brand") or brand_of(s["chain"], s.get("name", "")) or s["chain"]][xidx[k]].append(v)   # a branch kept from last time has no "brand" yet
    with open("prices/xc.json", "w", encoding="utf-8") as f:
        json.dump({"updated": updated, "c": {b: {str(i): trimmed_mean(v) for i, v in d.items()} for b, d in xb.items()}}, f, ensure_ascii=False, separators=(",", ":"))
    gnames = sorted({g for s in stores_all for g in s["g"] if not g.startswith("~")})
    with open("prices/names.json", "w", encoding="utf-8") as f:
        json.dump({"updated": updated, "departments": DEPTS,
                   "g": [[g, GDEPT[g] if g in GDEPT else (SMAP_DEPT[g].most_common(1)[0][0] if SMAP_DEPT[g] else -1)] for g in gnames],
                   "x": [[X_NAMES[k].most_common(1)[0][0] if X_NAMES[k] else k, X_DEPT[k].most_common(1)[0][0] if X_DEPT[k] else -1, 1 if X_KG[k] * 2 > sum(X_NAMES[k].values()) else 0] for k in xkeys]},
                  f, ensure_ascii=False, separators=(",", ":"))
    with open("not-products.json", "w", encoding="utf-8") as f:     # barcodes of "not a product" items (read by collect.py and promos.py)
        json.dump(sorted(NP_CODES), f, ensure_ascii=False, separators=(",", ":"))
    report.append(f"🚫 'לא מוצר' (דמי משלוח, שקית, פיקדון…) שהוצאו מהמערכת: ברקודים: {len(NP_CODES):,}")
    with open("simple-todo.json", "w", encoding="utf-8") as f:     # products waiting for a simple name (most sold first) — not in the app until mapped
        todo = sorted(X_TODO, key=lambda k: -sum(X_TODO[k].values()))
        json.dump([[k, X_TODO[k].most_common(1)[0][0], X_TODO_D[k].most_common(1)[0][0] if X_TODO_D[k] else -1, sum(X_TODO[k].values())] for k in todo],
                  f, ensure_ascii=False, separators=(",", ":"))
    report.append(f"🧾 מוצרים מדויקים (רמה 4): {len(xkeys):,} · עם שם פשוט: {len(SMAP_HIT):,} · בלי שם פשוט (לא מוצגים, ב-simple-todo.json): {len(SMAP_MISS):,} · שמות לחיפוש: {len(gnames) + len(xkeys):,} · קבצי מחיר לסניף: {xbytes / 1e6:.1f}MB בכל הערים")
    with open("prices/index.json", "w", encoding="utf-8") as f:
        alias = build_alias()
        per_kg = sorted(g for g, v in KG_VOTES.items() if v > 0)      # שמות שהמחיר שלהם לק״ג (ירקות, בשר...)
        json.dump({"updated": updated, "chains": chains, "cities": city_index, "alias": alias, "kg": per_kg,
                   "l1": {g: t for g, t in L1.items() if t != g}}, f, ensure_ascii=False, separators=(",", ":"))
    report.append(f"⚖️ מוצרים במחיר לק״ג: {len(per_kg)}")
    # רמה 3: prices/tokens.json  { מילה: {"t": סוג כללי, "c": {רשת: מחיר}, "x": {סוג אחר: {רשת: מחיר}}} }
    by_tok = defaultdict(Counter)
    for (w, t), n in TOK_CNT.items(): by_tok[w][t] += n
    tokens = {}
    for w, types in by_tok.items():
        if sum(types.values()) < 2: continue
        main = next((t for t, _ in types.most_common() if t), "")       # עדיף סוג ידוע על "בלי סוג"
        def prices_for(t): return {ch: round(acc[(w, t)][0] / acc[(w, t)][1], 2) for ch, acc in TOK_ACC.items() if acc.get((w, t)) and acc[(w, t)][1]}
        e = {"t": main, "c": prices_for(main)}
        x = {t: prices_for(t) for t, n in types.items() if t != main and t and n >= 2}
        if x: e["x"] = x
        if e["c"]: tokens[w] = e
    with open("prices/tokens.json", "w", encoding="utf-8") as f:
        json.dump({"updated": updated, "tokens": tokens}, f, ensure_ascii=False, separators=(",", ":"))
    report.append(f"🏷️ מוצרים ספציפיים/מותגים (רמה 3): {len(tokens):,}")
    # ברקודים: prices/bc/NN.json לפי 2 הספרות האחרונות — כל סריקה מורידה קובץ קטן אחד
    #   { ברקוד בלי אפסים מובילים: [שם המוצר כפי שהרשתות כותבות אותו, סוג פשוט או ""] }
    os.makedirs("prices/bc", exist_ok=True)
    for f in os.listdir("prices/bc"): os.remove(os.path.join("prices/bc", f))
    shards = defaultdict(dict)
    for code, names in BC_NAMES.items():
        shards[code[-2:].zfill(2)][code] = [names.most_common(1)[0][0], BC_TYPE.get(code, "")]
    for k, d in shards.items():
        with open(f"prices/bc/{k}.json", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    report.append(f"🔎 ברקודים במאגר לסריקה: {len(BC_NAMES):,}")
    # מחיר רגיל של מוצרים שבמבצע, לכל רשת (promos.py מחשב ממנו כמה חוסכים)
    bcp = {ch: {c: round(t / n, 2) for c, (t, n) in d.items() if n} for ch, d in BCP_ACC.items()}
    with open("prices/bcp.json", "w", encoding="utf-8") as f:
        json.dump(bcp, f, ensure_ascii=False, separators=(",", ":"))
    report.append(f"💸 מחירים רגילים למוצרים במבצע: {sum(len(d) for d in bcp.values()):,}")
    report.append(f"🔤 שמות חופשיים שמשויכים למוצר פשוט: {len(alias)}")
    if COVERAGE:
        report.append(f"🆕 שמות פשוטים חדשים שנמצאו אוטומטית: {len(AUTO)} (רשימה ב-prices/auto-names.txt)")
        report.append(f"📦 מוצרים שנכנסו תחת שם פשוט: {COVERAGE['before']:.0%} → {COVERAGE['after']:.0%} מתוך {COVERAGE['total']:,}")
        with open("prices/auto-names.txt", "w", encoding="utf-8") as f:
            for d in DEPTS:
                ts = sorted(t for t, dd in AUTO.items() if dd == d)
                if ts: f.write(f"\n{d} ({len(ts)}):\n" + "\n".join("  " + t for t in ts) + "\n")
    summary = [f"מחירים עודכנו: {updated}", f"סניפים: {len(stores_all)}", f"ערים: {len(city_index)}", ""] + report + \
              ["", "ערים עם הכי הרבה סניפים:"] + [f"  {c['name']}: {c['stores']}" for c in sorted(city_index, key=lambda c: -c["stores"])[:15]] + \
              ["", "סמלי ערים לא מוכרים: " + ", ".join(f"{c}×{n}" for c, n in UNKNOWN_CODES.most_common(40))] + \
              [f"\nזמן ריצה: {time.time() - t0:.0f} שניות"]
    open("prices-report.txt", "w", encoding="utf-8").write("\n".join(summary)); print("\n".join(summary))

if __name__ == "__main__":
    main()
