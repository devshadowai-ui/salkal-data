"""One tile = one product of one brand at one size (Tal, 27 Dec): "קולה 1 ליטר" and "קולה 1.5 ליטר" are two products.

Runs after barnames.apply(): every size of a product becomes a row of its own. Several barcodes stay together only when they are the very same thing:
same name, brand and size. A mark that some of the barcodes carry in the chains' own words and others don't (בד"ץ, ללא סוכר, לייט, a different %,
milk in a bag / bottle / carton) makes them different products. Fresh produce and weighed goods have no common barcode, so they stay joined by name.
The most sold size keeps the product's id; the others get an id made of the first one's and the size, the same every night.
As a script: python3 onesize.py <prices2 folder>  does the same to files that were already written (for tests)."""
import json, os, re, sys
from collections import Counter, defaultdict

MARKS = [('בד"ץ', re.compile(r"""(?<![א-ת])בד["״'`´”]{0,2}[צץ](?![א-ת])|(?<![א-ת])עדה? ?ה?חרדית|(?<![א-ת])עד["״']?ח(?![א-ת])""")),
         ("ללא סוכר", re.compile(r"ללא(?: תוספת)? סוכר|ל\.סוכר|ללס(?![א-ת])")), ("ללא גלוטן", re.compile(r"ללא גלוטן|ל\.גלוטן")), ("ללא לקטוז", re.compile(r"(?:ללא|נטול) לקטוז")),
         ("לייט", re.compile(r"(?<![א-ת])לייט(?![א-ת])")), ("דיאט", re.compile(r"(?<![א-ת])דיאט(?![א-ת])")), ("זירו", re.compile(r"(?<![א-ת])זירו(?![א-ת])")), ("אורגני", re.compile(r"(?<![א-ת])אורגני(?:ת|ים)?(?![א-ת])"))]
BOX = [("בשקית", re.compile(r"(?<![א-ת])ב?שקית(?![א-ת])")), ("בבקבוק", re.compile(r"(?<![א-ת])ב?בקבוק(?![א-ת])")), ("בקרטון", re.compile(r"(?<![א-ת])ב?קרטון(?![א-ת])"))]
PCT = re.compile(r"(?<![\d.])(\d{1,2}(?:[.,]\d+)?) ?%(?! ?(?:תוספת|חינם|הנחה|יותר|פחות))|%(\d{1,2}(?:[.,]\d+)?)(?!\d)")
MULTI = re.compile(r"(?<![\d.])(\d{1,2}) ?[*xX×] ?(\d{2,4}) ?(ג|גר|גרם|מל|מ\"ל|מ״ל)(?![א-ת])")
COUNT = re.compile(r"(?<![\d.*/xX])(\d{1,3}) ?(?:יח|יחי|יחידות|יחי?'|יח׳)(?![א-ת])|(?<=\d)\*(\d{1,2})(?!\d)|(?<!\d)(\d{1,2})\*(?=\d{2,4} ?(?:ג|מ))")
HOUSE = {"7296073": "שופרסל"}                             # the only company number that is a chain's own brand for sure
UNKNOWN = "גודל לא צוין"
SIZED = re.compile(r"^\d")


def fnv(s):
    h = 0x811C9DC5
    for b in s.encode(): h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def said(words, rx, share=.34):                            # do the chains' names of this barcode say it? (a third of them: many are cut short)
    n = sum(words.values()); return n and sum(c for t, c in words.items() if rx.search(t)) >= share * n


def pct(words):
    c = Counter()
    for t, n in words.items():
        m = PCT.search(t)
        if m: c[float((m[1] or m[2]).replace(",", "."))] += n
    return c.most_common(1)[0][0] if c else None


def kinds(name, dept, vids, wordings):
    """the barcodes of one size -> {what sets them apart ("" = nothing): barcodes}"""
    if len(vids) < 2: return {"": vids}
    W = {v: wordings(v) for v in vids}; tag = {v: [] for v in vids}
    for t, rx in MARKS + (BOX if dept == 1 and name.startswith("חלב") else []):
        if rx.search(name): continue
        has = [v for v in vids if said(W[v], rx)]
        if has and (len(has) < len(vids)):
            for v in has: tag[v].append(t)
    own = PCT.search(name); own = float((own[1] or own[2]).replace(",", ".")) if own else None
    p = {v: pct(W[v]) for v in vids}
    if own is not None and dept in (1, 2, 3):                # fat in dairy and meat: another % is another product
        for v in vids:
            if p[v] is not None and p[v] != own: tag[v].insert(0, f"{p[v]:g}%")
    out = defaultdict(list)
    for v in vids: out[" ".join(tag[v])].append(v)
    return out


def count(words):                                          # "500*12", "50 יח'": how many are in the pack, when the chains wrote it
    c = Counter()
    for t, n in words.items():
        m = COUNT.search(t)
        if m: c[int(next(x for x in m.groups() if x))] += n
    return c.most_common(1)[0][0] if c else 1


def far(lab, vids, cnt, price, wordings):
    """the same words at quite another price aren't the same thing: a pack of 12 beside one bottle, 25 nappies beside 50. When the chains wrote how many,
    each gets a tile of its own; when they didn't, the odd one is offered only by scanning it (never guessed)  -> [[label, barcodes], ...]"""
    vs = sorted(vids, key=lambda v: -cnt(v)); base = price(vs[0]) or 1; near, odd = [vs[0]], []
    for v in vs[1:]: (odd if cnt(v) >= 5 and not .66 <= (price(v) or base) / base <= 1.5 else near).append(v)
    if not odd: return [[lab, vids]]
    n0 = count(wordings(vs[0])); sized = SIZED.match(lab)
    name = lambda n: (f"{n}×{lab}" if sized and "×" not in lab else lab if sized else f"{n} יח'") if n > 1 else lab
    out = [[name(n0) if n0 > 1 else lab, near]]; by = defaultdict(list)
    for v in odd:
        n = count(wordings(v))
        if n != n0 and (n > 1 or n0 > 1): by[n].append(v)
    return out + [[name(n), vs] for n, vs in by.items() if name(n) != out[0][0]]


def label(lab, kg, vids, wordings):                          # no size known: a "2*850ג" written by the chains is one
    if kg or SIZED.match(lab): return lab
    c = Counter(m.groups() for v in vids for t, n in wordings(v).items() for m in [MULTI.search(t)] if m for _ in range(n))
    if c:
        (n, q, u), k = c.most_common(1)[0]
        if int(n) > 1 and k >= .34 * sum(sum(wordings(v).values()) for v in vids): return f"{n}×{q} " + ("גרם" if u.startswith("ג") else 'מ"ל')
    return lab


def titled(name, tag):                                       # "חלב 3% תנובה" + "1%" -> "חלב 1% תנובה"
    p = re.match(r"([\d.]+%) ?", tag)
    if p: name = PCT.sub(p[1], name, count=1); tag = tag[p.end():]
    return f"{name} {tag}".strip()


GOOD = re.compile(r"""^(?:\d+(?:\.\d+)?×)?\d+(?:\.\d+)? ?(?:גרם|ק"ג|מ"ל|ליטר|יח'|שקיקים|גלילים|מטר|ס"מ)$""")
LEAD = re.compile(r"^(\d{1,3})(?! ?ב ?-?\d)(?: ?(?=[א-ת(])|(?=[A-Z]))")
ROLLS = re.compile(r"^(?:נייר טואלט(?! לח)|מגבו?ת (?:נייר|הפלא))"); WIPES = re.compile(r"^מגבונ")


APART = re.compile(r"(?<![A-Za-z])(XXL|XL|L|M|S)(?![A-Za-z])|(?<!\d)(\d\d-\d\d)(?!\d)|(מנטה|גרז)")


def tidy(name, lab):
    """a size must read like a size. Some chains write the whole name there ("6מגבות נייר XPOגליל כפול") and the number before it says how many are in the pack;
    others call 32 rolls "32 גרם". Anything that can't be read for sure is left out, never guessed (Tal, 28 Dec)"""
    if ROLLS.match(name) or WIPES.match(name):
        m = re.match(r"^(\d{1,2}) (גרם|מ\"ל)$", lab)
        if m and int(m[1]) <= 64: return f"{m[1]} גלילים" if ROLLS.match(name) and m[2] == "גרם" and int(m[1]) > 1 else ""
    if not SIZED.match(lab) or GOOD.match(lab): return lab
    m = LEAD.match(lab); n = int(m[1]) if m else 0
    if not 2 <= n <= 100: return ""
    return f"{n} גלילים" if ROLLS.match(name) else f"{n} יח'"


def split(rows, opt, cnt, cheapest, wordings, price, fresh=(), reach=None):
    """rows / options of barnames.apply() -> the same, one size each"""
    out, new, ids = [], {}, {r[2] for r in rows}; st = Counter()
    brands = {r[7] for r in rows if len(r) > 7 and len(r[7]) > 1}; known = lambda t: any(f' {b} ' in f' {t} ' for b in brands if b in t)
    for r in rows:
        name, dept, pid = r[0], r[1], r[2]; parts = []
        for lab, kg, vids in opt[pid]:
            vids = [v for v in vids if cnt(v)] or vids
            ks = {"": vids} if kg or name in fresh else kinds(name, dept, vids, wordings)
            if len(ks) > 1: st["told_apart"] += 1
            for tag, vs in ks.items():
                l0 = label(lab, kg, vs, wordings); got = [[l0, vs]] if kg or name in fresh or len(vs) < 2 else far(l0, vs, cnt, price, wordings)
                st["left_out"] += len(vs) - sum(len(x[1]) for x in got)
                for l, ws in got:
                    own = defaultdict(list)                   # no brand known, and one of the makers is a chain's own brand
                    for v in ws: own["" if kg or name in fresh or (len(r) > 7 and r[7]) or len(ws) < 2 else next((b for p, b in HOUSE.items() if v.startswith(p) and b not in name and not known(name)), "")].append(v)
                    for b, us in own.items(): parts.append([titled(name, " ".join(x for x in (tag, b) if x)), l, kg, us, " ".join(x for x in (tag, b) if x), sum(map(cnt, us))])
        one = {}
        for p in parts:                                       # two sizes that turned out the same
            k = (p[0], p[1], p[2])
            if k in one: one[k][3] = one[k][3] + p[3]; one[k][5] += p[5]
            else: one[k] = p
        parts = sorted(one.values(), key=lambda p: (-p[5], p[1])); st["products"] += 1; st["split"] += len(parts) > 1
        for i, (nm, lab, kg, vs, tag, n) in enumerate(parts):
            q = pid
            if i:
                q = 10_000_000_000 + fnv(f"{pid}|{lab}|{kg}|{tag}") * 4
                while q in ids: q += 1
                ids.add(q)
            o = [lab if lab or len(parts) == 1 else UNKNOWN, kg, vs]; new[q] = [o]
            row = [nm, dept, q, 1, lab if kg or SIZED.match(lab) or lab == "יחידה" and len(parts) > 1 else "", n, *r[6:]]
            if len(row) > 8 and row[8] and tag: row[8] = titled(row[8], tag)
            elif len(row) > 8 and tag and row[7]: row[8] = titled(" ".join(f" {name} ".replace(f" {row[7]} ", " ", 1).split()), tag)
            if len(row) > 9: row[9] = cheapest([o])
            out.append(row)
    # the same name and size from two products: one tile
    by, res = {}, []
    for r in sorted(out, key=lambda r: -r[5]):
        k = (r[0], new[r[2]][0][0], new[r[2]][0][1])
        if SIZED.match(k[1]) and k in by: b = by[k]; new[b[2]][0][2] += new.pop(r[2])[0][2]; b[5] += r[5]; b[9:10] = [cheapest(new[b[2]])]; st["joined"] += 1; continue
        by[k] = r; res.append(r)
    was, seen = {}, defaultdict(list)                         # after the ids are given, so that nothing changes its id
    for r in res:
        o = new[r[2]][0]; t = o[0] if o[1] else tidy(r[0], o[0])
        if t != o[0]: was[r[2]] = o[0]; o[0] = t; r[4] = t if SIZED.match(t) else ""; st["tidied"] += 1
        if not o[1]: seen[r[0], o[0]].append(r)
    for (_, t), rs in seen.items():                           # two that read the same now: what told them apart (L / XL, 36-41) stays; nothing did = one tile
        if len(rs) < 2 or not SIZED.match(t) or not any(r[2] in was for r in rs): continue
        by = {}
        for r in rs:
            m = APART.search(was.get(r[2], "")) if len({x[1] for x in rs}) == 1 else None; w = next((g for g in m.groups() if g), "") if m else ""
            w = "גרז'" if w == "גרז" else w
            if w and w not in r[0].split(): new[r[2]][0][0] = r[4] = f"{t} {w}"
            k = r[4]
            if k in by: b = by[k]; new[b[2]][0][2] += new.pop(r[2])[0][2]; b[5] += r[5]; b[9:10] = [cheapest(new[b[2]])]; r[2] = None; st["joined"] += 1
            else: by[k] = r
    res = [r for r in res if r[2] is not None]
    if reach:                                                 # in how many BRANCHES it is sold (a branch with two barcodes of it counts once): what is sold everywhere comes first (Tal, 27 Dec)
        for r in res: r[5] = reach(new[r[2]][0][2])
    res.sort(key=lambda r: -r[5]); st["tiles"] = len(res)
    return res, new, dict(st)


if __name__ == "__main__":
    import glob, barnames
    from itertools import accumulate
    D = sys.argv[1]; J = lambda f: json.load(open(f, encoding="utf-8")); d = J(f"{D}/items.json"); seen = {r[2] for r in d["p"]}; rows = d["p"]
    for f in glob.glob(f"{D}/q/*.json"):
        for r in J(f)["p"]:
            if r[2] not in seen: seen.add(r[2]); rows.append(r)
    opt, nm, n, pr, at = {}, {}, {}, {}, {}
    for f in glob.glob(f"{D}/o/*.json"): opt.update({int(k): v for k, v in J(f)["p"].items()})
    for f in glob.glob(f"{D}/b/*.json"):
        for v, x in J(f)["p"].items(): nm[v] = x[0]; n[v] = sum(len(p) - 1 for p in x[1]); pr[v] = x[1]; at[v] = {i for g in x[1] for i in accumulate(g[1:])}
    def low(opts):
        p = sorted(q for o in opts for v in o[2] for g in pr.get(v, ()) for q in [g[0]] * (len(g) - 1)); return p[len(p) // 10] if p else 0
    def mid(v):
        p = sorted(q for g in pr.get(v, ()) for q in [g[0]] * (len(g) - 1)); return p[len(p) // 2] if p else 0
    rows = [r for r in rows if r[2] in opt]; green = {r[0] for r in rows if r[1] == 0}

    rows2, opt2, st = split(rows, opt, lambda v: n.get(v, 0), low, lambda v: Counter({nm.get(v, ""): 1}), mid, green, lambda vs: len(set().union(*[at.get(v, ()) for v in vs]))); print(st)
    v = d["v"]; W = lambda f, o: json.dump(o, open(f"{D}/{f}", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    s = defaultdict(dict)
    for p, o in opt2.items(): s[p % 256][p] = o
    for k in range(256): W(f"o/{k}.json", {"v": v, "p": s[k]})
    W("items.json", {"v": v, "p": [r for r in rows2 if r[5] >= 10]})
    for k, rs in barnames.search_files(rows2).items(): W(f"q/{k}.json", {"v": v, "p": rs})
