"""What produce.py, counter.py and scoop.py couldn't read and is still in no product (Tal, 27 Dec 2026: "add everything that has mostly no barcode":
fruit and vegetables, meat, fish, cheese, cold cuts, nuts, pastry). Last of the three, only names without a real barcode.
  1. fruit / vegetables whose every word produce.py knows join the product of that name.
  2. the rest keep the chain's own words, put in order: short forms opened, glued words parted, packing words out, a word cut at the end
     completed only from another chain's fuller name. Nothing is joined unless the words are the very same and the prices agree.
By weight only where the chains mark it or write it (`weighed`); looks like a kilo's price but nobody says so -> stays out (Tal: "don't guess, check")."""
import re
from collections import Counter
from counter import fnv, KOSHER, typo
import produce, scoop

APART = []
W = lambda s: s.split()
GROUPS = [(3, r"^(מיני )?(פסטרמ|נקניק|סלמי|קבנוס)"), (1, r"^(גבינ|גאוד|ברי |בולגרית|צפתית|פטה|צ'דר)"), (4, r"^(רוסטיק|לחם |לחמני|בגט)"), (2, r"^(שייטל|צלי |אנטריקוט|סינטה|כתף )"), (3, r"סלט(?!ה)|מטבוחה|חציל|איקרה|זיתי|חמוצי|מטיאס|הרינג|אנטיפסטי"), (4, r"^לחם|^חלה|^חלות|לחמני|^פית[הו]|בגט|בורקס|בורקיטס|מאפה|מאפי |קרואסון|רוגל|סופגני|ג'בטה|שנק |פילו |פילאס|^כיס |שטרודל|גביניות|אוזני פיל|קוקיס|^עוגי|^עוגת|קשקוואל בצק|אוזני המן|סמבוסק|ג'חנון|מלאווח"),
          (3, r"נקניק|פסטרמ|סלמי|קבנוס|מורטדלה|שינקן|סרוול|רוסטביף|פרושוטו|קורנביף|חזה הודו (ברביקיו|מעושן|דבש|בגריל|צלוי)|מעושן חזה|כתף בקר ב"),
          (1, r"גבינ|גאוד|מוצרל|פטה\b|קממבר|\bברי\b|צפתית|בולגרית|לאבנה|לבנה אבו|אמנטל|פרמז|ריקוטה|צ'דר|רוקפור|מנצ'?[סג`]|פטינה|חריץ|דנבלו|קשקבל|נפוליאון|\bנו?עם\b|\bעמק\b|גלבוע|סנט מור|מסקרפונה"),
          (2, r"אמנון|סלמון|לברק|דניס|בורי|קרפיון|פורל|נילוס|בקלה|הליבוט|מרלוזה|טונה (אלבקור|אדומה|כהה|בהירה)|^דג |ראש דג|מקרוסקה|פילה באס|קציצ[הו]ת? דג"),
          (2, r"עוף|הודו|אווז|ברווז|\bבקר|כבש|טלה|\bעגל|אנטריקוט|קבב|המבורגר|שניצל|צלי|פרגי|כנפי|כרעי|שוקיי|ירכיי|\bבשר|אסאדו|סינטה|שווארמה|שוארמה|סטייק|שריר|צלעות|אוסובוקו|\bכתף|פילה מדומה|עצמות מח|גידים|טחול|קוקטייל טרי|קרעה|פיקניי?ה|דנוור|מעורב ישראלי|גולש|\bכבד"),
          (9, r"אגוז|שקד|פיסטוק|קשיו|פקאן|בוטן|בוטנים|גרעי?נ|גרעין|צימוק|חמוצי|מיובש|צנובר|קבוקים|מקדמיה|בונדוק|פיצוחים|חמניות קלופות|חומוס קלוי|חטיף יפני|פירות יבשים|פירות אקזוטיים|^תמר"),
          (10, r"חלו?[בו]ה |סוכריות|פרלינים|לקריץ|אצבעות שוקולד")]
GROUPS = [(d, re.compile(p)) for d, p in GROUPS]
NOT = re.compile(r"(?<!\S)וולט(?!\S)|לעובד|עובד |קפה ו|קשיות|\d\s*ב\s*-?\s*\d|(?<!\S)ב-?\d|[{}%]\s*[{}]|^[א-ת] |אושן|גרעיני תירס|לקט ל|לקישוט|צ'יפס|ציפס|חט\.|חטיף (שוקולד|קרמל|בטעם)|פרוזן|תפוזינה|מרק|קמח|בטעם|סילאן|ממרח|שמן |חטיפי|נשנושי|אבקת|מלח |תבלי|לכלב|לחתול|יין|בירה|משקה|מים |שוקולד (פרה|מריר|חלב)|קרקר|גלידה|רוטב|פחם|אקונומ|מגב|כלי |סט |מזון|ריבת|וופל|ופל|דגני|פתיתים|קוסקוס|מגש ל|תבנית|חותך|קופס|פיקדון|פקדון|שקית גופי|טלית|מטלי|נייר|צעצוע|סיר |מחבת|יוגורט|מעדן(?! מטיאס)|פודינג|לחמית|סיגר|טבק|תרסיס|בושם|קרם |שמפו|כדורי ש|מחית|סרדינ|טונה סטאר|מיץ|נקטר|אורז|בקבוק|סלסלה לחג|תערובת ל|מנה חמה|ביצי|פירורי|סיגליות|בצק|מיקס|אבזר|אביזר|קדאיף|טירמיסו|חלב |נטורינה|מרגרינה|חמאה \d|ערכת|פטיסייר$|תו קני")
OPEN = [(r"מופשר(?=מוכ|חלק)", "מופשר "), (r"עגל(?=מעובד)", "עגל "), (r"(?<!\S)מח\s?\.", "מחפוד "), (r"(?<!\S)ע\s?\.\s?ע(?!\S)", "עם עצם"), (r"(?<!\S)צ\s?\.\s?(?=כתף)", "צלי "), (r"(?<!\S)פ\s?\.\s?(?=הודו|צלויה)", "פסטרמה "), (r"(?<!\S)פטר'?\s(?=שמפ|חורש)", "פטריות "), (r"לאבנהזעתר", "לאבנה זעתר"), (r"במשק(?=\s|$)", " "), (r"(?<=[א-ת]{4})פ\s?\.\s?ע\b", " עם פס עור"), (r"(?<!\S)ג\s?\.\s?צהובה|גבנ\"צ", "גבינה צהובה "), (r"-\s?משק?\b", " "), (r"\bטרי\s*/\s*מצונן\b", "טרי"), (r"\bמעו(?=\s|$)", "מעובד"), (r"\bבטעמי(?=\s|$)", "בטעמים"), (r"\bכוס?ברה גומי\b", "כוסברה"), (r"\bפטרוזיליה גומי\b", "פטרוזיליה"), (r"(?<=[א-ת])\s-\s?לה(?=\s|$)(?!\s*מ)", " לה מרשה"), (r"מחיר לפי\s*משקל|מחיר לפי\S*|לפי משקל|קצביה|קצבייה|\(עצמי\)|\bעצמי\b|מחיר$|שקילה\S*", " "), (r"\bח\s?\.\s?ט\b\.?|\bח\.\s?(?=טרי)", "חלק טרי " ), (r"\bחלק טרי\s+טרי\b", "חלק טרי"), (r"(?<!\S)ב\s?\.\s?(?=טחון|חזה|צלי|כתף)", "בשר "), (r"(?<!\S)פ\s?\.\s?(?=מדומה)", "פילה "), (r"(?<!\S)פ\s?\.\s?(?=יבש)", "פירות "), (r"(?<!\S)(גב|ג|גבנ)\s?\.\s?(?=[א-ת])", "גבינת "), (r"\bפסט\.\s?", "פסטרמה "),
        (r"\bפטר'?\s(?=שמפ|חורש|יער)", "פטריות "), (r"\bט\.(?=[א-ת])", "בטעם "), (r"\bלה\s?(מרשה?|מר|מ)?$", "לה מרשה"), (r"תפו\s*[\"'`]?\s*[אע]\b", 'תפו"א'), (r"\bש?ל?קיל\b|\bשקיל\b", " במשקל "), (r"גבנ\"צ", "גבינה צהובה"), (r"\bתפ\b", " "), (r"\bצ\s?'?\s?דר\b", "צ'דר"), (r"\bשווי?ארמה\b|\bשוארמה\b", "שווארמה"), (r"\bקטנ$", "קטן")]
OPEN = [(r"שמפניון", "שמפיניון"), (r"פילסב(?=\s|$)", "פילסברי"), (r"א\s?\.?\s?חלב נ\S*", " אבקת חלב נוכרי "), (r"בק\"ג", " "), (r"-(?=\s?אבקת)", " "), (r"\*?מבצע\*?", " "), (r"\bסול הולנד?(?=\s|$)", "סול הולנדי"), (r"ארטישוק ירוש(?=\s|$)", "ארטישוק ירושלמי"), (r"שפת הים", " "), (r"אירופ(?=\s|$)", "אירופאי"), (r"בעישו(?=\s|$)", "בעישון"), (r"\bב?וו?אקו?ם?(?=\s|$)", " "), (r"בציפ(?=\s|$)", "בציפוי"),
        (r"טורטונית", "טרוטונית"), (r"הרינד(?=\s)", "הרינג"), (r"פוטיט ", "פוטית "), (r"אילתית", "אלתית"), (r"ג\s?\.\s?וילי", " וילי"), (r"תוצרת \S+", " "), (r"\bפאפי+ה\b|\bפאפייה\b", "פפאיה"), (r"\bפג'ויה\b|\bפגויה\b", "פיג'ויה"), (r"\bקארע\b|\bקרעא\b", "קרע"), (r"\bמונצגו\b|\bמנצגו\b", "מנצ'גו"), (r"\bתפוא\b", 'תפו"א'), (r"(?<!\S)מס'?\s+(?=\d)", " מס' ")] + OPEN
OUT = set(W("מבצע מוזל רכיבים שומן ממותג במשקל משקל משק מש ארוז ארוזה ארוזים ארוזות מארז אריזה אריזת מגש במגש מגשים שקית בשקית תפזורת בתפזורת ק\"ג קג קילו לק\"ג יחידה יח' ליח' בודד צרכני מקוצב מקוצבת מקוצבות מוביל מחי דיל שופ שופרסל שלי קרפור ויקטורי ויקטוריה יוחננוף ישראל ישראלי תוצרת הארץ כשר כשרה בפיקוח וואקום בוואקום פלסטיק מעדנייה מעדניה נז ייבוא יבוא אריזות"))
WORD = {"מוכ": "מוכשר", "מופ": "מופשר", "מוכש": "מוכשר", "מוכשרת": "מוכשר", "מופשרמוכ": "מופשר", "פרימי": "פרימיום", "פרימ": "פרימיום", "פרמיום": "פרימיום", "קפא": "קפוא", "קפואה": "קפוא", "משולש": "", "חתוכה": "חתוך", "בוטן": "בוטנים", "שקד": "שקדים", "צימוק": "צימוקים", "סטיק": "סטייק", "אנטרקוט": "אנטריקוט", "מחיר": "", "גבנצ": "גבינה צהובה", "לל\"ע": "ללא עצם", "עע": "עם עצם", "ע\"ע": "עם עצם", "בסיגנון": "בסגנון", "מחפו": "מחפוד", "דנבר": "דנוור", "ארגנטינ": "ארגנטינה", "חריץ": "", "חריצי": "", "מופשרמוכש": "מופשר מוכשר", "פרוסדק": "פרוס דק", "מצונן": "טרי", "ופט": "ופטריות", "דק דק": "דק", "גאודת": "גאודה", "פסטרממיה": "פסטרמה", "קריספ": "קריספי"}
SIZE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(ק\"ג|קילו|גרם|גר'?|ג'?|יחידות|יח'?)(?![\wא-ת\"'%])\.?")


DEPOSIT = re.compile(r"פי[קק]?דון|פקדון|תו קני|שקית? ?(גופי|קופה|שרות|נשיאה|למכירה)|שקיות (נשיאה|ניילון)|פטור מעמ")          # not products


def vocab(raws):
    """whole words the chains use often -> to part words that were glued ("דקפרימיום" -> "דק פרימיום")"""
    c = Counter(w for r in raws for w in re.findall(r"[א-ת]{2,}", r)); return {w for w, n in c.items() if n >= 25}


TAIL = r"\s(מספר|מס'|מחלבת|לה מר|שו|בסגנון|מסוג|ללא|וללא|עם|של|על|בלי|או|כולל|בתוספת|בתיבול|לה|לפי|[א-ת])$"
BARE = {"לפרגיות", "הולנדית", "מסוג", "דג", "בשר", "גבינה", "גבינת", "נקניק", "עוף", "בקר", "הודו", "מאפה", "כבש", "עגל", "סלט"}

PL = {**scoop.MANY, "אמריקאי": "אמריקאים", "ספרדי": "ספרדים", "יווני": "יווניים"}


def agree(t):
    w = t.split()
    if w[0] in ("בוטנים", "שקדים", "צימוקים"): w[1:] = [PL.get(x, x) for x in w[1:]]
    if w[0] == "גבינת" and len(w) > 1 and w[1] in ("צהובה", "בולגרית", "צפתית", "קשה", "לבנה"): w[0] = "גבינה"
    return " ".join(w)


def clean(raw, V, full=None):
    """-> (name, size, kashrut kept in the name, says it is weighed) or None"""
    s = " " + re.sub(r"[״”“]", '"', raw).replace("׳", "'").replace("`", "'").replace("''", '"') + " "
    says = bool(re.search(r"משקל|במישקל|שקיל|תפזורת|לק\"?ג|מחיר לפי|(?<!\d)(?<!\d )ק\"?ג\s*$", s))
    for a, b in OPEN: s = re.sub(a, b, s)
    m = SIZE.search(s); size = ""
    if m and not (float(m[1].replace(",", ".")) == 1 and m[2] in ('ק"ג', "קילו") and says):
        u = m[2]; size = f"{float(m[1].replace(',', '.')):g} " + ('ק"ג' if u in ('ק"ג', "קילו") else "יח'" if u.startswith("יח") else "גרם"); s = s.replace(m[0], " ", 1)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*%", r" \1% ", s); s = re.sub(r"\bמס'?\s*'?(\d+)", r" מספר_\1 ", s); s = re.sub(r"(?<=[א-ת])[.](?=[א-ת\s])|[()\[\]{}*!_](?!\d+ )|[,;:~]| - |-(?=\s)|\s-|\.(?=\s)", " ", s.replace("מספר_", "מספר~")).replace("מספר~", "מספר ")
    s = re.sub(r"\s*[/+]\s*", " / ", s); s = re.sub(r"(?<!\S)/\s*$|(?<!\S)/(?=\s*$)", " ", s)
    out, kos = [], []
    ws = s.split()
    for i, w in enumerate(ws):
        w = w.strip("'") if w not in ("יח'",) else w
        w = WORD.get(w, w)
        for w in w.split() or []:
            if w in OUT or w == "**": continue
            if w in KOSHER: kos.append(KOSHER[w]); continue
            if re.fullmatch(r"[א-ת]{6,}", w) and w not in V:
                k = [(w[:j], w[j:]) for j in range(2, len(w) - 1) if w[:j] in V and w[j:] in V and max(j, len(w) - j) >= 4 and min(j, len(w) - j) >= 2 and (min(j, len(w) - j) > 2 or w[:j] in ("דק", "עם") )]
                if len(k) == 1:
                    for x in k[0]:
                        if x not in OUT and x not in out: out.append(WORD.get(x, x) or x)
                    continue
            if w not in out or w == "/": out.append(w)
    while out and (out[-1] == "/" or re.fullmatch(r"[א-ת]|ללא|וללא|עם|של|על|בלי|מן|או|כת|ה|כולל|בתוספת|בתיבול|בסגנון|לה|לפי|לא|ארו|במ|בד|מכיל|ח|א|קג|ומי|ופ", out[-1])): out.pop()
    while out and out[0] == "/": out.pop(0)
    if not out or len(out) > 8 or any(re.search(r"[A-Za-z]|\d{3,}|X", w) for w in out): return None
    t = " ".join(out).replace(" / ", "/")
    t = agree(t)
    return t, size, next((x for x in ('בד"ץ', "מהדרין", "חלק") if x in kos), ""), says


# weighed by the chain's own mark: also the names the rules above are careful with (Tal, 28 Dec: "put in the meat, cheese, fish, produce and spices that are left")
MORE = [(7, r"^(פפריקה|כמון|תבלין|תבליני |תבלינים /|פלפל (שחור|לבן|אנגלי|שטה|שאטה|סודני|4 עונות|מתוק (גרוס|שלם)|גרוס)|פלפלת 4|אבקת שום|חוויג|חווי?א[גג']|חוואג|קצח|קינמון|קימל|ציפורן|כורכום|הל (טחון|שלם)|בהרט|קארי|סומק|זעתר טחון|עלי דפנה|כוכבי אניס|ינסון|זנגביל|זנגויל|גינגי?ר (טחון|מופחת)|שום (גבישי|פרוס)|בצל מטוגן|ראס אל|חילבה|מלח (לימון|ים)|כוסברה טחונה|שומשום|פרג$|תערוב\S+ לאורז|מיקסים לאורז|עשבי תיבול|זעפרן|אורגנו)"),
        (0, r"^(חזרת|שום|ענב|ענבי|ענבים|חבוש|פול ירוק|גויבות?|שזיפון|קסב?יה|קולרבי|אגס|אגסים|פטריות|קארע|קרעא?$|פפאיה|פאפי[יא]?ה?|פגויה|פג'ויה|אנונה|דלורית|קוסב?ייה|פרסה|תפוז|תפוזינה|פלפל (כהה|מתוק|רומ|טינקרבל|נהריה|שושקה)|עגבניה שרי|קובו|ירקות שורש|פומלה)"),
        (2, r"^(פילה|חזה|נתח|נתחי|שפיץ|צאך|צוואר|לשון|זנב|צלעות|שריר|כף |רצועות|שפונדרה|דלמוניקו|איירון|פלאט|גולש|קוקטייל|ספריבס|ספרייס|דנוור|דנבר|לב |ראשי סלומון|אונטרי[בף]|לוקוס|סרדין|סרדינים|ברבוניה|בר ים|מקרל|רוטבש|פלמידה|פלאונדר|מושט|נסיכת|כנף|כתף|עוף|שומן|מעורב$|מעורב ישראלי|כל הבשר|גריל דג|קוריושקה|ביצי דג|לקס)"),
        (3, r"^(מרט?דלה|קורנדביף|בוזנינה|בייקון|רו בייקון|ברזאולה|שולטר|שפק|מוסקובסקיה|פריזר דוקטורסקיה|מונטניולו|מייאסי|שינקין|חטיפי קבנוס)|ברוטב|^(לטקס|פירה|גרטן|לזניה|קובה|אמפנדס|קנישס|פסטה|פלוב|מפרום|כיסונים|בלינצס|מוקפץ|רביולי|קציצות|אורז (לבן|מלא|מוקפץ|אטריות|עם))"),
        (1, r"^(קאשקבל|גרוייר|מארז חלומי|חלומי|בריזה|קצוטה|דנאבלו|מונצגו|מנצגו|אולד אמסטרדם|שמנות|חצי קשה|צהובה|תחליף (צהובה|גבינה)|כדורי (לאבנה|מוצרלה)|לבנה (עיזים|טבעי)|קממבר|לאבנה|עמק|גלבוע|סנט|מוצרלה)"),
        (10, r"^(נוגט|רחת לוקום|זנגביל מסוכר)"), (4, r"^(מקל פילו|אוזניים מתוקות|מיני שטרודל|מאפה נקניקי)")]
MORE = [(d, re.compile(p)) for d, p in MORE]
VAGUE = re.compile(r"^(תבלין|תבלינים.*|תבליני|פילה|פילה (טרי|לבן|לבן טרי)|חזה( (מס'|מספר) ?\d+)?|נתח|צוואר|לשון|כתף|שריר|צלעות|עוף|כנף|שומן|ענבים|כפיר|מעושנת.*|פטריות|שום|מארז.*|תפוז|רצועות|קציצות|ברוטב|צהובה|גבינה|.*קבוצה.*|.*מבצע.*|.*עובד|.*וולט.*|.*משלוח.*|כל הבשר)$|פי[קק]?דון|פקדון|שקית|תו קני|מוצר בשר|(?<!\S)לט$")


# produce the chains sell by the piece, the bunch or in a tray: the name as it is written -> name, how it is sold
UNIT = [(r"אננס( טרי)?( שלם| יחידה)?( ישראלי?| ייבוא| יבוא)?", "אננס", "יחידה"), (r"חסה( עגולה)?( ישראל)?", "חסה", "יחידה"), (r"חסה אמריקאית", "חסה אמריקאית", "יחידה"), (r"כרובית( ליח'?| יחידה)", "כרובית", "יחידה"), (r"ברוקולי יחידה", "ברוקולי", "יחידה"),
        (r"שורש פטרוז\S+( ארוז)?", "שורש פטרוזיליה", "מארז"), (r"פטר\S* שמפ\S+( יחידה)?( ארוז)?", "פטריות שמפיניון", "מארז"), (r"פטריות פורטובלה( יחידה)?", "פטריות פורטובלו", "מארז"), (r"פטריות יער יחידה", "פטריות יער", "מארז"), (r"(מארז )?תות שדה( מארז| יחידה)?", "תות שדה", "מארז"),
        (r"רביעיית שום", "שום", "4 יח'"), (r"(מארז )?שום( יבש)?( ארוז)?( ייבוא)?( יח'?)?( תוצרת סין)?", "שום יבש", "מארז"), (r"עירית( ארוזה?| תפזורת| ישראל)?", "עירית", "צרור"), (r"טימין( ארוז| ישראל)?", "טימין", "צרור"), (r"ג'?ינג'?ר( ארוז)?", "ג'ינג'ר", "מארז"),
        (r"כוסברה( רגילה)?( לא ארוז| תפזורת| ישראל)", "כוסברה", "צרור"), (r"פטרוזיליה( רגילה)?( לא ארוז| תפזורת| ישראל)", "פטרוזיליה", "צרור"), (r"נענע( רגילה)?( לא ארוז| תפזורת| ישראל)", "נענע", "צרור"), (r"שמיר( רגיל)?( לא ארוז| תפזורת| ישראל)", "שמיר", "צרור"),
        (r"קיווי ארוז ירוק|קיווי ירוק ארוז", "קיווי", "מארז"), (r"קיווי (זהוב|צהוב|זהב) ארוז", "קיווי זהוב", "מארז"), (r"אוכמניות( יחידה| ארוז)", "אוכמניות", "מארז"), (r"ענבים אדום מארז", "ענבים אדומים", "מארז"), (r"מלפפון מיני( ארוז)?", "מלפפון מיני", "מארז"), (r"ראשי קוקוס|קוקוס (יחידה|שלם)", "קוקוס", "יחידה"),
        (r"חמציץ", "חמציץ", "מארז"), (r"פלפל ביס מתוק", "פלפל ביס מתוק", "מארז"), (r"בצל שלות", "בצל שאלוט", "מארז"), (r"ירק סלרי אמריקאי", "סלרי אמריקאי", "יחידה"), (r"פק צ וי", "פאק צ'וי", "יחידה"), (r"צ ילי אדום", "צ'ילי אדום", "מארז"), (r"נבטי עדשים", "נבטי עדשים", "מארז"), (r"נבטי בצל", "נבטי בצל", "מארז"), (r"תות שדה סלסלה קטנה 250 גרם ליח'", "תות שדה", "250 גרם")]
UNIT = [(re.compile(p), n, l) for p, n, l in UNIT]


def unit(raw):
    t = re.sub(r"\s+", " ", re.sub(r"[*.]+", " ", raw.replace("`", "'"))).strip()
    m = re.fullmatch(r"(?:\d+ג' )?(תבלין \S+(?: \S+){0,3}?|פפריקה \S+(?: \S+)?|כמון \S+|כוסברה \S+|פלפל (?:שחור|לבן|אנגלי) \S+|אבקת שום)(?: 80 ג')? קופסא", t)
    if m: return m[1], "קופסה", 7
    return next(((n, l, 0) for p, n, l in UNIT if p.fullmatch(t)), None)


def group(name, kg=0):
    if kg and not VAGUE.search(name):
        d = next((d for d, p in MORE if p.search(name)), None)
        if d is not None: return d
    if NOT.search(name): return None
    return next((d for d, p in GROUPS if p.search(name)), None)


def apply(rows, options, PR, raw, cheapest, weighed=None, house=None, least=10):
    mid = lambda vs: (lambda p: p[len(p) // 2] if p else 0)(sorted(x for v in vs for x in PR[v].values()))
    have = {v for o in options.values() for x in o for v in x[2]}
    left = [v for v in PR if v.startswith("n:") and v not in have and PR[v] and not DEPOSIT.search(raw(v)) and not typo(raw(v), mid([v]))]
    V = vocab([raw(v) for v in PR if v.startswith("n:")]); unsure, st = [], Counter()
    byname = {}
    for r in rows:
        if r[1] == 0 and len(options[r[2]]) == 1 and options[r[2]][0][1]: byname.setdefault(r[0], r)
    def agrees(v, vs):           # in the branches that sell both: the prices within 25%
        low = {}
        for x in vs:
            for i, p in PR.get(x, {}).items(): low[i] = min(p, low.get(i, p))
        g = sorted(max(PR[v][i], low[i]) / min(PR[v][i], low[i]) for i in PR[v] if i in low)
        return not (len(g) >= 3 and g[len(g) // 2] > 1.25)
    ids = set(options); touched = {}
    def add(name, dep, lab, kg, vs, base, brand=""):
        pid = base + fnv(f"{name}|{lab}")
        while pid in ids: pid += 1
        ids.add(pid); options[pid] = [[lab, kg, vs]]
        rows.append([name, dep, pid, 1, lab, len(set().union(*[PR[v] for v in vs])), "", brand, "", cheapest(options[pid], PR)])
        return rows[-1]
    # 1. fresh produce
    done, new = set(), {}
    for v in sorted(left, key=lambda v: -len(PR[v])):
        if re.search("מיובש|קלוי|אורז |סלט|כבוש", raw(v)): continue
        t = produce.name_of(raw(v))
        if not t: continue
        c = clean(raw(v), V); r = byname.get(t); kg = weighed(v) if weighed else True
        if c and c[1] or re.search(r"יחידה|ליח|\bיח'", raw(v)): kg = False
        if r is not None:
            o = options[r[2]][0]; m = mid(o[2])
            if not kg or not m / 2.2 <= mid([v]) <= m * 2.2 or not agrees(v, o[2]): st["fresh_apart"] += 1; APART.append((len(PR[v]), raw(v), t, mid([v]), m, kg)); continue
            o[2].append(v); touched[r[2]] = r; done.add(v); st["fresh_joined"] += 1
        elif kg: new.setdefault(t, []).append(v)
    for t, vs in new.items():
        if len(set().union(*[PR[v] for v in vs])) >= 5: byname[t] = add(t, 0, 'לק"ג', 1, vs, 40_000_000_000); done |= set(vs); st["fresh_new"] += 1
    # 2. the chain's own words
    got = {}
    for v in left:
        if v in done: continue
        if not (weighed and weighed(v)):
            u = unit(raw(v))
            if u: got[v] = (u[0], u[1], "", False, u[2], False); continue
        c = clean(raw(v), V)
        if not c or len(c[0]) < 3: continue
        w = int(bool(weighed and weighed(v))); d = group(c[0], w) if w or produce.name_of(raw(v)) is None else None
        if d is None: continue
        t, size, k, says = c; t = {"מעורב": "מעורב ישראלי"}.get(t, t); got[v] = (t, size, k, says, d, len(raw(v).strip()) >= 18)
    whole = Counter(); 
    for v, x in got.items(): whole[x[0]] += len(PR[v])
    names = sorted(whole)
    import bisect
    def finish(t):              # "גבינת צ'דר אנגלית כת" -> the one fuller name that goes on from it
        i = bisect.bisect_right(names, t); go = []
        while i < len(names) and names[i].startswith(t): go.append(names[i]); i += 1
        last = t.split()[-1]; w = {g[len(t) - len(last):].split()[0] for g in go}
        if last in V or len(w) != 1: return t if last in V or len(last) >= 5 else t.rsplit(" ", 1)[0] if len(last) <= 3 and " " in t else t
        return t[:len(t) - len(last)] + next(iter(w))
    G = {}
    for v, (t, size, k, says, d, cut) in got.items():
        if cut and not size: t = finish(t)
        t = re.sub(r"(?<=\s)ב עצם|(?<=\s)ע(?=\s+(טרי|עצם))", lambda m: "עם עצם" if m[0] == "ב עצם" else "עם עצם", t).replace("עם עצם עצם", "עם עצם")
        t = re.sub(r"/[א-ת]{1,2}$", "", t)
        t = re.sub(r"(?<!עצמות)\s(?!(?:גד|דק|חם|קר|תה|דג|חי|לח|שף|עז|אש|תו)$)[א-ת]{2}$", "", t)
        while re.search(TAIL, t): t = re.sub(TAIL, "", t)
        if len(t) < 3 or " " not in t and t in BARE: continue
        kg = 0 if size else int(says or bool(weighed and weighed(v)))
        if not kg and not size and mid([v]) >= 25: unsure.append((len(PR[v]), raw(v), mid([v]))); continue
        G.setdefault((" ".join(sorted(t.split())), k, size, kg), []).append((v, t, d))
    there = {}
    for r in rows:
        for lab, kg, vs in options[r[2]]: there.setdefault((" ".join(sorted(r[0].split())), lab), (r, vs))
    for (_, k, size, kg), l in G.items():
        l.sort(key=lambda x: -len(PR[x[0]])); fit = []; m = mid([l[0][0]])
        for v, _, _ in l:
            if m / 1.6 <= mid([v]) <= m * 1.6 and agrees(v, fit): fit.append(v)
        name = l[0][1] + (f" {k}" if k else ""); lab = 'לק"ג' if kg else size
        if kg and not 4 <= m <= 600: continue
        o = there.get((" ".join(sorted(name.split())), lab))
        if o:
            if mid(o[1]) / 1.3 <= m <= mid(o[1]) * 1.3 and all(agrees(v, o[1]) for v in fit): o[1].extend(fit); touched[o[0][2]] = o[0]; st["joined"] += 1; done |= set(fit)
            continue
        if len(set().union(*[PR[v] for v in fit])) < least: continue
        add(name, l[0][2], lab, kg, fit, 50_000_000_000, "מותג הרשת" if house and all(house(v) for v in fit) else ""); done |= set(fit); st["new"] += 1; st["by_weight"] += kg
    for r in touched.values():
        o = options[r[2]]; r[5] = len(set().union(*[PR.get(v, {}) for x in o for v in x[2]])); r[9] = cheapest(o, PR)
    rows.sort(key=lambda r: -r[5])
    return rows, options, {**st, "names": len(done), "unsure": len(unsure), "unsure_top": sorted(unsure, reverse=True)[:150]}
