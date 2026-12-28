"""Products a chain writes with no barcode ("בירה גולדסטאר 500") that we already have with one: the chain's price joins the product
(Tal, 28 Dec 2026; mostly מחסני השוק). Only a sure thing: every word of the chain's name is known to the product, every word that says
what the product is stands in the chain's name, the size is written and the same (or there is only one size), and the price is close.
Two products fit = none is joined."""
import json, os, re
from collections import Counter, defaultdict

UN = {'ק"ג': ("g", 1000), "קג": ("g", 1000), "קילו": ("g", 1000), "גרם": ("g", 1), "גר": ("g", 1), "גר'": ("g", 1), "ג": ("g", 1), "ג'": ("g", 1), "ליטר": ("ml", 1000), "ל": ("ml", 1000), "ל'": ("ml", 1000), 'מ"ל': ("ml", 1), "מל": ("ml", 1), "מ": ("ml", 1), "יח": ("n", 1), "יח'": ("n", 1), "יחידות": ("n", 1), "יחי'": ("n", 1), "גלילים": ("n", 1)}
_SZ = re.compile(r"(\d+(?:[.,]\d+)?)\s*(ק\"ג|קג|קילו|גרם|גר'?|ג'?|ליטר|ל'?|מ\"ל|מל|מ|יחידות|יחי'|יח'?|גלילים)(?![א-ת\"'])")
_PACK = {"שישייה": 6, "שישיית": 6, "שישיה": 6, "שישית": 6, "רביעייה": 4, "רביעיית": 4, "רביעיה": 4, "שלישייה": 3, "שלישיית": 3, "שלישיה": 3, "זוג": 2, "צמד": 2, "חמישייה": 5, "חמישיית": 5, "שמינייה": 8, "עשירייה": 10, "מאגדת": -1, "מארז": -1}
# words that say nothing about which product it is
FREE = set("של עם ו או טעם בטעם בטעמי בקבוק בק פחית קרטון שקית שקיות אריזה קופסא קופסה קופסת צנצנת גביע מיכל יחידה יח בודד בודדת בודדים כשר מהדרין בדץ בד\"ץ בד\"צ רבנות חלבי פרווה חדש חדשה מבצע ישראל תוצרת גרם מל ליטר יין יבש בירה משקה מוגז חוזר חד פעמי ח\"פ חברת קלאסי קלאסיק קלאסית רגיל רגילה ה ב ל עד\"ח חזק מוצר פרוק פירוק מוביל".split())
MUST = set("זירו דיאט לייט ללא דל נטול בלי אורגני אורגנית מלא מלאה טבעוני לתינוק לכלב לחתול חריף מתוק מריר לבן לבנה אדום אדומה שחור ירוק כחול צהוב ורוד מיני ענק גדול קטן מעושן מעושנת קפוא קפואה טרי נוזל אבקה אבקת ג'ל רול ספריי תרסיס מילוי ראש סטיק קרם שמנת".split())
from leftover import DEPOSIT
TIN = re.compile(r"(?<![א-ת])פחית"); BOTTLE = re.compile(r"(?<![א-ת])(בקבוק|בק)(?![א-ת])")
_FIN = str.maketrans("ךםןףץ", "כמנפצ")

WHY = []
GLOB = {}


def words(s):
    s = re.sub(r"[״”“]", '"', s).replace("׳", "'").replace("`", "'").replace("''", '"')
    s = _SZ.sub(" ", s); s = re.sub(r"[()\[\]{}*,;:|!?+/\\]|-|\.(?!\d)", " ", s)
    out = []
    for w in s.split():
        w = w.strip("'\"") if not re.fullmatch(r'[א-ת]+"[א-ת]', w) else w
        if w: out.append(w)
    return out


def key(w):
    w = w.translate(_FIN).lower(); return re.sub(r"י+", "י", re.sub(r"ו+", "ו", w)).replace("'", "").replace('"', "")


def size(s):
    """{("g", 500.0)} and how many are in the pack (None = not said)"""
    s = re.sub(r"[״”“]", '"', s).replace("׳", "'").replace("`", "'").replace("''", '"'); z = set(); n = None
    for m in _SZ.finditer(s):
        k, f = UN.get(m[2], (None, 0)); x = float(m[1].replace(",", ".")) * f if f else 0
        if k == "n": n = int(x)
        elif k: z.add((k, round(x, 1)))
    for w in s.split():
        p = _PACK.get(re.sub(r"[^א-ת]", "", w))
        if p: n = p
    if not z:
        m = re.search(r"(?<![\d.%])(\d{2,4})\s*$", s.strip(" .*)(]["))
        if m and int(m[1]) >= 20: z.add(("?", float(m[1])))
        m = re.search(r"(?<![\d.])((?:0|1)\.\d+)(?![\d%])", s)
        if m and not z: z.add(("?", float(m[1]) * 1000))
    if not any(k == "?" for k, _ in z):
        for x in re.findall(r"(?<![\d.,%/*-])(\d{3,4})(?![\d.,%/*])(?!\s*(?:ק.?ג|גר|גרם|ג|מ.?ל|ל|יח)(?![א-ת]))", s):
            if not any(abs(float(x) - y) < 1 for _, y in z) and 100 <= int(x) <= 2000 and not re.match(r"20[12]\d$", x): z = z or {("?", float(x))}
    return z, n


def same_size(a, b):
    return any(x[1] and abs(x[1] - y[1]) <= .02 * y[1] + .5 and (x[0] == y[0] or "?" in (x[0], y[0]) or {x[0], y[0]} == {"g", "ml"}) for x in a for y in b)


# names the rules would join and a person said no
NO = {"קוקה קולה פחית בודד", "עוגת טעם דבש", "קפה הפוך", "ביס פרצל", "מים מינרלים", "מיקס פלפל", "מארז ביצים 18 L"}


def apply(rows, options, PR, raws, cheapest, weighed, chain, least=5, hand=None):
    mid = lambda d: (lambda p: p[len(p) // 2] if p else 0)(sorted(d.values()))
    have = {v for o in options.values() for x in o for v in x[2]}
    P, idx = [], defaultdict(set); by = {}; st = Counter(); shown = []
    byrow = {r[2]: r for r in rows}
    for pid, o in options.items():
        for x in o:
            for v in x[2]: by[v] = (pid, x)
    def put(v, pid, x, pm):
        r = byrow[pid]; old = set().union(*[PR.get(y, {}).keys() for y in x[2]])
        x[2].append(v); have.add(v); st["new_prices"] += len([i for i in PR[v] if i not in old])
        r[5] = len(set().union(*[PR.get(y, {}).keys() for z in options[pid] for y in z[2]])); r[9] = cheapest(options[pid], PR)
        shown.append((len(PR[v]), raws(v)[0], r[0], r[7], r[4], mid(PR[v]), pm))
    if hand is None: hand = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "names2/links.json"), encoding="utf-8"))
    said = {}
    for v in PR:
        if v.startswith("n:"): said.setdefault(raws(v)[0].strip(), v)
    for t, b in hand.items():                       # read one by one: {the chain's name: a barcode of the same product}
        v = said.get(t)
        if not v or v in have or weighed(v) or b not in by or by[b][0] not in byrow: continue
        pid, x = by[b]; pm = mid(PR.get(b, {}))
        if not pm or not .65 <= mid(PR[v]) / pm <= 1.5: st["hand_price"] += 1; continue
        put(v, pid, x, pm); st["by_hand"] += 1
    for r in rows:
        o = options[r[2]]
        if len(o) != 1 or o[0][1]: continue
        real = [v for v in o[0][2] if not v.startswith("n:")]
        if not real: continue
        if DEPOSIT.search(r[0]): continue
        core = {key(w) for w in words(r[0] + " " + (r[7] or ""))} - {""}
        brand = {key(w) for w in words(r[7] or "")}
        voc = Counter(k for v in real for t in raws(v) for k in {key(w) for w in words(t)})
        known = core | set(voc); all_pr = {}
        for v in real:
            for i, p in PR.get(v, {}).items(): all_pr[i] = min(p, all_pr.get(i, p))
        if not all_pr: continue
        z, n = size(r[4] or ""); z2, n2 = size(r[0]); z = z or z2; n = n or n2
        i = len(P); P.append((r, core, brand, known, z, n, mid(all_pr), all_pr))
        for k in core: idx[k].add(i); idx["~" + k[:4]].add(i)
    GLOB.update(P=P, idx=idx, df=None); free = {key(w) for w in FREE}; must = {key(w) for w in MUST}
    df = Counter(k for p in P for k in p[1])
    for v in sorted((v for v in PR if v.startswith("n:") and v not in have and len(PR[v]) >= least and not weighed(v) and not DEPOSIT.search(raws(v)[0])), key=lambda v: -len(PR[v])):
        t = raws(v)[0]
        if t.strip() in NO or re.search(r"(?<![א-ת])בדצ?ץ?(?![א-ת])|פרוק|פירוק", t): continue
        w = [key(x) for x in words(t)]; w = [x for x in w if x and not x.isdigit()]; z, n = size(t)
        main = [x for x in w if x not in free]
        if len(main) < 2 and not z: st["short"] += 1; continue
        long_ = len(t.strip()) >= 18; last = w[-1] if w else ""
        rare = sorted((x for x in main if df[x]), key=lambda x: df[x])[:3]
        cand = set().union(*[idx[x] for x in rare]) if rare else set(); m = mid(PR[v]); fit = []
        for i in cand:
            r, core, brand, known, pz, pn, pm, apr = P[i]
            if not pm or not .8 <= m / pm <= 1.25: continue
            if z and pz:
                if not same_size(z, pz): continue
            elif z or not pz and not n: 
                if z: continue
            if (n or 1) != (pn or 1) and not (n == -1 or pn == -1): continue
            if n == -1 and (pn or 1) == 1: continue
            ok = lambda x: x in known or len(x) >= 4 and x == last and long_ and any(k.startswith(x) for k in known) or len(x) >= 4 and x[0] in "הבלומש" and x[1:] in known
            if not all(ok(x) or x in free for x in w): continue
            miss = [k for k in core if k not in free and not (k in w or any(len(x) >= 3 and (k.startswith(x) and x == last or x[1:] == k and x[0] in "הבלוש") for x in w))]
            miss = [k for k in miss if k not in brand or not brand & set(w) and len(brand) >= 1]
            hard = [k for k in miss if k not in brand]
            if hard: continue
            nobrand = bool(brand) and not brand & set(w)
            if any(k in must and k not in known for k in w) or any(k in must and k not in w for k in core): continue
            if TIN.search(t) and (BOTTLE.search(r[0]) or any(k == 'ml' and x >= 600 for k, x in pz)) or BOTTLE.search(t) and TIN.search(r[0]): continue
            if not z and not pz and not brand and r[1] >= 12 and (r[0] != t.strip() or not .9 <= m / pm <= 1.11): continue
            fit.append((nobrand, not z, -len(core), i))
        if not fit: st["none"] += 1; WHY.append((len(PR[v]), t, m, [])); continue
        sure = [f for f in fit if not f[0]]
        if not sure and len(fit) == 1 and z and P[fit[0][3]][4] and .9 <= m / P[fit[0][3]][6] <= 1.11 and len(P[fit[0][3]][1] - P[fit[0][3]][2] - free) >= 3: sure = fit; st["by_size"] += 1        # the maker isn't written, but only one product is all of this
        if len(sure) != 1: st["two" if len(sure) > 1 else "no_brand"] += 1; WHY.append((len(PR[v]), t, m, [(P[f[3]][0][0], P[f[3]][0][7], P[f[3]][0][4], P[f[3]][6]) for f in fit[:3]])); continue
        f = sure[0]; r, core, brand, known, pz, pn, pm, apr = P[f[3]]
        if f[1] and pz and not .87 <= m / pm <= 1.15: st["no_size"] += 1; continue
        if not brand and len(core - free) < 2: st["thin"] += 1; continue
        both = [i for i in PR[v] if i in apr]
        if both:
            g = sorted(max(PR[v][i], apr[i]) / min(PR[v][i], apr[i]) for i in both)
            if g[len(g) // 2] > 1.12: st["apart"] += 1; continue
        put(v, r[2], options[r[2]][0], pm); st["joined"] += 1
    rows.sort(key=lambda r: -r[5])
    return rows, options, dict(st), shown
