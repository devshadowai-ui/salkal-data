"""Which of our barcodes have a photo in the Open Food Facts family (official nightly exports, https://world.openfoodfacts.org/data).
Photos: CC BY-SA, by the people who took them — the credit must be shown in the app. Only an exact barcode counts.
Writes pics/off.json {barcode: photo address} and pics/report.txt. Downloads no photos."""
import csv, glob, gzip, io, json, os, sys, urllib.request

csv.field_size_limit(10 ** 9)
SRC = [("food", "https://static.openfoodfacts.org/data/en.openfoodfacts.org.products.csv.gz"),
       ("beauty", "https://static.openbeautyfacts.org/data/en.openbeautyfacts.org.products.csv.gz"),
       ("products", "https://static.openproductsfacts.org/data/en.openproductsfacts.org.products.csv.gz"),
       ("pets", "https://static.openpetfoodfacts.org/data/en.openpetfoodfacts.org.products.csv.gz")]
UA = {"User-Agent": "SalKal/1.0 (shopping list app, Israel)"}
norm = lambda c: str(c).strip().lstrip("0")


def ours(root):
    rows, codes = {}, {}
    for f in glob.glob(root + "/q/*.json"):
        for r in json.load(open(f, encoding="utf8"))["p"]: rows[r[2]] = r
    for f in glob.glob(root + "/o/*.json"):
        for pid, opts in json.load(open(f, encoding="utf8"))["p"].items():
            for o in opts:
                for v in o[2]:
                    v = str(v)
                    if v.isdigit() and len(norm(v)) >= 7 and not v.startswith("2"): codes.setdefault(norm(v), []).append(int(pid))   # 2… = numbers a store gives itself
    return rows, codes


def read(name, url, codes, found):
    n = hit = 0
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        t = io.TextIOWrapper(gzip.GzipFile(fileobj=r), encoding="utf8", errors="replace", newline="")
        for row in csv.DictReader(t, delimiter="\t", quoting=csv.QUOTE_NONE):
            n += 1; c = norm(row.get("code") or "")
            if c not in codes: continue
            hit += 1; u = row.get("image_url") or ""
            if u.startswith("https://images.") and c not in found: found[c] = u
    return n, hit


def report(rows, codes, found, log):
    pids = {p for c in found for p in codes[c] if p in rows}; order = sorted(rows.values(), key=lambda r: -(r[5] or 0)); T = sum(r[5] or 0 for r in order) or 1
    out = log + [f"barcodes with a photo: {len(found)} of {len(codes)}", f"products with a photo: {len(pids)} of {len(rows)}", f"by shelf: {100 * sum(rows[p][5] or 0 for p in pids) / T:.1f}%"]
    for k in (300, 1000, 3000, 5000, 10000): out.append(f"top {k}: {100 * sum(r[2] in pids for r in order[:k]) / min(k, len(order)):.0f}%")
    dep = {}
    for r in order[:10000]: d = dep.setdefault(r[1], [0, 0]); d[0] += 1; d[1] += r[2] in pids
    out += [f"dept {d}: {b} of {a} ({100 * b / a:.0f}%)" for d, (a, b) in sorted(dep.items())]
    return out


def main(root="prices2", src=SRC):
    rows, codes = ours(root); found, log = {}, []
    for name, url in src:
        try: n, hit = read(name, url, codes, found); log.append(f"{name}: {n} products read, {hit} are ours")
        except Exception as e: log.append(f"{name}: failed ({type(e).__name__}: {str(e)[:120]})")
        print(log[-1], flush=True)
    out = report(rows, codes, found, log); print("\n".join(out))
    if not found: sys.exit("nothing found")                  # never write an empty file over a good one
    os.makedirs("pics", exist_ok=True)
    json.dump(dict(sorted(found.items())), open("pics/off.json", "w", encoding="utf8"), separators=(",", ":"))
    open("pics/report.txt", "w", encoding="utf8").write("\n".join(out) + "\n")


if __name__ == "__main__": main()
