#!/usr/bin/env python3
"""
Sal Kal: a one-off look at the chains' own websites, to see where each one shows its branches' opening hours.
It opens each chain's site in a real (headless) browser, follows its "branches" links, and keeps:
  - the page text and HTML of every branch page it visited
  - every JSON answer the page loaded in the background (that's usually where the branch list lives)
Nothing is parsed yet: the result is an archive to read, so a proper reader can be written per chain.
Polite: it obeys robots.txt, waits between pages and visits at most a handful of pages per site.
"""
import json, os, re, sys, time, urllib.parse, urllib.request, urllib.robotparser
from playwright.sync_api import sync_playwright

# our chains (by number of branches in our data) -> their likely website addresses; the first that answers is used
SITES = {
    "שופרסל": ["shufersal.co.il"],
    "סופר ספיר": ["super-sapir.co.il", "supersapir.co.il"],
    "נתיב החסד": ["nativ-hahesed.co.il", "netivhahesed.co.il", "netiv-hachesed.co.il"],
    "רמי לוי": ["rami-levy.co.il"],
    "קינג סטור": ["kingstore.co.il"],
    "סיטי מרקט": ["citymarket.co.il", "city-market.co.il", "citymarket-shops.co.il"],
    "מעיין 2000": ["maayan2000.co.il", "maayan-2000.co.il"],
    "זול ובגדול": ["zolvebegadol.co.il", "zol-vebegadol.co.il", "zolvbegadol.co.il"],
    "ויקטורי": ["victory.co.il", "victoryonline.co.il"],
    "שפע ברכת השם": ["shefa-birkat-hashem.co.il", "shefabirkathashem.co.il", "shefa.co.il"],
    "אושר עד": ["osherad.co.il", "osher-ad.co.il"],
    "מחסני השוק": ["mck.co.il", "mahsaneyhashuk.co.il", "mahsanei-hashuk.co.il"],
    "שוק העיר": ["shukhair.co.il", "shuk-hair.co.il", "shukhaeer.co.il"],
    "סופר ברקת": ["superbareket.co.il", "super-bareket.co.il", "bareket.co.il"],
    "חצי חינם": ["hazi-hinam.co.il", "shop.hazi-hinam.co.il"],
    "פרשמרקט": ["freshmarket.co.il"],
    "קרפור": ["carrefour.co.il"],
    "סופר יודה": ["superyuda.co.il", "super-yuda.co.il"],
}
LINK = re.compile(r"סניפ|איתור|branch|store|locat|shops?\b|outlet", re.I)
GUESS = ["/branches", "/stores", "/he/branches", "/he/stores", "/store-locator", "/סניפים", "/our-branches", "/branch"]
TIME = re.compile(r"\b([01]?\d|2[0-3])[:.][0-5]\d\b")
DAYS = re.compile(r"ראשון|שני|שלישי|רביעי|חמישי|שישי|מוצ\"?ש|מוצאי שבת|ימים?\s?[א-ו]['׳]|[א-ו]['׳]\s?-\s?[א-ו]['׳]|sunday|friday", re.I)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36 salkal-hours-probe"
OUT = os.environ.get("PROBE_OUT", "probe")
BASES = json.loads(os.environ["PROBE_BASES"]) if os.environ.get("PROBE_BASES") else None   # for a local test only
MAX_PAGES = 7

def score(text):
    return len(TIME.findall(text)) + 3 * len(DAYS.findall(text))

def robots_for(base):
    rp = urllib.robotparser.RobotFileParser()
    try:
        req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            rp.parse(r.read().decode("utf-8", "replace").splitlines())
    except Exception:
        rp.parse([])          # no robots.txt (or it didn't answer): nothing is forbidden
    return rp

def safe(s):
    return re.sub(r"[^\w\u0590-\u05ff.-]+", "_", s)[:80] or "page"

def probe(ctx, chain, bases, log):
    folder = os.path.join(OUT, safe(chain)); os.makedirs(folder, exist_ok=True)
    res = {"chain": chain, "site": None, "pages": [], "json": 0, "best": None, "note": ""}
    page = ctx.new_page(); jsons = []
    def on_resp(r):
        try:
            ct = r.headers.get("content-type", "")
            if ("json" in ct or r.request.resource_type in ("xhr", "fetch")) and len(jsons) < 60:
                body = r.text()
                if 20 < len(body) < 3_000_000:
                    jsons.append((r.url, body))
        except Exception:
            pass
    page.on("response", on_resp)
    base = None
    for b in bases:
        try:
            page.goto(b, wait_until="domcontentloaded", timeout=30000); page.wait_for_timeout(3500)
            base = b; break
        except Exception as e:
            log.append(f"{chain}: {b} did not open ({type(e).__name__})")
    if not base:
        res["note"] = "the site did not open (wrong address, or it blocks visitors from outside Israel)"
        page.close(); return res
    res["site"] = page.url
    origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(page.url))
    rp = robots_for(origin)
    links = page.eval_on_selector_all("a[href]", "as => as.map(a => [a.href, (a.innerText || a.title || '').trim().slice(0, 60)])")
    cands, seen = [], set()
    for href, txt in links:
        u = href.split("#")[0]
        if u.startswith(origin) and (LINK.search(urllib.parse.unquote(u)) or LINK.search(txt)) and u not in seen:
            seen.add(u); cands.append(u)
    cands += [origin + g for g in GUESS if origin + g not in seen]
    pages = [page.url] + cands
    visited = 0
    for u in pages:
        if visited >= MAX_PAGES:
            break
        if not rp.can_fetch(UA, u) and not rp.can_fetch("*", u):
            log.append(f"{chain}: robots.txt asks not to visit {u}, skipped"); continue
        try:
            if u != page.url:
                time.sleep(2)
                r = page.goto(u, wait_until="domcontentloaded", timeout=30000)
                if r and r.status >= 400:
                    continue
                page.wait_for_timeout(3500)
            # some branch lists load as you scroll
            for _ in range(3):
                page.mouse.wheel(0, 4000); page.wait_for_timeout(600)
            text, html = page.inner_text("body"), page.content()
        except Exception as e:
            log.append(f"{chain}: {u} failed ({type(e).__name__})"); continue
        visited += 1
        n = len(res["pages"]) + 1
        open(os.path.join(folder, f"page{n}.txt"), "w", encoding="utf-8").write(page.url + "\n\n" + text)
        open(os.path.join(folder, f"page{n}.html"), "w", encoding="utf-8").write(html)
        sc = score(text)
        res["pages"].append({"n": n, "url": page.url, "score": sc, "chars": len(text)})
    for i, (u, body) in enumerate(jsons, 1):
        sc = score(body)
        open(os.path.join(folder, f"json{i}.txt"), "w", encoding="utf-8").write(u + "\n\n" + body)
        res["json"] += 1
        if sc and (not res["best"] or sc > res["best"]["score"]):
            res["best"] = {"what": f"json{i}", "url": u, "score": sc}
    for p in res["pages"]:
        if p["score"] and (not res["best"] or p["score"] > res["best"]["score"]):
            res["best"] = {"what": f"page{p['n']}", "url": p["url"], "score": p["score"]}
    if not res["best"]:
        res["note"] = "no opening hours seen on the pages visited"
    page.close()
    return res

def main():
    os.makedirs(OUT, exist_ok=True)
    log, results = [], []
    with sync_playwright() as pw:
        # a fresh browser for every chain: one site that crashes it can't take the others down with it
        for chain, doms in SITES.items():
            bases = BASES.get(chain, []) if BASES else [f"https://www.{d}" for d in doms] + [f"https://{d}" for d in doms]
            if not bases:
                continue
            print("…", chain, flush=True)
            br = None
            try:
                br = pw.chromium.launch(args=["--disable-dev-shm-usage"])
                ctx = br.new_context(user_agent=UA, locale="he-IL", viewport={"width": 1280, "height": 900})
                results.append(probe(ctx, chain, bases, log))
            except Exception as e:
                results.append({"chain": chain, "site": None, "pages": [], "json": 0, "best": None, "note": f"error: {str(e)[:160]}"})
            finally:
                try:
                    br and br.close()
                except Exception:
                    pass
    json.dump(results, open(os.path.join(OUT, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(OUT, "log.txt"), "w", encoding="utf-8").write("\n".join(log))
    lines = ["# Sal Kal · where the chains show opening hours", "",
             "| Chain | Site | Pages | Background data | Hours seen in | Note |", "|---|---|---:|---:|---|---|"]
    for r in results:
        b = r["best"]
        lines.append(f"| {r['chain']} | {r['site'] or '—'} | {len(r['pages'])} | {r['json']} | {(b['what'] + ' (' + str(b['score']) + ')') if b else '—'} | {r['note']} |")
    found = sum(1 for r in results if r["best"])
    lines += ["", f"**Hours seen on {found} of {len(results)} chain sites.** Download the `hours-probe` archive below and send it."]
    rep = "\n".join(lines); print(rep)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(rep + "\n")

if __name__ == "__main__":
    main()
