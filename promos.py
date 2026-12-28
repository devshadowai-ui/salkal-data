"""מבצעים לפי סניף (קובצי PromoFull שהרשתות מפרסמות לפי חוק שקיפות המחירים).

רץ אחרי prices.py (צריך את prices/c עם מזהה הסניף ואת prices/bc לשמות המוצרים).
כותב:
  promos/p/<רשת>.json   – כל המבצעים של הרשת פעם אחת: { "p": { מזהה: [תיאור, מבצע, מועדון, עד, מ־, מחלקה, שם מוצר, מספר מוצרים] } }
  promos/s/<סניף>.json  – אילו מבצעים יש בסניף: { "c": <רשת>, "ids": [...] }
  שם הקובץ = FNV-1a של "רשת" / "רשת|מספר סניף" (האפליקציה מחשבת אותו דבר).
מאז 20 בדצמבר כל הקבצים מגיעים מהשרת בישראל (dumps-il); הורדה מחו״ל רק לרשת שחסרה שם.
"""
import glob, html, json, os, re, sys, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests
from collect import get, parse_xml, ci_all, ci_text, CERB, CERB_CHAINS, UA, _tok, classify, tidy, JUNK_RE, DEPTS, CATS, NOT_PRODUCTS

BUDGET = int(os.environ.get("PROMO_BUDGET_SEC", "2100"))   # stop starting new downloads after ~35 minutes
MAX_PER_STORE = 900
PROMO_RE = re.compile(r"PromoFull(\d+)((?:-\d+)+)", re.I)
TODAY = (datetime.now(timezone.utc) + timedelta(hours=2)).date()


def fnv(s):
    h = 0x811c9dc5
    for ch in s:
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xffffffff
    return format(h, "08x")


def file_info(name):
    m = PROMO_RE.search(name)
    if not m: return None
    parts = m.group(2).strip("-").split("-")
    if len(parts) >= 3 and len(parts[-2]) == 8: return int(parts[-3]), parts[-2] + parts[-1]
    if len(parts) >= 2 and len(parts[-1]) >= 12: return int(parts[-2]), parts[-1]
    return None


from extras import id_offset
def latest_by_store(links):
    best = {}
    for u in links:
        inf = file_info(u.split("/")[-1].split("?")[0])
        if inf and id_offset(u): inf = (inf[0] + id_offset(u), inf[1])      # City Market's second list (extras.ID_OFFSET), same as prices.py
        if inf and (inf[0] not in best or inf[1] > best[inf[0]][0]): best[inf[0]] = (inf[1], u)
    return {sid: u for sid, (d, u) in best.items()}


# ---------- where the files are ----------
def shufersal_links():
    links = []
    for page in range(1, 200):
        r = get(f"https://prices.shufersal.co.il/FileObject/UpdateCategory?catID=4&storeId=0&page={page}")   # 4 = PromoFull
        found = re.findall(r'href="(https://[^"]+?\.(?:gz|xml|zip)[^"]*)"', r.text)
        if not found: break
        links += [html.unescape(u) for u in found]
    return links, None


def cerberus_links(user, pw):
    for k in range(4):
        try:
            s = requests.Session(); s.headers["User-Agent"] = UA; s.verify = False
            t = _tok(s.get(CERB + "/login", timeout=60).text)
            s.post(CERB + "/login/user", data={"r": "", "username": user, "password": pw, "Submit": "Sign in", "csrftoken": t}, timeout=60)
            t = _tok(s.get(CERB + "/file", timeout=60).text)
            r = s.post(CERB + "/file/json/dir", data={"sEcho": 1, "iColumns": 5, "sColumns": ",,,,", "iDisplayStart": 0,
                       "iDisplayLength": 100000, "mDataProp_0": "fname", "mDataProp_1": "type", "mDataProp_2": "size",
                       "mDataProp_3": "ftime", "mDataProp_4": "", "sSearch": "", "bRegex": "false", "iSortingCols": 0,
                       "cd": "/", "csrftoken": t}, timeout=120)
            names = [f["fname"] for f in r.json().get("aaData", [])]
            return [CERB + "/file/d/" + n for n in names if n.lower().startswith("promofull")], s
        except Exception:
            if k == 3: raise
            time.sleep(30 * (k + 1))


# ---------- reading a promo file ----------
def num(x):
    try: return float(str(x).replace(",", "."))
    except (TypeError, ValueError): return 0.0


def fmt(x): return str(int(x)) if x == int(x) else f"{x:.2f}".rstrip("0").rstrip(".")


def date_of(s):
    s = (s or "").strip()[:10]
    try: return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError: return None


BC = {}
def load_barcodes():
    for f in glob.glob("prices/bc/*.json"):
        try: BC.update(json.load(open(f, encoding="utf-8")))
        except Exception: pass


BCP = {}          # prices/bcp.json: {chain: {barcode: regular price}} from prices.py
CODES = set()     # promos/codes.json: the barcodes in tonight's deals (prices.py prices them next night)
def reg_price(chain, codes):
    v = sorted(BCP.get(chain, {}).get(c) for c in codes if BCP.get(chain, {}).get(c))
    return v[len(v) // 2] if v else 0

SHOWN = set()
BC_MAX = 400      # a deal on more products than this ("5% on everything") says nothing about one product
BC_FILES = 512

def write_codes(by_code, fresh):
    """promos/b/<fnv(barcode) % 512>.json = {barcode: {chain hash: [deal ids]}}: which deals a product is in, by its barcode.
    by_code: tonight's; fresh = the chains that were renewed tonight. A chain that kept its previous deals keeps its previous barcodes too."""
    old = {}
    for f in glob.glob("promos/b/*.json"):
        try:
            for bc, m in json.load(open(f, encoding="utf-8")).items():
                m = {c: ids for c, ids in m.items() if c not in fresh and os.path.exists(f"promos/p/{c}.json")}
                if m: old[bc] = m
        except Exception: pass
    for bc, m in by_code.items():
        for c, ids in m.items(): old.setdefault(bc, {})[c] = sorted(ids)
    os.makedirs("promos/b", exist_ok=True); shard = {}
    for bc, m in old.items(): shard.setdefault(int(fnv(bc), 16) % BC_FILES, {})[bc] = m
    for n in range(BC_FILES):
        json.dump(dict(sorted(shard.get(n, {}).items())), open(f"promos/b/{n}.json", "w", encoding="utf-8"), separators=(",", ":"))
    return len(old)

def _field(el, tag):
    """a promotion's field: its own child first, else the first one anywhere inside it (some chains nest them)"""
    v = ci_text(el, tag)
    if v: return v
    t = tag.lower()
    for e in el.iter():
        if e is not el and isinstance(e.tag, str) and e.tag.lower() == t: return (e.text or "").strip()
    return ""

def promos_of(url, session, chain=""):
    root = parse_xml(get(url, session=session, timeout=240).content)
    out = []
    prs = ci_all(root, "promotion")
    if prs and chain not in SHOWN:      # once per chain: what a promotion looks like in this chain's file (for the log)
        SHOWN.add(chain)
        try:
            from lxml import etree as _et
            print(f"  🔎 {chain}: {len(prs)} promotions · first: " + " ".join(_et.tostring(prs[0], encoding="unicode").split())[:1200], flush=True)
        except Exception: pass
    for pr in prs:
        desc = re.sub(r"\s+", " ", html.unescape(_field(pr, "promotiondescription"))).strip()
        if not desc or JUNK_RE.search(desc): continue
        start = date_of(_field(pr, "promotionstartdate") or _field(pr, "promotionstartdatetime"))
        end = date_of(_field(pr, "promotionenddate") or _field(pr, "promotionenddatetime"))   # most chains: …DateTime
        if end and end < TODAY: continue
        if start and start > TODAY + timedelta(days=3): continue
        codes = [_field(i, "itemcode").lstrip("0") for i in ci_all(pr, "item") + ci_all(pr, "promotionitem")]   # <Item> (Cerberus) or Groups/Group/PromotionItems/<PromotionItem>
        codes = [c for c in codes if c]
        if codes and all(c in NOT_PRODUCTS for c in codes): continue      # only "not a product" items (deposit, bag…)
        name = next((BC[c][0] for c in codes if c in BC), "")
        if name and JUNK_RE.search(name): continue
        minq, dp, rate = num(_field(pr, "minqty")), num(_field(pr, "discountedprice")), num(_field(pr, "discountrate"))
        if dp > 0: deal = f"{fmt(minq)} ב־{fmt(dp)} ₪" if minq > 1 else f"{fmt(dp)} ₪"
        elif rate > 0: deal = f"{fmt(rate / 100 if rate > 100 else rate)}% הנחה"
        else: deal = ""
        # who the deal is for: 0 everyone · 1 the chain's club · 2 the chain's credit card · 3 other terms (the highest one listed)
        clubs = [(e.text or "").strip() for e in ci_all(pr, "clubid")]
        kinds = [int(m.group(1)) for c in clubs for m in [re.match(r"^\s*(\d+)", c)] if m]
        club = max([k for k in kinds if k in (1, 2, 3)] or [0])
        # extra terms, only when the file states them: minimum basket, coupon needed, most units per customer
        cond = {}
        mb = num(_field(pr, "additionalminbasketamount"))
        if mb > 0: cond["mb"] = int(mb) if mb == int(mb) else round(mb, 2)
        if str(_field(pr, "additionaliscoupon")).strip() in ("1", "true", "True"): cond["cp"] = 1
        mx = num(_field(pr, "maxqty"))
        if 0 < mx < 50 and mx != minq: cond["mx"] = int(mx)
        # how much you save off the regular price (when we know it): rp = regular price for the deal's quantity, sv = the saving
        CODES.update(codes[:5])
        reg = reg_price(chain, codes[:5])
        if reg > 0:
            q = minq if minq > 1 else 1
            if dp > 0: rp, sv = reg * q, reg * q - dp
            elif rate > 0: rp, sv = reg, reg * (rate / 100 if rate <= 100 else rate / 10000)
            else: rp, sv = 0, 0
            if rp > 0 and 0.1 <= sv < rp * 0.9: cond["rp"], cond["sv"] = round(rp, 2), round(sv, 2)
        d = classify(tidy(name or desc))
        dept = DEPTS[d] if d >= 0 else CATS["other"]
        pid = _field(pr, "promotionid") or fnv(desc)
        rec = [desc[:90], deal, club, end.isoformat() if end else "", start.isoformat() if start else "", dept, name[:70], len(codes)]
        if cond: rec.append(cond)
        out.append((pid, rec, codes if len(set(codes)) <= BC_MAX else []))
    return out


def main():
    t0 = time.time(); report = []
    load_barcodes()
    global BCP
    try: BCP = json.load(open("prices/bcp.json", encoding="utf-8"))
    except Exception: BCP = {}
    wanted = set()                       # only the branches the app already shows (prices/c)
    for f in glob.glob("prices/c/*.json"):
        for s in json.load(open(f, encoding="utf-8"))["stores"]:
            if "id" in s: wanted.add((s["chain"], int(s["id"])))
    if not wanted:
        print("אין מזהי סניפים ב-prices/c (צריך להריץ קודם את prices.py המעודכן)"); sys.exit(0)
    # every chain's promo files come from the Israeli server (dumps-il); downloading from abroad only for a chain that's missing there
    try:
        import extras
        local = extras.local_promo_sources()
    except Exception as e:
        local = {}; report.append(f"⚠️ קבצים מהשרת בישראל: {str(e)[:120]}")
    sources = [(c, (lambda ls=ls: (ls, None))) for c, ls in local.items()]
    if "שופרסל" not in local: sources.append(("שופרסל", shufersal_links))
    sources += [(c, (lambda u=u, p=p: cerberus_links(u, p))) for c, (u, p) in CERB_CHAINS.items() if c not in local]
    os.makedirs("promos/p", exist_ok=True); os.makedirs("promos/s", exist_ok=True)
    new_files = set(); by_code, fresh = {}, set()
    for chain, fn in sources:
        if time.time() - t0 > BUDGET: report.append(f"⏱️ {chain}: לא הספיק"); continue
        try:
            links, sess = fn()
            files = {sid: u for sid, u in latest_by_store(links).items() if (chain, sid) in wanted}
            allp, per_store, codes_of = {}, {}, {}
            def work(item):
                sid, url = item
                if time.time() - t0 > BUDGET: return sid, None
                try: return sid, promos_of(url, sess, chain)
                except Exception as e: print("  failed", chain, sid, str(e)[:100]); return sid, None
            with ThreadPoolExecutor(6) as ex:
                for sid, res in ex.map(work, files.items()):
                    if not res: continue
                    ids = []
                    for pid, row, cs in res[:MAX_PER_STORE]:
                        k = pid if allp.get(pid, row) == row else pid + "_" + fnv(row[0])
                        allp[k] = row; ids.append(k); codes_of.setdefault(k, set()).update(cs)
                    per_store[sid] = ids
            if not per_store:
                report.append(f"⚠️ {chain}: לא ירדו קובצי מבצעים"); print(report[-1], flush=True); continue
            ch = fnv(chain)
            # QUALITY GATE: tonight's promos replace the previous ones only if they are not clearly worse
            # (far fewer promos, far fewer branches, or the deal / product name went missing). Otherwise the previous stay.
            why = ""
            try:
                old = json.load(open(f"promos/p/{ch}.json", encoding="utf-8"))["p"]
                old_stores = sum(1 for f in glob.glob("promos/s/*.json") if json.load(open(f, encoding="utf-8")).get("c") == ch)
            except Exception:
                old, old_stores = {}, 0
            good = lambda rows: sum(1 for r in rows if r[1] or r[6]) / max(1, len(rows))
            if len(old) >= 50 and len(allp) < 0.5 * len(old):
                why = f"רק {len(allp)} מבצעים (בפעם הקודמת {len(old)})"
            elif old_stores >= 5 and len(per_store) < 0.5 * old_stores:
                why = f"רק {len(per_store)} סניפים עם מבצעים (בפעם הקודמת {old_stores})"
            elif len(old) >= 50 and good(old.values()) - good(allp.values()) > 0.3:
                why = f"רק {good(allp.values()):.0%} מהמבצעים עם מחיר או שם מוצר (בפעם הקודמת {good(old.values()):.0%})"
            if why:
                report.append(f"♻️ {chain}: {why} — נשארו המבצעים מהעדכון הקודם"); print(report[-1], flush=True); continue
            if len(allp) >= 50 and good(allp.values()) < 0.3:
                report.append(f"⚠️ {chain}: רק {good(allp.values()):.0%} מהמבצעים עם מחיר או שם מוצר — כנראה מבנה קובץ שלא נקרא נכון")
                print(report[-1], flush=True)
            json.dump({"chain": chain, "updated": TODAY.isoformat(), "p": allp}, open(f"promos/p/{ch}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            new_files.add(f"promos/p/{ch}.json"); fresh.add(ch)
            for k, cs in codes_of.items():
                for bc in cs: by_code.setdefault(bc, {}).setdefault(ch, set()).add(k)
            for sid, ids in per_store.items():
                fn_ = f"promos/s/{fnv(f'{chain}|{sid}')}.json"
                json.dump({"c": ch, "ids": ids}, open(fn_, "w", encoding="utf-8"), separators=(",", ":"))
                new_files.add(fn_)
            avg = sum(len(v) for v in per_store.values()) / len(per_store)
            clubs = sum(1 for r in allp.values() if r[2])
            named = sum(1 for r in allp.values() if r[6])
            priced = sum(1 for r in allp.values() if r[1])
            report.append(f"✅ {chain}: {len(per_store)} סניפים, {len(allp)} מבצעים שונים, ממוצע {avg:.0f} לסניף · מועדון {clubs} · עם מחיר {priced} · עם שם מוצר {named}")
        except Exception as e:
            report.append(f"❌ {chain}: {str(e)[:150]}")
        print(report[-1], flush=True)
    # files of branches/chains that had no promos tonight are removed, so nothing old is shown
    done = {fnv(c) for c, _ in sources if f"promos/p/{fnv(c)}.json" in new_files}
    for f in glob.glob("promos/s/*.json"):
        if f in new_files: continue
        try: c = json.load(open(f, encoding="utf-8")).get("c")
        except Exception: c = None
        if c is None or c in done: os.remove(f)
    # a light map of the branches that have promos: the app and the shopper's link find the nearest one without the big price files
    near = []
    for f in glob.glob("prices/c/*.json"):
        d = json.load(open(f, encoding="utf-8"))
        for s in d["stores"]:
            if "id" not in s or s.get("lat") is None: continue
            h = fnv(f"{s['chain']}|{int(s['id'])}")
            if os.path.exists(f"promos/s/{h}.json"):
                near.append([round(s["lat"], 5), round(s["lon"], 5), s["chain"], s.get("name", ""), s.get("addr", ""), d.get("city", ""), h])
    json.dump({"updated": TODAY.isoformat(), "s": near}, open("promos/stores.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(sorted(CODES), open("promos/codes.json", "w", encoding="utf-8"), separators=(",", ":"))
    try: report.append(f"🔗 ברקודים שמחוברים למבצע: {write_codes(by_code, fresh):,}")
    except Exception as e: report.append(f"⚠️ promos/b: {str(e)[:120]}")
    saved = sum(1 for f in glob.glob("promos/p/*.json") for r in json.load(open(f, encoding="utf-8"))["p"].values() if len(r) > 8 and isinstance(r[8], dict) and "sv" in r[8])
    report.append(f"💸 מבצעים עם חיסכון מהמחיר הרגיל: {saved:,} · ברקודים במבצעים: {len(CODES):,}")
    report.append(f"📍 סניפים עם מבצעים במפה: {len(near)}")
    summary = [f"מבצעים עודכנו: {TODAY}", ""] + report + [f"\nזמן ריצה: {time.time() - t0:.0f} שניות"]
    open("promos-report.txt", "w", encoding="utf-8").write("\n".join(summary)); print("\n".join(summary))


if __name__ == "__main__":
    main()
