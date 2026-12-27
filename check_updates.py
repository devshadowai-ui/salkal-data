"""One-time look at the chains' update files, on the Israeli server. Prints a table; writes nothing to the repository."""
import collections, glob, gzip, io, os, re, shutil, subprocess, sys, tempfile, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import extras

RUN = extras.RUNNER.replace('(("PRICE" in t or "PROMO" in t) and "FULL" in t)', '(("PRICE" in t or "PROMO" in t) and "FULL" not in t)').replace('"STORE" in t or ', "")
assert "not in t" in RUN and '"STORE" in t' not in RUN


def body(path):
    b = open(path, "rb").read()
    if b[:2] == b"\x1f\x8b": b = gzip.decompress(b)
    elif b[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(b)); b = z.read(z.namelist()[0])
    return b.decode("utf-16", "replace") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("utf-8", "replace")


def one(key):
    t0 = time.time(); stage = os.path.abspath(f"upd/{key}"); tmp = tempfile.mkdtemp(prefix="sk", dir="/tmp"); out = []
    env = dict(os.environ, SALKAL_KEYS=key, SALKAL_WHEN="today", STORAGE_PATH=stage, OUTPUT_MODE="disk", ENABLED_FILE_TYPES="PRICE_FILE,PROMO_FILE", NUMBER_OF_PROCESSES="2", TMPDIR=tmp)
    try: subprocess.run([sys.executable, "-c", RUN], env=env, capture_output=True, text=True, timeout=480); cut = ""
    except subprocess.TimeoutExpired: cut = " (stopped after 8 min)"
    shutil.rmtree(tmp, ignore_errors=True)
    files = [f for f in glob.glob(stage + "/**/*", recursive=True) if os.path.isfile(f)]
    for kind in ("price", "promo"):
        fs = [f for f in files if os.path.basename(f).lower().startswith(kind) and "full" not in os.path.basename(f).lower()]
        hours, stores, items, status = collections.Counter(), set(), [], collections.Counter(); sample = ""
        for f in fs:
            b = os.path.basename(f); toks = re.split(r"[-_.]", b)
            m = re.search(r"20\d{6}[-_]?(\d{2})\d{2}", b); hours[m.group(1) if m else "?"] += 1
            di = next((i for i, t in enumerate(toks) if t.isdigit() and len(t) >= 8 and t.startswith("20")), None)
            if di: stores.add(toks[di - 1])
        for f in fs[:: max(1, len(fs) // 60)]:
            try: x = body(f)
            except Exception as e: status[f"unreadable {type(e).__name__}"] += 1; continue
            items.append(len(re.findall(r"<(?:Item|Product|Promotion|Sale)>|<(?:Item|Promotion) ", x, re.I)))
            status.update(re.findall(r"<ItemStatus>\s*([^<]*)", x, re.I))
            if not sample: sample = " ".join(x.split())[:700]
        out.append(f"{key} {kind}: files {len(fs)} · branches {len(stores)} · products per file {sorted(items)[len(items) // 2] if items else 0} (max {max(items, default=0)}) · by hour {dict(sorted(hours.items()))} · status {dict(status.most_common(6))}")
        if fs: out += [f"   name: {os.path.basename(fs[0])}", f"   {sample}"]
    shutil.rmtree(stage, ignore_errors=True)
    print(f"--- {key} {time.time() - t0:.0f}s{cut}\n" + "\n".join(out), flush=True)


if __name__ == "__main__":
    keys = [k for k in extras.IL_KEYS.split(",") if k != "CARREFOUR"]
    with ThreadPoolExecutor(3) as ex: list(ex.map(one, keys))
