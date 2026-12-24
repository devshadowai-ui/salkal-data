"""סל קל — שם מוצר = מה זה + מה מיוחד בו + מותג (טל, 24 בדצמבר 2026), ואף פעם לא שני מותגים תחת שם אחד.

The brand of a barcode comes only from evidence, in this order:
  1. the hand-written name (names2: [name, kind, brand])      2. a brand word in any chain's own name for it
  3. the manufacturer the chains publish for it               4. its barcode's company prefix, when 90%+ of that company's
     products of the same kind (3+) carry one brand
No evidence -> the barcode is left out of the search list (still found by scanning) and listed in prices2/no-brand.txt.
Goods that have no brand by nature stay as they are: produce, goods weighed at the counter, eggs, in-store bakery.
"""
import re
from collections import Counter, defaultdict

NOT_BRAND = {"פרה", "מעולה", "כיף", "אקס", "מיה", "טבעי", "אורגני", "קלאסי", "ביתי", "טרי", "מקורי"}   # brand words that are also plain words
# words the hand-written list marked as a brand though they only say what the thing is
NO_BRAND = set("טיטולים לקקנים לקקן קיווי טקסטיל קרחונים קרחון פנקו קרמבו נאמס הרינג טופי עלים שלוקים לחיץ שיכר גזוז מיקס מרינדה בקר לפידונים אסאדו "
               "ירוקים חלבי פת נשנוש אלולוז קצף לברק בייגל ברוסקטה צפתית שקדי צ'דר גין פרצל באן וארניקי גיוזה וניל ארטיק נשכן זיפר טעם סטיקס סינטה מוצ'י "
               "ברכה מטיאס שמרים טריאקי טואלט גאודה בראוניז קורנפלקס מרסס אדום מלך ריחן און כוסמת טישו ריבה קוויאר הדרים סחלב פרלין בורבון דקל ברזל קטנה "
               "צומה גליליות קצפיות סנדוויצ'ון שלגון סביבון מיני זירו דל בלי פלוס פלטינום 5 12 D3 מובחר עשיר דקים שטוחים רחב תכלת נתח לימונית כפרי כפרית "
               "דאבל טריפל סופר ג'מבו סיני טרופי שמיניות טעמים לונגו לואיזה פלטה ז'אוול בר פראנוי מולטי קלאסיק קריספי קריספיות אקסטרא סקוטי מוסקטו "
               "גוורצטרמינר סרוולד קימל וינר צ'וריסוס צוריסוס שוקוצ'יפס בעלז מהדרין בחושה מחייב סמוצ'י שלגוני אובלי בונבון נפוליטנים קנקרס XL "
               "ללס לל זוג עוף חריף אישי משפחתי פרוביוטי מגה מאסק פיור פה נשמה פסגור".split()) | {'בד"ץ', "בד''ץ", "ביצי חופש"}
# real brands that are also everyday words: true when our own list says so, but no proof when a chain's name merely has the word
WEAK = set("נטו סושי שמיר פרג אדמה פוף וזלין קולון גפן תמר שדה מנה גרוס פרי מנורה גליל לקט אל שלווה פרנה פרוזן פנינה בייבי טהרה דפנה הימלאיה הדס סול אמול מחמאה "
           "מן פרו גלי אקסטרים עמק הבית גורמה קריסטל הפלא בלדי בלאדי פרש שורש קראנצ'י קראנץ' בלו לוטוס פיינט מרינה חושן ארומה ספיר אקסטרה סופט ורסאי סטייל "
           "פרימיום רוסטיק סולו אלגנט טעמי כתר רויאל ג'וניור ביו יהלום בלונדי טוויסטר בייסיק אסטייט שקד קידס סלסולי אורנים מקס גמבו יסמין שוהם סלים גולד בריז "
           "אומגה ביג תאי נוגה פרח טום טוטאל אביב טוסקנה ביס קונוס משי בלה השף מילאנו עננים מטרה טריו פס להב הל ספא אקו ריינבו לוקס סלנובה חוחובה נטורל דריי "
           "פאן בזק אמרלד גריי מינוט סילבר וויט לונדון סוויט סובה דובאי ספארי סטון פרוטי נרקיס פיה זפיר משומשו פלא נעם נועם אור טל דור יעד מאסטר תירוש הדר "
           "לה דה פריים מיקסים סיטי נייס טיפוח חן מור שף ביתן זהב הזהב כפיר טעים טופ קינג מג'יק סמי הפי הוט יש קליר פמילי עלמה טעם ריו נור ליים שמש שקדיה שושן "
           "פרוטאין נוגט נקי נקה יורו גו פלאש סטאר בסט אחלה גביע מאגדת בוס שלי מוטי טומי מאיר דני נטלי דניאל לונה סבא צבר כרמל גולן יבנה נגב תבור יובל רותם".split())
SPELL = {"קוטג תנובה": "תנובה", "קוטג' תנובה": "תנובה", "חלב תנובה": "תנובה", "אוסם": "אסם", "יוטבתה": "יטבתה", "עילית": "עלית", "וילי פוד": "ויליפוד", "וילפוד": "ויליפוד", "אחוה": "אחווה", "תפוציפס": "תפוצ'יפס", "ציטוס": "צ'יטוס",
         "פרי ניר": "פריניר", "פרי ניב": "פריניב", "ר.שמאי": "ר. שמאי", "ביטון יוחאי": "יוחאי ביטון", "מאסטרשף": "מאסטר שף", "מיימונס": "מימונס", "פנטה": "פאנטה",
         "פיוזטי": "פיוז טי", "גאטורייד": "גטורייד", "שימרית": "שמרית", "גלילנד": "ג'לילנד", "אלסבון": "אל סבון", "כייף": "כיף", "מאמא מיה": "מאמאמיה", "ממולדה": "מומולדה",
         "קיטקט": "קיט קט", "קיט קאט": "קיט קט", "קיטקאט": "קיט קט", "נסקפה": "נס קפה", "קרנצ'י": "קראנצ'י", "ואזלין": "וזלין", "ואניש": "וניש", "ווניש": "וניש", "ונייש": "וניש",
         "סנו בון": "סנובון", "סינבון": "סנובון", "סימילק": "סימילאק", "כלורקס": "כלורוקס", "סנסודין": "סנסודיין", "אנגל": "אנג'ל", "בר-מן": "ברמן", "בר מן": "ברמן",
         "אוריאו": "אוראו", "אנרגי": "אנרג'י", "אינרג'י": "אנרג'י", "טאץ'": "טאצ'", "לוואקר": "לואקר", "חמצמוצים": "חמוצמוצים", "פלומבר": "פלומביר", "מג'יק": "מג'יק",
         "ורטר'ס": "וורטר'ס", "ורטרס": "וורטר'ס", "וורטרס": "וורטר'ס", "לה-קט": "לה קט", "להקט": "לה קט", "סופרקט": "סופר קט", "סופר-קט": "סופר קט", "להפרוטה": "לה פרוטה",
         "סנסציה": "סנסציה", "נעם": "נועם", "היינקן": "הייניקן", "שוויפס": "שוופס", "ג'קובס": "ג'ייקובס", "קלית גת": "קליית גת", "פילטונה": "פיל טונה", "פתי בר": "פתיבר"}
BAD_MF = {"", "כללי", "כללית", "לא", "לא ידוע", "שונות", "שונים", "ללא", "אחר", "אחרים", "לא ידוע לא", "unknown", "none", "null", "general", "יצרן", "ספק", "יבואן", "יבוא"}
# sales companies that carry many makers' goods: their name on a product doesn't say its brand
SELLERS = ("דיפלומט", "שסטוביץ", "ליימן שליסל", "גלוברנדס", "סקל")
EGGS = {"ביצים", "ביצי חופש", "ביצים אורגניות", "ביצי אומגה", "ביצים אומגה", "ביצים טריות"}
PACK = (("שקית", r"שקית|בשקית"), ("קרטון", r"קרטון|בקרטון"), ("בקבוק", r"בקבוק|בבקבוק"))
WORD = re.compile(r"[א-ת]+(?:'[א-ת]*)?")
NOT_FAT = r"\s*(?:חלבון|פחות|יותר|קקאו|הנחה|מוזל|תוספת|טבעי|סחוט|פרי)"
VSTOP = set("מהדרין בדץ בד ץ בדצ עדה חרדית כשר כשרות לפסח פסח בהשגחת השגחה רבנות הרב שקית שקיות קרטון בקרטון בשקית ארוז ארוזה ארוזים "
            "מארז במארז אריזה אריזת חיסכון חסכון יח יחידות יחידה גרם גר ק ג קג קילו ליטר ל מ ל מל מיליליטר בקבוק בבקבוק פחית טרי טרייה טריים "
            "חדש חדשה מבצע אישי משפחתי גדול גדולה קטן קטנה בינוני מיני ענק ישראלי תוצרת הארץ פרוס פרוסות פרוסה שלם שלמה כ את של עם ו ב "
            "אורגני אורגנית אורגניים שומן מפוסטר מהומוגן הומוגני הומוגן מפוקח בפיקוח".split())


# fresh fruit & veg: the same word in a jar, dried, stuffed or roasted is another product ("כרוב ממולא" isn't "כרוב")
PROCESSED = re.compile(r"(?<!\S)ו?ב?(?:ממולא|מיובש|יבש|מוחמצ|מוחמץ|חמוצ|חמוץ|כבוש|מטוגנ|מטוגן|אפוי|אפויה|אפויים|צלוי|קלוי|מבושל|מרינדה|קוריאני|ווסבי|בטעמ|בטעם|צ'ילי|מתובל|מסוכר|קפוא|פרסי|משומר|מעושנ|מעושן|סלט|ריבת|מיצ|מיץ|ללא סוכר|פירה|צ'יפס)[א-ת]*")
# "without": different goods, and what a shopper must not miss. The chains write it many ways and cut it often
WITHOUT = (("ללא סוכר", r"(?:ללא|בלי|נטול)\s+(?:תוספת\s+)?סוכר|לל\"?ס|ל\"ס"), ("ללא גלוטן", r"(?:ללא|נטול)\s+גלוטן|לל\"?ג"),
           ("ללא לקטוז", r"(?:ללא|נטול)\s+לקטוז"), ("דל לקטוז", r"(?:דל|מופחת)\s+לקטוז"), ("נטול קפאין", r"(?:ללא|נטול)\s+קפאין"),
           ("ללא מלח", r"(?:ללא|נטול)\s+(?:תוספת\s+)?מלח|לל\"?מ"), ("ללא אבקה", r"(?:ללא|נטול)\s+אבקה"), ("ללא חמץ", r"(?:ללא|נטול)\s+חמץ"),
           ("ללא אלכוהול", r"(?:ללא|נטול)\s+אלכוהול"), ("ללא בישום", r"(?:ללא|נטול)\s+(?:בישום|בושם)"), ("ללא שמן", r"(?:ללא|נטול)\s+(?:תוספת\s+)?שמן"))
WITHOUT = [(k, re.compile(rf"(?<!\S)(?:{r})(?!\S)")) for k, r in WITHOUT]
SKEL = lambda w: re.sub(r"[וי'\"]", "", w)              # "קפוצ'ינו" = "קפוצינו", "שווייצרי" = "שויצרי"


def tidy(name, brand, common=()):
    """one spelling of a word, once: "קוטג' 9% קוטג תנובה", "אייס קפוצ'ינו קפוצינו", "חיתולים טיטולים", "לחמניות כוסמין לחמנ" """
    name = re.sub(r"(?<!\S)ללס(?!\S)", "ללא סוכר", name)
    name = re.sub(r"(?<!\S)ללג(?!\S)", "ללא גלוטן", name)
    bw = set(brand.split()) if brand else set()
    ws, out = name.split(), []
    cutb = len(ws) - len(brand.split()) if brand and name.endswith(" " + brand) else len(ws)
    for i, w in enumerate(ws):
        if i >= cutb: out.append(w); continue             # the brand itself is never touched
        if len(w) > 3 and re.match("[א-ת]", w) and w not in bw:
            if any(o != w and len(o) > 3 and (SKEL(o) == SKEL(w) and len(SKEL(w)) > 2 or w not in common and w[-1] != "י" and 0 < len(o) - len(w) <= 4 and len(w) >= 4 and o.startswith(w)) for o in out): continue
        if w == "במשקל" and w in out: continue
        if cutb < len(ws) and w in WEAK and w in bw and i and brand.split()[0] != w: continue         # "יוגורט פרו לימון דנונה פרו"
        out.append(w)
    if len(out) > 1 and out[0] == "חיתולים" and out[1] == "טיטולים": out = out[1:]
    return re.sub(r"(בטעם) (ללא סוכר) (.+)$", r"\1 \3 \2", " ".join(out)) if not brand else re.sub(rf"(בטעם) (ללא סוכר) (.+?) ({re.escape(brand)})$", r"\1 \3 \2 \4", " ".join(out))


def norm(s):
    s = re.sub("[׳`’]", "'", s.replace("״", '"'))
    s = re.sub(r"[{}*()\[\],;:/\\|_+]|(?<=[א-ת])[.\-](?=[א-ת\s])", " ", s)
    s = re.sub(r"(?<=[א-תA-Za-z])(?=\d)|(?<=\d)(?=[א-ת])", " ", s)
    return " " + " ".join(s.split()) + " "


def cut(name, brand):
    """the name without its brand"""
    return " ".join(re.sub(rf"(?<!\S){re.escape(brand)}(?!\S)", " ", name, count=1).split())


def clean_mf(m):
    m = re.sub(r"[\"'״׳]", "", m)
    m = re.sub(r"\(.*?\)|[.,\-/]|(?<!\S)(?:בע\s*מ|בעמ|ltd|inc|gmbh|תעשיות|תעשיית|מחלבות|מחלבת|מאפיית|מאפית|יקבי|יקב|ישראל|יבוא|ויבוא|שיווק|ושיווק|והפצה|הפצה|מזון|חברת|קבוצת|מפעלי|מפעל|מרכז שיתופי.*)(?!\S)", " ", m, flags=re.I)
    return " ".join(m.split()[:2])


def packs(sizes, VN, PR, dept):
    """milk in a bag and in a carton: two options of the product, not one (only when both exist in the same size)"""
    if dept != 1: return
    for lab in list(sizes):
        by = defaultdict(list)
        for v in sizes[lab][2]:
            t = norm(VN[v].most_common(1)[0][0])
            by[next((p for p, r in PACK if re.search(rf"(?<!\S)(?:{r})(?!\S)", t)), "")].append(v)
        if len([p for p in by if p]) < 1 or len(by) < 2: continue
        _, kg, _, _ = sizes.pop(lab)
        for p, vs in by.items():
            l = f"{lab} · {p}" if p else lab
            sizes[l] = [l, kg, vs, sum(len(PR[v]) for v in vs)]


def build(names, groups, gname, VN, VM, VK, VD, PR, PCT_RE):
    from prices2 import fnv
    PRO = names["p"]
    N = lambda v: VN[v].most_common(1)[0][0]
    cnt = Counter(b for n, _, b in PRO if b and re.search(r"[א-תA-Za-z]", b))
    kinds = {k for _, k, _ in PRO}
    BR = {b for b, c in cnt.items() if c >= 3 and len(b) >= 2 and b not in NOT_BRAND | NO_BRAND | WEAK and b not in kinds}
    first = defaultdict(list)
    for b in sorted(BR, key=len, reverse=True): first[b.split()[0]].append(b)

    def word(raw):                                            # the first brand word in a chain's name
        t = norm(raw)
        for w in t.split():
            for b in first.get(w, ()):
                if f" {b} " in t: return SPELL.get(b, b)
        return None

    def maker(v):
        c = Counter()
        for m, n in VM.get(v, {}).items():
            if any(x in m for x in SELLERS): continue
            q = clean_mf(m)
            if q.lower() in BAD_MF or not re.search(r"[א-תa-zA-Z]{2}", q): continue
            c[word(m) or q] += n
        if not c: return None
        b, n = c.most_common(1)[0]
        return b if n * 2 > sum(c.values()) else None         # the chains don't agree whose it is

    def own(pid):
        b = PRO[pid][2] if pid < 1_000_000 else ""
        return "" if b in NO_BRAND or not re.search(r"[א-תA-Za-z]", b) else SPELL.get(b, b)

    vids = [(v, pid) for pid, vs in groups.items() for v in vs]
    known, how = {}, {}
    mk = {v: maker(v) for v, _ in vids if not v.startswith("n:")}
    MC = Counter(b for b in mk.values() if b)
    for v, pid in vids:
        b = own(pid)
        if b: known[v], how[v] = b, "name"; continue
        c = Counter()
        w = word(gname[pid]) if pid < 1_000_000 else None     # the brand is in our own name, only not marked
        if w: known[v], how[v] = w, "name"; continue
        for raw, n in VN[v].items():
            w = word(raw)
            if w: c[w] += n
        if c: known[v], how[v] = c.most_common(1)[0][0], "word"; continue
        b = mk.get(v)
        if b and (MC[b] >= 3 or b in BR): known[v], how[v] = b, "maker"
    head = lambda pid: (gname[pid].split() or [""])[0]
    pre = defaultdict(Counter)
    for v, pid in vids:
        if v in known and len(v) == 13: pre[v[:10], head(pid)][known[v]] += 1
    for v, pid in vids:
        if v in known or len(v) != 13 or pid >= 2_000_000: continue
        c = pre.get((v[:10], head(pid)))
        if c:
            b, n = c.most_common(1)[0]
            if n >= 3 and n >= sum(c.values()) * .9: known[v], how[v] = b, "prefix"

    # "חלב" after "שוקולד" tells a kind of chocolate; learned from names of 3+ brands: such a word stays with the kind
    after = defaultdict(set)
    for n, k, b in PRO:
        if not b or n.startswith(b): continue
        w = cut(n, b).split()
        for i in range(len(w) - 1): after[w[i], w[i + 1]].add(b)

    def compose(base, kind, brand, extra):
        """(name, short name for the search)"""
        ex = f" {extra}" if extra else ""
        if not brand: return base + ex, ""
        if f" {brand} " not in f" {base} ": return f"{base}{ex} {brand}", ""
        rest, kind = cut(base, brand), " ".join(kind.split())
        rw = rest.split()
        if rw and rw[0] in ("יוגורט", "גבינה", "גבינת", "קפיר", "לבנה") and kind.split()[:1] == ["חלב"] and base.startswith(brand + " "): return f"{rest}{ex} {brand}", base   # "צוריאל יוגורט עיזים" of kind "חלב עיזים"
        if kind.endswith("בטעם") and base.startswith(brand + " "): return f"{kind} {' '.join(w for w in rw if not any(w[:4] == k[:4] for k in kind.split()))}{ex} {brand}", base
        if not base.startswith(brand + " ") and base != brand:
            if base.endswith(" " + brand): return f"{rest}{ex} {brand}", ""
            i = f" {base} ".split(f" {brand} ")[0].split()    # "שוקולד מילקה חלב", "קוטג' תנובה 9%" -> the brand goes last
            if "%" in rw[len(i)] or len(after[i[-1], rw[len(i)]]) >= 3: return f"{rest}{ex} {brand}", ""
            return base + ex, ""
        if brand in kind: kind = cut(kind, brand)
        if kind == "משקה קל" and brand in FIZZ: kind = "משקה מוגז"
        kw = kind.split()
        if not kw or kw[0] == brand.split()[0]: return base + ex, ""
        if rw and rw[0] in ("חלב", "מריר", "לבן") and ("שוקולד" in kind or "פרלין" in kind): kind, kw = "שוקולד", ["שוקולד"]
        elif rw and rw[0] == kw[0]: return f"{rest}{ex} {brand}", base      # "פריניר רוטב לשקשוקה" -> "רוטב לשקשוקה פריניר"
        elif rw and rw[0] in kw[1:]: rw = rw[1:]                             # "משקה מוגז" + "שוופס מוגז פירות"
        elif any(w in rw or "ל" + w in rw for w in kw): return base + ex, "" # it already says what it is
        rest = " ".join(rw)
        if rw and (len(after[kw[-1], rw[0]]) >= 3 or "%" in rw[0]): return f"{kind} {rest}{ex} {brand}", base
        return " ".join(f"{kind} {brand} {rest}{ex}".split()), base

    FIZZ = {b for _, k, b in PRO if k == "משקה מוגז"}
    WORDF = Counter()
    for c in VN.values():
        for w in set(WORD.findall(norm(c.most_common(1)[0][0]))): WORDF[w] += 1
    COMMON = {w for w, c in Counter(w for n, _, _ in PRO for w in set(n.split())).items() if c >= 8}     # whole words, not a word the chain cut short
    BW = {w for b in BR for w in b.split()} | {w for b in MC for w in b.split()}

    def special(v, base):                                     # what tells goods of one general name apart, in the chain's words
        out = []
        for w in WORD.findall(norm(N(v))):
            if w in base or w in VSTOP or w in BW or len(w) < 2 or WORDF[w] < 3 or w in out: continue
            out.append(w)
            if len(out) == 2: break
        return " ".join(out)

    def pct(v):
        t = N(v); m = PCT_RE.search(t)
        if not m or re.match(NOT_FAT, t[m.end():]): return None
        p = m.group(1).replace(",", ".")
        return p.rstrip("0").rstrip(".") if "." in p else p

    G, GN, AL, st, miss = defaultdict(list), {}, {}, Counter(), []
    for pid, vs in groups.items():
        dept = VD[pid].most_common(1)[0][0] if VD.get(pid) else -1
        if pid >= 2_000_000:                                  # fresh produce by its old name
            keep = [v for v in vs if not PROCESSED.search(norm(N(v)).replace(f" {gname[pid]} ", " "))]
            st["processed_out"] += len(vs) - len(keep); G[pid] += keep; GN[pid] = gname[pid]; continue
        base0 = re.sub(r"(?<!\S)(?<!בד\"ץ )בעלז(?!\S)", 'בד"ץ בעלז', gname[pid])
        kind, pbrand = (PRO[pid][1] if pid < 1_000_000 else ""), own(pid)
        if pbrand and PRO[pid][2] != pbrand and f" {PRO[pid][2]} " in f" {base0} ": base0 = f" {base0} ".replace(f" {PRO[pid][2]} ", f" {pbrand} ").strip()
        egg = pid >= 1_000_000
        general = not egg and not pbrand and len(base0.split()) <= 2
        pcs = {v: pct(v) for v in vs}
        kgs = {v: VK[v] * 2 > sum(VN[v].values()) for v in vs}
        many_p, many_k = len({p for p in pcs.values() if p}) > 1, len(set(kgs.values())) > 1
        for v in vs:
            b, kg, loose = known.get(v), kgs[v], v.startswith("n:")
            free = kg or egg or dept == 0 or (loose and dept == 4)       # no brand by nature
            if not b and not free:
                miss.append((len(PR[v]), base0, N(v), v, "; ".join(m for m, _ in VM.get(v, Counter()).most_common(3)))); st["no_brand"] += 1; continue
            base = base0; ex = special(v, set(base.split())) if general else ""
            p = pcs[v]
            if p and (many_p or (dept == 1 and "%" not in base and float(p) <= 60)):
                base = " ".join(PCT_RE.sub("", base).split()); ex = f"{ex} {p}%".strip()
            if kg and many_k: ex = f"{ex} במשקל".strip()
            t = norm(N(v)); has = f" {base} {ex} "
            for lab, rx in WITHOUT:
                if rx.search(t) and not rx.search(has.replace("ללס", "ללא סוכר")) and lab.split()[1] not in has: ex = f"{ex} {lab}".strip()
            if "לקטוז" in base.split() and not re.search(r"(?:ללא|נטול|דל) לקטוז", base):      # "חלב לקטוז": which one — only when the chain says it
                w = next((l for l, rx in WITHOUT if "לקטוז" in l and rx.search(t)), "")
                if w: base = " ".join(base.replace("לקטוז", "").split()); ex = f"{ex} {w}".strip()
            nm, al = compose(base, kind, b, ex)
            nm = tidy(" ".join(nm.split()), b, COMMON)
            q = pid if nm == base0 else 3_000_000 + fnv(nm) % 1_000_000
            while q in GN and GN[q] != nm: q += 1
            G[q].append(v); GN[q] = nm; VD.setdefault(q, VD.get(pid, Counter()))
            if al: AL.setdefault(q, al)
            st["by_" + how.get(v, "nature")] += 1
    miss.sort(reverse=True)
    tot = sum(len(PR[v]) for v, _ in vids); out = sum(m[0] for m in miss)
    st["no_brand_pct"] = round(100 * out / max(tot, 1), 1)
    rep = [f"{len(miss)} ברקודים בלי מותג ({st['no_brand_pct']}% מהמדפים)", "", "סניפים | השם שלנו | השם אצל הרשת | ברקוד | יצרן כפי שהרשתות כתבו"]
    rep += [" | ".join(map(str, m)) for m in miss] + ["", "יצרנים ששימשו כמותג:"]
    rep += [f"{b} {n}" for b, n in Counter(known[v] for v in known if how[v] == "maker").most_common()]
    return G, GN, AL, {"stats": dict(st), "report": "\n".join(rep)}
