"""The butcher, the fish counter and the deli counter (Tal, 27 Dec 2026: "fresh meat by weight, frozen meat, deli cheeses are missing from the search").

These have no real barcode, only the name each chain gave them ("כנפיים עוף טרי ארוז", "כנף עוף טרי במגש ק\"ג" -> "כנפיים עוף טרי"), so they were
in no product. Same way as produce.py: EVERY word of the name must be known here, otherwise None and nothing changes. A word cut at the end of the
chain's 20 letters counts only when a single known word goes on from it. What stays in the name: the cut, the animal, fresh / frozen / thawed,
the fat of a cheese, its milk, what makes it another thing (smoked, minced, without bone). Kashrut and the maker = the brand, on the second line."""
import re

def fnv(s):
    h = 0x811c9dc5
    for b in s.encode("utf-8"): h ^= b; h = (h * 0x01000193) & 0xffffffff
    return h

SAY = [(r"\bשוקיים (הודו|אווז|ברווז)\b", r"שוק \1"), (r"\bגרונות הודו\b", "גרון הודו"), (r"\bרולדה (הודו|עוף|עגל|בקר)\b", r"רולדת \1"), (r"\bצלי בקר כתף\b", "צלי כתף בקר"), (r"\bרוסטביף צלויה\b", "רוסטביף צלוי")]
CHEESY = re.compile(r"גבינ|גאודה|(כדורי )?מוצרלה|טל העמק|פרמזן|קממבר|רוקפור|צ'דר|קשקבל|אמנטל|מנצ'גו|פקורינו|חלומי|ריקוטה|טבורוג|מאסדם|איבריקו|גרנה|דנה|גורגונ|גרוייר|אידם|קולבי")
DELI = re.compile(r"פסטרמה|נקניק|סלמי|קורנביף|קבנוס|רוסטביף|(כתף|חזה|לשון|שוק|פילה)[^,]*מעושן(?!.*(סלמון|פורל))")

W = lambda s: s.split()
STATE = {"טרי": "טרי", "קפוא": "קפוא", "מופשר": "מופשר"}
SPELL = {}
def sp(to, words):
    for w in words.split(): SPELL[w] = to
sp("טרי", "טרי מצונן מצוננת מצוננים טריה טרייה טריים טריות טר"); sp("קפוא", "קפוא קפואה קפואים קפואות קפו קפ קפוא. מוקפא"); sp("מופשר", "מופשר מופשרת מופשרים")
sp("עוף", "עוף עופ"); sp("הודו", "הודו"); sp("בקר", "בקר"); sp("עגל", "עגל עגלה עגלים"); sp("כבש", "כבש"); sp("טלה", "טלה טלא"); sp("אווז", "אווז אוז"); sp("ברווז", "ברווז ברוז")
sp("כנפיים", "כנפיים כנפים כנפי כנף"); sp("שוקיים", "שוקיים שוקים שוקי שוק שוקיי"); sp("כרעיים", "כרעיים כרעים כרעי כרע"); sp("ירכיים", "ירכיים ירכים ירכי ירך")
sp("פרגיות", "פרגיות פרגית פרגיו פרגי"); sp("חזה", "חזה"); sp("שניצל", "שניצל שניצלים שניצלונים"); sp("כבד", "כבד כבדים כבדי"); sp("לבבות", "לבבות לבבו לב"); sp("קורקבן", "קורקבן קורקבנים קורקבני")
sp("גרונות", "גרונות גרון גרונו"); sp("צוואר", "צוואר צואר צווארי"); sp("גב", "גב"); sp("שלם", "שלם שלמה שלמים"); sp("חצי", "חצי חצאי"); sp("רבע", "רבע רבעי"); sp("טחון", "טחון טחונה"); sp("עצמות", "עצמות עצם עצמו")
sp("בלי_עצם", "בלי_עצם"); sp("פרוס", "פרוס פרוסה פרוסות פרוסים פר פרו"); sp("דק", "דק דקיק"); sp("עבה", "עבה"); sp("חצוי", "חצוי חצויה חצויים"); sp("קוביות", "קוביות קובית קוב"); sp("רצועות", "רצועות רצועו להקפצה"); sp("גולש", "גולש")
sp("שיפודי", "שיפודי שיפוד שיפודים"); sp("שווארמה", "שווארמה שוארמה"); sp("קבב", "קבב קבבים"); sp("המבורגר", "המבורגר המבורגרים"); sp("קציצות", "קציצות קציצה"); sp("נקניקיות", "נקניקיות נקניקיה נקניקייה"); sp("מרגז", "מרגז")
sp("אנטריקוט", "אנטריקוט אנטרקוט אנטריקו"); sp("סינטה", "סינטה"); sp("פילה", "פילה פילט"); sp("אסאדו", "אסאדו אסדו"); sp("צלי", "צלי"); sp("כתף", "כתף"); sp("שריר", "שריר"); sp("אוסובוקו", "אוסובוקו אסובוקו אוסבוקו"); sp("צלעות", "צלעות צלע")
sp("לשון", "לשון"); sp("זנב", "זנב"); sp("רגל", "רגל רגלי"); sp("מוח", "מוח"); sp("טחול", "טחול"); sp("ריאות", "ריאות ריאה"); sp("שייטל", "שייטל שיטל"); sp("סטייק", "סטייק סטיק סטייקים"); sp("פלדה", "פלדה"); sp("רוסטביף", "רוסטביף"); sp("דנוור", "דנוור דנבר"); sp("נתח", "נתח נתחי"); sp("קצבים", "קצבים")
sp("בשר", "בשר"); sp("רולדה", "רולדה"); sp("ראש", "ראש"); sp("מעובד", "מעובד מעובדת"); sp("מעושן", "מעושן מעושנת מעושנים מעוש"); sp("עיזים", "עיזים עזים עז"); sp("כבשים", "כבשים צאן"); sp("אנגוס", "אנגוס"); sp("אמריקאי", "אמריקאי")
sp("אמנון", "אמנון מושט"); sp("סלמון", "סלמון סלומון"); sp("לברק", "לברק"); sp("דניס", "דניס"); sp("בורי", "בורי"); sp("פורל", "פורל"); sp("נסיכת_הנילוס", "נסיכת_הנילוס נסיכה"); sp("בקלה", "בקלה"); sp("מוסר", "מוסר"); sp("קרפיון", "קרפיון"); sp("הליבוט", "הליבוט"); sp("סול", "סול"); sp("ברמונדי", "ברמונדי"); sp("טונה", "טונה"); sp("מקרל", "מקרל"); sp("הרינג", "הרינג"); sp("סלומון", "סלומון")
SPELL["סלומון"] = "סלמון"
sp("נורווגי", "נורווגי נורבגי נורוגי נורווגיה נורבגיה נורווג נורבג"); sp("מנות", "מנות מנה"); sp("ללא_עור", "ללא_עור"); sp("עם_עור", "עם_עור"); sp("נקי", "נקי מנוקה נקיים"); sp("יפני", "יפני")
sp("פילה_מדומה", "פילה_מדומה"); sp("פרימיום", "פרימיום"); sp("קשתית", "קשתית"); sp("אונטריב", "אונטריב"); sp("בריסקט", "בריסקט"); sp("שפיץ", "שפיץ שפיץ_צ'אך"); sp("פיקניה", "פיקניה פיקאניה"); sp("קשתית", "קשתית"); sp("ורד", "ורד_הצלע"); sp("מפורק", "מפורק מפורקת"); sp("אצבעות", "אצבעות"); sp("זרוע", "זרוע"); sp("מרלוזה", "מרלוזה"); sp("ממולאות", "ממולאות ממולא"); sp("מינוט", "מינוט"); sp("מתובל", "מתובל מתובלת מתובלים"); sp("ריב", "ריב")
sp("ברינזה", "ברינזה"); sp("קאש", "קאש"); sp("טבורוג", "טבורוג"); sp("מאסדם", "מאסדם מסדם"); sp("סקנדינבית", "סקנדינבית"); sp("איבריקו", "איבריקו"); sp("גרנה_פדנו", "גרנה_פדנו"); sp("דנה_בלו", "דנה_בלו דנהבלו"); sp("גורגונזולה", "גורגונזולה"); sp("גרוייר", "גרוייר"); sp("אידם", "אידם"); sp("קולבי", "קולבי"); sp("בייבי", "בייבי"); sp("דל_שומן", "דל_שומן"); sp("קטן", "קטן"); sp("ענק", "ענק"); sp("פלפל", "פלפל בפלפל"); sp("ירוק", "ירוק"); sp("סגנון", "סגנון בסגנון"); sp("כפרית", "כפרית כפרי"); sp("טהור", "טהור"); sp("של_פעם", "של_פעם"); sp("קצוות", "קצוות"); sp("אגוזים", "אגוזים"); sp("רומני", "רומני רומנית"); sp("וינר", "וינר"); sp("קרקוב", "קרקוב"); sp("חריף", "חריף חריפה")
sp("גבינה", "גבינה גבינת גב גבינות גבנ"); sp("גאודה", "גאודה גאודא"); sp("מוצרלה", "מוצרלה מוצרלהה"); sp("בולגרית", "בולגרית בולגרי"); sp("צפתית", "צפתית"); sp("פטה", "פטה"); sp("עמק", "עמק"); sp("גלבוע", "גלבוע"); sp("נעם", "נעם"); sp("טל_העמק", "טל_העמק"); sp("פרמזן", "פרמזן פרמז'ן פרמיזן"); sp("ברי", "ברי"); sp("קממבר", "קממבר קממברט"); sp("רוקפור", "רוקפור"); sp("צ'דר", "צ'דר צדר"); sp("קשקבל", "קשקבל"); sp("אמנטל", "אמנטל"); sp("מנצ'גו", "מנצ'גו מנצגו"); sp("פקורינו", "פקורינו"); sp("חלומי", "חלומי"); sp("שמנת", "שמנת"); sp("חמד", "חמד"); sp("ריקוטה", "ריקוטה"); sp("אדם", "אדם"); sp("צהובה", "צהובה צהוב"); sp("מגורדת", "מגורדת מגורד מגוררת"); sp("מעודנת", "מעודנת מעודן"); sp("מסורתית", "מסורתית"); sp("כמהין", "כמהין"); sp("פסטו", "פסטו"); sp("כמון", "כמון"); sp("זיתים", "זיתים זית"); sp("מיושנת", "מיושנת מיושן בשלה"); sp("הולנדית", "הולנדית הולנדי הולנד מהולנד"); sp("צרפתית", "צרפתית צרפתי צרפת"); sp("איטלקית", "איטלקית איטלקי איטליה"); sp("כדורי", "כדורי כדורים"); sp("שום", "שום"); sp("שמיר", "שמיר"); sp("עשבי_תיבול", "עשבי_תיבול"); sp("מגד", "מגד")
sp("פסטרמה", "פסטרמה"); sp("נקניק", "נקניק"); sp("סלמי", "סלמי"); sp("דבש", "דבש בדבש"); sp("גחלים", "גחלים"); sp("תה", "תה"); sp("פפרוני", "פפרוני"); sp("סרוולד", "סרוולד סרוולט סרולט"); sp("קורנביף", "קורנביף"); sp("מקסיקנית", "מקסיקנית מקסיקני"); sp("טבעי", "טבעי טבעית"); sp("ברביקיו", "ברביקיו"); sp("מפולפל", "מפולפל מפולפלת"); sp("קבנוס", "קבנוס")

# changes nothing: how it's packed and sold, sex and number codes, kashrut in general
SKIP = set(W("""ארוז ארוזה ארוזים ארוזות ארו אר מגש במגש מגשים מגשית במשקל משקל שקיל שקילה תפזורת בתפזורת תפ קג ק"ג קילו לקג ג גר גרם יח יחידה יחי צרכני עצמי וואקום בוואקום בואקום ואקום בוואק סקין 
איכותי חלק גלאט מהדרין למהדרין כשר כשרה בדץ בד"צ בד"ץ בדצ מוכשר מוכשרת מוכש לצליה לצלייה לתנור לבישול לגריל נקבה זכר פטם טבורי קצביה קצבייה מעדניה מעדנייה דלי מחיר לפי א ב ק ט ח ל מ ש ע ה ד צ פ ר נ מח מע ישראל ישראלי ישראלית תוצרת הארץ מקומי ארצי
בית הבית שלי של חריץ חריצי משולש משולשים גלגל בלוק קופסא נטו חי במים טוב חדש מיוחד מקוצב מנוקר מנוקרת אבר איבר קמעונאי מוביל דיל בלבד מבצע מזרע מחלב חלב קשה חצי_קשה רכה רך על שוויצרי"""))
# like fruit and vegetables (Tal, 27 Dec): no company, unless the name says one people ask for. The chain's own name says nothing
KOSHER = {**{w: "חלק" for w in W("חלק גלאט")}, **{w: "מהדרין" for w in W("מהדרין למהדרין מהדר")}, **{w: 'בד"ץ' for w in ("בדץ", 'בד"צ', 'בד"ץ', "בדצ", "בד''ץ", "בד''צ")}}
SKIP -= set(KOSHER)          # another kashrut = another product (Tal, 27 Dec)
SKIP |= set(W("שופרסל שופרס שופר רמי_לוי קרפור ויקטורי יוחננוף נטו אושר יש מוביל שלי דיל"))
# the maker or the kashrut people ask for by name -> how it's written
BRAND = {}
for b in ("מחפוד", "עטרה", "קהילות", "לנדא", "זוגלובק", "יחיעם", "תנובה", "גד", "טרה", "מחלבות גד", "טירת צבי", "עוף טוב", "אחדות", "חתם סופר", "דבאח", "בלדי", "צוריאל", "רוזנרס", "המושבה", "טיבון", "דלידג", "מאמא עוף", "הוד", "יכין", "ירושלים", "עדה חרדית", "הרב לנדא", "הרב מחפוד", "חוגלה", "קוקוריקו", "מיטב", "ביסט", "בית יוסף", "תבור", "יעקבס", "משק יעקבס", "ויליפוד", "הנרי וילי", "פיראוס", "ארלה", "עוף העמק", "מעולה", "אדום אדום", "סלטי צבר", "שארית ישראל", "שופרא"):
    BRAND[b.replace(" ", "_")] = b
ALIAS = [(r"(?<!\S)ע ?ע(?!\S)|(?<!\S)ע\"ע(?!\S)", "עם_עצם"), (r"(?<!\S)ל ?ע(?!\S)|(?<!\S)ב ?ע(?!\S)", "בלי_עצם"), (r"(?<!\S)(פרימיום|פרמיום|פרימיו|פרימי|פרימ|פרימה|מובחר|מובחרת)(?!\S)", "פרימיום"), (r"\bדל שומן\b", "דל_שומן"), (r"\bשל פעם\b", "של_פעם"), (r"\bלה מרש\S*|\bלה מר\b|\bלה$", "לה_מרשה"), (r"\bגרנה פדנו\b", "גרנה_פדנו"), (r"\bדנה בלו\b", "דנה_בלו"), (r"\bב\"?י\b", "בית_יוסף"), (r"\bורד הצלע\b", "ורד_הצלע"), (r"\bשארית( ישראל| ישר\S*)?(?!\S)", "שארית_ישראל"), (r"\bעדה\b", "עדה_חרדית"), (r"\bפילה מדומה\b", "פילה_מדומה"), (r"\bחב\"?ד\b", "חב\"ד"), (r"\bעד\"?ח\b|\bעדה\"?ח\b|\bעדה חרדית\b", "עדה_חרדית"), (r"\bחת\"?ס\b|\bחתם סופר\b|\bחתם\b", "חתם_סופר"), (r"\bהרב\s+לנדא\b|\bלנדאו\b", "לנדא"), (r"\bהרב\s+מחפוד\b|\bר\.?מחפוד\b", "מחפוד"),
         (r"\bקהילו?\b", "קהילות"), (r"\bטירת צבי\b", "טירת_צבי"), (r"\bעוף טוב\b", "עוף_טוב"), (r"\bרמי לוי\b", "רמי_לוי"), (r"\bבית יוסף\b|\bב\"י\b", "בית_יוסף"), (r"\bמאמא עוף\b", "מאמא_עוף"), (r"\bעוף העמק\b", "עוף_העמק"), (r"\bסנט מור\b", "סנט_מור"),
         (r"\bנסיכת\s+(ה?נילוס|הני\S*|ה)\b", "נסיכת_הנילוס"), (r"\bטל[- ]העמק\b", "טל_העמק"), (r"\b(ללא|בלי) עור\b|\bלל\"?ע\b", "ללא_עור"), (r"\b(עם|ע\.) ?עור\b", "עם_עור"), (r"\bעם עצם\b", "עם_עצם"), (r"\b(ללא|בלי) עצם\b", "בלי_עצם"), (r"\bעשבי תיבול\b", "עשבי_תיבול"), (r"\bחצי קשה\b", "חצי_קשה")]
BRAND.update({"לה_מרשה": "לה מרשה", "סנט_מור": "סנט מור", "לולו": "לולו", "עטר": "עטרה", "קהיל": "קהילות", "ביסטריצקי": "ביסטריצקי", "דיר_רפאת": "דיר רפאת", "גולן": "גולן", "עין": None})
BRAND.pop("עין")
BRAND["חב\"ד"] = "חב\"ד"

L = lambda s, **k: {**{w: w.replace("_", " ") for w in s.split()}, **k}
CUTS_P = "כנפיים שוקיים כרעיים ירכיים פרגיות חזה שניצל כבד לבבות קורקבן גרונות צוואר גב עצמות שלם טחון פילה סטייק שיפודי שווארמה קבב קציצות מרגז רולדה צלי"
MORE_P = L("פרוס דק עבה חצוי קוביות רצועות חצי רבע מעובד מעושן ללא_עור עם_עור פרימיום", עם_עצם="עם עצם", בלי_עצם="ללא עצם", נתח="", נקי="", קצבים="", בשר="", מנות="", מפורק="מפורק", ממולאות="ממולאות", מתובל="מתובל", גחלים="", אצבעות="אצבעות", דל_שומן="דל שומן", קטן="")
CUTS_B = "אנטריקוט סינטה פילה אסאדו צלי כתף שריר אוסובוקו צלעות לשון זנב רגל מוח טחול ריאות שייטל סטייק רוסטביף דנוור גולש טחון כבד לבבות עצמות צוואר קבב המבורגר שווארמה קציצות מרגז שניצל שיפודי ראש חזה נתח שוקיים קורקבן רולדה קשתית אונטריב בריסקט שפיץ פיקניה זרוע מינוט פילה_מדומה"
MORE_B = L("פרוס דק עבה קוביות רצועות חצי מעובד מעושן אנגוס פרימיום", עם_עצם="עם עצם", בלי_עצם="ללא עצם", עצמות="עם עצם", נקי="", בשר="", שלם="שלם", מנות="", קצבים="קצבים", פלדה="פלדה", צלי="לצלי", צלעות="צלעות", כתף="כתף", אמריקאי="אמריקאי", מפורק="מפורק", ריב="ריב", מפולפל="מפולפל", פלפל="בפלפל", מתובל="מתובל", ממולאות="ממולא", ראש="", קטן="", דל_שומן="דל שומן")
FISH = "אמנון סלמון לברק דניס בורי פורל נסיכת_הנילוס בקלה מוסר קרפיון הליבוט סול ברמונדי טונה מקרל הרינג מרלוזה"
MORE_F = L("פילה שלם פרוס מעושן ללא_עור עם_עור יפני קוביות טחון פרימיום", נורווגי="נורווגי", סטייק="סטייק", נתח="נתחי", מנות="מנות", נקי="", ראש="ראש", דק="", אדום="אדום", ים="", דג="", דגי="", חצי="")
CHEESE = "גאודה מוצרלה בולגרית צפתית פטה עמק גלבוע נעם טל_העמק פרמזן ברי קממבר רוקפור צ'דר קשקבל אמנטל מנצ'גו פקורינו חלומי ריקוטה אדם ברינזה קאש טבורוג מאסדם סקנדינבית איבריקו גרנה_פדנו דנה_בלו גורגונזולה גרוייר אידם קולבי"
MORE_C = L("עיזים כבשים מעושן מגורדת מעודנת מסורתית כמהין פסטו כמון זיתים מיושנת הולנדית צרפתית איטלקית כדורי שום שמיר עשבי_תיבול", פרימיום="", גבינה="", צהובה="", בקר="", פרוס="פרוסה", לבן="לבנה", אדום="אדומה", טבעי="", בייבי="בייבי", קטן="קטן", ירוק="ירוק", סגנון="", פלפל="פלפל", אגוזים="אגוזים", דל_שומן="דלת שומן", ענק="", חריף="חריפה", כפרית="כפרית", מעושן="מעושנת", קוביות="קוביות")
COLD = "פסטרמה נקניק סלמי קורנביף רוסטביף קבנוס"
MORE_D = L("דבש גחלים תה פפרוני סרוולד מקסיקנית ברביקיו מפולפל פרימיום", עוף="עוף", הודו="הודו", בקר="בקר", חזה="חזה", פרגיות="פרגית", אווז="אווז", מעושן="מעושן", פרוס="", דק="דק", טבעי="", כתף="כתף", איטלקית="איטלקי", צרפתית="צרפתי", הולנדית="הולנדי", שום="שום", זיתים="זיתים", צלי="צלוי", כפרית="כפרית", סגנון="", טהור="", של_פעם="של פעם", דל_שומן="דל שומן", קטן="", ענק="", אגוזים="אגוזים", רומני="רומנית", חריף="חריף", פלפל="בפלפל", קצוות="קצוות", וינר="וינר", קרקוב="קרקוב")
EXTRA = set(W("אדום לבן ים דג דגי שחור"))
KNOWN = set(SPELL) | SKIP | set(KOSHER) | set(BRAND) | EXTRA | set(W("ללא_עור עם_עור עם_עצם בלי_עצם עשבי_תיבול טל_העמק נסיכת_הנילוס"))
ORDER_CUT = {w: i for i, w in enumerate((CUTS_P + " " + CUTS_B).split())}
FEM = set(W("פסטרמה"))
UNKNOWN = {}
MAKERS = set("זוגלובק יחיעם תנובה גד טרה צוריאל רוזנרס המושבה טיבון דלידג הוד יכין תבור יעקבס ויליפוד פיראוס ארלה גולן לולו".split()) | {"טירת צבי", "עוף טוב", "מחלבות גד", "משק יעקבס", "הנרי וילי", "סנט מור", "לה מרשה", "מאמא עוף"}      # a company, not a kashrut


def words(raw):
    s = " " + re.sub(r"[״”“]", '"', raw).replace("׳", "'").replace("`", "'") + " "
    s = re.sub(r"(?<=[א-ת])(?=\d)|(?<=[\d%])(?=[א-ת])", " ", s)
    pct = re.search(r"(\d{1,2}(?:[.,]\d+)?)\s*%", s)
    bones = None
    s = re.sub(r"\d+([.,]\d+)?\s*%\s*(מי\S*|נטו)?", lambda m: " " if not m[2] else " ", s)
    s = re.sub(r"(?<!\S)(ק\"ג|לק\"ג|ק'ג|יח'|גר')(?!\S)", " ", s)
    s = re.sub(r"[()\[\]{}.,+*/\\:;!_|&~=-]", " ", s); s = re.sub(r"\s+", " ", s)
    for a, b in ALIAS: s = re.sub(a, b, s)
    s = re.sub(r"\bמס'? ?(\d+)|\bמס\b", " ", s)
    return [w.strip("'\"") if w not in KNOWN else w for w in s.split()], pct[1].replace(",", ".") if pct else None


def parse(raw):
    """-> (name, brand) or None. A named kashrut (מחפוד, עטרה …) is the brand and says it all; otherwise חלק / מהדרין / בד"ץ is part of the name"""
    k = []; t = _parse(raw, k)
    if not t: return None
    return (t[0] if t[1] and t[1] not in MAKERS or not k else t[0] + " " + next(x for x in ('בד"ץ', "מהדרין", "חלק") if x in k)), t[1]


def _parse(raw, kosher):
    ws, pct = words(raw)
    ws = [w for w in ws if w]
    if not ws: return None
    out, brand = [], []
    cut = len(raw.strip()) >= 18
    for k, w in enumerate(ws):
        if re.fullmatch(r"\d+([-/]\d+)*", w):
            if re.search(rf"{w}\s*(גר|ג'|יח|מ\"ל)", raw): return None           # a closed pack with a size of its own
            continue
        if w not in KNOWN and k == len(ws) - 1 and cut:
            go = {SPELL.get(x, KOSHER.get(x, "" if x in SKIP else x)) for x in KNOWN if x.startswith(w)}
            if len(go) == 1: w = next(iter(go)) or "ארוז"
            elif len(w) <= 2: continue
        if w in SPELL: w = SPELL[w]
        elif w in KOSHER or w in KOSHER.values(): kosher.append(KOSHER.get(w, w)); continue
        elif w in BRAND: brand.append(BRAND[w]); continue
        elif w in SKIP: continue
        elif w not in KNOWN: UNKNOWN[w] = UNKNOWN.get(w, 0) + 1; return None
        if w not in out: out.append(w)
    S = set(out); st = [STATE[w] for w in out if w in STATE]
    if len(st) > 1: return None
    rest = [w for w in out if w not in STATE]; b = " ".join(dict.fromkeys(brand))
    if len(set(brand)) > 1: b = brand[0]
    def fin(head, more, used):
        add = []
        for w in rest:
            if w in used: continue
            if w not in more: return None
            if more[w] and more[w] not in head.split() and more[w] not in add: add.append(more[w])
        return " ".join([head] + add)
    has = lambda l: [w for w in l.split() if w in S]
    # cold cuts first: they name an animal too
    c = has(COLD)
    if c and not st:
        head = "נקניק סלמי" if set(c) == {"נקניק", "סלמי"} else c[0]
        if len(c) > 1 and head == c[0]: return None
        t = fin(head, MORE_D, set(c))
        if t and "פסטרמה" in t: t = t.replace("מעושן", "מעושנת").replace("איטלקי", "איטלקית").replace("בדבש", "דבש").replace("דבש", "בדבש").replace("צלוי", "צלויה").replace("חריף", "חריפה").replace("מפולפל", "מפולפלת")
        if t and "פסטרמה" not in t: t = t.replace("רומנית", "רומני").replace("כפרית", "כפרי").replace("מקסיקנית", "מקסיקני")
        return (t, b) if t else None
    c = has(CHEESE)
    if not c and "גבינה" in S and "שמנת" in S:
        t = fin("גבינת שמנת", {**MORE_C, "סלמון": "סלמון"}, {"גבינה", "שמנת"}); return (t + (f" {pct}%" if pct else ""), b) if t and not st else None
    if not c and "גבינה" in S and "צהובה" in S: c = ["צהובה"]
    if not c and "גבינה" in S and S & {"עיזים", "כבשים"} and not st:
        t = fin("גבינת " + ("עיזים" if "עיזים" in S else "כבשים"), MORE_C, {"עיזים", "כבשים"}); return (t + (f" {float(pct):g}%" if pct else ""), b) if t else None
    if c and not st:
        if len(c) > 1 and set(c) != {"ברי", "קממבר"}: return None
        if len(c) > 1: return None
        k = c[0]; head = {"צהובה": "גבינה צהובה", "בולגרית": "גבינה בולגרית", "צפתית": "גבינה צפתית", "ברי": "גבינת ברי", "פטה": "גבינת פטה", "עמק": "גבינת עמק", "גלבוע": "גבינת גלבוע", "נעם": "גבינת נעם", "אדם": "גבינת אדם", "סקנדינבית": "גבינה סקנדינבית", "קאש": "גבינת קאש", "ברינזה": "גבינת ברינזה"}.get(k, k.replace("_", " "))
        if k == "מוצרלה" and "כדורי" in S: head = "כדורי מוצרלה"
        t = fin(head, MORE_C, {k, "כדורי"} if k == "מוצרלה" else {k}); return (t + (f" {float(pct):g}%" if pct else ""), b) if t else None
    f = has(FISH)
    if f:
        if len(f) > 1: return None
        t = fin(f[0].replace("_", " "), MORE_F, {f[0]} | {w for w in ("פילה", "נתח", "מנות", "סטייק", "קוביות", "ראש") if w in S})
        if t is None: return None
        pre = [p for w, p in (("ראש", "ראש"), ("נתח", "נתחי"), ("מנות", "מנות"), ("פילה", "פילה"), ("סטייק", "סטייק"), ("קוביות", "קוביות")) if w in S]
        return " ".join(pre + [t] + st), b
    for an, cuts, more in (("עוף", CUTS_P, MORE_P), ("הודו", CUTS_P, MORE_P), ("אווז", CUTS_P, MORE_P), ("ברווז", CUTS_P, MORE_P), ("פרגיות", CUTS_P, MORE_P), ("בקר", CUTS_B, MORE_B), ("עגל", CUTS_B, MORE_B), ("טלה", CUTS_B, MORE_B), ("כבש", CUTS_B, MORE_B), ("", "אנטריקוט סינטה אסאדו אוסובוקו שייטל רוסטביף קשתית אונטריב בריסקט שפיץ פיקניה דנוור פילה_מדומה", MORE_B)):
        if an and an not in S: continue
        others = S & {"עוף", "הודו", "אווז", "ברווז", "בקר", "עגל", "טלה", "כבש"} - {an}
        if others: return None
        c = [w for w in rest if w in cuts.split()]
        if an == "פרגיות": c = ["פרגיות"] + [w for w in c if w != "פרגיות"]
        if not c: 
            return None
        first = min((w for w in c if w not in ("עצמות", "שלם", "פילה", "צלי", "נתח", "כתף", "צלעות", "סטייק", "שניצל", "קוביות") or len(c) == 1), key=lambda w: rest.index(w), default=c[0])
        lead = [w for w in ("סטייק", "שיפודי", "שווארמה", "קבב", "שניצל", "נתח", "פילה", "צלי") if w in c and w != first and w in S]
        t = fin("", {**more, **{w: "" for w in lead}}, {first, an} | ({"בשר"}))
        if t is None: return None
        nm = " ".join(lead + ([first] if not (first == "שלם") else []) + ([an] if an and an != first else []) + (["שלם"] if first == "שלם" else []) + t.split() + st)
        if first == "טחון": nm = " ".join(["בשר", an, "טחון"] + t.split() + st) if an not in ("עוף", "הודו") else " ".join([an, "טחון"] + t.split() + st)
        for x, y in SAY: nm = re.sub(x, y, nm)
        return re.sub(r"\s+", " ", nm).strip().replace("_", " "), b
    return None


def also(name):
    """the same name from its main word on, for the search: "פילה סלמון טרי" is found under "סלמון", "גבינה בולגרית 5%" under "בולגרית" """
    w = name.split(); k = 0
    while k < len(w) - 1 and w[k] in ("פילה", "נתחי", "מנות", "סטייק", "ראש", "קוביות", "צלי", "בשר", "כדורי", "שיפודי", "שניצל", "נקניק"): k += 1
    if k: return " ".join(w[k:] + w[:k])
    return " ".join(["פרגית"] + w[1:]) if w[0] == "פרגיות" else ""


def dept(name): return 1 if CHEESY.match(name) else 3 if DELI.match(name) else 2


def typo(name, price):
    """raw chicken / turkey at 150+ a kilo = the chain's own typing mistake (fresh turkey breast at 279.90): never shown"""
    return price >= 150 and bool(re.search(r"(?<!\S)(עוף|הודו)(?!\S)", name)) and bool(re.search(r"חזה|שניצל|כנפי|כרע|שוק|ירכ|שלם|טחון", name)) and not re.search(r"מעושן|נקניק|פסטרמ|סלמי|מיובש|יבש|צלוי|בגריל|אווז", name)


def apply(rows, options, PR, raw, cheapest, weighed=None):
    """rows / options as barnames.apply returns them. Only ids without a real barcode ("n:...") are moved; prices aren't touched."""
    mid = lambda vs: (lambda p: p[len(p) // 2] if p else 0)(sorted(x for v in vs for x in PR[v].values()))
    got = {}
    for v in PR:
        if not v.startswith("n:") or not PR[v]: continue
        if typo(raw(v), mid([v])): continue
        t = parse(raw(v))
        if t: got.setdefault(t[0] + (" " + t[1] if t[1] and t[1] not in t[0] else ""), [t[1], []])[1].append(v)
    new, taken = {}, set()
    for name, (brand, vs) in got.items():
        m = mid(vs); vs = [v for v in vs if m / 2.2 <= mid([v]) <= m * 2.2]        # far from the usual price: a piece, not a kilo
        # Tal: a mess in the prices is worse than a product less. Two names that meet in the same branches at prices 25%+ apart aren't one
        # thing (another grade, another cut), so the rarer one stays out; nor is a name whose whole chain asks far from what that chain asks for the rest
        # by weight and in a closed pack are two things: what the chain doesn't mark as weighed joins only when its price is clearly a kilo's
        kg = [v for v in vs if weighed(v)] if weighed else vs
        if weighed and kg: m2 = mid(kg); vs = [v for v in vs if v in set(kg) or m2 / 1.25 <= mid([v]) <= m2 * 1.25]
        elif weighed: continue
        vs = sorted(vs, key=lambda v: -len(PR[v])); fit = []
        for v in vs:
            low = {}
            for x in fit:
                for i, p in PR[x].items(): low[i] = min(p, low.get(i, p))
            g = sorted(max(PR[v][i], low[i]) / min(PR[v][i], low[i]) for i in PR[v] if i in low)
            if len(g) >= 3 and g[len(g) // 2] > 1.25: continue
            fit.append(v)
        vs = fit; n = len(set().union(*[PR[v] for v in vs])) if vs else 0
        if n < 5 or not 3 <= m <= 600: continue
        new[name] = (brand, sorted(vs, key=lambda v: -len(PR[v])), n); taken |= set(vs)
    byname, gone = {r[0]: r for r in rows}, set()
    for r in rows:
        o = options[r[2]]
        if not any(v in taken for x in o for v in x[2]): continue
        for x in o: x[2] = [v for v in x[2] if v not in taken]
        o = [x for x in o if x[2]]; options[r[2]] = o
        if not o: gone.add(r[2]); continue
        r[3] = len(o); r[5] = len(set().union(*[PR.get(v, {}) for x in o for v in x[2]])); r[9] = cheapest(o, PR)
    ids, joined = set(options), 0
    for name, (brand, vs, n) in new.items():
        old = byname.get(name)
        if old is not None and old[2] in gone: pid = old[2]; gone.discard(pid); joined += 1      # the same name: the same product number, so lists keep working
        elif old is not None and all(x[1] for x in options[old[2]]): vs = vs + [v for x in options[old[2]] for v in x[2]]; pid = old[2]; joined += 1; n = len(set().union(*[PR[v] for v in vs]))
        else:
            pid = 20_000_000_000 + fnv(name)
            while pid in ids: pid += 1
        opt = [["לק\"ג", 1, vs]]; ids.add(pid); options[pid] = opt
        shown = name if old is None or old[2] == pid else f"{name} במשקל"
        row = [shown, dept(name), pid, 1, "לק\"ג", n, also(name), brand, "" if not brand else name[:-len(brand) - 1] if name.endswith(" " + brand) else "", cheapest(opt, PR)]
        rows[:] = [r for r in rows if r[2] != pid] + [row]
    rows[:] = [r for r in rows if r[2] not in gone]
    for p in gone: options.pop(p, None)
    rows.sort(key=lambda r: -r[5])
    return rows, options, {"names": len(taken), "products": len(new), "same_number": joined, "emptied": len(gone)}
