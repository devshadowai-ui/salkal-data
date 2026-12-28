"""Branch check with Google (Places API New), once every 4 weeks. Needs the secret GOOGLE_PLACES_KEY.

Only for branches whose location is missing or approximate (and those already using Google's location, to refresh it):
  1. finds the branch in Google (Text Search) and keeps its Google place id (allowed to keep)
  2. keeps Google's location for at most 30 days (Google's terms) — prices.py uses it while it is fresh
  3. writes places-report.txt and opens a GitHub issue for Tal: branches Google marks as closed,
     branches whose location in the app is more than 1 km away from Google's, branches Google couldn't find.
Opening hours and business status are NOT stored (Google's terms) — they go only into the report for checking.
Cost: one Text Search (Pro) per such branch per run; a few hundred a month, inside the 5,000 free."""
import glob, json, math, os, re, sys, time
from datetime import date, datetime
import requests
try:
    from prices import SUB_BRANDS          # the sign on the door (same mapping as the app)
except Exception:
    SUB_BRANDS = {}
def brand_of(chain, name):
    return next((b for r, b in SUB_BRANDS.get(chain, []) if r.search(name or "")), chain)

KEY = os.environ.get("GOOGLE_PLACES_KEY", "")
OUT = "places/google.json"
TODAY = date.today()
URL = "https://places.googleapis.com/v1/places:searchText"
FIELDS = "places.id,places.displayName,places.location,places.businessStatus,places.formattedAddress"

def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))

def words(s): return {w for w in re.split(r"[\s\-,.()'\"/]+", s or "") if len(w) >= 2}

def main():
    if not KEY: print("אין מפתח GOOGLE_PLACES_KEY — לא בודק"); sys.exit(0)
    stores = []
    for f in glob.glob("prices/c/*.json"):
        d = json.load(open(f, encoding="utf-8")); city = "" if d.get("city") == "לא ידוע" else d.get("city", "")
        for s in d["stores"]:
            if "id" in s: stores.append(dict(s, city=city))
    try: old = json.load(open(OUT, encoding="utf-8"))
    except Exception: old = {}
    # only the branches whose location is missing or approximate (the town's centre), plus the ones that already rely on
    # Google's location (it must be refreshed within 30 days). Branches we already place well are not sent to Google.
    try: manual = json.load(open("stores-manual.json", encoding="utf-8"))
    except Exception: manual = {}
    fresh = lambda k: "t" in manual.get(k, {}) and "lat" not in manual[k]      # name and address by hand, no exact location yet
    need = lambda s: s.get("lat") is None or s.get("approx") or "lat" in old.get(f"{s['chain']}|{int(s['id'])}", {}) or fresh(f"{s['chain']}|{int(s['id'])}")
    total = len(stores)
    if os.environ.get("PLACES_ALL") != "1": stores = [s for s in stores if need(s)]   # one-time full comparison: PLACES_ALL=1
    if os.environ.get("PLACES_NEW") == "1": stores = [s for s in stores if fresh(f"{s['chain']}|{int(s['id'])}")]   # only the ones added by hand
    # "סניף 31" with no address: Google would just give one of the chain's branches (28 Dec)
    stores = [s for s in stores if not (re.fullmatch(r"סניף \d+", (s.get("name") or "").strip()) and not (s.get("addr") or "").strip())]
    print(f"סניפים לבדיקה: {len(stores)} מתוך {total} (חסר מיקום / מיקום משוער)")
    out, closed, moved, notfound, signs, errs, asked = {}, [], [], [], [], 0, 0
    sess = requests.Session()
    sess.headers.update({"X-Goog-Api-Key": KEY, "X-Goog-FieldMask": FIELDS, "Content-Type": "application/json"})
    for s in stores:
        k = f"{s['chain']}|{int(s['id'])}"
        q = " ".join(x for x in (s["chain"] if s["chain"] not in s.get("name", "") else "", s.get("name", ""), s.get("addr", ""), s["city"]) if x)
        try:
            r = sess.post(URL, json={"textQuery": q, "languageCode": "he", "regionCode": "IL", "pageSize": 3}, timeout=30); asked += 1
            if r.status_code != 200:
                errs += 1; print("  ⚠️", r.status_code, r.text[:200])
                if r.status_code in (400, 401, 403) or errs >= 10: print("❌ Google מסרב — עוצר"); break
                time.sleep(2); continue
            cands = r.json().get("places", [])
        except Exception as e:
            errs += 1; print("  ⚠️", str(e)[:120]); continue
        ours = (s["lat"], s["lon"]) if s.get("lat") is not None else None
        ours_brand = brand_of(s["chain"], s.get("name", ""))
        brand = words(s["chain"]) | words(ours_brand) | words(s.get("name", "").split(" ")[0])
        best = None
        for c in cands:
            loc = c.get("location") or {}
            if "latitude" not in loc: continue
            ll = (loc["latitude"], loc["longitude"])
            name_ok = bool(brand & words((c.get("displayName") or {}).get("text", "")))
            near_ok = ours is None or km(ours, ll) < 25           # the same town area at least
            if name_ok and near_ok: best = (c, ll); break
        if not best:
            notfound.append(f"{s['chain']}: {s.get('name','')} / {s.get('addr','')} {s['city']}"); 
            if k in old and "pid" in old[k]: out[k] = {"pid": old[k]["pid"]}
            continue
        c, ll = best
        out[k] = {"pid": c["id"], "lat": round(ll[0], 5), "lon": round(ll[1], 5), "t": TODAY.isoformat()}
        gname = (c.get("displayName") or {}).get("text", "")
        if gname and not (words(ours_brand) & words(gname)):
            signs.append(f"{s['chain']}: {s.get('name','')} ({s['city']}) — אצלנו \"{ours_brand}\", בגוגל \"{gname}\"")
        st = c.get("businessStatus", "")
        if st in ("CLOSED_PERMANENTLY", "CLOSED_TEMPORARILY"):
            closed.append(f"{'סגור לצמיתות' if st == 'CLOSED_PERMANENTLY' else 'סגור זמנית'} · {s['chain']}: {s.get('name','')} ({s['city']})")
        if ours and not s.get("approx") and km(ours, ll) > 1:
            moved.append(f"{s['chain']}: {s.get('name','')} ({s['city']}) — {km(ours, ll):.1f} ק״מ מהמיקום אצלנו")
    # locations older than 30 days are deleted (Google's terms); place ids stay
    for k, v in old.items():
        if k not in out and "pid" in v:
            keep = {"pid": v["pid"]}
            if v.get("t") and (TODAY - date.fromisoformat(v["t"])).days <= 30: keep.update({x: v[x] for x in ("lat", "lon", "t")})
            out[k] = keep
    os.makedirs("places", exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    rep = [f"בדיקת סניפים מול Google · {TODAY}", f"נבדקו {len(stores)} סניפים (מתוך {total}) · נמצאו: {sum(1 for v in out.values() if 't' in v and v['t'] == TODAY.isoformat())} · פניות: {asked} · שגיאות: {errs}", ""]
    rep += [f"🚫 סניפים ש-Google מסמנת כסגורים ({len(closed)}):"] + ["  " + x for x in closed] + [""]
    rep += [f"📍 מיקום אצלנו רחוק מ-Google ביותר מ-1 ק״מ ({len(moved)}) — מעכשיו האפליקציה משתמשת במיקום של Google:"] + ["  " + x for x in moved[:150]] + [""]
    rep += [f"🪧 השם על השלט שונה ממה שמוצג אצלנו ({len(signs)}) — לבדוק ולתקן במיפוי המותגים:"] + ["  " + x for x in signs[:200]] + [""]
    rep += [f"❓ לא נמצאו ב-Google ({len(notfound)}):"] + ["  " + x for x in notfound[:150]]
    if os.environ.get("PLACES_ALL") == "1" and not errs:
        hours_compare(sess, {k: v["pid"] for k, v in out.items() if "pid" in v}, rep)
    open("places-report.txt", "w", encoding="utf-8").write("\n".join(rep)); print("\n".join(rep[:3] + [rep[3]] + closed[:30]))


def _mins(t):
    h, m = t.split(":"); return int(h) * 60 + int(m)

def hours_compare(sess, ids, rep):
    """ours (places/hours-app.json, a copy of the app's hours.json) vs Google's regular hours.
    Google's hours are not stored or printed — only which days differ by more than 30 minutes."""
    try: ours = json.load(open("places/hours-app.json", encoding="utf-8"))
    except Exception: return
    days = ["א׳", "ב׳", "ג׳", "ד׳", "ה׳", "ו׳", "ש׳"]
    diff, same, nog, asked = [], 0, 0, 0
    for k, v in ours.items():
        pid = ids.get(k)
        if not pid: continue
        try:
            r = requests.get(f"https://places.googleapis.com/v1/places/{pid}", timeout=30,
                             headers={"X-Goog-Api-Key": KEY, "X-Goog-FieldMask": "regularOpeningHours"}); asked += 1
            if r.status_code != 200: print("  ⚠️ hours", r.status_code, r.text[:150]); continue
            per = (r.json().get("regularOpeningHours") or {}).get("periods", [])
        except Exception as e: print("  ⚠️", str(e)[:100]); continue
        if not per: nog += 1; continue
        g = {}
        for x in per:
            o, c = x.get("open", {}), x.get("close")
            d = o.get("day")
            if d is None or d in g: continue
            g[d] = (o.get("hour", 0) * 60 + o.get("minute", 0), (c.get("hour", 0) * 60 + c.get("minute", 0)) if c else 24 * 60)
        bad = []
        for d, tok in enumerate(v.get("h", [])):
            tok = (tok or "").strip()
            if tok == "-":
                if d in g: bad.append(days[d])
            elif re.fullmatch(r"\d\d:\d\d-\d\d:\d\d", tok):
                a, b = tok.split("-"); oa, ob = _mins(a), _mins(b) or 24 * 60
                if d not in g or abs(g[d][0] - oa) > 30 or abs((g[d][1] or 24 * 60) - ob) > 30: bad.append(days[d])
        if bad: diff.append(f"{k.replace('|', ' סניף ')}: ימים {' '.join(bad)}")
        else: same += 1
    rep += ["", f"🕒 שעות פתיחה (השוואה חד-פעמית, {asked} פניות): תואמות {same} · שונות {len(diff)} · ל-Google אין שעות {nog}",
            "   (רק אילו ימים שונים — השעות של Google לא נשמרות ולא מוצגות; כדאי לבדוק את הסניפים האלה מול אתר הרשת)"]
    rep += ["  " + x for x in diff[:300]]

if __name__ == "__main__": main()
