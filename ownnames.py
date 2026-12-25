"""A proper name from the chain's own text (Tal, 25 Dec 2026: "every product you can put in the app, with a proper name").

For barcodes sold in a few chains only, where there are too few wordings to compare: the fullest whole wording is cleaned — short
forms are opened, sizes, kashrut marks and till codes go, a word cut at the end of the till's 20 letters is completed only when
practically every other product with the same words before it goes on the same way. Anything unclear -> no name (None). Nothing is invented."""
import re
from collections import Counter, defaultdict

import autonames as A

H = lambda p: re.compile(rf"(?<![א-ת])(?:{p})(?![א-ת])")
KASHRUT = re.compile(r"\(\s*[קכד]\s*\)|\)\s*[קכד]\s*\(|(?<![א-ת])(?:בד\"?[\"']*[צץ]|כשל[\"'`״]*פ|עד[\"'`״]*ח|ע[\"'`״]+ח|רב\"?נות|רבנות \S+|מהדרין|למהדרין|כשר לפסח|לפסח|כשר|כ\.?ל\.?פ\.?|לא כ?לפסח|פיקוח|גלאט|חלק|חתם סופר|העדה? החרדית|עדה חרדית|איגוד רבנים|איגוד הרבנים|מחפוד רבנות|OU|OK)(?![א-ת])")
CODES = re.compile(r"\d+/\d+(?:/\d+)*|\(\s*\d+\s*(?:יח\S*)?\s*\)|\[[^\]]*\]|(?<!\d)\d{5,}(?!\d)|[Aa]2\b|\*+[^*]*מבצע[^*]*\*+|ללא חזרות|אין חזרות|\(אין חזרות\)|להמון|מרכז$|-ליח'?|ליחידה|יבוא|חדש!?$|NEW")
SIZE = re.compile(r"(?<![א-ת\d.])\d+(?:[.,]\d+)?\s*[*xX×]\s*\d+(?:[.,]\d+)?\s*(?:גרם|גר'?|ג'?|מ\"?ל|ליטר|ל'?|יח\S*)?(?![א-ת])|כ?-?\d+(?:[.,]\d+)?\s*-?\s*(?:ק\"ג|ק'ג|קג|ק\"\"ג|קילו\S*|ק'|גרם|גרמ|גר'?|ג'?|מ\"ל|מ'ל|מ\"\"ל|מל'?|מ'|מ|מיליל\S*|ליטר|ליט'?|לי'?|ל'?|יח'?\S*|יחי\S*|שק'?|שקיק\S*|ש'|טב'?|טבל\S*|כביסות|גלילים|גל'|דפים|דף|ס\"?מ|ס''מ|מטר|קפס\S*|קפסולות|נרות|גרעין|מיקרון)(?![א-ת\"'])|(?<![א-ת])(?:חצי )?(?:ליטר|קילו|ק\"ג)(?![א-ת])(?:\s*[\d.]+)?")
OPEN = [(re.compile(r"(?<![א-ת])" + a), b) for a, b in (
    (r"ש\.? ?חלב(?![א-ת])", "שוקולד חלב"), (r"ש\. ?(?:מריר|לבן)", lambda m: "שוקולד " + m.group(0).split(".")[-1].strip()), (r"שוק[.'`] ?", "שוקולד "), (r"שוקו[.] ?", "שוקולד "), (r"ש\. ?זית", "שמן זית"),
    (r"ש\. ?(?:כתית)", "שמן זית כתית"), (r"ש\.? ?שועל", "שיבולת שועל"), (r"ש\. ?אשפה", "שקיות אשפה"), (r"ש\. ?שיניים", "משחת שיניים"), (r"ש\. ?סנדוו?יץ", "שקיות סנדוויץ"),
    (r"מ\. ?כביסה", "מרכך כביסה"), (r"מ\. ?שיניים", "משחת שיניים"), (r"מ\. ?רצפה", "מטליות רצפה"), (r"מ\. ?לחות", "מטליות לחות"), (r"מ\. ?טואלט", "מגבוני טואלט"), (r"מ\. ?לימון", "מיץ לימון"), (r"מ\. ?(?:ענבים|תפוזים|תפוחים|גזר|רימונים|רימון)", lambda m: "מיץ " + m.group(0).split(".")[-1].strip()),
    (r"נ\.? ?כלים", "נוזל כלים"), (r"נ\. ?רצפות", "נוזל רצפות"), (r"נ\. ?רצפה", "נוזל רצפה"), (r"נ\. ?ניקוי", "נוזל ניקוי"), (r"נ\. ?לניקוי", "נוזל לניקוי"), (r"נ\.? ?ט(?:ואלט|\.)", "נייר טואלט"), (r"נ\. ?טואלט", "נייר טואלט"), (r"נ\. ?אפי+ה", "נייר אפייה"), (r"נ\. ?לקטוז", "נטול לקטוז"),
    (r"ג\.? ?רחצה", "ג'ל רחצה"), (r"ת\. ?רחצה|תח\. ?רחצה|תח' ?רחצה", "תחליב רחצה"), (r"תח\. ?גוף", "תחליב גוף"), (r"תח\. ?שמנת", "תחליף שמנת"), (r"ק\. ?(?:גוף|ידיים|פנים|לחות|הגנה|קוקוס)", lambda m: "קרם " + m.group(0).split(".")[-1].strip()), (r"ק\. ?שיער", "קרם שיער"),
    (r"ר\. ?(?:פסטה|לפסטה|עגבניות|סויה|טריאקי|שום|צ'ילי|ברביקיו|לסלט|ויניגרט|קיסר|אלף|פיצה|בולונז|נפוליטנה)", lambda m: "רוטב " + m.group(0).split(".")[-1].strip()), (r"גב[.'] ?", "גבינה "), (r"גבנ\"?צ", "גבינה צהובה"), (r"ג\. ?צהובה", "גבינה צהובה"), (r"ג\.? ?לבנה", "גבינה לבנה"), (r"ג\. ?(?:בולגרית|צפתית|פטה|שמנת|קשה|מותכת)", lambda m: "גבינת " + m.group(0).split(".")[-1].strip()),
    (r"דאו(?:ד|דורנט)?[.'`] ?|דאו ", "דאודורנט "), (r"אל תוש", "אל תוש"), (r"עוג[.'] ?", "עוגיות "), (r"סוכ[.'] ?", "סוכריות "), (r"חט[.'] ?", "חטיף "), (r"ביסק[.'] ?", "ביסקוויט "), (r"קפס[.'] ?", "קפסולות "), (r"יוג[.'] ?", "יוגורט "), (r"פסט[.'] ?", "פסטרמה "), (r"נקנ[.'] ?|נקנקיו[.'] ?", "נקניקיות "), (r"עגב(?:נ|ני)?[.'] ?", "עגבניות "), (r"מלפפ?[.'] ?", "מלפפונים "), (r"תער[.'] ?", "תערובת "), (r"תב[.'] ?", "תבלין "), (r"פריכ[.'] ?", "פריכיות "), (r"איטר[.'] ?|אטר[.'] ?", "אטריות "), (r"אלומ['`.] ?", "אלומיניום "), (r"מגב['] ?", "מגבונים "), (r"בונב?[.'] ?", "בונבוניירה "), (r"מאג[.'] ?", "מאגדת "), (r"לל[\"'״]*ס(?![א-ת])|לל?ת[\"'״]*ס(?![א-ת])", "ללא סוכר"), (r"לל[\"'״]*ג(?![א-ת])", "ללא גלוטן"), (r"ל\.? ?גלוטן", "ללא גלוטן"), (r"ל\. ?סוכר", "ללא סוכר"),
    (r"ללא תוספת סוכר", "ללא סוכר"), (r"ח\.? ?מלאה", "חיטה מלאה"), (r"ק\. ?מלא", "קמח מלא"), (r"פ\. ?יער", "פירות יער"), (r"תפו[\"'״]+א", "תפוחי אדמה"), (r"תפו[\"'״]+ע", "תפוחי עץ"), (r"ח[\"'״]+פ(?![א-ת])|חד[\"'״]+פ(?![א-ת])|חדפ(?![א-ת])", "חד פעמי"), (r"ר\. ?שמאי", "שמאי"), (r"ב\. ?יהודה", "בית יהודה"), (r"א\. ?אדמה", ""), (r"ע\. ?הבית", ""), (r"וי?לי ?פוד|ו\. ?פוד", "ויליפוד"),
    (r"בטעמי?(?![א-ת])", ""), (r"בניחוח(?![א-ת])", ""), (r"ט\. ?(?=[א-ת]{3})", ""), (r"בקופ'", ""), (r"מ\. ?חיסכון", ""))]
NOISE = H(r"מארז|מאגדת|אריזת|אריזה|בקבוק|בקבוקים|בקופסה|בקופסא|קופסה|קופסא|קופסת|בשקית|שקית|בצנצנת|צנצנת|בקרטון|קרטון|פחית|פחיות|בפח|פח|גדולה? מאוד|יחידה|יחידות|בודד|בודדת|יח|ארוז|ארוזה|ארוזים|תפזורת|סיטונאי|פיקדון|חיסכון|חסכון|מוגדלת|מוגדל|גודל|שומן|כולל|חדש|חדשה|מבצע|במבצע|לקוח|ייצור|תוצרת|מיוצר|סופר ?מרקט|יחי|גרם|גר|מל|ליטר|קילו|מחייב|גנרי|דיפלו|בשק")
VAGUE = H(r"אביזרים?|אביזרי|משקה מצונן|מים מצוננים|אריזה|חבילות|מוצרי|מוצר|מתנה|מתנות|כללי|שונות|שונים|הפתעה|קופון|פיקדון|שי|לקט|מגוון|סט|מיקס|מארז|ספר|חוברת|עיתון|מגזין|טעינה|כרטיס|סיגריות|סיגריה|סיגר|טבק|נרגילה|גלגול|פילטרים לסיגריות|אידוי|וייפ|IQOS|TEREA|HEETS")
TOBACCO = re.compile(r"סיגרי|טבק|נרגיל|וייפ|IQOS|TEREA|HEETS|מרלבורו|וינסטון|ל\.מ|פרלמנט|קנט |קאמל|ניקוטין|סנוס|SNUS|ZYN|ELF ?BAR|לגלגול|MARLBORO|WINSTON|CAMEL|VELO", re.I)
PACK = {"זוג": 2, "זוגות": 2, "צמד": 2, "שלישיה": 3, "שלישייה": 3, "שלישיית": 3, "שלישית": 3, "רביעיה": 4, "רביעייה": 4, "רביעיית": 4, "רביעית": 4, "חמישיה": 5, "חמישייה": 5, "חמישיית": 5, "חמישית": 5, "שישיה": 6, "שישייה": 6, "שישיית": 6, "שישית": 6, "שמיניה": 8, "שמינייה": 8, "שמיניית": 8, "שמינית": 8, "עשיריה": 10, "עשירייה": 10, "עשיריית": 10, "עשירית": 10}
PACKW = {2: "זוג", 3: "שלישייה", 4: "רביעייה", 5: "חמישייה", 6: "שישייה", 8: "שמינייה", 10: "עשירייה"}
NEXT = defaultdict(Counter)
KNOWN = Counter()


def norm(t):
    t = t.replace("״", '"').replace("׳", "'").replace("`", "'").replace("´", "'").replace("’", "'").replace("''", '"').replace("–", "-").replace("\xa0", " ").replace("_", " ")
    t = KASHRUT.sub(" ", t); t = CODES.sub(" ", t)
    for r, b in OPEN: t = r.sub(b if callable(b) else (" " + b + " " if b else " "), t)
    return re.sub(r"\s+", " ", t).strip()


def words(t):
    """-> (the words that stay, how many are in the pack)"""
    t = norm(t)
    t = re.sub(r"(\d) ?ב ?-? ?1(?!\d)", r"\1ב1", t)
    t = re.sub(r"%\s*(\d+(?:\.\d+)?)(?!\d)|(\d+(?:\.\d+)?)\s*%", lambda m: f" {m.group(1) or m.group(2)}% ", t)
    t = re.sub(r"(?<![א-ת])(מס'?|מספר|שלב|מידה|גיל) ?\+?(\d+)", r"\1_\2", t)
    t = re.sub(r"([א-ת'])(\d)", r"\1 \2", t); t = re.sub(r"(\d)([א-ת]{3,})", r"\1 \2", t)
    t = SIZE.sub(" ", t); t = NOISE.sub(" ", t)
    t = re.sub(r"[()\[\]{}|\\*,;:!?=~^#@$<>]|(?<![א-תA-Za-z\d])-|-(?![א-תA-Za-z\d])|(?<=[א-ת])-(?=[א-ת])", " ", t); t = re.sub(r"/", " ", t)
    out, pk = [], 0
    for w in t.split():
        w = w.strip(".\"") if not re.search(r"\"[א-ת]$", w) else w.strip(".")
        w = w.strip("'") if not re.search(r"[גזצץתד]'$", w) else w.lstrip("'")
        if not w: continue
        if w in PACK: pk = PACK[w]; continue
        if re.fullmatch(r"[\d.,+\-xX]+|%|SIZE?|ML|GR|KG|PCS", w): continue
        out.append(w)
    return out, pk


def learn(ev):
    """which word usually follows which, and how many products every word is in — from every wording of every barcode"""
    NEXT.clear(); KNOWN.clear()
    for v in ev.values():
        seen, pairs = set(), set()
        for t, _, _ in v["n"][:12]:
            w, _ = words(t)
            if len(t) >= 19: w = w[:-1]                       # the last word may be cut
            seen |= set(w); pairs |= set(zip(["^"] + w, w))
        for w in seen: KNOWN[w] += 1
        for a, b in pairs: NEXT[a][b] += 1


def usual(w):
    """the usual spelling, for a word almost nobody writes this way"""
    if KNOWN[w] >= 6 or not re.search("[א-ת]", w) or len(w) < 4: return w
    c = A.VOC.get(A.skn(w))
    if not c: return w
    b, n = c.most_common(1)[0]
    return b if n >= 25 and KNOWN[b] >= 15 and abs(len(b) - len(w)) <= 2 else w


def one(t):
    """one wording -> (words, pack, what is wrong with it: 0 = nothing)"""
    raw = re.sub(r"\s+", " ", t).strip(); w, pk = words(t); bad = 0
    if not w: return w, pk, 9
    cut = 19 <= len(raw) <= 21 and re.search(r"[א-ת]$", raw) and w[-1].strip("'\"") and raw.endswith(w[-1][-2:])
    w = [usual(x) for x in w[:-1]] + [w[-1]]
    if cut:
        x, prev = w[-1], w[-2] if len(w) > 1 else "^"
        full = KNOWN[x] >= 25 and len(x) >= 3
        longer = Counter({y: n for y, n in NEXT[prev].items() if y.startswith(x) and y != x})
        same = NEXT[prev][x]
        if longer and longer.most_common(1)[0][1] >= 4 and longer.most_common(1)[0][1] >= .85 * (sum(longer.values()) + same): w[-1] = longer.most_common(1)[0][0]
        elif not full: bad += 3
    else: w[-1] = usual(w[-1])
    for x in w:
        if re.search(r"[א-ת]\.[א-ת]|^[א-ת]{1,3}\.$|[א-ת]\+", x) or re.fullmatch(r"[א-ת]['\"]?", x): bad += 2
        elif re.search("[א-ת]", x) and "_" not in x and KNOWN[x] < 3: bad += 1.5
        elif re.search(r"[א-ת][A-Za-z\d]|[A-Za-z][א-ת]", x) and "_" not in x and not re.fullmatch(r"\dב1", x): bad += 1
    return w, pk, bad


def name(v):
    """evidence of one barcode -> a name, or None"""
    if any(TOBACCO.search(t) for t, _, _ in v["n"]): return None
    best = None
    L = [(t, b, len(c)) for t, b, c in v["n"]] + [(t, 0, 0) for t, _ in v.get("d", []) if not re.search(r"בע\"?מ|רחוב|רח'", t) and len(t) < 70]
    pk = 0
    base = {A.skn(x) for t, _, _ in v["n"] for x in words(t)[0]}
    for t, b, c in L:
        if not b and not {A.skn(x) for x in words(t)[0]} & base: continue      # a description that talks about something else
        w, p, bad = one(t); pk = pk or p
        u = []
        for x in w:
            if x not in u: u.append(x)
        n = sum(1 for x in u if len(x) > 1)
        if n < 2 or n > 9: bad += 1
        s = -3 * bad + min(n, 7) + .3 * min(c, 5) - (1.5 if not b else 0)
        if best is None or s > best[0]: best = (s, bad, u)
    if not best or best[1] >= 1: return None
    u = best[2]; t = " ".join(u).replace("_", " ")
    t = re.sub(r"(\d)ב1", r"\1 ב-1", t); t = re.sub(r"\s+", " ", t).strip(" -+.")
    pc = [x for x in t.split() if x.endswith("%")]
    if pc and pc[0] != t.split()[-1]: t = " ".join([x for x in t.split() if not x.endswith("%")] + pc[:1])
    t = re.sub(r"(?: (?:עם|ללא|של|על|ו|תפו|בתוספת|מס'|מספר|מידה|שלב|לל|ב|ל|עד|או))+$", "", t)
    if len(t.split()) < 2 or not re.search("[א-ת]{2}", t) or VAGUE.match(t) or len(re.findall("[א-ת]{2,}", t)) < 1: return None
    if len(t.split()) == 2 and VAGUE.search(t): return None
    return t + (" " + PACKW[pk] if pk else "")


TAIL = re.compile(r"(?:\s+(?:כ?-?\d+(?:[.,]\d+)?\s*(?:ק\"ג|קג|גרם|גר'?|ג'?|מ\"ל|מל|ליטר|ל'?|ס\"?מ?|יח\S*)?|[א-ת]|גר'?|ג'|מהדרי?ן?|מהדר|ארוז|ארו|אר|פיט|סמ|ס\"מ|HK overseas|HK|overseas|מרלוג GSD|GSD|Germany|germany|SPA|HELLAS|יחי?'?|מארז))+$")
FIXES = [(re.compile(r"(?<![א-ת'])" + a + r"(?![א-ת'])"), b) for a, b in ((r"ציפס", "צ'יפס"), (r"וופל", "ופל"), (r"וופלים", "ופלים"), (r"אלומניום", "אלומיניום"), (r"קוטג", "קוטג'"), (r"אוסם", "אסם"), (r"היינקן", "הייניקן"), (r"תפוא", "תפוחי אדמה"), (r"תפו\"א", "תפוחי אדמה"), (r"גילט", "ג'ילט"), (r"מוקפא", "קפוא"), (r"מוקפאת", "קפואה"), (r"מוקפאים", "קפואים"), (r"מוקפאות", "קפואות"), (r"ס'מ", ""), (r"פת\.?", ""))]


def tidy_old(n):
    """a name from the first round: without a size / a lone letter / "ארוז" at its end, a cut last word completed, a word said twice once"""
    t = re.sub(r"\s+", " ", KASHRUT.sub(" ", n)).strip().replace("אנג ל", "אנג'ל")
    for r, b in FIXES: t = r.sub(b, t)
    t = re.sub(r"\s+", " ", t).strip(); u = re.sub(r" עד$", "", TAIL.sub("", t))
    if re.search(r"ו?ויסקי|קוניאק|(?<![א-ת])רום(?![א-ת])|שנה|שנים", t): u = t                                  # its age
    if re.search(r"(?:מס'|מספר|מידה|שלב|גיל|קוטר|פורטה|סמי קיט|נקה)$|^\S*$", u): u = t               # "נר מס' 3", "פורטה 6": the number is the name
    w = u.split()
    if len(w) > 2 and KNOWN[w[-1]] < 5 and re.search("[א-ת]$", w[-1]):
        c = Counter({y: k for y, k in NEXT[w[-2]].items() if y.startswith(w[-1]) and y != w[-1]})
        if c and c.most_common(1)[0][1] >= 3 and c.most_common(1)[0][1] >= .85 * sum(c.values()): w[-1] = c.most_common(1)[0][0]
    o = []
    for x in w:
        if x not in o or x == "דק" or re.match(r"\d", x): o.append(x)
    return " ".join(o) if len(o) and re.search("[א-תA-Za-z]{2}", " ".join(o)) else n


def label(k):
    """its size, only when a wording says it"""
    l, c = A.label(k); s = A.size(A.E[k])
    if A.THING.search(" ".join(t for t, _, _ in A.E[k]["n"][:3])) and "n" not in s[2]: return ""
    return l if c >= 2 or "n" in s[2] else ""


def more(PR, have, chain_of, chain_n, price, dept_of, min_all=5):
    """the products that weren't in the app: every barcode sold in 5+ branches (or in half the branches of its own small chain) that
    gets a proper name -> rows like prices2's items. One name = one product only when the prices agree; `have` = barcodes already in"""
    by = defaultdict(list); none = 0
    for k, v in A.E.items():
        if k in have or k.startswith("n:") or not v["n"] or not PR.get(k): continue
        n = len(PR[k])
        if n < min_all:
            c = Counter(chain_of(i) for i in PR[k])
            if n < 2 or not any(m * 2 >= chain_n[x] for x, m in c.items()): continue
        t = name(v)
        if not t: none += 1; continue
        by[" ".join(sorted(t.split()))].append((t, k, label(k)))
    out = []
    for l in by.values():
        l.sort(key=lambda x: -len(PR[x[1]])); t = l[0][0]; opts = {}
        for _, k, lab in l:
            o = opts.setdefault(lab, [lab or "", 0, []])
            if o[2] and abs(price(k) - price(o[2][0])) > .35 * max(price(k), price(o[2][0])): continue        # the same words, another thing
            o[2].append(k)
        d = Counter(dept_of(k) for o in opts.values() for k in o[2]); d.pop(-1, None)
        out.append([t, d.most_common(1)[0][0] if d else -1, list(opts.values()), sum(len(PR[k]) for o in opts.values() for k in o[2])])
    return out, none
