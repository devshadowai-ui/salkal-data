"""Names by barcode (Tal, 25 Dec 2026). names2/barcodes.json: barcode -> [name, brand, size, English, 1 = written by hand].

A name there was worked out from ALL the chains' wordings of the same barcode. Such a barcode leaves the product it was under
until now and goes to its exact product: one product = one name + one brand, its sizes are the options. A barcode that isn't in the
file keeps the name it has. Nothing here touches prices.
Also writes the search files: prices2/q/<n>.json = the products by the first two letters of each of their words (n = fnv % 512),
so the app loads only what a search needs."""
import json, re
from collections import Counter, defaultdict

import cats, depts, lastfix, ownnames, produce

SIZED = re.compile(r"^\d|^לק\"ג$")


def fnv(s):
    h = 0x811c9dc5
    for b in s.encode("utf-8"):
        h ^= b; h = (h * 0x01000193) & 0xffffffff
    return h


def name_is_fresh(name):
    return produce.name_of(name) is not None


def tidy_own(raw):                  # the chain's own name, without kashrut marks, stars and loose brackets
    s = re.sub(r"[)(]\s*ק\s*[)(]|\*|!", " ", raw)
    return re.sub(r"\s+", " ", s).strip(" .-,")


CORP = re.compile(r"^(?!.*ב-\d)(?:.*[א-תA-Za-z][.,\\].*|(?:גרופ|סחר|תעשיות|חברה|ייצור|ושיווק|שיווק|אחזקות|פודס|פוד|משואות|קוסמטיקס|נייר|גורי|מוצרי|מפעלי|מפעל|יבוא|השקעות|אינטרנשיונל|קורפוריישן|קומפני|אגש|קריות|זול|SPA|SA|SARL|LTD|LIMITED|CO|INC|GROUP|FOODS?|PACK|INTERNATIONAL|INDUSTRY|INDUSTRIES|GMBH|IMPORT|TRADING|COMPANY|SHIJIAZHUANG|GAOCHENG|NINGBO|QINGDAO|YIWU|YIWA))$", re.I)


def no_company(name, said):
    """"ג'ל אלוורה סאסא קוסמטיקס" -> "ג'ל אלוורה": a company glued to the end of the name, that no chain writes on the product"""
    w = re.sub(r"ר\. ?שמאי(?: ב)?$", "שמאי", name).split()
    i = next((i for i in range(max(2, len(w) - 3), len(w)) if CORP.match(w[i]) and w[i].strip(".,") not in said), None)
    if i is None: return " ".join(w)
    if i > 2 and w[i - 1] not in said and not re.search(r"\d|%|^(?:זוג|.*ייה|ללא|עם|אורגני.*)$", w[i - 1]): i -= 1
    return " ".join(w[:i])


def low(vids, PR):
    """"from": what at least a tenth of the branches ask, in agorot — not one odd branch"""
    p = sorted(x for v in vids for x in PR[v].values())
    return round(p[len(p) // 10] * 100) if p else 0


def cheapest(opts, PR):
    return min((x for x in (low(o[2], PR) for o in opts) if x), default=0)


def words(t):                       # exactly as the app cuts them (n2Norm in app.js)
    t = re.sub(r"[-–_\"'׳״`]", " ", t).lower()
    return re.sub(r"\s+", " ", re.sub(r"[’”]", "", t)).strip().replace("יי", "י").replace("וו", "ו").split()


def mid(vids, PR):
    p = sorted(x for v in vids for x in PR[v].values())
    return p[len(p) // 2] if p else 0


def greens(items, PR, wordings):
    """fresh fruit and vegetables out of all the products -> ({name: {label: [label, kg, [ids]]}}, the ids taken)"""
    got = defaultdict(list)
    for name, dept, opts, pid, _ in items:
        for lab, kg, vids in opts:
            for v in vids:
                if not PR.get(v): continue
                if dept in (0, -1) or v.startswith("n:"):
                    t = produce.fresh(v, wordings(v), lab, kg)
                    if t: got[t].append((v, kg, lab))
    out, taken = {}, set()
    for t, l in got.items():
        n = lambda q: sum(len(PR[v]) for v, k, _ in l if k == q)
        main = 1 if n(1) >= n(0) else 0                       # the way it is mostly sold keeps the plain name (Tal: weighed and packed are two products)
        for q in (0, 1):
            part = [x for x in l if x[1] == q]
            if not part: continue
            sizes = {}
            for v, _, lab in part:
                lab = 'לק"ג' if q else lab if SIZED.match(lab) and produce.grams(lab) else "יחידה"
                sizes.setdefault(lab, [lab, q, []])[2].append(v)
            for o in sizes.values():                          # a price far from the usual one = something else under the same word
                m = mid(o[2], PR); o[2] = [v for v in o[2] if m / 2.6 <= mid([v], PR) <= m * 2.6]
            sizes = {k: o for k, o in sizes.items() if o[2]}
            n_all = sum(len(PR[v]) for o in sizes.values() for v in o[2])      # an odd pack in a handful of branches is noise
            sizes = {k: o for k, o in sizes.items() if sum(len(PR[v]) for v in o[2]) >= min(10, n_all * .5)}
            if list(sizes) == ["יחידה"]: sizes["יחידה"][0] = ""            # the only way it is sold: nothing to say
            if not sizes: continue
            out[t if q == main else f"{t} במשקל" if q else f"{t} במארז"] = sizes
            taken |= {v for o in sizes.values() for v in o[2]}
    return out, taken


def apply(items, PR, weighed, dept_of, NB, wordings):
    """items: [name, dept, [[label, kg, [barcodes]], ...], id, branches] -> (search rows, {id: options}, numbers)"""
    veg, taken = greens(items, PR, wordings)
    use = {v for v in NB if PR.get(v) and v not in weighed and v not in taken}
    was, old, rows, opt, loose = {}, {}, [], {}, defaultdict(list)
    hidden = 0
    for name, dept, opts, pid, _ in items:
        keep = []
        for lab, kg, vids in opts:
            for v in vids:
                if v in use: was[v] = dept
            rest = [v for v in vids if v not in use and v not in taken]
            if rest: keep.append([lab, kg, rest])
        if keep and dept in (0, -1) and name_is_fresh(name):        # what is left under a fresh name isn't it (dried plums under "שזיף"): each goes by the chain's own name
            for lab, kg, vids in keep:
                for v in vids:
                    w = wordings(v); own = tidy_own(max(w, key=lambda x: (w[x], len(x))))
                    loose[own, kg].append(v)
        elif keep: old[pid] = [name, dept, keep]
    for (own, kg), vids in loose.items():
        if own in veg or f"{own} במארז" in veg or f"{own} במשקל" in veg:                          # the same name at a far-off price: we can't say what it is, so it isn't offered
            if not any(v[:10] in produce.NOT_FRESH or v in produce.NOT_FRESH for v in vids): hidden += len(vids); continue
        if kg and (own, 0) in loose: own += " במשקל"
        twin = next((p for p, o in old.items() if o[0] == own), None)
        if twin is not None and not kg: old[twin][2].append(["גודל לא צוין", 0, vids]); continue
        q = 8_000_000 + fnv(f"{own}|{kg}") % 1_000_000
        while q in old: q += 1
        old[q] = [own, 0, [['לק"ג' if kg else "גודל לא צוין", kg, vids]]]
    names = {o[0] for o in old.values()} | set(veg); cleaned = 0
    for o in old.values():
        for x in o[2]:                                        # no size on the option, though the chain's wording says one
            if not x[1] and not SIZED.match(x[0]) and len(x[2]) == 1 and x[2][0] in ownnames.A.E:
                l = ownnames.label(x[2][0]); x[0] = l if SIZED.match(l) else x[0]
        n = ownnames.tidy_old(o[0])
        if n != o[0] and n not in names: names.add(n); o[0] = n; cleaned += 1
        n = no_company(o[0], " ".join(t for x in o[2] for v in x[2][:3] for t in wordings(v)))
        if n != o[0] and n not in names: names.add(n); o[0] = n; cleaned += 1
    groups, full = defaultdict(list), {}
    for v in use:
        t, b = NB[v][:2]; full[v] = t if not b or f" {b} " in f" {t} " else f"{t} {b}"
        groups[" ".join(sorted(full[v].split()))].append(v)
    same = defaultdict(list)
    for pid, o in old.items(): same[" ".join(sorted(o[0].split()))].append(pid)
    cnt = lambda o: sum(len(PR[v]) for v in o[2])
    ids = set(old); joined = 0
    for key, vids in groups.items():
        vids.sort(key=lambda v: (-NB[v][4], -len(PR[v])))
        title, brand = NB[vids[0]][:2]; name = full[vids[0]]
        sizes = {}
        for v in vids: sizes.setdefault(NB[v][2], [NB[v][2], 0, []])[2].append(v)
        d = Counter(was[v] for v in vids if was.get(v, -1) != -1)
        for p in same.get(key, ()):
            if p >= 8_000_000_000: continue                   # came in tonight by its own text: joined below, only if the price agrees
            if any(o[1] for o in old[p][2]): continue         # sold by weight: another thing
            # barcodes the file doesn't cover, already under the very same name: one product, not two
            for lab, _, vs in old.pop(p)[2]:
                lab = lab if SIZED.match(lab) else ""         # the till's own text is not a size
                sizes.setdefault(lab, [lab, 0, []])[2].extend(vs)
            joined += 1
        opts = sorted(sizes.values(), key=lambda o: -cnt(o)); tot = sum(map(cnt, opts))
        if len(opts) > 1:                                     # no size known, in under 5% of the branches: noise
            opts = [o for o in opts if o[0] or cnt(o) >= tot * .05] or opts
            for o in opts: o[0] = o[0] or "גודל לא צוין"
        pid = 4_000_000 + fnv(key) % 4_000_000                # the same id every night
        while pid in ids: pid += 1
        ids.add(pid); opt[pid] = opts
        for v in vids if not d else ():
            x = dept_of(v)
            if x != -1: d[x] += 1
        plain = " ".join(f" {name} ".replace(f" {brand} ", " ", 1).split()) if brand and name != brand else name
        rows.append([name, d.most_common(1)[0][0] if d else -1, pid, len(opts), opts[0][0] if SIZED.match(opts[0][0]) else "", sum(map(cnt, opts)),
                     "", brand, "" if plain == title else title, cheapest(opts, PR)])
    for pid, (name, dept, keep) in old.items():
        one = {}
        for lab, kg, vs in keep: one.setdefault((lab, kg), [lab, kg, []])[2].extend(vs)
        keep = sorted(one.values(), key=lambda o: -cnt(o)); opt[pid] = keep
        first = keep[0][0] if keep[0][1] or SIZED.match(keep[0][0]) else ""
        rows.append([name, dept, pid, len(keep), first, sum(map(cnt, keep)), "", "", "", cheapest(keep, PR)])
    for name, sizes in veg.items():
        opts = sorted(sizes.values(), key=lambda o: -cnt(o)); pid = 9_000_000 + fnv(name) % 1_000_000
        while pid in ids or pid in opt: pid += 1
        opt[pid] = opts; rows.append([name, 0, pid, len(opts), opts[0][0], sum(map(cnt, opts)), "", "", "", cheapest(opts, PR)])
    green = {n for n in veg}
    for r in rows:                                            # "פיוז טי אפרסק" isn't a fruit
        if r[1] == 0 and r[0] not in green:
            d = produce.dept(r[0], [v for o in opt[r[2]] for v in o[2]]); r[1] = d if d is not None else r[1]
    d_stats = depts.fix(rows, green); d_stats["new_depts"] = cats.fix(rows, opt); d_stats["last"] = lastfix.fix(rows)
    # one name, one product
    by, apart = defaultdict(list), 0
    for r in rows: by[r[0]].append(r)
    for name, same_ in by.items():
        if len(same_) < 2: continue
        same_.sort(key=lambda r: -r[5]); big = same_[0]
        for r in same_[1:]:
            if all(o[1] for o in opt[r[2]]) and not any(o[1] for o in opt[big[2]]) and f"{name} במשקל" not in by: r[0] = f"{name} במשקל"; r[8] = ""; continue
            one = {(o[0], o[1]): o for o in opt[big[2]]}
            own = r[2] >= 8_000_000_000 or big[2] >= 8_000_000_000
            for lab, kg, vs in opt.pop(r[2]):
                if own:                                       # the same words from one chain's text: the same thing only with a size and a price that fit
                    y = one.get((lab, kg))
                    if not SIZED.match(lab) or y and abs(mid(y[2], PR) - mid(vs, PR)) > .35 * max(mid(y[2], PR), mid(vs, PR)): apart += len(vs); continue
                if lab == lab and not kg and not SIZED.match(lab) and "יחידה" in [o[0] for o in opt[big[2]]]: lab = "יחידה"
                one.setdefault((lab, kg), [lab, kg, []])[2].extend(vs)
            opt[big[2]] = sorted(one.values(), key=lambda o: -cnt(o)); big[3] = len(one); big[5] += r[5]; r[2] = None
    rows = [r for r in rows if r[2] is not None and ("סושי" in r[0] or not ownnames.TOBACCO.search(r[0])) and not lastfix.smoke(r[0])]         # nothing for smoking
    for p in set(opt) - {r[2] for r in rows}: opt.pop(p)
    rows.sort(key=lambda r: -r[5])
    return rows, opt, {"by_barcode": len(use), "new_products": len(groups), "old_products": len(old), "joined": joined, "greens": len(veg), "greens_ids": len(taken), "hidden": hidden, "cleaned": cleaned, "apart": apart, **d_stats}


def search_files(rows):
    q = defaultdict(dict)
    for r in rows:
        for w in words(r[0] + " " + (r[8] if len(r) > 8 else "") + (" " + re.sub(" ו", " ", cats.NAMES[r[1] - cats.FIRST]) if r[1] >= cats.FIRST else "")): q[fnv(w[:2]) % 512][r[2]] = r
    return {n: list(q[n].values()) if n in q else [] for n in range(512)}
