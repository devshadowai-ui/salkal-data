"""Names by barcode (Tal, 25 Dec 2026). names2/barcodes.json: barcode -> [name, brand, size, English, 1 = written by hand].

A name there was worked out from ALL the chains' wordings of the same barcode. Such a barcode leaves the product it was under
until now and goes to its exact product: one product = one name + one brand, its sizes are the options. A barcode that isn't in the
file keeps the name it has. Nothing here touches prices.
Also writes the search files: prices2/q/<n>.json = the products by the first two letters of each of their words (n = fnv % 512),
so the app loads only what a search needs."""
import json, re
from collections import Counter, defaultdict

SIZED = re.compile(r"^\d|^לק\"ג$")


def fnv(s):
    h = 0x811c9dc5
    for b in s.encode("utf-8"):
        h ^= b; h = (h * 0x01000193) & 0xffffffff
    return h


def low(vids, PR):
    """"from": what at least a tenth of the branches ask, in agorot — not one odd branch"""
    p = sorted(x for v in vids for x in PR[v].values())
    return round(p[len(p) // 10] * 100) if p else 0


def cheapest(opts, PR):
    return min((x for x in (low(o[2], PR) for o in opts) if x), default=0)


def words(t):                       # exactly as the app cuts them (n2Norm in app.js)
    t = re.sub(r"[-–_\"'׳״`]", " ", t).lower()
    return re.sub(r"\s+", " ", re.sub(r"[’”]", "", t)).strip().replace("יי", "י").replace("וו", "ו").split()


def apply(items, PR, weighed, dept_of, NB):
    """items: [name, dept, [[label, kg, [barcodes]], ...], id, branches] -> (search rows, {id: options}, numbers)"""
    use = {v for v in NB if PR.get(v) and v not in weighed}
    was, old, rows, opt = {}, {}, [], {}
    for name, dept, opts, pid, _ in items:
        keep = []
        for lab, kg, vids in opts:
            for v in vids:
                if v in use: was[v] = dept
            rest = [v for v in vids if v not in use]
            if rest: keep.append([lab, kg, rest])
        if keep: old[pid] = [name, dept, keep]
    groups, full = defaultdict(list), {}
    for v in use:
        t, b = NB[v][:2]; full[v] = t if f" {b} " in f" {t} " else f"{t} {b}"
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
        plain = " ".join(f" {name} ".replace(f" {brand} ", " ", 1).split()) if name != brand else name
        rows.append([name, d.most_common(1)[0][0] if d else -1, pid, len(opts), opts[0][0] if SIZED.match(opts[0][0]) else "", sum(map(cnt, opts)),
                     "", brand, "" if plain == title else title, cheapest(opts, PR)])
    for pid, (name, dept, keep) in old.items():
        keep.sort(key=lambda o: -cnt(o)); opt[pid] = keep
        first = keep[0][0] if keep[0][1] or SIZED.match(keep[0][0]) else ""
        rows.append([name, dept, pid, len(keep), first, sum(map(cnt, keep)), "", "", "", cheapest(keep, PR)])
    rows.sort(key=lambda r: -r[5])
    return rows, opt, {"by_barcode": len(use), "new_products": len(groups), "old_products": len(old), "joined": joined}


def search_files(rows):
    q = defaultdict(dict)
    for r in rows:
        for w in words(r[0] + " " + (r[8] if len(r) > 8 else "")): q[fnv(w[:2]) % 512][r[2]] = r
    return {n: list(q[n].values()) if n in q else [] for n in range(512)}
