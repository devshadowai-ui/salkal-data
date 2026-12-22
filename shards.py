"""
Fast comparison files, made from the city files (prices/c/*.json) right after prices.py writes them.
Nothing new is computed here: the same prices, only cut differently, so the app downloads just the
products that are on the list instead of every product of every branch.

  prices/s.json        all branches in one short list (no prices): where each one is, + "f" its city file,
                       "gn" how many price names it has and "b" whether it sells bread (the app's isStore check)
  prices/k/<n>.json    n = fnv(name) % 1024: for each price name in that bucket, {branch number in s.json: price}

Both carry "v" = prices/index.json "updated"; the app uses them only when all three agree, else the city files.
"""
import json, os

BUCKETS = 1024
FIELDS = ("chain", "name", "addr", "lat", "lon", "approx", "id", "kept", "ks")


def fnv(s):   # the same as fnvHex() in the app
    h = 0x811c9dc5
    for ch in s:
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xffffffff
    return h


def build(base="prices"):
    idx = json.load(open(f"{base}/index.json", encoding="utf-8"))
    tag = idx["updated"]
    stores, buckets = [], [dict() for _ in range(BUCKETS)]
    for c in idx["cities"]:
        d = json.load(open(f"{base}/c/{c['file']}.json", encoding="utf-8"))
        for s in d["stores"]:
            i = len(stores)
            g = s.get("g") or {}
            e = {k: s[k] for k in FIELDS if k in s}
            e["f"] = c["file"]
            e["gn"] = len(g)
            if g.get("לחם") is not None: e["b"] = 1
            stores.append(e)
            for k, v in g.items():
                if v is None: continue
                buckets[fnv(k) % BUCKETS].setdefault(k, {})[str(i)] = v
    with open(f"{base}/s.json", "w", encoding="utf-8") as f:
        json.dump({"v": tag, "n": BUCKETS, "s": stores}, f, ensure_ascii=False, separators=(",", ":"))
    os.makedirs(f"{base}/k", exist_ok=True)
    for f in os.listdir(f"{base}/k"): os.remove(os.path.join(f"{base}/k", f))
    size = 0
    for n, b in enumerate(buckets):
        body = json.dumps({"v": tag, "k": b}, ensure_ascii=False, separators=(",", ":"))
        size += len(body.encode())
        with open(f"{base}/k/{n}.json", "w", encoding="utf-8") as f: f.write(body)
    return len(stores), size


if __name__ == "__main__":
    n, size = build()
    print(f"⚡ קבצי השוואה מהירה: {n} סניפים, {BUCKETS} קבצים, {size / 1e6:.1f}MB")
