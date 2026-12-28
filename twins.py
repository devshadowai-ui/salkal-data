"""A product with no size beside the very same product with one ("טונה בשמן רביעייה · סטארקיסט" next to "… 4×160 גרם") — Tal, 28 Dec 2026.
1. names2/sizes.json: {barcode: size}, read one by one from what the chains wrote ("4*140 גר'", "80 גרם").
2. The rest joins the sized one only on proof: same name, same brand, food, and in 30+ branches that sell both, the same price in 90% of them
   (one price group of the maker). A close price alone proves nothing: most of these turned out to be another size.
What neither says stays as it is.
0. A pack of four written with the size of one ("רביעייה · 120 גרם") says so: "4×120 גרם" — when a chain wrote "4*120" / "120*4", or it is tuna (a can is 60–200 g)."""
import json, os, re
from collections import Counter, defaultdict
from onesize import fnv, SIZED

HERE = os.path.dirname(os.path.abspath(__file__))
SAID = re.compile(r"\d\s*[*xX×]\s*\d|\d\s*(?:גרם|גר|ג|ק\"?ג|מ\"?ל|ליטר|ל|יח)(?![א-ת])")


PACK = {"זוג": 2, "שלישייה": 3, "רביעייה": 4, "חמישייה": 5, "שישייה": 6, "שמינייה": 8, "עשירייה": 10}
ONE = re.compile(r"^([\d.]+) (גרם|מ\"ל|ליטר)$")
MANY = re.compile(r"(?<![\d.,])(\d+(?:\.\d+)?)\s*(?:גרם|גר'?|ג'?|מ\"?ל|מ|ליטר|ל'?)?\s*[*xX×]\s*(\d+(?:\.\d+)?)(?![\d.])")


def many(name, lab, words):
    n = next((PACK[w] for w in name.split() if w in PACK), 0); m = ONE.match(lab or "")
    if not n or not m: return lab
    x = float(m[1]); k = 1 if m[2] != "ליטר" else 1000
    said = any({float(a), float(b)} in ({float(n), x}, {float(n), x * k}) for t in words for a, b in MANY.findall(t.replace("''", '"')))
    return f"{n}×{lab}" if said or "טונה" in name and m[2] == "גרם" and 60 <= x <= 200 else lab


def apply(rows, options, PR, wordings, cheapest, sizes=None):
    if sizes is None: sizes = json.load(open(os.path.join(HERE, "names2/sizes.json"), encoding="utf-8"))
    st, ids = Counter(), {r[2] for r in rows}; row = {r[2]: r for r in rows}
    at = {v: r[2] for r in rows for o in options[r[2]] for v in o[2]}
    group = defaultdict(list)
    for r in rows: group[(r[0], r[7] if len(r) > 7 else "")].append(r)
    mid = lambda vs: (lambda p: p[len(p) // 2] if p else 0)(sorted(x for v in vs for x in PR.get(v, {}).values()))
    vids = lambda r: options[r[2]][0][2]

    def tidy(r):                                          # after a barcode came or went
        r[5] = len(set().union(*[PR.get(v, {}).keys() for v in vids(r)]))
        if len(r) > 9: r[9] = cheapest(options[r[2]], PR)

    def leave(v):
        a = row[at[v]]; vids(a).remove(v)
        if not vids(a): options.pop(a[2]); row.pop(a[2]); group[(a[0], a[7] if len(a) > 7 else "")].remove(a); return
        tidy(a)

    def join(v, b): leave(v); vids(b).append(v); at[v] = b[2]; tidy(b)

    for r in list(row.values()):
        if options[r[2]][0][1] or not r[4]: continue
        lab = many(r[0], r[4], [t for v in vids(r) for t in wordings(v)])
        if lab == r[4]: continue
        same = next((b for b in group[(r[0], r[7])] if b[4] == lab), None)
        if same:
            for v in list(vids(r)): join(v, same)
            st["pack_joined"] += 1
        else: r[4] = options[r[2]][0][0] = lab; st["pack"] += 1

    for v, lab in sizes.items():
        a = row.get(at.get(v))
        if a is None or options[a[2]][0][1] or a[4] == lab: continue
        same = next((b for b in group[(a[0], a[7])] if b[4] == lab), None)
        if same:
            if .66 <= (mid([v]) or 1) / (mid(vids(same)) or 1) <= 1.5: join(v, same); st["size_joined"] += 1
            else: st["size_price"] += 1
        elif len(vids(a)) == 1: a[4] = options[a[2]][0][0] = lab; st["size_said"] += 1
        else:
            q = 15_000_000_000 + fnv(f"{a[0]}|{a[7]}|{lab}")
            while q in ids: q += 1
            ids.add(q); leave(v); b = list(a); b[2], b[4] = q, lab; options[q] = [[lab, 0, [v]]]; row[q] = b; at[v] = q; group[(a[0], a[7])].append(b); tidy(b); st["size_new"] += 1

    shown = []
    for k, g in list(group.items()):
        for a in [x for x in g if not x[4]]:
            if not 1 <= a[1] <= 11 or options[a[2]][0][1]: continue
            for v in list(vids(a)):
                if v.startswith("n:") or any(SAID.search(t) for t in wordings(v)) or wordings(v) and re.search(r"(?:^| )(?:עם|בטעם|בט|טעם|ו|של)\s*$", wordings(v)[0]): continue      # a name cut right before the flavour
                fit = []
                for b in g:
                    if b is a or not SIZED.match(b[4]) or options[b[2]][0][1]: continue
                    for w in vids(b):
                        both = PR.get(v, {}).keys() & PR.get(w, {}).keys()
                        if len(both) >= 30 and sum(PR[v][i] == PR[w][i] for i in both) >= .9 * len(both): fit.append(b); shown.append((k[0], b[4], len(both), v)); break
                if len(fit) == 1: join(v, fit[0]); st["proved"] += 1
    out = [r for r in rows if r[2] in row]; seen = {r[2] for r in out}; out += [r for p, r in row.items() if p not in seen]
    out.sort(key=lambda r: -r[5]); return out, options, dict(st), shown
