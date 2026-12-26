"""Last word on the departments (26 Dec 2026, Tal: every product in its place). Runs after depts.fix and cats.fix.
1. smoke(): cigarettes, rolling tobacco, papers and filters that carry only a brand name ("נקסט אורגינל") — never in the app.
2. MOVE: a name that says plainly what the thing is, sitting somewhere else ("מרכך שיער שמן קוקוס" among the oils).
3. names2/deps.json: products no rule could place, placed by hand by their exact name (only what is certain; the rest stays without one)."""
import json, os, re

_H = r"(?<![א-ת])(?:%s)(?![א-ת])"
_SMOKE = re.compile("|".join((
    r"^נקסט (?:אורגינל|אוריגינל|אדג'|פיין|פילטר)", r"^באלי (?:לבן סופר|נטוראל)", r"^בא לי שאג", r"^ברודווי ארוך", r"^לאקי סטריק", r"^אל ?די(?: |$)", r"^ווג (?:ירוק|ליידי|סלים|כחול)", r"^רד ארוך אדום טיים",
    r"^פיין (?:ילו|סקי)", r"^רויאל (?:רד|(?:אדום|כחול) (?:קצר|ארוך))", r"^לד כחול ארוך", r"^מונטנה מנטה$", r"ניי?רות? גלגול|נייר RAW|נייר גיזה|^גיזה ", r"^פילטר(?:ים|ס)? (?:ארוך|קצר|RAW|SLIM|ספוג|פחם|\d)", r"סטאר פילטרים|פילטרים סטאר",
    r"^רויאל .*פאקט|^אירופה (?:פקט|פאקט)", r"^ALLURE (?:תפוח|כסוף|לבן|כחול|אדום|מנטה)", r"^PINE (?:סלי|אדום|כחול|לבן|צהוב)", r"^INFINITY (?:אדום|כחול|לבן|כסוף)")))
smoke = lambda name: bool(_SMOKE.search(name))
_SAFE = re.compile(_H % "קפה|מליטה|בריטה|מים")

# (to, what the name says, unless it also says)
MOVE = [(d, re.compile(y), re.compile(n) if n else None) for d, y, n in (
    (12, r"^קוביית מים כחולים|תרכיז ניקוי|ניקוי רובה|^כריות ניקוי|לניקוי כלים|לניקוי אבנית", None),
    (13, r"מרכך (?:ל)?שיער|^מרכך .*לשיער|דאודורנט|" + _H % "תרחיץ|תחליב רחצה|תחליב ידיים|סבון ידיים|שמן אמבט|מסכת פנים|צבע לשיער" + r"|^סבון מוצק|לניקוי ידיים|ניקוי לשיניים|^ג'ל ניקוי (?:פנים|ויטמין)|אמבט ביסייק|^מסכה שמן", r"לתינוק|לכלב|קוביית|אסלה|סקוטש"),
    (17, r"^סיר (?:אידוי|קוסקוס)|^סכין לחם", None), (18, r"^סיר אורז", None), (22, r"^סט קופס", None), (19, r"^מגבת (?:גוף|פנים|ידיים)", "לחות|נייר"),
    (16, r"^צלחות|^צלוחיות|^קעריות|^מדליק (?!ו)(?=פחם|להדלקת)|מדליק פחמים|^פחם (?:גריל|עץ|דרום)|^קערה לאירוח|^כוסות|^קופסאות (?!פופקורן ו?חטיפים במילוי)|^כפפות גומי|^קשיות סוכריות עם", r"יין מבעבע"),
    (25, r"^דבק (?:פלסטי|קריסטלי|מגע|גלו|סופר)", None), (26, r"^זרעי .*(?:אגרו|זרעים)$|^גזר צהוב זרעים$", None),
    (4, r"עוגת ספוג|^סופגני|^מיני סופגני|^מאפה ספוג", None), (10, r"^עוגיות|^מילקה עוגיות|^דלי עוגיות|^ביסקוויט|^(?:סוכריות )?אמ? ?אם אנד|^אם אנד", r"ללא לקטוז|תינוק|לכלב|לחתול(?!ים? B)|כלב|דבש להכנה"),
    (3, r"^פסטרמה", None), (2, r"^נתחי סלמון", None), (11, r"^משקה מוגז|^יין (?:אדום|לבן|רוזה)", None),
)]


def fix(rows, path="names2/deps.json"):
    hand = {n: int(d) for d, ns in (json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}).items() for n in ns}
    moved = placed = 0
    for r in rows:
        for d, y, n in MOVE:
            if y.search(r[0]) and not (n and n.search(r[0])):
                if r[1] != d and not (d == 13 and r[1] in (14, 24)) and not (d == 10 and r[1] in (14, 15)) and not (d == 16 and r[1] in (17, 20, 22)) and not (d in (4, 10) and r[1] == 5) and not (d == 13 and r[1] == 12 and "סבון" in r[0]): r[1] = d; moved += 1
                break
        else:
            if r[1] < 0 and r[0] in hand: r[1] = hand[r[0]]; placed += 1
    return {"moved": moved, "placed": placed}
