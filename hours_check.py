#!/usr/bin/env python3
"""
Sal Kal: how many of our branches have opening hours in OpenStreetMap?
A one-off check, it changes nothing in the repo. It reads our branches (prices/c/*.json),
asks OpenStreetMap once for every supermarket in Israel, matches them by location + chain name
and writes a short report (to the run's Summary page and to hours-report.txt).
"""
import glob, json, math, os, re, sys, time, urllib.parse, urllib.request
from collections import defaultdict

OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
# all of Israel (a box, so towns outside the official border polygon are in too)
QUERY = """[out:json][timeout:240];
nwr["shop"~"^(supermarket|convenience|wholesale|department_store|greengrocer|deli)$"](29.4,34.2,33.4,35.95);
out center tags;"""

# our chain name -> words that appear in OSM name/brand tags (Hebrew + English)
ALIASES = {
    "שופרסל": ["שופרסל", "shufersal", "יש חסד", "יש בשכונה", "יוניברס", "גוד מרקט", "good market", "be "],
    "רמי לוי": ["רמי לוי", "rami levy", "rami levi"],
    "יוחננוף": ["יוחננוף", "yochananof", "yohananof"],
    "אושר עד": ["אושר עד", "osher ad"],
    "ויקטורי": ["ויקטורי", "victory"],
    "טיב טעם": ["טיב טעם", "tiv taam", "tiv ta'am"],
    "קשת טעמים": ["קשת טעמים", "keshet"],
    "סטופ מרקט": ["סטופ מרקט", "stop market"],
    "פרשמרקט": ["פרשמרקט", "fresh market", "freshmarket", "מחסני להב", "סופר דוש", "חביב", "טיפ טוב", "היפר דודו"],
    "פוליצר": ["פוליצר", "politzer"],
    "קרפור": ["קרפור", "carrefour", "מגה", "mega"],
    "חצי חינם": ["חצי חינם", "hatzi hinam", "hazi hinam"],
    "סיטי מרקט": ["סיטי מרקט", "city market"],
    "מחסני השוק": ["מחסני השוק", "mahsanei hashuk"],
    "סופר יודה": ["סופר יודה", "super yuda"],
    "AM:PM": ["am:pm", "ampm", "am pm"],
    "נתיב החסד": ["נתיב החסד", "netiv hahesed", "netiv hachesed"],
    "זול ובגדול": ["זול ובגדול", "zol vebegadol"],
    "סופר ברקת": ["ברקת", "bareket"],
    "שוק העיר": ["שוק העיר"],
    "קינג סטור": ["קינג סטור", "king store"],
    "מעיין 2000": ["מעיין 2000", "maayan"],
    "שפע ברכת השם": ["שפע ברכת"],
    "היפר כהן": ["היפר כהן"],
    "סאלח דבאח": ["דבאח", "dabah"],
    "סופר ספיר": ["סופר ספיר"],
}

def km(a, b, c, d):
    r = math.radians
    h = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))

def norm(s):
    return re.sub(r"[\s\-_'\"״׳.:]+", " ", str(s or "").lower()).strip()

def fetch_osm():
    data = urllib.parse.urlencode({"data": QUERY}).encode()
    for url in OVERPASS:
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, data=data, headers={"User-Agent": "salkal-hours-check/1.0 (github actions)"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    return json.load(r)["elements"]
            except Exception as e:
                print(f"overpass {url} try {attempt + 1}: {e}", file=sys.stderr)
                time.sleep(20)
    sys.exit("OpenStreetMap did not answer: try running again later")

def our_stores():
    seen, out = set(), []
    for f in glob.glob("prices/c/*.json"):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        for s in d.get("stores", []):
            k = (s.get("chain"), s.get("id"), s.get("name"))
            if k in seen:
                continue
            seen.add(k)
            out.append({"chain": s.get("chain") or "", "name": s.get("name") or "", "addr": s.get("addr") or "",
                        "city": s.get("city") or d.get("city") or "", "lat": s.get("lat"), "lon": s.get("lon")})
    return out

def main():
    stores = our_stores()
    if not stores:
        sys.exit("no branches found under prices/c/ — run this from the salkal-data repo")
    osm = []
    for e in fetch_osm():
        t = e.get("tags", {})
        lat, lon = (e.get("lat"), e.get("lon")) if "lat" in e else (e.get("center", {}).get("lat"), e.get("center", {}).get("lon"))
        if lat is None:
            continue
        txt = norm(" ".join(t.get(k, "") for k in ("name", "name:he", "name:en", "brand", "brand:he", "brand:en", "operator")))
        osm.append({"lat": lat, "lon": lon, "txt": txt, "hours": t.get("opening_hours", ""), "name": t.get("name", "")})
    # a coarse grid so matching is quick
    grid = defaultdict(list)
    for o in osm:
        grid[(round(o["lat"], 2), round(o["lon"], 2))].append(o)
    def near(lat, lon):
        for dy in (-0.01, 0, 0.01):
            for dx in (-0.01, 0, 0.01):
                yield from grid.get((round(lat + dy, 2), round(lon + dx, 2)), [])

    by = defaultdict(lambda: {"all": 0, "noloc": 0, "matched": 0, "hours": 0})
    samples, used = [], set()
    for s in stores:
        c = by[s["chain"]]; c["all"] += 1
        if s["lat"] is None:
            c["noloc"] += 1; continue
        words = [norm(w) for w in ALIASES.get(s["chain"], [s["chain"]])]
        cands = [(km(s["lat"], s["lon"], o["lat"], o["lon"]), o) for o in near(s["lat"], s["lon"])]
        named = sorted((d, id(o), o) for d, o in cands if d <= 0.6 and any(w and w in o["txt"] for w in words))
        close = sorted((d, id(o), o) for d, o in cands if d <= 0.04)
        hit = named[0][2] if named else (close[0][2] if len(close) == 1 else None)
        if not hit:
            continue
        c["matched"] += 1
        if hit["hours"]:
            c["hours"] += 1
            if len(samples) < 12 and s["chain"] not in [x[0] for x in samples]:
                samples.append((s["chain"], s["city"], hit["hours"]))

    # the other side: how many shops of each chain OpenStreetMap has at all, and how many of them have hours.
    # This is the most hours we could ever get from OpenStreetMap, however well we match.
    osm_by = defaultdict(lambda: [0, 0])
    for o in osm:
        for ch, ws in ALIASES.items():
            if any(norm(w) in o["txt"] for w in ws):
                osm_by[ch][0] += 1; osm_by[ch][1] += bool(o["hours"]); break
    any_hours = sum(1 for o in osm if o["hours"])
    tot = {k: sum(v[k] for v in by.values()) for k in ("all", "noloc", "matched", "hours")}
    pct = lambda a, b: f"{(100 * a / b):.0f}%" if b else "—"
    lines = [
        "# Sal Kal · opening hours in OpenStreetMap",
        "",
        f"**Our branches:** {tot['all']}  ·  **without a location:** {tot['noloc']}",
        f"**Found in OpenStreetMap:** {tot['matched']} ({pct(tot['matched'], tot['all'])})",
        f"**With opening hours:** {tot['hours']} ({pct(tot['hours'], tot['all'])} of all our branches)",
        f"OpenStreetMap shops in Israel checked: {len(osm)}",
        "",
        "| Chain | Branches | Found | With hours | % with hours |",
        "|---|---:|---:|---:|---:|",
    ]
    for ch, v in sorted(by.items(), key=lambda x: -x[1]["all"]):
        lines.append(f"| {ch} | {v['all']} | {v['matched']} | {v['hours']} | {pct(v['hours'], v['all'])} |")
    lines += ["", f"**In OpenStreetMap itself:** {len(osm)} food shops in Israel, {any_hours} of them with opening hours ({pct(any_hours, len(osm))})", "",
              "| Chain | Shops in OSM | With hours |", "|---|---:|---:|"]
    for ch, (n, hh) in sorted(osm_by.items(), key=lambda x: -x[1][0]):
        lines.append(f"| {ch} | {n} | {hh} |")
    lines += ["", "**Examples of the hours as written in OpenStreetMap:**", ""]
    lines += [f"- {ch} · {city}: `{h}`" for ch, city, h in samples]
    report = "\n".join(lines)
    print(report)
    open("hours-report.txt", "w", encoding="utf-8").write(report + "\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(report + "\n")

if __name__ == "__main__":
    main()
