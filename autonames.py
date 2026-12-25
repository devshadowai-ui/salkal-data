"""New barcodes get their exact name by themselves, every night (Tal, 25 Dec 2026).

Input: everything ALL the chains publish tonight about each barcode (their wordings, the maker, the quantity, the price per unit).
Output: names2/auto.json  barcode -> [name, brand, size, "", 0, date]  - a name that was given once never changes by itself;
        names2/todo.json  the barcodes sold in many branches that are still unclear, with the reason - they keep the name they have.
The hand-written names in names2/barcodes.json are what the reader learns from. Never invents a word: every word of a name was
written by the chains themselves."""
import json,re
from collections import Counter,defaultdict

E={};TK={};VOC=defaultdict(Counter);FREQ={};BRANDS={}
VSTOP = set(['אורגני', 'אורגניים', 'אורגנית', 'אישי', 'ארוז', 'ארוזה', 'ארוזים', 'אריזה', 'אריזת', 'את', 'ב', 'בבקבוק', 'בד', 'בדץ', 'בדצ', 'בהשגחת', 'בינוני', 'במארז', 'בפיקוח', 'בקבוק', 'בקרטון', 'בשקית', 'ג', 'גדול', 'גדולה', 'גר', 'גרם', 'הארץ', 'הומוגן', 'הומוגני', 'הרב', 'השגחה', 'ו', 'חדש', 'חדשה', 'חיסכון', 'חסכון', 'חרדית', 'טרי', 'טרייה', 'טריים', 'יח', 'יחידה', 'יחידות', 'ישראלי', 'כ', 'כשר', 'כשרות', 'ל', 'ליטר', 'לפסח', 'מ', 'מארז', 'מבצע', 'מהדרין', 'מהומוגן', 'מיליליטר', 'מיני', 'מל', 'מפוסטר', 'מפוקח', 'משפחתי', 'עדה', 'עם', 'ענק', 'פחית', 'פסח', 'פרוס', 'פרוסה', 'פרוסות', 'ץ', 'ק', 'קג', 'קטן', 'קטנה', 'קילו', 'קרטון', 'רבנות', 'שומן', 'של', 'שלם', 'שלמה', 'שקיות', 'שקית', 'תוצרת'])
NO_BRAND = set(['12', '5', 'D3', 'XL', 'אדום', 'אובלי', 'און', 'אישי', 'אלולוז', 'אסאדו', 'אקסטרא', 'ארטיק', 'באן', 'בד"ץ', "בד''ץ", 'בונבון', 'בורבון', 'בחושה', 'בייגל', 'ביצי חופש', 'בלי', 'בעלז', 'בקר', 'בר', 'בראוניז', 'ברוסקטה', 'ברזל', 'ברכה', "ג'מבו", 'גאודה', 'גוורצטרמינר', 'גזוז', 'גיוזה', 'גין', 'גליליות', 'דאבל', 'דל', 'דקים', 'דקל', 'הדרים', 'הרינג', 'וארניקי', 'וינר', 'וניל', "ז'אוול", 'זוג', 'זיפר', 'זירו', 'חלבי', 'חריף', 'טואלט', 'טופי', 'טיטולים', 'טישו', 'טעם', 'טעמים', 'טקסטיל', 'טרופי', 'טריאקי', 'טריפל', 'ירוקים', 'כוסמת', 'כפרי', 'כפרית', 'לברק', 'לואיזה', 'לונגו', 'לחיץ', 'לימונית', 'לל', 'ללס', 'לפידונים', 'לקקן', 'לקקנים', 'מאסק', 'מגה', 'מהדרין', 'מובחר', 'מולטי', 'מוסקטו', "מוצ'י", 'מחייב', 'מטיאס', 'מיני', 'מיקס', 'מלך', 'מרינדה', 'מרסס', 'משפחתי', 'נאמס', 'נפוליטנים', 'נשכן', 'נשמה', 'נשנוש', 'נתח', 'סביבון', 'סופר', 'סחלב', 'סטיקס', 'סינטה', 'סיני', "סמוצ'י", "סנדוויצ'ון", 'סקוטי', 'סרוולד', 'עוף', 'עלים', 'עשיר', 'פה', 'פיור', 'פלוס', 'פלטה', 'פלטינום', 'פנקו', 'פסגור', 'פראנוי', 'פרוביוטי', 'פרלין', 'פרצל', 'פת', "צ'דר", "צ'וריסוס", 'צומה', 'צוריסוס', 'צפתית', 'קוויאר', 'קוסקוס', 'קורנפלקס', 'קטנה', 'קיווי', 'קימל', 'קלאסיק', 'קנקרס', 'קצף', 'קצפיות', 'קרחון', 'קרחונים', 'קריספי', 'קריספיות', 'קרמבו', 'רחב', 'ריבה', 'ריחן', "שוקוצ'יפס", 'שטוחים', 'שיכר', 'שלגון', 'שלגוני', 'שלוקים', 'שמיניות', 'שמרים', 'שקדי', 'תכלת'])
NOT_BRAND = set(['אורגני', 'אקס', 'ביתי', 'טבעי', 'טרי', 'כיף', 'מיה', 'מעולה', 'מקורי', 'פרה', 'קלאסי'])
WEAK = set(['אביב', 'אדמה', 'אומגה', 'אור', 'אורנים', 'אחלה', 'אל', 'אלגנט', 'אמול', 'אמרלד', 'אסטייט', 'אקו', 'אקסטרה', 'אקסטרים', 'ארומה', 'בוס', 'בזק', 'ביג', 'ביו', 'בייבי', 'בייסיק', 'ביס', 'ביתן', 'בלאדי', 'בלדי', 'בלה', 'בלו', 'בלונדי', 'בסט', 'בריז', "ג'וניור", 'גביע', 'גו', 'גולד', 'גולן', 'גורמה', 'גלי', 'גליל', 'גמבו', 'גפן', 'גרוס', 'גריי', 'דה', 'דובאי', 'דור', 'דני', 'דניאל', 'דפנה', 'דריי', 'הבית', 'הדס', 'הדר', 'הוט', 'הזהב', 'הימלאיה', 'הל', 'הפי', 'הפלא', 'השף', 'וויט', 'וזלין', 'ורסאי', 'זהב', 'זפיר', 'חוחובה', 'חושן', 'חן', 'טהרה', 'טוויסטר', 'טוטאל', 'טום', 'טומי', 'טוסקנה', 'טופ', 'טיפוח', 'טל', 'טעים', 'טעם', 'טעמי', 'טריו', 'יבנה', 'יהלום', 'יובל', 'יורו', 'יסמין', 'יעד', 'יש', 'כפיר', 'כרמל', 'כתר', 'לה', 'להב', 'לוטוס', 'לונדון', 'לונה', 'לוקס', 'ליים', 'לקט', 'מאגדת', 'מאיר', 'מאסטר', "מג'יק", 'מוטי', 'מור', 'מחמאה', 'מטרה', 'מילאנו', 'מינוט', 'מיקסים', 'מן', 'מנה', 'מנורה', 'מקס', 'מרינה', 'משומשו', 'משי', 'נגב', 'נוגה', 'נוגט', 'נועם', 'נור', 'נטו', 'נטורל', 'נטלי', 'נייס', 'נעם', 'נקה', 'נקי', 'נרקיס', 'סבא', 'סובה', 'סוויט', 'סול', 'סולו', 'סופט', 'סושי', 'סטאר', 'סטון', 'סטייל', 'סיטי', 'סילבר', 'סלים', 'סלנובה', 'סלסולי', 'סמי', 'ספא', 'ספארי', 'ספיר', 'עלמה', 'עמק', 'עננים', 'פאן', 'פוף', 'פיה', 'פיינט', 'פלא', 'פלאש', 'פמילי', 'פנינה', 'פס', 'פרג', 'פרו', 'פרוזן', 'פרוטאין', 'פרוטי', 'פרח', 'פרי', 'פריים', 'פרימיום', 'פרנה', 'פרש', 'צבר', 'קולון', 'קונוס', 'קידס', 'קינג', 'קליר', "קראנץ'", "קראנצ'י", 'קריסטל', 'רויאל', 'רוסטיק', 'רותם', 'ריו', 'ריינבו', 'שדה', 'שוהם', 'שורש', 'שושן', 'שלווה', 'שלי', 'שמיר', 'שמש', 'שף', 'שקד', 'שקדיה', 'תאי', 'תבור', 'תירוש', 'תמר'])
# --- sizes
U={'גרם':('g',1),'גרמים':('g',1),'קילוגרם':('g',1000),'קילוגרמים':('g',1000),'ק"ג':('g',1000),'קג':('g',1000),'קילו':('g',1000),'מיליליטר':('ml',1),'מ"ל':('ml',1),'ליטר':('ml',1000),'ליטרים':('ml',1000)}
RX=re.compile(r'(?<![\d.*xX%])(\d+(?:[.,]\d+)?)\s*-?\s*(ק"ג|קג|קילו|גרם|גר\'|גר|ג\'|ג|מ"ל|מל|מיליליטר|ליטר|לי|ל\'|ל)(?![א-ת"\d%])')
def un(u):
    if u in('ק"ג','קג','קילו'):return('g',1000)
    if u in('גרם',"גר'",'גר',"ג'",'ג'):return('g',1)
    if u in('מ"ל','מל','מיליליטר'):return('ml',1)
    return('ml',1000)
def chk(c):
    if not c.isdigit() or len(c) not in(8,12,13,14):return False
    d=[int(x) for x in c.zfill(14)];return (10-sum(x*(3 if i%2==0 else 1) for i,x in enumerate(d[:13]))%10)%10==d[13]
def size(v):
    """votes: names (chains), quantity field (branches), unit price (branches). -> (unit,value),confidence,sources"""
    src=defaultdict(lambda:defaultdict(float));B=max(1,v['b'])
    for t,b,ch in v.get('n',[])+[[d[0],d[1],['d']] for d in v.get('d',[])]:
        t=t.replace("''",'"').replace('״','"').replace('׳',"'")
        for a,u in RX.findall(t):
            k,f=un(u);x=float(a.replace(',','.'))*f
            if x>=5: src['n'][k,x]+=min(len(ch),3)
    for a,u,b in v.get('q',[]):
        if u in U:
            k,f=U[u]
            try:x=float(a)*f
            except:continue
            if x>=5: src['q'][k,x]+=b/B
    for s,b in v.get('u',[]):
        a,u=s.split(' ',1)
        if u in U:
            k,f=U[u];x=float(a)*f
            if x>=5: src['u'][k,x]+=b/B
    cand=Counter();why=defaultdict(set)
    vals={kx for s in('n','q') for kx in src[s]} or set(src['u'])
    for k,x in vals:
        for s in src:
            T=sum(src[s].values());w=0
            for (k2,x2),b in src[s].items():
                tol=.03 if s=='u' else .005
                if abs(x2-x)<=tol*x and (k==k2 or s!='n'): w+=b
            if w and T: cand[k,x]+={'n':1.2,'q':1,'u':.8}[s]*w/T; (w/T>=.4 or w>=2) and why[k,x].add(s)
    # "1 kg" is what the chains' files say when nobody filled the field in: a size only if a wording says so too
    for kx in [x for x in cand if x[0]=='g' and abs(x[1]-1000)<5 and not any(abs(y[1]-1000)<5 for y in src['n'])]:del cand[kx]
    if not cand:return None,0,''
    (kx,c),*r=cand.most_common(2);c2=0
    for kk,cc in r:
        if abs(kk[1]-kx[1])>.02*kx[1]:c2=cc
    n=len(why[kx]);conf=3 if n>=2 and c>=1.5*c2 else 2 if n>=1 and c>1.3*c2 else 1
    return kx,conf,''.join(sorted(why[kx]))
def show(kx):
    if not kx:return ''
    k,x=kx
    f=lambda y:('%.2f'%y).rstrip('0').rstrip('.')
    return (f(x/1000)+(' ק"ג' if k=='g' else ' ליטר')) if x>=1000 else f(x)+(' גרם' if k=='g' else ' מ"ל')
MP=re.compile(r"(?<!\d)(\d{1,3})\s*(?:יח'?|יחידות)?\s*[*xX×]\s*(\d+(?:\.\d+)?)|(?<!\d)(\d+(?:\.\d+)?)\s*(?:גרם|גר|ג|מ\"ל|מל|ליטר|ל)?'?\s*[*xX×]\s*(\d{1,2})(?![\d.])")
def pack(v,kx):
    if not kx:return None
    c=Counter()
    for t,b,ch in v['n']+[[a,b,['d']] for a,b in v.get('d',[])]:
        for m in MP.findall(t):
            a,b2=(m[0],m[1]) if m[0] else (m[3],m[2])
            n=int(a);x=float(b2)
            for f in(1,1000):
                if 2<=n<=60 and abs(n*x*f-kx[1])<.012*kx[1] : c[n,x*f]+=len(ch)
                if 2<=n<=12 and abs(x*f-kx[1])<.012*kx[1] and len(ch)<0: pass
    return c.most_common(1)[0][0] if c else None
CNT=(('שקיקים',re.compile(r'(?<![א-ת])(?:תה|חליט\S*)(?![א-ת])')),('גלילים',re.compile(r'טואלט|מגבות? (?:נייר|מטבח)|מגבת נייר')),("יח'",re.compile(r'חיתול|טיטול|תחבוש|טמפונ|מגבוני|מגבונ|קפסול|טבלי|מפיות|ממחטות|סוללות|מגיני? תחתון|שקיות אשפה|שקיות זיפר|להבים')))
CR=re.compile(r"(?<![\d.*xX×/])(\d{1,4})\s*(?:יח\S*|יחי\S*|שק\S*|ש'|גל(?:ילים|יל|')?|טב\S*|קפ\S*|נרות)(?![א-ת])")
def count(k):
    """things sold by the piece (diapers, pads, tea bags, rolls): how many are in the pack"""
    v=E[k];txt=[(t,ch) for t,b,ch in v['n']]+[(a,['d']) for a,b in v.get('d',[])]
    al=' '.join(t for t,_ in txt);W=Counter()
    for u,r in CNT:
        for t,ch in txt:
            if r.search(t):W[u]+=len(ch)
    N=sum(len(ch) for _,ch in txt)
    if not W or W.most_common(1)[0][1]<.4*N or re.search(r'תה קר|משקה|ארוחת',al) and W.most_common(1)[0][0]=='שקיקים':return None
    u=W.most_common(1)[0][0];c=Counter();src={}
    for t,ch in txt:
        for x in CR.findall(t):
            if 1<int(x)<=2000:c[int(x)]+=len(ch);src.setdefault(int(x),set()).add('n')
    B=max(1,v['b'])
    for a,un,b in v.get('q',[]):
        if un=='יחידות':
            try:x=float(a)
            except:continue
            if x>1 and x==int(x):c[int(x)]+=3*b/B;src.setdefault(int(x),set()).add('q')
    if not c:return u,None,0
    (x,w),*r=c.most_common(2);return u,x,3 if len(src[x])>1 and (not r or w>1.3*r[0][1]) else 2 if w>=2 and (not r or w>1.5*r[0][1]) else 1
def label(k):
    n=count(k)
    if n:
        if n[1]:return f'{n[1]} {n[0]}',n[2]
        if n[0]!='שקיקים':return '',0
    kx,cf,_=size(E[k])
    if kx and kx[1]>=2000 and kx[1]%1000==0:      # "12 kg" of eggs, "400 kg" of straws: the pieces written in the weight field
        al=' '.join(t for t,b,ch in E[k]['n']);n=int(kx[1]/1000)
        if re.search(rf"(?<!\d){n}\s*=?\s*יח",al) and not re.search(rf"(?<!\d){n}\s*(?:ק\"ג|קג|קילו|ליטר|ל')",al):return f"{n} יח'",cf
    p=pack(E[k],kx)
    if p:return f'{p[0]}×{show((kx[0],p[1]))}',cf
    return show(kx),cf
# --- words
PH=[(r'(?:מידה|מיד|שלב) ?\+?(\d)(?: ?\+|(?=\D|$))',lambda m:' '+('שלב' if 'שלב' in m.group(0) else 'מידה')+'_'+m.group(1)+('+' if '+' in m.group(0) else '')+' '),(r"(?:מס'?|מספר) ?(\d{1,2})(?!\d)",r"מס'_\1"),(r'(?:ללא|נטול) (?:אבנים|ריח)','ללא_ריח'),(r'לל["\']*ס\b|ללת["\']*ס|(?:ללא|בלי|נטול) (?:תוספת |תוס\S* )?סוכר','ללא_סוכר'),(r'(?:ללא|נטול\S*|בלי) לקטוז','נטול_לקטוז'),(r'(?:דל|דלת) לקטוז','דל_לקטוז'),(r'(?:ללא|נטול\S*|בלי) גלוטן|לל["\']*ג\b','ללא_גלוטן'),
(r'(?:ללא|נטול\S*|בלי) (?:תוספת )?מלח','ללא_מלח'),(r'(?:ללא|נטול\S*|נט\.) ?קפאין','נטול_קפאין'),(r'(?:ללא|לא) (?:בישום|מבושם)','ללא_בישום'),(r'(?:ללא|בלי) אלכוהול','ללא_אלכוהול'),(r'(?:ללא|בלי) גלעין|מגולענ\S*','ללא_גלעין'),(r'(\d) ב ?-?1\b',r'\1ב1'),
(r'ש\.? ?שועל|שיבולת ש\S*|שב\S* שועל','שיבולת_שועל'),(r'פ\.? ?יער|פירות ה?יער','פירות_יער'),(r'תפו["\']?א|תפוחי? אדמה|תפ\.אדמה','תפוחי_אדמה'),(r'שמן זית','שמן_זית'),(r'חיטה מלאה','חיטה_מלאה'),(r'אורז מלא','אורז_מלא'),(r'אגוז\S* לוז','אגוזי_לוז'),(r'קברנה סוב\S*','קברנה_סוביניון'),
(r'גב["\'.]*צ\b|גבינה צה\S*','גבינה צהובה'),(r'דק דק','דק_דק'),(r'ר\.? ?ט?טבע\S*|רכיבים טבע\S*','רכיבים_טבעיים'),(r'נ\.? ?טואלט|נייר ט\S*','נייר טואלט')]
PH=[(r"בן ?(?:אנד|&|ו)? ?-?ג['\"]?יי?רי?ס?\S*|בן&? ?ו?ג['\"]?רי\S*|בן ?(?:אנד|&)? ?ג['\"]?ריס","בן_אנד_גריס"),(r'דגני בוקר','דגני_בוקר'),(r'מלח הארץ|מ\.הארץ','מלחהארץ'),(r'ים תיכונ\S*','ים_תיכוני'),(r'קפה טורקי','קפה_טורקי'),(r'תה קר','תה_קר'),(r'על האש','על_האש'),(r'(?:ב)?מי מלח','במי_מלח'),(r'עוף טוב','עוף_טוב'),(r'אל סבון','סבון_ידיים'),(r'חד[ -]פעמי\S*','חד_פעמי')]+PH
PH=[(re.compile(r'(?<![א-ת])'+a+r'(?![א-ת])' if not a.endswith(r'\b') else r'(?<![א-ת])'+a),b) for a,b in PH]
STOP=set(VSTOP)|set('''חדש חדשה פיקדון פקדון שומן מארז מאגדת בטעם טעם ט עם של בניחוח ניחוח בריח ריח במילוי מילוי יח יחידות יחידה יחי גרם גר ג מל ליטר ל קג ק כשלפ כשל"פ בדצ מהדרין פיקוח סליק פח בודד וועסטהיים ווסטהיים וסטהיים מנצסטר מנצ'סטר רובין דיפלומט מבצע שקיק שקיקים שק מיוחד ללקוח קל תוצרת אין חזרות לבד מקורי יצור ייצור בתוספת תוספת בציפוי המכיל גודל עמ בעמ זוגי במחיר כל ארוז חתם סופר פת איגוד הרבנים בית יוסף לפסח פסח קטניות מגדים מ ב ה ו א ש ר ס פ ח ת נ ד מס אריזה גדולה קופסא קופסה חצי מעולה כשר למהדרין ליח ליט לי גרי מיל מ"ל'''.split())
SAME={'zero':'זירו','go':'גו','gо':'גו','mix':'מיקס','muller':'מולר','müller':'מולר','froop':'פרופ','pro':'פרו','sera':'סרה','fuze':'פיוז','tea':'','fuze-t':'פיוז טי','פיוזטי':'פיוז טי','פיוז-טי':'פיוז טי','max':'מקס','top':'טופ','light':'לייט','diet':'דיאט','ultra':'אולטרה','lime':'ליים','kinder':'קינדר','נט':'נטול','תח':'תחליב','וילי פוד':'ויליפוד','וילי':'ויליפוד','פוד':'','מאמאמיה':'מאמא מיה','אוסם':'אסם','יוטבתה':'יטבתה','פנטה':'פאנטה','היינקן':'הייניקן','היינז':'היינץ','הלמנז':'הלמנס','נועם':'נעם','גומי לעיסה':'מסטיק','חמוצ':'חמוץ','ניטשר':"נייצ'ר",'נטשר':"נייצ'ר",'נייטשר':"נייצ'ר",'ואלי':'וואלי','קורנפלס':'קורנפלקס','קרונפלקס':'קורנפלקס','טוסטר':'','אקסטרא':'אקסטרה','מוקפא':'קפוא','מוקפאת':'קפואה','מוקפאים':'קפואים','וופל':'ופל','וופלים':'ופלים','פיינט':'','פיינטים':'','sugar':'','no':'','ציפס':"צ'יפס",'תפוציפס':"תפוצ'יפס",'ציטוס':"צ'יטוס",'טיטולי':'חיתולי','טיטולים':'חיתולים','קוטג':"קוטג'",'קראנצ':"קראנץ'",'קראנץ':"קראנץ'",'קרנץ':"קראנץ'",'מעושר':'מועשר','פילה':'פילה','100%':'','thin':'','a2':'','a1':'','a9':'','a2.5':'','adr2':'','סודהש':'סודה','דאו':'דאודורנט','גבנ"צ':'גבינה','טיב':'טיב','תריסר':'','שוק':'','גל':"ג'ל"}
PACKW={2:'זוג',3:'שלישייה',4:'רביעייה',5:'חמישייה',6:'שישייה',7:'שביעייה',8:'שמינייה',10:'עשירייה'}
PWR=[(re.compile(p),n) for p,n in((r'זוג|צמד|זוגי',2),(r'שלי?שי?[יה]+ת?',3),(r'רבי?עי[יה]+ת?',4),(r'חמי?שי[יה]+ת?',5),(r'שי?שי[יה]+ו?ת?',6),(r'שמי?ני[יה]+ת?',8),(r'עשי?רי[יה]+ת?',10))]
SZ=re.compile(r"(?<![א-ת\d])\d+(?:[.,]\d+)?\s*[*xX×]\s*\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s*-?\s*(?:ק\"ג|ק'ג|קג|קילו\S*|גרם|גר'?|ג'?|מ\"ל|מ'ל|מל|מיליל\S*|ליטר|ליט|לי'?|ל'?|יח'?\S*|שק\S*|ש'|טב\S*|כביסות|גלילים|גל)(?![א-ת])")
def pre(t):
    t=t.replace('״','"').replace('׳',"'").replace('`',"'").replace('–','-').replace('\xa0',' ')
    t=re.sub(r"''",'"',t);t=re.sub(r'(\d)%|%(\d+(?:\.\d+)?)',lambda m:(m.group(1)+'%') if m.group(1) else m.group(2)+'%',t)
    prot=re.search(r'(\d\d) ?(?:גרם|גר\'?|ג\'?|ג)? ?חלבון',t)
    for a,b in PH:t=a.sub(b if callable(b) else ' '+b+' ',t)
    t=re.sub(r'(?<![\d%.])(\d{1,2})-(\d{1,2})(?![\d%.])',r' \1־\2 ',t)
    t=re.sub(r"(?<!_)([א-ת])(\d)",r'\1 \2',t);t=re.sub(r"(\d%?)([א-ת]{2,})",r'\1 \2',t);t=SZ.sub(' ',t)
    t=re.sub(r"[^א-תA-Za-z0-9%+־'\"_.\- ]",' ',t);t=re.sub(r"(?<=[א-ת])-(?=[א-ת])|(?<=[א-ת])\.(?=[א-ת])",' ',t)
    return t
def toks(t):
    out=[]
    for w in pre(t).split():
        w=w.strip(".-'\"" if not re.search(r"[צגזץ]'$",w) else '.-"')
        w=SAME.get(w.lower(),SAME.get(w,w))
        for w in w.split():
            if w and w not in STOP:out.append(w)
    return out
def sk(w):
    if not re.search('[א-ת]',w):return w.lower()
    w=re.sub(r"['\"]","",w).replace('וו','ו').replace('יי','י').translate(str.maketrans('ךםןףץ','כמנפצ'))
    return w[0]+re.sub('י','',w[1:-1])+w[-1] if len(w)>3 else w
def skn(w):
    s=sk(w);return s if len(s)>=2 else w

def load(ev,brands):
    """the words of every barcode, and the usual spelling of every word by how many barcodes / chains write it"""
    E.clear();E.update(ev);BRANDS.clear();BRANDS.update(brands);TK.clear();VOC.clear();FREQ.clear()
    for k,v in E.items():
        L=[]
        for t,b,ch in v['n']: L.append((toks(t),set(ch) or {'?'},len(t)>=19))
        for t,b in v.get('d',[]):
            if 'בע' not in t and 'רח' not in t: L.append((toks(t),{'d:'+t[:6]},len(t)>=19))
        TK[k]=L
        for w,n in Counter(x for a,c,_ in L for x in set(a)).items(): VOC[skn(w)][w]+=min(n,3)
    FREQ.update({s:sum(c.values()) for s,c in VOC.items()})
def spell(s):return VOC[s].most_common(1)[0][0]
LINE=set()
def lines(gold):
    n=Counter();d=Counter()
    for g in gold:n[g['br']]+=1;d[g['br']]+=g['t'].startswith(g['br'])
    return {b for b in n if d[b]/n[b]>=.5}
def spell_here(k):
    C=defaultdict(Counter)
    for a,c,cutd in TK[k]:
        for i,w in enumerate(a):
            if not(cutd and i==len(a)-1):C[skn(w)][w]+=len(c)+min(VOC[skn(w)][w],300)/200
    return lambda q:C[q].most_common(1)[0][0] if q in C else (spell(q) if q in VOC else q)
def split_brands(gold):
    """brand words: the brands known so far (names3 run + the given hand-written ones)"""
    B={}
    for b,n in BRANDS.items():B.setdefault(tuple(skn(x) for x in toks(b)),Counter())[b]+=n
    for g in gold:B.setdefault(tuple(skn(x) for x in toks(g['br'])),Counter())[g['br']]+=10**6
    B.pop((),None);gk={tuple(skn(x) for x in toks(g['br'])) for g in gold}
    gw={skn(x) for g in gold for x in toks(g['t'])}-{skn(x) for g in gold for x in toks(g['br'])}
    out={}
    for k,c in B.items():
        b=c.most_common(1)[0][0]
        if k not in gk and (any(x in gw for x in k) or b in NO_BRAND or b in NOT_BRAND or b in WEAK or sum(c.values())<8 or (len(k)==1 and len(k[0])<3) or len(k)<len(b.replace('-',' ').split()) or re.search(r'\d|%',b) or b in STOP or (len(k)>1 and any(k[:i] in B for i in range(1,len(k))))):continue
        out[k]=b
    return out
def owner(gold):
    """a product line's brand (קליק -> עלית), learned from the hand-written names"""
    O=defaultdict(Counter)
    for g in gold:
        for w in set(skn(x) for x in toks(g['t'])):O[w][g['br']]+=1
    return {w:c.most_common(1)[0][0] for w,c in O.items() if sum(c.values())>=3 and c.most_common(1)[0][1]/sum(c.values())>=.95}
def read(k,BR,OW,OM=frozenset()):
    v=E[k];L=TK[k];sp=spell_here(k);chains=set().union(*[c for _,c,_ in L]) if L else set()
    real={c for c in chains if not c.startswith('d:')};N=len(chains)
    full=Counter()
    for a,c,cutd in L:
        for i,w in enumerate(a):
            if not(cutd and i==len(a)-1):full[skn(w)]+=len(c)
    vote=defaultdict(set);pos=defaultdict(list);seqs=[]
    for a,c,cutd in L:
        s=[]
        for i,w in enumerate(a):
            q=skn(w);last=cutd and i==len(a)-1
            if last or FREQ.get(q,0)<25 or len(w)<=3:
                up=[x for x in full if x!=q and x.startswith(q) and full[x]>=1 and len(x)>len(q) and FREQ.get(x,0)>=FREQ.get(q,0)*(.2 if last else 1)]
                if up:q=max(up,key=lambda x:full[x])
                elif last and not full.get(q) and len(q)<3:continue
                elif last and not full.get(q) and FREQ.get(q,0)<200:continue
            s.append(q)
        seqs.append((s,c))
        for i,q in enumerate(s):vote[q]|=c;pos[q].append((i/max(1,len(s)),len(c)))
    # percent: one value only
    pc=[(len(c),q) for q,c in vote.items() if re.fullmatch(r'\d+(?:\.\d+)?%',q)];pbest=max(pc)[1] if pc else None
    pamb=len(pc)>1 and sorted(pc)[-2][0]>=.5*max(pc)[0]
    keep={}
    for q,c in vote.items():
        w=sp(q)
        if w in STOP or q in STOP or w.strip("'\"") in STOP or len(w)<2:continue
        if any(p.fullmatch(w) for p,_ in PWR):continue
        if re.fullmatch(r"[\d.\-]+",w):continue
        if w.endswith('%') and q!=pbest:continue
        f=len(c)/max(1,N)
        if (N<=2) or (len(c)>=2 and f>=.1) or f>=.34:keep[q]=f
    # brand
    br=None;bk=()
    cand=[]
    for n in(3,2,1):
        for s,c in seqs:
            for i in range(len(s)-n+1):
                t=tuple(s[i:i+n])
                if t in BR:cand.append((t,c))
    if cand:
        W=defaultdict(set)
        for t,c in cand:W[t]|=c
        bk=max(W,key=lambda t:(len(W[t])*(1+.35*(len(t)-1)),len(t)));br=BR[bk]
        if len(W[bk])<max(1,.08*N):br=None;bk=()
    if cand and br:      # two brands written (company + its line): the company is the brand, the line stays in the name
        mf=' '.join(m for m,b in v.get('m',[])[:4]);ms={skn(x) for x in toks(mf)}
        oth=[t for t in W if len(W[t])>=max(2,.2*N) and not set(t)&set(bk) and set(t)<=ms]
        if oth and not set(bk)<=ms:bk=max(oth,key=lambda t:len(W[t]));br=BR[bk]
    if br is None or len(W[bk])<.12*N:
        own=[OW[q] for q in keep if q in OW]
        if own:br=Counter(own).most_common(1)[0][0];bk=tuple(skn(x) for x in toks(br))
    if br is None:
        for m,b in v.get('m',[]):
            t=tuple(skn(x) for x in toks(m))
            hit=[x for x in BR if len(x)<=len(t) and t[:len(x)]==x]
            if hit:br=BR[max(hit,key=len)];break
    if br:
        nz=lambda x:re.sub(r"[\"'׳״ .&\-_]",'',x).replace('יי','י').replace('וו','ו')
        al=nz(' '.join(t for t,b,c in v['n'])+' '+' '.join(a for a,b in v.get('d',[]))+' '+' '.join(a for a,b in v.get('m',[])));fw=[x for x in br.split() if len(x)>1]
        if fw and sum(nz(x)[:5] in al for x in fw)<len(fw) and not re.search('[A-Za-z]',br) and br not in ("בן אנד ג'ריס",'מלח הארץ'):br=None;bk=()
    body={q:f for q,f in keep.items() if q not in bk and q not in OM}
    if len(body)<2:body={q:f for q,f in keep.items() if q not in bk}
    if not body and br:body={q:keep.get(q,1) for q in bk};
    # a real wording is the base (people write in a natural order): the one closest to what the chains agree on;
    # then only what most chains say and it lacks is added, and what almost nobody else says is dropped
    TOT=sum(f for f in body.values())
    def sc(x):
        S=set(x[0]);inn=sum(body.get(q,0) for q in S);ex=sum(1 for q in S if q not in keep and q not in bk);lowv=sum(.3-body[q] for q in S if q in body and body[q]<.3)
        return inn-.35*ex-.9*lowv+.02*min(len(x[1]),5)
    base=max(seqs,key=sc)[0] if seqs else []
    order=[q for i,q in enumerate(base) if q in body and q not in base[:i] and (body[q]>=.17 or N<=4)]
    av=lambda q:sum(p*n for p,n in pos[q])/max(1,sum(n for p,n in pos[q]))
    stem=lambda q:re.sub(r'(ימ|ות|ת|ה|י|מ)$','',q) if len(q)>3 else q
    have=set();o2=[]
    for q in order:
        z=stem(q);z2=z[1:] if z[0] in 'לו' and len(z)>4 else z
        if z in have or z2 in have or any(len(h)>=4 and (h.startswith(z2) or z2.startswith(h)) and abs(len(h)-len(z2))<=1 for h in have):continue
        have.add(z);o2.append(q)
    order=o2
    for q in sorted(set(body)-set(order),key=lambda q:(av(q),q)):
        if body[q]<(.42 if N>4 else .6) or stem(q) in have:continue
        i=next((j for j,x in enumerate(order) if av(x)>av(q)+.12),len(order));order.insert(i,q);have.add(stem(q))
    if not order:order=sorted(body,key=lambda q:(-body[q],q))[:3]
    if order and sp(order[-1]) in ('בסגנון','ללא','עם','נגד','של','על','אל','עד'):order.pop()      # a cut ending says nothing
    if pbest in keep and pbest not in bk:
        if pbest in order:order.remove(pbest)
        order.append(pbest)
    tt=' '.join(sp(q) for q in order).replace('_',' ').replace('־','-');tt=re.sub(r'(?<![א-ת])([א-ת]{3,}) \1(?![א-ת])',r'\1',tt)
    if br and (len(order)<=1 or br in LINE) and not set(bk)&set(order):tt=br+' '+tt
    kx,cf,_=size(v);p=pack(v,kx)
    pn=p[0] if p else None
    if not pn:
        W=Counter()
        for t,b,c in v['n']:
            for w in toks(t):
                for r,n in PWR:
                    if r.fullmatch(w):W[n]+=len(c)
        if W and W.most_common(1)[0][1]>=max(1,.25*len(real)):pn=W.most_common(1)[0][0]
    if br:
        for co,ln in (('סנו','מקסימה'),('סנו',"ז'אוול"),('סנו','זאוול'),('סנו','סושי'),('סנו','ריצפז'),('מולר','פרוטאין')):
            if br==co and re.search(rf'(?<![א-ת]){ln}(?![א-ת])',tt):tt=re.sub(rf' ?(?<![א-ת]){ln}(?![א-ת])','',tt).strip();br=co+' '+("ז'אוול" if ln=='זאוול' else ln);break
        if br=='תנובה' and 'אלטרנטיב' in tt or br=='אלטרנטיב':tt=re.sub(' ?אלטרנטיב','',tt).strip();br='תנובה אלטרנטיב'
        if br=='צוריאל':tt=re.sub(r' ?(?<![א-ת])משק(?![א-ת])','',tt).strip();br='משק צוריאל'
        if br=='מלח הארץ' and 'מלח' not in tt:tt='מלח '+tt
        if br in('דנונה פרו','יופלה GO','מולר פרוטאין') and not re.search('יוגורט|משקה|מעדן',tt):tt='יוגורט חלבון '+re.sub(r'(?<![א-ת])ו?ב?חלבון ?','',tt)
        if br=='נביעות':tt=re.sub(r'^נביעות\+? ?|(?<= )נביעות\+?','',tt).strip()
    if pn in PACKW:tt+=' '+PACKW[pn]
    lab,cf=label(k)
    weak=[q for q in body if keep.get(q,1)<.25]
    conf=3 if len(real)>=5 and len(body)>=1 and not pamb else 2 if len(real)>=3 and not pamb else 1
    return dict(o=order,keep=keep,t=tt,br=br or '',size=lab,sc=cf,conf=conf,n=len(real),weak=len(weak),ks=[(sp(q),round(f,2)) for q,f in body.items()])
def learn(G, tr, read0):
    BR=split_brands([G[k] for k in tr]);OW=owner([G[k] for k in tr])
    OW={w:b for w,b in OW.items() if FREQ.get(w,0)<900 and (w,) not in BR}
    n=Counter();d=Counter()
    for k in tr:
        ks_=read0[k];gg={skn(x) for x in toks(G[k]['t']+' '+G[k]['br'])};gg|={re.sub('(ת|ה|מ|ימ)$','',x) for x in gg}
        for q in ks_:
            n[q]+=1;d[q]+=q not in gg and re.sub('(ת|ה|מ|ימ)$','',q) not in gg
    LINE.clear();LINE.update(lines([G[k] for k in tr]))
    KEEP={skn(x) for x in 'תפוחי_אדמה נטול גרעינים אגוז זית תחבושת ללא מופחת מופחתת לייט חריף מלוח מעודנת מעודן קטן קטנים גדול גדולים שלם איטלקי קשה עמיד לסלט לכביסה חטיף גלידה מרסס צנצנת'.split()}
    BR[(skn('בן_אנד_גריס'),)]="בן אנד ג'ריס";BR[('מלחהארץ',)]='מלח הארץ'
    for b in ('מיה','אחלה','עוף_טוב','עללחם'):BR[(skn(b),)]=b.replace('_',' ')
    return BR,OW,frozenset(q for q in n if n[q]>=6 and d[q]/n[q]>=.85 and not q.endswith('%') and q not in KEEP)


# --- which names are sure enough
STR=re.compile(r"^[א-תA-Za-z0-9 '\"%+\-.,&×־()!/]+$")
BC=re.compile(r"\d{7,14}$")
MIN_CHAINS=5
UNIT1=re.compile(r"(?<![א-ת])(?:ס\"מ|ע\"ב|עד\"ח|ח\"פ|ד\"ר|מ\"מ|ק\"ג|לל\"ג|לל\"ס|ב-\d|נ'|ר')(?![א-ת])")
def tidy(t):
    """the little things the reader leaves behind: "2ב" = "2 ב-1", a unit left alone, a word twice"""
    t=re.sub(r"(?<![\d א-ת])(\d) ?ב ?-? ?1?(?![א-ת\d])",r"\1 ב-1",t) if re.match(r"\d ?ב",t) else re.sub(r" (\d) ?ב ?-? ?1?(?= |$)",r" \1 ב-1",t)
    t=re.sub(r"(?: ס\"מ| מ\"מ| עד\"ח| כשל\"פ)(?= |$)","",t);t=re.sub(r" (?:קוטר|מידה|בגודל|גודל|עובי|מס'?|מספר)$","",t)
    t=re.sub(r' סה"כ(?= |$)| צי$','',t)
    t=t.replace("ע\"ב","על בסיס").replace("ח\"פ","חד פעמי").replace("לל\"ג","ללא גלוטן").replace("לל\"ס","ללא סוכר")
    w=[]
    for x in t.split():
        if x not in w or re.match(r"\d",x):w.append(x)
    return ' '.join(w)
def doubt(k,r):
    """'' = the name can stand; otherwise why not"""
    t=r['t'].strip();w=t.split();u=UNIT1.sub('',t)
    if not STR.match(t) or re.search(r"[א-ת][A-Za-z]|[A-Za-z][א-ת]|(?<![א-ת'\"׳])[א-ת](?![א-ת'\"])",u) or len(w)>10 or len(t)<3:return 'odd text'
    if 'שלב' not in t and any('שלב' in x for x,_,_ in E[k]['n']):return 'stage not sure'
    if len(re.findall('[A-Za-z]{2,}',t))>=4 or not re.search('[א-ת]{2}',t+r['br']):return 'mostly foreign'
    return ''
def more_brand(k,r,BW):
    """no brand found: the list of brands put together by hand (names2/brandwords.json)"""
    al=[x for x,_,_ in E[k]['n']]+[x for x,_ in E[k].get('d',[])];mk=[m for m,_ in E[k].get('m',[])][:3]
    txt=' '+' ¦ '.join(al)+' '
    for step in('text','maker'):                            # what is written on the product first, then who makes it
      for b,w,m in BW:
        if step=='text' and w and re.search(w,txt) or step=='maker' and m and not any(b2!=b and len(b2)>3 and b2 in txt for b2 in BRANDS) and any(re.search(m,re.sub("[\"'״׳]",'',x)) for x in mk):
            t=r['t']
            if w:
                t=re.sub(r'(?<![א-תA-Za-z])(?:'+w.replace('$','(?![א-ת])')+r')(?![א-תA-Za-z])',' ',t)
            t=re.sub(r'(?<![א-תA-Za-z])'+re.escape(b)+r'(?![א-תA-Za-z])',' ',t)
            if b=='תבליני טעם וריח':t=re.sub(r'(?<![א-ת])(?:ו?ריח|תבליני)(?![א-ת])',' ',t)
            t=re.sub(r'\s+',' ',t).strip(' -')
            return (t,b) if len(t)>2 else (r['t'],'')
    return r['t'],''
# brands the reader writes in another way than the names we already have
BRAND_AS={"ארטיזנל":"אנג'ל ארטיזנל","סנדלפור":"סנט דלפור","יקבי כרמל":"כרמל","גי אנד":"גי אנד גי"}
NOT_A_BRAND=set("נודלס איטריות מאפית XXL VISION נון טבעי פרי פרו טרו מנה תמי בלו לף סין P.C טיטניום מהודרים מאמא סאפה מדף חלב תות גדול ויט פרח אריסטו קריסטל שורש קשת הימלאיה".split())|{"פאד תאי","פריטי המותג","ווק","דרך הטבע"}
def stems(t):
    s={sk(x) for x in re.sub(r"[\"'\-]",' ',t).split()}
    return frozenset(re.sub(r'(ימ|ות|ת|ה|מ|י)$','',x) if len(x)>3 else x for x in s if x)
def main_words(r):
    """what at least a quarter of the chains say about it"""
    return {x for q,f in r['ks'] if f>=.25 for x in stems(q.replace('_',' '))}


# things nobody sells by weight or volume: a weight in the files is somebody's mistake, unless a chain writes it in the name
THING=re.compile(r"(?<![א-ת])(?:מברש|צלח|צלוח|תבני|מחבת|סכינ|סכין|כפפות|מטלי|מגבת|מגבות|מנקי ציפ|מנקי ניק|נייר|ניילון|מגן תחתון|מגני תחתון|תחבוש|טמפונ|דפי בישום|קערו?ת|קעריו?ת|כוס(?!מ|ב|ת)|סיר(?!ו)|מטאטא|יעה|מטרי|גרב|קולב|אטבי|פינצט|מספרי|מסרק|קשיות|מזלג|כפות|כפיות|סכו\"?ם|שקיות|שקית|מפת|מפיות|סוללות|נורת|נורה|מצית|גפרור|מוצצ|מוצץ|מגב|סקוצ|כרית|סט |ספוג(?!ת|י)|רדיד)")
WEIGHT=re.compile(r'גרם|ליטר|ק"ג|מ"ל')
ORG=re.compile(r"(?<![א-ת])אורגני(?:ת|ים|ות)?(?![א-ת])")
def polish(k,t,br,sz):
    """what the reader leaves out: "organic" is a different product, a baby bottle is a bottle, a brush has no weight"""
    v=E[k];al=[(x,c) for x,_,c in v['n']];N={c for _,h in al for c in h}
    o={c for x,h in al if re.search(r"(?<![א-ת])אורג(?:ני\S*|נ|')?(?![א-ת])|organic",x,re.I) for c in h}
    if len(o)>=max(2,.3*len(N)) and 'אורגנ' not in t+br:
        W=Counter(m for x,h in al for m in ORG.findall(x) for _ in h);w=W.most_common(1)[0][0] if W else 'אורגני'
        m=re.search(r' (?:זוג|שלישייה|רביעייה|חמישייה|שישייה|שמינייה|עשירייה|[\d.]+%)',t);t=t[:m.start()]+' '+w+t[m.start():] if m else t+' '+w
    g={(m.group(1),c) for x,h in al for m in re.finditer(r'שלב ?\+?([0-4])(?!\d)',x) for c in h};w={a for a,_ in g}
    if len(w)==1 and len(g)>=2 and 'שלב' not in t:t+=' שלב '+w.pop()          # the stage of a baby formula is never left out
    if re.match('אשפה |לצלייה|לבישול',t) and any('שקיות' in x for x,_ in al):t='שקיות '+t
    if br=='תבליני טעם וריח':t=re.sub(r'(?<![א-ת])ב?מיכל ?(?:גדול|קטן)?','',t);t=re.sub(r'\s+',' ',t).strip().replace('תבלין תיבול','תיבול').replace('תערובת תיבול','תיבול') or t
    if 'חלב' in t and 'ריבת' not in t and sum(len(h) for x,h in al if 'ריבת חלב' in x)>=max(2,.3*len(N)):t=re.sub(r'(?<!נטול )(?<![א-ת])(?:שוקולד )?חלב(?![א-ת])','ריבת חלב',t,count=1)
    t=t.replace('מהמטבח אמא','מהמטבח של אמא')
    if br=='רקיט בנקיזר' and re.search('ויט|VEET',' '.join(x for x,_ in al)):t,br=re.sub(r'(?<![א-ת])ויט ?','',t).strip(),'ויט'
    if br in('האגיס','פמפרס','בייביסיטר') and re.search(r'מידה \d',t) and 'חיתול' not in t:t='חיתולים '+t
    if br=='סלטי שמיר':t=re.sub(r'(?<![א-ת])(?:שמיר|גורמה) ?','',t).strip() or t
    if br=="בן אנד ג'ריס":t=re.sub(r' ?(?<![א-ת])ג?ריס(?![א-ת])','',t)
    if br=='יבנה':t=re.sub(r' ?(?<![א-ת])קבוצת(?![א-ת])','',t).strip()
    if br=='נורד פורט':t=re.sub(r' ?(?<![א-ת])(?:נורד|פורט)(?![א-ת])','',t).strip()
    if 'קוליק' in t and 'בקבוק' not in t and any('בקבוק' in x for x,_ in al):t='בקבוק '+t
    if WEIGHT.search(sz) and THING.search(t):
        if 'n' not in size(v)[2]:sz=''
    return t,br,sz


def said(k,br):
    """the brand is in the wordings of two chains, or in the maker's name"""
    nz=lambda x:re.sub(r"[\"'׳״ .&\-_]",'',x).lower().replace('יי','י').replace('וו','ו')
    b=nz(br)[:7];c={c for x,_,h in E[k]['n'] if b in nz(x) for c in h};return len(c)>=2 or any(b in nz(m) for m,_ in E[k].get('m',[]))


def pick(ev,NB,auto,today,brands,BW=(),min_branches=30):
    """-> (new names {barcode: [name, brand, size, '', 0, date]}, the unclear ones [[barcode, reason, draft, brand, size, chains, branches, wordings]])
    sold in fewer than five chains: too little to learn from, the barcode keeps the name it has"""
    load(ev,brands)
    G={k:dict(t=x[0],br=x[1],size=x[2]) for k,x in NB.items() if x[4]==1 and k in E}
    if len(G)<500:return {},[]                              # too little to learn from tonight (a failed download): nothing new
    B0=split_brands([]);r0={k:list(read(k,B0,{})['keep']) for k in G};M=learn(G,list(G),r0)
    known={**auto,**NB};by=defaultdict(list)
    good=Counter(x[1] for x in known.values())
    for k,x in known.items():by[stems(x[0]+' '+x[1])].append(k)
    new,todo={},[];get=lambda x:known.get(x,new.get(x))
    cand=[k for k in E if k not in known and not k.startswith('n:') and BC.match(k)]
    for k in sorted(cand,key=lambda k:(-E[k]['b'],k)):
        if len({c for _,_,ch in E[k]['n'] for c in ch})<MIN_CHAINS or 'ביצים' in E[k]['n'][0][0]:continue      # eggs: the old rule names them by size (L / M)
        r=read(k,*M);r['br']=BRAND_AS.get(r['br'],r['br'])
        if r['br'] in NOT_A_BRAND or r['br'] and (good[r['br']]<3 or not said(k,r['br'])) or r['br']=='XL' and 'אנרגיה' not in r['t']:
            if r['br'] and r['br'] not in r['t'] and any(r['br'] in x for x,_,_ in E[k]['n']):r['t']+=' '+r['br']      # not a brand we know: its word stays in the name
            r['br']=''
        if not r['br']:r['t'],r['br']=more_brand(k,r,BW)
        r['t'],r['br'],l=polish(k,tidy(r['t'].strip()),r['br'],r['size'])
        s=size(E[k])
        if r['sc']<2 or WEIGHT.search(l) and 'n' not in s[2] and s[1]<3:l=''          # a size that isn't sure isn't said
        r['size']=l;why=doubt(k,r)
        t,br=r['t'].strip(),r['br']
        if not why and any(f>=.5 and not stems(q.replace('_',' '))&(stems(t)|stems(br)) and re.search('[א-ת]{3}',q) for q,f in r['ks']):why='a word is missing'
        if not why:
            tw=[x for x in by.get(stems(t+' '+br),()) if get(x)[1]==br]
            if tw:                                          # the same words as a product we have: written the same way ...
                x=max(tw,key=lambda x:(get(x)[4],E[x]['b'] if x in E else 0));t=get(x)[0]
                for x in tw:                                # ... and the same thing only if the price and what the chains say agree
                    if x not in E or get(x)[2]!=l and br:continue
                    p,q=E[x]['p'],E[k]['p']
                    if get(x)[2]==l and abs(p-q)>(.12 if br else .3)*max(p,q):why='like another product, other price';break
                    if not br and maker(x)!=maker(k):why='like another product, other maker';break
                    a,b=main_words(r),main_words(read(x,*M))
                    if a-b or len(b-a)>1:why='like another product, other words';break
        if why:
            if E[k]['b']>=min_branches:todo.append([k,why,t,br,l,r['n'],E[k]['b'],[x[0] for x in sorted(E[k]['n'],key=lambda x:-len(x[2]))[:4]]])
            continue
        new[k]=[t,br,l,'',0,today];by[stems(t+' '+br)].append(k)
    return new,todo
def maker(k):
    for m,_ in E[k].get('m',[]):
        m=re.sub(r"[^א-תA-Za-z ]",'',m).strip()
        if len(m)>2 and not re.match('לא ידוע|כללי|unknown',m,re.I):return m[:9]
    return ''
