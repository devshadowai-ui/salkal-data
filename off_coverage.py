"""How many of our products have a photo in Open Food Facts (free, CC BY-SA, credit: "(c) Open Food Facts contributors").
Reads the OFF products export as it downloads (no need to keep the 1 GB file), matches it to our barcodes
(prices/bc/*.json) and writes:
  off-coverage.txt          — the numbers, in Hebrew
  prices/off-images.json    — {barcode: small front photo path on images.openfoodfacts.org} for the barcodes it found
"""
import csv, glob, gzip, io, json, sys, time, urllib.request
from collections import Counter, defaultdict

URL = "https://static.openfoodfacts.org/data/en.openfoodfacts.org.products.csv.gz"
t0 = time.time()
ours, kind = set(), {}
for f in glob.glob("prices/bc/*.json"):
    for code, (name, typ) in json.load(open(f, encoding="utf-8")).items():
        c = code.lstrip("0"); ours.add(c); kind[c] = typ or ""
print("our barcodes:", len(ours), flush=True)

csv.field_size_limit(10 ** 9)
req = urllib.request.Request(URL, headers={"User-Agent": "SalKal coverage check - contact via github.com/devshadowai-ui"})
found, photo, rows = {}, {}, 0
with urllib.request.urlopen(req, timeout=120) as resp:
    text = io.TextIOWrapper(gzip.GzipFile(fileobj=resp), encoding="utf-8", errors="replace", newline="")
    rd = csv.reader(text, delimiter="\t")
    head = next(rd); ix = {h: i for i, h in enumerate(head)}
    ic, iimg, ismall = ix["code"], ix.get("image_url"), ix.get("image_small_url")
    for r in rd:
        rows += 1
        if rows % 500000 == 0: print(f"  {rows:,} rows, {len(found):,} matched, {time.time() - t0:.0f}s", flush=True)
        if len(r) <= ic: continue
        c = r[ic].lstrip("0")
        if c not in ours: continue
        found[c] = 1
        small = r[ismall] if ismall is not None and len(r) > ismall else ""
        big = r[iimg] if iimg is not None and len(r) > iimg else ""
        if small or big: photo[c] = (small or big).replace("https://images.openfoodfacts.org/images/products/", "")

il = {c for c in ours if c.startswith("729")}
types_all = Counter(kind[c] for c in ours if kind[c])
types_ok = {t for t in types_all if any(kind[c] == t for c in photo)}
miss = Counter({t: n for t, n in types_all.items() if t not in types_ok})
pct = lambda a, b: f"{a / b * 100:.1f}%" if b else "0%"
lines = [
    f"Open Food Facts מול המאגר שלנו · {time.strftime('%Y-%m-%d %H:%M')} UTC",
    f"שורות שנקראו מ-OFF: {rows:,} ({time.time() - t0:.0f} שניות)",
    "",
    f"📦 ברקודים אצלנו: {len(ours):,}",
    f"🔎 נמצאים ב-OFF: {len(found):,} ({pct(len(found), len(ours))})",
    f"🖼️ עם תמונה: {len(photo):,} ({pct(len(photo), len(ours))})",
    "",
    f"🇮🇱 ברקודים ישראליים (729): {len(il):,}",
    f"   נמצאים ב-OFF: {len(found.keys() & il):,} ({pct(len(found.keys() & il), len(il))})",
    f"   עם תמונה: {len(photo.keys() & il):,} ({pct(len(photo.keys() & il), len(il))})",
    "",
    f"🏷️ סוגי מוצרים פשוטים (חלב, במבה...): {len(types_all):,}",
    f"   לפחות מוצר אחד עם תמונה: {len(types_ok):,} ({pct(len(types_ok), len(types_all))})",
    "",
    "סוגים בלי אף תמונה (הכי הרבה ברקודים קודם):",
] + [f"   {t}: {n} ברקודים" for t, n in miss.most_common(40)]
open("off-coverage.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
json.dump(photo, open("prices/off-images.json", "w", encoding="utf-8"), separators=(",", ":"))
print("\n".join(lines))
