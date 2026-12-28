"""סל קל — התהליך החדש (רמה אחת, 24 בדצמבר 2026). רץ אחרי prices.py ולא משנה שום קובץ שלו.

כל מוצר שנמכר בסופרים מזוהה לפי ברקוד (או, כשאין ברקוד אמיתי, לפי השם המדויק שלו), ומקבל מחיר בכל סניף — בלי ממוצעים.
השמות לתצוגה באים מ-names2/products.json (נכתבו ידנית עם טל): כל שם הוא מוצר אחד בתצוגה, ומתחתיו כל הגדלים/הגרסאות שלו.
מוצר בלי שם בתצוגה לא מופיע בחיפוש, אבל נמצא בסריקה לפי ברקוד (שם הרשת + מחיר בכל סניף).

פלט (תיקייה prices2/, שום קובץ של התהליך הישן לא נוגעים בו):
  prices2/items.json      — רשימת החיפוש: [שם, מחלקה, מזהה, מספר אפשרויות, האפשרות הראשונה] (בגודל עם כמה ברקודים — המחיר בסניף הוא הזול מביניהם)
  prices2/o/<id%256>.json — האפשרויות (גדלים) של כל מוצר תצוגה; items.json עצמו קטן: [שם, מחלקה, מזהה, מספר אפשרויות, האפשרות הראשונה]
  prices2/b/<n>.json      — לכל מזהה גרסה: [שם אצל הרשת, [[מחיר באגורות, סניף ראשון, הפרש, הפרש...], ...]]   (n = fnv(מזהה) % 512;
                            הסניפים = אינדקסים ב-prices2/s.json; כל קבוצה = הסניפים עם אותו מחיר)
  prices2/v.json          — גרסה (שווה ל-v של prices/s.json) ומספרים לבדיקה
"""
import json, os, re, sys, time
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor

import prices as P          # only its readers/helpers; nothing in it is changed or re-written
import extras
import autonames      # new barcodes get their name by themselves (names2/auto.json)
import ownnames       # a proper name from the chain's own text, for what is sold in few chains
import barnames, onesize, lastfix       # names by barcode (names2/barcodes.json)
import link           # a chain's name with no barcode = the same product with one
import leftover       # the rest without a barcode
import twins          # one tile where a product stood twice, once with no size
import scoop          # pastry, nuts, olives, salads sold by weight
import counter        # meat, fish and cheese sold by weight
import keep as guard           # what left a branch's list for a night isn't forgotten

SHARDS = 512
OUT = "prices2"
PCT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
SIZE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(ק\"ג|קג|קילו|גרם|גר|ג'|ג|מ\"ל|מ״ל|מל|מ|ליטר|ל'|ל|יח'|יחידות|יח)(?![א-ת])")
UNIT = {"ק\"ג": "ק\"ג", "קג": "ק\"ג", "קילו": "ק\"ג", "גרם": "גרם", "גר": "גרם", "ג'": "גרם", "ג": "גרם",
        "מ\"ל": "מ\"ל", "מ״ל": "מ\"ל", "מל": "מ\"ל", "מ": "מ\"ל", "ליטר": "ליטר", "ל'": "ליטר", "ל": "ליטר", "יח'": "יח'", "יחידות": "יח'", "יח": "יח'"}


def fnv(s):
    h = 0x811c9dc5
    for b in s.encode("utf-8"):
        h ^= b; h = (h * 0x01000193) & 0xffffffff
    return h


def size_of(name):
    m = SIZE_RE.search(name.replace("״", '"'))
    if not m: return ""
    n = m.group(1).replace(",", ".")
    pre = re.search(r"(\d+(?:[.,]\d+)?)\s*[*xX×]\s*$", name.replace("״", '"')[:m.start()])
    if pre:                                   # "330*6 מ"ל" / "6*1.5 ליטר": the small whole number is the count, the other the size
        a = pre.group(1).replace(",", ".")
        if re.fullmatch(r"\d{1,2}", n) and int(n) <= 24 and not re.fullmatch(r"\d{1,2}", a or "x"): n = a
        elif re.fullmatch(r"\d{1,2}", n) and int(n) <= 24 and float(a) > float(n): n = a
    if n.endswith(".0"): n = n[:-2]
    return f"{n} {UNIT[m.group(2)]}"


def plain(name):
    """the chain's name without codes/stray signs, for an option that has no size"""
    t = re.sub(r"\s+", " ", re.sub(r"[*_|]+", " ", name)).strip(" -.,")
    return t[:40]


def pack_prices(pr):
    """{store index: price} -> [[agorot, first index, gap, gap, ...], ...] (same price grouped; ~4x smaller)"""
    g = defaultdict(list)
    for i, p in pr.items(): g[round(p * 100)].append(int(i))
    out = []
    for a, ids in sorted(g.items()):
        ids.sort(); out.append([a, ids[0]] + [ids[k] - ids[k - 1] for k in range(1, len(ids))])
    return out


# Eggs (Tal, 24 Dec): one display product per kind and size letter — "ביצים L", "ביצי חופש M", "ביצים אורגניות XL" —
# with the counts (12 / 18 / 30) as its options. Everything sold as plain "ביצים" is split by the chain's own name.
EGG_NAMES = {"ביצים", "ביצי חופש", "ביצים אורגניות", "ביצי אומגה", "ביצים אומגה", "ביצים טריות"}
def egg_name(raw):
    t = re.sub(r"(?<=[א-ת])(?=[A-Za-z])|(?<=[A-Za-z])(?=[א-ת])", " ", raw)          # "ביציםXL" -> "ביצים XL"
    t = " " + re.sub(r"[`'\"*.\-]", " ", t) + " "
    kind = "ביצים אורגניות" if "אורגני" in t else "ביצי חופש" if "חופש" in t else "ביצי אומגה" if "אומגה" in t else "ביצים"
    size = ("XL" if re.search(r"\sXL\s|ענק|אקסטרה", t, re.I) else "L" if re.search(r"\sL\s|לארג|גדול", t, re.I) else
            "M" if re.search(r"\sM\s|בינוני|בנוני|מידיום", t, re.I) else "S" if re.search(r"\sS\s|קטן", t, re.I) else "")
    return f"{kind} {size}".strip()


def drop_outliers(pr):
    """a branch price 3x above / below the product's own median is left out (a per-kg price, a typo, a pack of many)"""
    if len(pr) < 5: return pr, 0
    v = sorted(pr.values()); m = v[len(v) // 2]
    keep = {i: p for i, p in pr.items() if m / 3 < p < m * 3}
    return keep, len(pr) - len(keep)


def by_unit(price, per, unit):
    """price 5.90 at 2.36 for "100 גרם" -> "250 גרם": what the chain itself counts as the size"""
    try: per = float(per)
    except (TypeError, ValueError): return ""
    m = re.match(r"\s*(?:ל\s*-?\s*)?(\d+(?:\.\d+)?)?\s*(\D+)", unit or "")
    if per <= 0 or not m: return ""
    u = m.group(2).strip().replace("״", '"')
    k = "גרם" if u.startswith("גר") else 'מ"ל' if u.startswith(('מ"ל', "מל", "מיל")) else 'ק"ג' if u.startswith(('ק"ג', "קג", "קיל")) else "ליטר" if u.startswith("ל") else ""
    n = price / per * float(m.group(1) or 1)
    return f"{n:.4g} {k}" if k and n < 1e5 else ""


def main():
    t0 = time.time()
    names = json.load(open("names2/products.json", encoding="utf-8"))
    MK, MB = names["k"], names["b"]
    XK, XB = set(names["x"]["k"]), set(names["x"]["b"])
    s = json.load(open("prices/s.json", encoding="utf-8"))
    ver = s.get("v")
    sidx = {(st["chain"], int(st["id"])): i for i, st in enumerate(s["s"])}

    PR = defaultdict(dict)          # variant id -> {store index: price}
    VN = defaultdict(Counter)       # variant id -> raw names
    VP = {}                         # variant id -> display product
    VK = Counter()                  # variant id -> weighted votes
    VM = defaultdict(Counter)       # variant id -> manufacturer as the chains write it
    VD = defaultdict(Counter)       # display product -> departments (from the old classifier, only to place it)

    VQ = defaultdict(Counter)       # variant id -> (quantity, unit) as the chains publish them
    VX = defaultdict(Counter)       # variant id -> the maker's own description of the item (a field of the law's files, apart from the till's name)
    VC = defaultdict(lambda: defaultdict(set))   # variant id -> name -> chains that write it
    VE = defaultdict(Counter)      # the same items: what each chain writes about them (weighed?, maker, quantity, unit) - the proof behind "by weight" and "whose brand"
    VW = defaultdict(lambda: defaultdict(Counter))   # sold without a real barcode: name -> chain -> the chain's own code (the same code in a chain = the same thing)
    VU = defaultdict(Counter)       # size worked out from the price and the price per unit

    def store_items(chain, sid, url):
        root = P.parse_xml(P.get(url).content)
        rows = []
        for it in P.ci_all(root, "item"):
            name, price = P.ci_text(it, "itemname"), P.ci_text(it, "itemprice")
            try: p = float(price)
            except (TypeError, ValueError): continue
            if not name or p <= 0 or p > 2000: continue
            name = P.html.unescape(name)
            if P.JUNK_RE.search(name): continue
            g, _ = P.generic_of(name)
            if P.wholesale(name, P.GDEPT.get(g, -1) if g else -1): continue      # a pack for shops (same rule as prices.py)
            code = P.ci_text(it, "itemcode").strip()
            weighted = P.is_weighted(it, name)
            ex = P.exact_of(name)
            k = ex[0] if ex else None
            if k in XK: continue
            real = not weighted and P.BC_RE.match(code) and not (len(code) == 13 and code[0] == "2")
            if real:
                code = code.lstrip("0")
                if code in XB: continue
                vid = code
                pid = MB.get(code, MK.get(k) if k else None)
            else:
                if not k: continue
                vid = "n:" + k                       # no real barcode (weighed / the branch's own code): by its exact name
                pid = MK.get(k)
            if pid is None and g and P.GDEPT.get(g) == 0:     # fresh fruit & veg with no name of their own: the old produce name ("עגבניה", "מלפפון")
                pid = "g:" + g
            rows.append((vid, pid, p, name, weighted, (P.ci_text(it, "manufacturername") or P.ci_text(it, "manufacturename") or P.ci_text(it, "manufacturer") or "").strip(),
                         ((P.ci_text(it, "quantity") or "").strip(), (P.ci_text(it, "unitqty") or "").strip()),
                         P.html.unescape(P.ci_text(it, "manufactureritemdescription") or P.ci_text(it, "manufactureitemdescription") or "").strip(),
                         by_unit(p, P.ci_text(it, "unitofmeasureprice"), P.ci_text(it, "unitofmeasure")), code))
        return rows

    n_files = 0
    for chain, stores_list, files in extras.local_sources():
        links = P.latest_by_store(files)
        todo = [(sid, u) for sid, u in links.items() if (chain, int(sid)) in sidx]
        def work(item):
            sid, url = item
            try: return sid, store_items(chain, sid, url)
            except Exception as e: print("  failed", chain, sid, str(e)[:100]); return sid, None
        with ThreadPoolExecutor(6) as ex:
            for sid, rows in ex.map(work, todo):
                if rows is None: continue
                n_files += 1
                i = sidx[(chain, int(sid))]
                for vid, pid, p, name, w, mf, qty, desc, per, code in rows:
                    PR[vid][i] = p; VN[vid][name] += 1
                    if mf: VM[vid][mf] += 1
                    if vid.startswith("n:"):
                        if code: VW[vid][chain][code.lstrip("0")] += 1
                        VE[vid][(chain, int(bool(w)), mf, qty[0], qty[1], per or "")] += 1
                    else:
                        VC[vid][name].add(chain)
                        if qty[0]: VQ[vid][qty] += 1
                        if desc and desc != name: VX[vid][desc] += 1
                        if per: VU[vid][per] += 1
                    if w: VK[vid] += 1
                    if pid is not None:
                        VP[vid] = pid
                        VD[pid][P.classify(P.tidy(name))] += 1
        print(f"{chain}: {len(todo)} branches", flush=True)

    # what a branch sold until now stays when its file didn't come, came cut, or one product fell out of it (Tal, 27 Dec)
    kept, keep_stats, alerts = None, {}, []
    try:
        NBK = {**json.load(open("names2/auto.json", encoding="utf-8")), **json.load(open("names2/barcodes.json", encoding="utf-8"))} if os.path.exists("names2/auto.json") else json.load(open("names2/barcodes.json", encoding="utf-8"))
        tonight = set(PR)
        def same(v): return v if v.startswith("n:") else (tuple(NBK[v][:3]) if v in NBK else None)
        def allowed(v, raw, p):
            if P.JUNK_RE.search(raw) or v in XB or (v.startswith("n:") and v[2:] in XK): return False
            g, _ = P.generic_of(raw)
            return not P.wholesale(raw, P.GDEPT.get(g, -1) if g else -1)
        PR2, VN2 = defaultdict(dict), defaultdict(Counter)
        for v, m in PR.items(): PR2[v] = dict(m)
        kept, keep_stats, alerts = guard.fill(PR2, VN2, sidx, same, allowed, OUT)
        for v, m in PR2.items(): PR[v] = m
        for v, c in VN2.items():
            VN[v].update(c)
            if v in tonight: continue                     # sold somewhere tonight too: everything else about it is known
            raw = c.most_common(1)[0][0]
            for ch in {s["s"][i]["chain"] for i in PR[v]}: VC[v][raw].add(ch)
            if v.startswith("n:"): VK[v] += sum(c.values())
            pid = MK.get(v[2:]) if v.startswith("n:") else MB.get(v)
            if pid is None:
                g, _ = P.generic_of(raw)
                if g and P.GDEPT.get(g) == 0: pid = "g:" + g
            if pid is not None: VP[v] = pid; VD[pid][P.classify(P.tidy(raw))] += 1
    except Exception as e:
        print("keep failed:", repr(e)[:300], flush=True); kept, keep_stats = None, {"error": repr(e)[:200]}

    # display products and their sizes
    dropped = 0
    for vid in list(PR):
        PR[vid], d = drop_outliers(PR[vid]); dropped += d
    groups, gname = defaultdict(list), {}
    for vid, pid in VP.items():
        if isinstance(pid, str):                              # produce by its old name: stable id from the name
            nm = pid[2:]; pid = 2_000_000 + fnv(nm) % 1_000_000; groups[pid].append(vid); gname[pid] = nm
            VD.setdefault(pid, Counter({0: 1})); continue
        nm = names["p"][pid][0]
        if nm in EGG_NAMES:
            nm = egg_name(VN[vid].most_common(1)[0][0]); pid = 1_000_000 + fnv(nm) % 1_000_000    # stable id from the name
        groups[pid].append(vid); gname[pid] = nm
        VD.setdefault(pid, VD.get(VP[vid], Counter()))
    # every brand its own product (Tal, 24 Dec): a name with no brand in it ("חלב") splits by the brand of each barcode —
    # a known brand word in the chain's name first, else the manufacturer; the same brand from several suppliers stays one product
    bcount = Counter(b for n, _, b in names["p"] if b and b in n and re.search(r"[א-ת]", b))   # brands as written in our own names
    NOT_BRAND = {"פרה", "מעולה", "כיף", "אקס", "מיה", "טבעי", "אורגני", "קלאסי", "ביתי", "טרי", "מקורי"}   # brand words that are also plain words
    BRANDS = sorted((b for b, c in bcount.items() if c >= 3 and len(b) >= 2 and b not in NOT_BRAND), key=len, reverse=True)
    def mf_brand(m):
        m = re.sub(r"[\"'״׳]|בע\s*מ|בעמ|בע\"מ|ltd\.?|מרכז שיתופי.*|תעשיות|מחלבות|מחלבת|ישראל|יבוא|ושיווק|שיווק|והפצה|הפצה|מזון|\(.*?\)|-", " ", m, flags=re.I)
        w = m.split()
        return " ".join(w[:2]) if w else ""
    MFC = Counter()
    for v, c in VM.items(): MFC[mf_brand(c.most_common(1)[0][0])] += 1
    BAD_MF = {"", "כללי", "לא ידוע", "שונות", "שונים", "ללא", "אחר", "לא ידוע לא", "unknown", "none"}
    def brand_of(v):
        raw = " " + VN[v].most_common(1)[0][0] + " "
        for b in BRANDS:
            if f" {b} " in raw: return b
        if VM.get(v):
            b = mf_brand(VM[v].most_common(1)[0][0])
            if b.lower() not in BAD_MF and MFC[b] >= 3 and re.search(r"[א-תa-zA-Z]", b): return b
        return None
    # a general name ("לחם", "חלב") holds different kinds: the words that tell them apart in the chains' own names become
    # part of the name ("לחם כוסמין", "לחם שיפון", "חלב נטול לקטוז") — Tal, 24 Dec. Not sizes, brands, kashrut, packaging or
    # numbers, and only words that appear in 3+ different chain names (a name cut at 20 letters leaves half words)
    WORDF = Counter()
    for c in VN.values():
        for w in set(re.findall(r"[א-ת]+(?:['׳][א-ת]*)?", c.most_common(1)[0][0])): WORDF[w] += 1
    BW = {w for b in BRANDS for w in b.split()}
    VSTOP = set("מהדרין בדץ בד ץ בדצ עדה חרדית כשר כשרות לפסח פסח בהשגחת השגחה רבנות הרב שקית שקיות קרטון בקרטון בשקית ארוז ארוזה ארוזים "
                "מארז במארז אריזה אריזת חיסכון חסכון יח יחידות יחידה גרם גר ק ג קג קילו ליטר ל מ ל מל מיליליטר בקבוק פחית טרי טרייה טריים "
                "חדש חדשה מבצע אישי משפחתי גדול גדולה קטן קטנה בינוני מיני ענק ישראלי תוצרת הארץ פרוס פרוסות פרוסה שלם שלמה כ את של עם ו ב".split())
    VSTOP |= {"אורגני", "אורגנית", "אורגניים"} - set()
    def var_words(v, base_w):
        raw = VN[v].most_common(1)[0][0]
        out = []
        for w in re.findall(r"[א-ת]+(?:['׳][א-ת]*)?", raw):
            if w in base_w or w in VSTOP or w in BW or len(w) < 2 or WORDF[w] < 3 or w in out: continue
            out.append(w)
            if len(out) == 2: break
        return " ".join(out)
    brandless = {pid for pid in groups if 1_000_000 <= pid < 2_000_000 or (pid < 1_000_000 and not names["p"][pid][2])}
    vsplit = 0
    for pid in list(groups):
        if pid >= 1_000_000 or pid not in brandless or len(gname[pid].split()) > 2: continue   # only short general names
        base = gname[pid]; bw = set(base.split())
        parts = defaultdict(list)
        for v in groups[pid]: parts[var_words(v, bw)].append(v)
        if len(parts) < 2: continue
        groups[pid] = []
        for w, vs in parts.items():
            nm = f"{base} {w}".strip()
            if nm == base: groups[pid] += vs; continue
            q = 3_000_000 + fnv(nm) % 1_000_000
            groups[q] = groups.get(q, []) + vs; gname[q] = nm; VD.setdefault(q, VD.get(pid, Counter())); brandless.add(q); vsplit += 1
    bsplit = 0
    for pid in list(groups):
        if pid not in brandless: continue   # produce, or a name that already has its brand (eggs split too — Tal)
        parts = defaultdict(list)
        for v in groups[pid]: parts[brand_of(v) if not v.startswith("n:") else None].append(v)
        if len(parts) < 2 and None in parts: continue
        base = gname[pid]; groups[pid] = []
        for b, vs in parts.items():
            nm = base if not b or b in base else f"{base} {b}"
            if nm == base: groups[pid] += vs; continue
            q = 3_000_000 + fnv(nm) % 1_000_000
            groups[q] = groups.get(q, []) + vs; gname[q] = nm; VD.setdefault(q, VD.get(pid, Counter())); bsplit += 1
    # only 100% identical goods share a product (Tal, 24 Dec): weighed at the counter vs a closed pack, and a different
    # fat/alcohol percent in the chains' own names, become separate products ("גבינה צהובה עמק 15%", "... במשקל")
    split = 0
    for pid in list(groups):
        parts = defaultdict(list)
        for v in groups[pid]:
            raw = VN[v].most_common(1)[0][0]
            kg = 1 if VK[v] * 2 > sum(VN[v].values()) else 0
            m = PCT_RE.search(raw)
            pc = m.group(1).replace(",", ".") if m else None
            if pc and "." in pc: pc = pc.rstrip("0").rstrip(".")
            parts[(kg, pc)].append(v)
        if len(parts) < 2: continue
        kgs, pcts = {k for k, _ in parts}, {c for _, c in parts if c}
        base = gname[pid]; groups[pid] = []
        kgw = Counter()                                   # which way it's mostly sold (weighed / packed) keeps the plain name
        for (kg, _), vs in parts.items(): kgw[kg] += sum(len(PR[v]) for v in vs)
        main_kg = kgw.most_common(1)[0][0]
        for (kg, pc), vs in parts.items():
            nm = base
            if pc and len(pcts) > 1:
                nm = PCT_RE.sub("", nm).strip() + f" {pc}%"
            if len(kgs) > 1 and kg != main_kg: nm += " במשקל" if kg else " ארוז"
            nm = re.sub(r"\s+", " ", nm).strip()
            if nm == base: groups[pid] = vs; continue
            q = 3_000_000 + fnv(nm) % 1_000_000
            groups[q] = groups.get(q, []) + vs; gname[q] = nm; VD.setdefault(q, VD.get(pid, Counter())); split += 1
    for pid in [q for q in groups if not groups[q]]: groups.pop(pid)
    byname = {}                                               # the same name twice (produce + a named product, or after a split): one item
    ALIAS = {"סוכר": "סוכר לבן"}                                  # a bare general name that is really one kind
    for pid in groups: gname[pid] = ALIAS.get(gname[pid], gname[pid])
    spell = lambda n: re.sub(r"וו", "ו", re.sub(r"יי", "י", n))   # "עגבנייה" = "עגבניה"
    for pid in sorted(groups):
        k = spell(gname[pid])
        if k in byname: groups[byname[k]] += groups.pop(pid)
        else: byname[k] = pid
    items, off_dept = [], 0
    for pid, vids in groups.items():
        name = gname[pid]
        dept = next((d for d, _ in VD[pid].most_common() if d != -1), -1)
        sizes = {}                                        # one option per size; same-size barcodes (other packers) priced together
        if dept != -1:                                    # a barcode the chains' names put in another department isn't this product (grape juice / Schweppes under grapes)
            keep = [v for v in vids if P.classify(P.tidy(VN[v].most_common(1)[0][0])) in (dept, -1)]
            off_dept += len(vids) - len(keep); vids = keep or vids
        for v in vids:
            raw = VN[v].most_common(1)[0][0]
            kg = 1 if VK[v] * 2 > sum(VN[v].values()) else 0
            lab = "לק\"ג" if kg else (size_of(raw) or plain(raw))     # no size in the chain's name: its own name, so the shopper sees what it is
            o = sizes.setdefault(lab, [lab, kg, [], 0])
            o[2].append(v); o[3] += len(PR[v])
        opts = sorted(sizes.values(), key=lambda o: -o[3])  # most stocked size first
        tot = sum(o[3] for o in opts)
        if any(SIZE_RE.search(o[0]) or o[1] for o in opts):   # an option without a size in under 5% of the branches is noise
            opts = [o for o in opts if SIZE_RE.search(o[0]) or o[1] or o[3] >= tot * 0.05] or opts
        items.append([name, dept, [o[:3] for o in opts], pid, sum(o[3] for o in opts)])
    items.sort(key=lambda x: -x[4])
    items = [x[:5] for x in items]

    # names by barcode: a barcode in names2/barcodes.json goes to its exact product (name + brand + size); the rest stay as they are
    NB = json.load(open("names2/barcodes.json", encoding="utf-8"))
    # new barcodes: a name by themselves, when it is sure. Given once, it stays; the unclear ones are listed apart and keep the name they have
    auto = {}
    try:
        try: auto = json.load(open("names2/auto.json", encoding="utf-8"))
        except FileNotFoundError: pass
        ev = {}
        for v in VC:
            if VK[v] * 2 > sum(VN[v].values()): continue
            ps = sorted(PR[v].values())
            ev[v] = {"n": [[t, c, sorted(VC[v][t])] for t, c in VN[v].most_common(25)], "d": VX[v].most_common(8), "m": VM[v].most_common(6),
                     "q": [[*q, c] for q, c in VQ[v].most_common(6)], "u": VU[v].most_common(4), "p": ps[len(ps) // 2] if ps else 0, "b": len(ps)}
        new, todo = autonames.pick(ev, NB, auto, time.strftime("%Y-%m-%d"), json.load(open("names2/brands.json", encoding="utf-8")), json.load(open("names2/brandwords.json", encoding="utf-8")))
        auto.update(new)
        json.dump(auto, open("names2/auto.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        if todo: open("names2/todo.json", "w", encoding="utf-8").write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in todo) + "\n]\n")
        auto_stats = {"auto_names": len(auto), "auto_new": len(new), "auto_todo": len(todo)}
    except Exception as e:                                   # names are a bonus: the prices go out also without tonight's new ones
        print("autonames failed:", repr(e)[:300], flush=True); auto_stats = {"auto_error": repr(e)[:200]}
    # the chains' own words put in order, for barcodes nobody else named (Tal, 27 Dec): the last word cut by the till is left out, never guessed
    try: PLAIN = json.load(open("names2/plain.json", encoding="utf-8"))
    except FileNotFoundError: PLAIN = {}
    NB = {**{v: x for v, x in PLAIN.items() if v in VN and VK[v] * 2 <= sum(VN[v].values())}, **auto, **NB}
    # every other barcode sold in 5+ branches that gets a proper name comes in too (Tal, 25 Dec)
    try:
        ownnames.learn(autonames.E)
        chain_n = Counter(st["chain"] for st in s["s"]); have = {v for x in items for o in x[2] for v in o[2]}
        dept1 = lambda v: P.classify(P.tidy(VN[v].most_common(1)[0][0]))
        for v in NB:                                          # named, but in no product until now
            if v in VN and v not in have and PR.get(v) and VK[v] * 2 <= sum(VN[v].values()): have.add(v); items.append([NB[v][0], dept1(v), [["", 0, [v]]], 7_000_000_000 + fnv(v) % 900_000_000, len(PR[v])])
        extra, unnamed = ownnames.more({v: p for v, p in PR.items() if VK[v] * 2 <= sum(VN[v].values())}, have, lambda i: s["s"][i]["chain"], chain_n, lambda v: autonames.E[v]["p"], dept1)
        for t, d, opts, n in extra:
            q = 8_000_000_000 + fnv(t); items.append([t, d, opts, q, n])
        auto_stats.update(own_names=len(extra), own_unnamed=unnamed)
        # what still has no name: everything the chains write about it, to be read by hand (Tal, 27 Dec: "check, compare and find what it is")
        inn = {v for x in items for o in x[2] for v in o[2]}
        json.dump({v: [e["n"][:8], e["d"][:3], e["m"][:2], e["q"][:2], e["p"], e["b"]] for v, e in ev.items() if v not in inn and e["b"] >= 5}, open(f"{OUT}/unclear.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    except Exception as e:
        print("ownnames failed:", repr(e)[:300], flush=True); auto_stats["own_error"] = repr(e)[:200]
    weighed = {v for v in NB if v in VN and VK[v] * 2 > sum(VN[v].values())}
    rows, options, nb_stats = barnames.apply(items, PR, weighed, lambda v: P.classify(P.tidy(VN[v].most_common(1)[0][0])), NB, lambda v: VN[v])
    # every size is a product of its own; barcodes stay together only for the very same thing: name, brand, size (Tal, 27 Dec)
    try:
        r1, o1, one = onesize.split(rows, options, lambda v: len(PR[v]), lambda o: barnames.cheapest(o, PR), lambda v: VN[v], lambda v: barnames.mid([v], PR), {r[0] for r in rows if r[1] == 0}, lambda vs: len(set().union(*[PR[v] for v in vs])))
        if len(r1) >= len(rows) and all(len(o) == 1 for o in o1.values()): rows, options = r1, o1; nb_stats["one_size"] = one
    except Exception as e: print("onesize failed:", repr(e)[:300], flush=True); nb_stats["one_size_error"] = repr(e)[:200]
    # the butcher, the fish and the deli counters: no real barcode, so by the words of the name (Tal, 27 Dec)
    try:
        import copy
        r1, o1, cs = counter.apply(copy.deepcopy(rows), copy.deepcopy(options), PR, lambda v: VN[v].most_common(1)[0][0], barnames.cheapest, lambda v: VK[v] * 2 > sum(VN[v].values()))
        if len(r1) >= len(rows) * .98: rows, options = r1, o1; nb_stats["counter"] = cs
    except Exception as e: print("counter failed:", repr(e)[:300], flush=True); nb_stats["counter_error"] = repr(e)[:200]
    # pastry, nuts, sweets, olives and salads sold by weight or baked in the branch (Tal, 27 Dec)
    try:
        r1, o1, cs = scoop.apply(copy.deepcopy(rows), copy.deepcopy(options), PR, lambda v: VN[v].most_common(1)[0][0], barnames.cheapest, lambda v: VK[v] * 2 > sum(VN[v].values()))
        if len(r1) >= len(rows) * .98: rows, options = r1, o1; nb_stats["scoop"] = cs
    except Exception as e: print("scoop failed:", repr(e)[:300], flush=True); nb_stats["scoop_error"] = repr(e)[:200]
    # what is still in no product and has no barcode: fresh produce by its name, the rest by the chains' own words (Tal, 27 Dec)
    try:
        r1, o1, cs = leftover.apply(copy.deepcopy(rows), copy.deepcopy(options), PR, lambda v: VN[v].most_common(1)[0][0], barnames.cheapest, lambda v: VK[v] * 2 > sum(VN[v].values()))
        if len(r1) >= len(rows) * .98: rows, options = r1, o1; nb_stats["leftover"] = cs
    except Exception as e: print("leftover failed:", repr(e)[:300], flush=True); nb_stats["leftover_error"] = repr(e)[:200]
    # names with no barcode that are a product we already have: their price joins it (Tal, 28 Dec; mostly מחסני השוק)
    try:
        r1, o1, cs, _ = link.apply(copy.deepcopy(rows), copy.deepcopy(options), PR, lambda v: [x for x, _ in VN[v].most_common()] or [""], barnames.cheapest, lambda v: VK[v] * 2 > sum(VN[v].values()), None)
        if len(r1) >= len(rows) * .98: rows, options = r1, o1; nb_stats["link"] = cs
    except Exception as e: print("link failed:", repr(e)[:300], flush=True); nb_stats["link_error"] = repr(e)[:200]
    # the same product once with a size and once without; "רביעייה 120 גרם" = 4×120 (Tal, 28 Dec)
    try:
        r1, o1, cs, _ = twins.apply(copy.deepcopy(rows), copy.deepcopy(options), PR, lambda v: [x for x, _ in VN[v].most_common()] or [""], barnames.cheapest)
        if len(r1) >= len(rows) * .98 and len(r1) == len(o1): rows, options = r1, o1; nb_stats["twins"] = cs
    except Exception as e: print("twins failed:", repr(e)[:300], flush=True); nb_stats["twins_error"] = repr(e)[:200]

    os.makedirs(f"{OUT}/b", exist_ok=True)
    for f in os.listdir(f"{OUT}/b"): os.remove(os.path.join(f"{OUT}/b", f))
    shards = defaultdict(dict)
    for vid, pr in PR.items():
        if lastfix.smoke(VN[vid].most_common(1)[0][0]): continue   # nothing for smoking, by barcode either
        shards[fnv(vid) % SHARDS][vid] = [VN[vid].most_common(1)[0][0], pack_prices(pr)]
    size = 0
    for n, d in shards.items():
        body = json.dumps({"v": ver, "p": d}, ensure_ascii=False, separators=(",", ":"))
        size += len(body.encode()); open(f"{OUT}/b/{n}.json", "w", encoding="utf-8").write(body)
    # search list (small: name, department, id, how many options, the first option) + the options apart, loaded on a tap
    os.makedirs(f"{OUT}/o", exist_ok=True)
    for f in os.listdir(f"{OUT}/o"): os.remove(os.path.join(f"{OUT}/o", f))
    opt = defaultdict(dict)
    for pid, opts in options.items(): opt[pid % 256][pid] = opts
    for n, d in opt.items():
        open(f"{OUT}/o/{n}.json", "w", encoding="utf-8").write(json.dumps({"v": ver, "p": d}, ensure_ascii=False, separators=(",", ":")))
    body = json.dumps({"v": ver, "p": [r for r in rows if r[5] >= 10]}, ensure_ascii=False, separators=(",", ":"))
    open(f"{OUT}/items.json", "w", encoding="utf-8").write(body)
    os.makedirs(f"{OUT}/q", exist_ok=True)                    # the same rows, by the first two letters of their words (what the app loads for a search)
    for n, rs in barnames.search_files(rows).items():
        open(f"{OUT}/q/{n}.json", "w", encoding="utf-8").write(json.dumps({"v": ver, "p": rs}, ensure_ascii=False, separators=(",", ":")))
    json.dump({v: {c: dict(k.most_common(6)) for c, k in m.items()} for v, m in VW.items()}, open(f"{OUT}/codes.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump({v: [[*k, n] for k, n in c.most_common(12)] for v, c in VE.items() if len(PR.get(v, ())) >= 5}, open(f"{OUT}/proof.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if kept is not None: guard.save(kept, alerts, OUT)
    stats = {"v": ver, "kept": keep_stats, "files": n_files, "outliers_dropped": dropped, "variants": len(PR), "named_variants": len(VP), "mf_vids": len(VM), "mf_top": [m for m, _ in MFC.most_common(15)], "kind_split": vsplit, "brand_split": bsplit, "split": split, "off_dept": off_dept, "items": len(rows), **nb_stats, **auto_stats,
             "items_kb": len(body.encode()) // 1024, "shards_mb": round(size / 1e6, 1), "minutes": round((time.time() - t0) / 60, 1)}
    json.dump(stats, open(f"{OUT}/v.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(json.dumps(stats, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
