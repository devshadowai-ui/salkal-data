"""סל קל — התהליך החדש (רמה אחת, 24 בדצמבר 2026). רץ אחרי prices.py ולא משנה שום קובץ שלו.

כל מוצר שנמכר בסופרים מזוהה לפי ברקוד (או, כשאין ברקוד אמיתי, לפי השם המדויק שלו), ומקבל מחיר בכל סניף — בלי ממוצעים.
השמות לתצוגה באים מ-names2/products.json (נכתבו ידנית עם טל): כל שם הוא מוצר אחד בתצוגה, ומתחתיו כל הגדלים/הגרסאות שלו.
מוצר בלי שם בתצוגה לא מופיע בחיפוש, אבל נמצא בסריקה לפי ברקוד (שם הרשת + מחיר בכל סניף).

פלט (תיקייה prices2/, שום קובץ של התהליך הישן לא נוגעים בו):
  prices2/items.json      — רשימת החיפוש: [שם, מחלקה, מזהה, מספר אפשרויות, האפשרות הראשונה, כמה סניפים, השם הקצר לחיפוש, המותג] (בגודל עם כמה ברקודים — המחיר בסניף הוא הזול מביניהם)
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
import names3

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


def item_more(name, alias, brand):
    """[the short name for the search, the brand] — only what is needed"""
    a = alias if alias and alias != name else ""
    b = brand if brand and f" {brand} " in f" {name} " and name != brand else ""
    if not b: return [a] if a else []
    t = names3.title(name, b)
    return [a, b, t] if t != " ".join(f" {name} ".replace(f" {b} ", " ", 1).split()) else [a, b]      # the first line on the screen, when it isn't just the name without the brand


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
    VQ = defaultdict(Counter)       # variant id -> (quantity, unit) as the chains publish them
    VX = defaultdict(Counter)       # variant id -> the maker's own description of the item (a field of the law's files, apart from the till's name)
    VC = defaultdict(lambda: defaultdict(set))   # variant id -> name -> chains that write it
    VY, VU = defaultdict(Counter), defaultdict(Counter)   # country; size worked out from the price and the price per unit
    VD = defaultdict(Counter)       # display product -> departments (from the old classifier, only to place it)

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
                         (P.ci_text(it, "manufacturecountry") or "").strip(), by_unit(p, P.ci_text(it, "unitofmeasureprice"), P.ci_text(it, "unitofmeasure"))))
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
                for vid, pid, p, name, w, mf, qt, md, ctry, bu in rows:
                    PR[vid][i] = p; VN[vid][name] += 1
                    if mf: VM[vid][mf] += 1
                    VC[vid][name].add(chain)
                    if ctry: VY[vid][ctry] += 1
                    if bu: VU[vid][bu] += 1
                    if len(md) > 3 and md != name: VX[vid][md] += 1
                    if qt[0] and qt[1]: VQ[vid][qt] += 1
                    if w: VK[vid] += 1
                    if pid is not None:
                        VP[vid] = pid
                        VD[pid][P.classify(P.tidy(name))] += 1
        print(f"{chain}: {len(todo)} branches", flush=True)

    # display products and their sizes
    gname0 = {v: (names["p"][q][0] if not isinstance(q, str) else q[2:]) for v, q in VP.items()}     # the hand-written name it has now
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
    # every name = product + what is special about it + brand, nothing of two brands together (names3.py — Tal, 24 Dec)
    groups, gname, alias, n3 = names3.build(names, groups, gname, VN, VM, VK, VD, PR, PCT_RE)
    for pid in [q for q in groups if not groups[q]]: groups.pop(pid)
    byname = {}                                               # the same name twice (produce + a named product, or after a split): one item
    ALIAS = {"סוכר": "סוכר לבן"}                                  # a bare general name that is really one kind
    for pid in groups: gname[pid] = ALIAS.get(gname[pid], gname[pid])
    spell = lambda n: re.sub(r"וו", "ו", re.sub(r"יי", "י", n))   # "עגבנייה" = "עגבניה"
    for pid in sorted(groups):
        b = n3["brand"].get(pid); k = (" ".join(sorted(spell(names3.title(gname[pid], b)).split())), b)      # "משקה סויה אלפרו וניל" = "משקה סויה וניל אלפרו"
        if k in byname:
            groups[byname[k]] += groups.pop(pid); alias.setdefault(byname[k], alias.get(pid, ""))
        else: byname[k] = pid
    items, off_dept = [], 0
    for pid, vids in groups.items():
        name = gname[pid]
        dept = next((d for d, _ in VD[pid].most_common() if d != -1), -1)
        sizes = {}                                        # one option per size; same-size barcodes (other packers) priced together
        if dept != -1:                                    # a barcode the chains' names put in another department isn't this product (grape juice / Schweppes under grapes)
            keep = [v for v in vids if P.classify(P.tidy(VN[v].most_common(1)[0][0])) in (dept, -1)]
            off_dept += len(vids) - len(keep); vids = keep or vids
        sizes = names3.options(name, vids, VN, VK, VQ, PR, n3["wordf"], size_of, dept)
        if "" in sizes and len(sizes) > 1:                # nothing known about it, beside options that say what they are
            sizes["גודל לא צוין"] = ["גודל לא צוין"] + sizes.pop("")[1:]
        names3.packs(sizes, VN, PR, dept)                 # a bag and a carton of the same size aren't one thing
        opts = sorted(sizes.values(), key=lambda o: -o[3])  # most stocked size first
        tot = sum(o[3] for o in opts)
        if any(SIZE_RE.search(o[0]) or o[1] for o in opts):   # an option without a size in under 5% of the branches is noise
            opts = [o for o in opts if SIZE_RE.search(o[0]) or o[1] or o[3] >= tot * 0.05] or opts
        items.append([name, dept, [o[:3] for o in opts], pid, sum(o[3] for o in opts)])
    items.sort(key=lambda x: -x[4])
    items = [x[:5] for x in items]

    os.makedirs(f"{OUT}/b", exist_ok=True)
    for f in os.listdir(f"{OUT}/b"): os.remove(os.path.join(f"{OUT}/b", f))
    shards = defaultdict(dict)
    for vid, pr in PR.items():
        shards[fnv(vid) % SHARDS][vid] = [VN[vid].most_common(1)[0][0], pack_prices(pr)]
    size = 0
    for n, d in shards.items():
        body = json.dumps({"v": ver, "p": d}, ensure_ascii=False, separators=(",", ":"))
        size += len(body.encode()); open(f"{OUT}/b/{n}.json", "w", encoding="utf-8").write(body)
    # search list (small: name, department, id, how many options, the first option) + the options apart, loaded on a tap
    os.makedirs(f"{OUT}/o", exist_ok=True)
    for f in os.listdir(f"{OUT}/o"): os.remove(os.path.join(f"{OUT}/o", f))
    opt = defaultdict(dict)
    for name, dept, opts, pid, _ in items: opt[pid % 256][pid] = opts
    for n, d in opt.items():
        open(f"{OUT}/o/{n}.json", "w", encoding="utf-8").write(json.dumps({"v": ver, "p": d}, ensure_ascii=False, separators=(",", ":")))
    body = json.dumps({"v": ver, "p": [[name, dept, pid, len(opts), opts[0][0], st] + item_more(name, alias.get(pid), n3["brand"].get(pid)) for name, dept, opts, pid, st in items]}, ensure_ascii=False, separators=(",", ":"))
    open(f"{OUT}/items.json", "w", encoding="utf-8").write(body)
    stats = {"v": ver, "files": n_files, "outliers_dropped": dropped, "variants": len(PR), "named_variants": len(VP), "mf_vids": sum(1 for v in VP if VM.get(v)), **n3["stats"], "off_dept": off_dept, "items": len(items),
             "items_kb": len(body.encode()) // 1024, "shards_mb": round(size / 1e6, 1), "minutes": round((time.time() - t0) / 60, 1)}
    json.dump(stats, open(f"{OUT}/v.json", "w", encoding="utf-8"), ensure_ascii=False)
    open(f"{OUT}/no-brand.txt", "w", encoding="utf-8").write(n3["report"])     # left out of the search: no evidence whose product it is
    if os.environ.get("SALKAL_MAKERS"):                       # trial runs only: the maker each chain wrote, to check the names by
        json.dump({v: c.most_common(3) for v, c in VM.items() if v in VP}, open(f"{OUT}/makers.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        # everything every chain publishes about a barcode, to work out offline exactly what it is:
        # names [text, branches, chains], maker's description, maker, country, (quantity, unit), size worked out from price / price per unit, usual price, branches
        ev = {}
        for v in VN:
            if v not in VP and v.startswith("n:"): continue          # every real barcode, also the rare ones
            ps = sorted(PR[v].values()); cp = defaultdict(list)      # the usual price in each chain: far apart = maybe not the same thing under one code
            for i, p in PR[v].items(): cp[s["s"][i]["chain"]].append(p)
            ev[v] = {"n": [[t, c, sorted(VC[v][t])] for t, c in VN[v].most_common(25)], "d": VX[v].most_common(8), "m": VM[v].most_common(6), "c": VY[v].most_common(2),
                     "q": [[*q, c] for q, c in VQ[v].most_common(6)], "u": VU[v].most_common(4), "p": ps[len(ps) // 2] if ps else 0, "b": len(ps), "cp": {c: sorted(x)[len(x) // 2] for c, x in cp.items()}, "w": VK[v], "g": gname0.get(v, "")}
        os.makedirs(f"{OUT}/raw", exist_ok=True)
        for k in range(32): open(f"{OUT}/raw/{k}.json", "w", encoding="utf-8").write(json.dumps({v: x for v, x in ev.items() if fnv(v) % 32 == k}, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps(stats, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
