"""What a branch sold is not forgotten because of one night's file (Tal, 27 Dec: "better shown as sold than shown as missing").

The chains' files are not perfect: a branch may publish nothing one night, or half a list. So tonight's prices are filled from
the previous update (prices2/b), before the products are built:
  · a branch with no file tonight — keeps its whole previous list, up to 3 days;
  · a product that left a branch's list — stays with its last price for 7 days (14 when half the list went at once), unless the branch now sells the very same
    product (name, brand, size) under another barcode: then the live price is the right one.
  · one steady line (Tal, 27 Dec: "a change that drastic is probably a fault"): a price that doubled or halved overnight, or a
    branch where a fifth of the prices moved by 10%+ at once, waits: yesterday's price stays until a second day says the same.
What a branch usually sells = the middle of its last 14 real lists (prices2/usual.json), so a slow leak is noticed too. Everything
unusual goes to prices2/alerts.txt, and the workflow opens an issue (e-mail) from it.
A branch that left the branch list (closed) is not brought back. When each kept price was last really seen: prices2/kept.json
{date: {"chain|id": [barcodes]}}. Nothing here may stop the prices: an error = tonight's files as they are."""
import datetime, glob, json
from collections import defaultdict

ITEM_DAYS, CUT_DAYS, BRANCH_DAYS, SHRANK, GREW = 7, 14, 3, 0.6, 1.8     # 7: in the last month about a third of what vanished was back within a week
JUMP, MOVED, SHARE = 2, 0.10, 0.20

def _load(path):
    try: return json.load(open(path, encoding="utf-8"))
    except FileNotFoundError: return {}

def middle(v): v = sorted(v); return v[len(v) // 2]


def previous(folder):
    """{(chain, id): {variant: (price, raw name)}} of the last update"""
    st = [(x["chain"], int(x["id"])) for x in json.load(open(f"{folder}/s.json", encoding="utf-8"))["s"]]
    out = defaultdict(dict)
    for f in glob.glob(f"{folder}/b/*.json"):
        for v, (raw, groups) in json.load(open(f, encoding="utf-8"))["p"].items():
            for g in groups:
                i = 0
                for j, d in enumerate(g[1:]):
                    i = i + d if j else d
                    out[st[i]][v] = (g[0] / 100, raw)
    return out


def fill(PR, VN, sidx, same, allowed, folder="prices2", today=None):
    """adds the kept prices to PR / VN. sidx {(chain, id): index}, same(variant) -> what makes two barcodes the same product,
    allowed(variant, raw name, price) -> may it be in the app at all (tonight's rules). Returns (files to save, stats, alerts)."""
    today = today or datetime.date.today()
    prev = previous(folder)
    try: prev_day = datetime.date.fromisoformat(json.load(open(f"{folder}/v.json", encoding="utf-8"))["v"][:10])
    except Exception: prev_day = today - datetime.timedelta(days=1)
    seen = {(k, v): datetime.date.fromisoformat(d) for d, m in _load(f"{folder}/kept.json").items() for k, vs in m.items() for v in vs}
    live = defaultdict(set)
    for v, m in PR.items():
        for i in m: live[i].add(v)
    usual, held = _load(f"{folder}/usual.json"), _load(f"{folder}/held.json")
    kept, stats = defaultdict(lambda: defaultdict(list)), {"items": 0, "branches": 0, "expired": 0, "replaced": 0, "held": 0, "accepted": 0}
    alerts, new, hold = [], [], defaultdict(dict)
    day = today.isoformat()
    for key, i in sidx.items():
        k, was, now = f"{key[0]}|{key[1]}", prev.get(key, {}), live.get(i, set())
        hist = [x for x in usual.get(k, []) if x[0] != day]
        really = sum((k, v) not in seen for v in was)            # kept ones don't count: only what was in the last real list
        base = middle([n for _, n in hist]) if hist else really
        whole = base >= 200 and len(now) < SHRANK * base
        if now and not whole: usual[k] = (hist + [[day, len(now)]])[-14:]      # a cut list doesn't become the usual one ...
        elif now:
            low = [x for x in usual.get(k + "#", []) if x[0] != day] + [[day, len(now)]]
            if len(low) >= CUT_DAYS: usual[k] = low[-14:]; usual.pop(k + "#", None)      # ... unless it stays so for two weeks
            else: usual[k + "#"] = low
        if now and not whole: usual.pop(k + "#", None)
        if not was: continue
        if not now and base: stats["branches"] += 1; alerts.append(f"{k}: אין קובץ (בדרך כלל {base:,} מוצרים)")
        elif whole: stats["branches"] += 1; alerts.append(f"{k}: רק {len(now):,} מוצרים (בדרך כלל {base:,})")
        elif base >= 200 and len(now) > GREW * base: alerts.append(f"{k}: קפץ ל-{len(now):,} מוצרים (בדרך כלל {base:,})")
        # prices that jumped
        both = [v for v in now if v in was and (k, v) not in seen]
        moved = sum(abs(PR[v][i] / was[v][0] - 1) > MOVED for v in both)
        mass = len(both) >= 200 and moved >= SHARE * len(both)
        if mass: alerts.append(f"{k}: {moved:,} מחירים מתוך {len(both):,} השתנו בבת אחת")
        for v in both:
            p, q = PR[v][i], was[v][0]; r = p / q
            if not (r >= JUMP or r <= 1 / JUMP or (mass and abs(r - 1) > MOVED)): continue
            h = held.get(k, {}).get(v)
            if h and h[1] != day and abs(p / h[0] - 1) <= MOVED: stats["accepted"] += 1; continue      # a second day says the same
            hold[k][v] = [p, h[1] if h and abs(p / h[0] - 1) <= MOVED else day]; PR[v][i] = q; stats["held"] += 1
        # what is missing
        have = {same(v) for v in now} - {None}
        for v, (p, raw) in was.items():
            if v in now: continue
            last = seen.get((k, v), prev_day); age = (today - last).days
            if age > (BRANCH_DAYS if not now else CUT_DAYS if whole else ITEM_DAYS): stats["expired"] += 1; continue
            if same(v) in have: stats["replaced"] += 1; continue
            if not allowed(v, raw, p): continue
            new.append((v, i, p, raw)); kept[last.isoformat()][k].append(v); stats["items"] += 1
    for v, i, p, raw in new: PR[v][i] = p; VN[v][raw] += 1
    stats["alerts"] = len(alerts)
    return {"kept": {d: dict(m) for d, m in kept.items()}, "held": hold, "usual": usual}, stats, alerts


def save(files, alerts, folder="prices2"):
    for n, d in files.items(): json.dump(d, open(f"{folder}/{n}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(f"{folder}/alerts.txt", "w", encoding="utf-8").write("\n".join(alerts))
