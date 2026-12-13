"""English / Arabic. Every drawn string passes through tr(): exact phrases are looked up in AR, and common
dynamic sentences are matched by templates. Anything without a translation stays in English, so nothing breaks.
Arabic text is shaped (letter joining) and reordered for right-to-left display with arabic-reshaper + python-bidi."""
from __future__ import annotations

import re

lang = "en"

try:                                    # optional dependencies (listed in requirements.txt)
    import arabic_reshaper
    from bidi.algorithm import get_display
    _OK = True
except Exception:                       # noqa: BLE001
    _OK = False

_AR_RE = re.compile(r"[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]")

AR = {
    # --- menus
    "New Game": "لعبة جديدة", "Load Game": "تحميل لعبة", "Save Game": "حفظ اللعبة", "Settings": "الإعدادات", "Exit": "خروج", "Back": "رجوع",
    "A Grand Strategy Atlas": "أطلس الاستراتيجية الكبرى", "Resume": "متابعة", "Main Menu": "القائمة الرئيسية", "Quit to Desktop": "الخروج إلى سطح المكتب",
    "Paused": "إيقاف مؤقت", "Done": "تم", "Master volume": "مستوى الصوت العام", "Music volume": "صوت الموسيقى", "Sound effects": "المؤثرات الصوتية",
    "Fullscreen": "ملء الشاشة", "Resolution": "الدقة", "UI scale": "حجم الواجهة", "Language": "اللغة", "Sound and display": "الصوت والعرض",
    "Empty": "فارغ", "Autosave": "حفظ تلقائي", "Delete": "حذف", "Load": "تحميل", "Save": "حفظ", "Choose a slot": "اختر خانة",
    "Found Settlement": "تأسيس المستوطنة", "Random Starting Location": "موقع بداية عشوائي", "Real World": "العالم الحقيقي", "New World": "عالم جديد",
    "YOUR NATION": "أمتك", "WORLD": "العالم", "SEED": "البذرة", "Reroll": "إعادة", "TRIBE COLOUR": "لون قبيلتك", "Play tutorial first": "ابدأ بالتدريب",
    "ADVANTAGES": "المزايا", "DISADVANTAGES": "العيوب", "NEARBY": "بالجوار", "Population potential": "إمكانية السكان",
    "Neighbouring territories": "مناطق مجاورة", "Resource": "المورد", "None": "لا شيء", "High": "عالية", "Medium": "متوسطة", "Low": "منخفضة",
    # --- HUD
    "Territory": "المنطقة", "Armies": "الجيوش", "Empire": "الإمبراطورية", "TERRITORY": "المنطقة", "ARMIES": "الجيوش", "EMPIRE": "الإمبراطورية",
    "Diplomacy": "الدبلوماسية", "Technology": "التقنية", "Menu": "القائمة", "Newspaper": "الجريدة", "Skip tutorial": "تخطي التدريب",
    "troops": "جنود", "territories": "مناطق", "overextended!": "توسع مفرط!", "Stable": "مستقر", "Prosperous": "مزدهر", "Uneasy": "قلق",
    "Unrest": "اضطراب", "Rebellious": "متمرد", "Population": "السكان", "Food balance": "الغذاء", "Income": "الدخل", "Production": "الإنتاج",
    "Fortification": "التحصين", "Stability": "الاستقرار", "Coast": "ساحل", "Geography": "الجغرافيا", "Develop Territory": "تطوير المنطقة",
    "Settle (free)": "استيطان (مجاني)", "Declare War": "إعلان الحرب", "Open Diplomacy": "فتح الدبلوماسية", "ATTACK WITH": "الهجوم بـ",
    "QUICK RECRUIT (100 men)": "تجنيد سريع (100 رجل)", "ARMIES HERE": "الجيوش هنا", "No territory selected": "لم تُختر منطقة",
    "No armies": "لا جيوش", "Unclaimed land": "أرض غير مملوكة", "Relative power": "القوة النسبية", "CHRONICLE": "السجل",
    "Right-click anything: details & actions  |  Drag: pan  |  Wheel: zoom  |  Space: pause": "زر الفأرة الأيمن: تفاصيل وإجراءات  |  اسحب: تحريك  |  العجلة: تقريب  |  مسافة: إيقاف",
    "Order Move (or right-click map)": "أمر بالتحرك", "Split": "تقسيم", "Merge here": "دمج هنا", "Halt": "توقف", "Disband": "تسريح",
    "Morale": "المعنويات", "Supplies": "الإمدادات", "Organisation": "التنظيم", "High taxes": "ضرائب مرتفعة", "Normal taxes": "ضرائب عادية", "Low taxes": "ضرائب منخفضة",
    "GOVERNMENT": "الحكومة", "Military budget": "ميزانية الجيش", "Auto-develop": "تطوير تلقائي", "TAX POLICY": "سياسة الضرائب", "FINANCES (per turn)": "المالية",
    "Taxes": "الضرائب", "Trade": "التجارة", "Army upkeep": "تكلفة الجيش", "Buildings": "المباني", "Administration": "الإدارة", "Net": "الصافي",
    "STRATEGIC RESOURCES": "الموارد الاستراتيجية", "PATH TO DOMINATION": "الطريق إلى الهيمنة", "WORLD POWERS": "قوى العالم",
    "Access": "متاح", "FOOD AND PRODUCTION": "الغذاء والإنتاج", "Food produced": "الغذاء المنتج", "Food eaten": "الغذاء المستهلك", "Materials": "المواد",
    # --- tutorial
    "Look at your settlement": "انظر إلى مستوطنتك", "Settle free land": "استوطن أرضاً حرة", "Raise an army": "كوّن جيشاً", "Move your army": "حرّك جيشك",
    "Declare war": "أعلن الحرب", "Attack!": "هجوم!", "Hold the ground": "احتفظ بالأرض", "Read the newspaper": "اقرأ الجريدة", "Control time": "تحكم بالوقت",
    "Click your glowing territory on the map. Scroll the wheel to zoom, drag to pan.": "اضغط على منطقتك المضيئة في الخريطة. استخدم العجلة للتقريب واسحب للتحريك.",
    "Click a neighbouring unclaimed territory (the plain markers) and press 'Settle'. Land is free; only time limits you.": "اضغط على منطقة مجاورة غير مملوكة ثم اضغط استيطان. الأرض مجانية والوقت وحده هو القيد.",
    "Soldiers cost gold. Your military budget (Empire tab) recruits automatically. Or press a Quick Recruit button.": "الجنود يكلفون ذهباً. ميزانية الجيش في تبويب الإمبراطورية تجنّد تلقائياً، أو اضغط تجنيد سريع.",
    "Select your army (click the little soldiers), then right-click a territory and choose Move here.": "اختر جيشك (اضغط على الجنود الصغار) ثم اضغط بالزر الأيمن على منطقة واختر التحرك إلى هنا.",
    "Open Diplomacy (D), pick the tribe on the island and press Declare War. In a real game think twice: war has consequences!": "افتح الدبلوماسية (D) واختر القبيلة على الجزيرة ثم أعلن الحرب. في اللعبة الحقيقية فكّر جيداً: للحرب عواقب!",
    "Select an enemy territory and press Attack. Choose how much of your army to send: 25%, 50%, 75% or all.": "اختر منطقة عدو واضغط هجوم. حدد نسبة جيشك: 25% أو 50% أو 75% أو الكل.",
    "Armies in an enemy territory besiege it. Stay until it falls. Watch your supplies: far from home armies starve.": "الجيوش داخل أرض العدو تحاصرها. ابقَ حتى تسقط. راقب الإمدادات: الجيوش البعيدة تجوع.",
    "Press the Newspaper button. Wars, conquests and rivalries are reported there as they happen.": "اضغط زر الجريدة. الحروب والفتوحات والمنافسات تُنشر هناك فور حدوثها.",
    "The world runs in real time. Use the speed buttons (or Space) to pause, 2x or 4x.": "العالم يعمل في الزمن الحقيقي. استخدم أزرار السرعة (أو المسافة) للإيقاف أو 2x أو 4x.",
    "Tutorial complete!": "اكتمل التدريب!", "Begin real game": "ابدأ اللعبة الحقيقية",
    # --- eras and weapons
    "Stone Age": "العصر الحجري", "Bronze Age": "العصر البرونزي", "Iron Age": "العصر الحديدي", "Gunpowder Age": "عصر البارود", "Industrial Age": "العصر الصناعي", "Modern Age": "العصر الحديث",
    "Clubmen": "حاملو الهراوات", "Spearmen": "رماحة", "Phalanx": "الكتيبة", "Musketeers": "حاملو البنادق", "Riflemen": "بنادق", "Mechanized Infantry": "مشاة آلية",
    "Slingers": "رماة المقلاع", "Archers": "رماة السهام", "Crossbowmen": "رماة النشاب", "Arquebusiers": "الأركبوز", "Machine Gunners": "رشاشون", "Missile Troops": "قوات صواريخ",
    "Beast Riders": "راكبو الوحوش", "Chariots": "عربات حربية", "Horsemen": "فرسان", "Dragoons": "فرسان البارود", "Tanks": "دبابات", "Armored Corps": "فيلق مدرع",
    "Battering Rams": "كباش الحصار", "Catapults": "منجنيقات", "Trebuchets": "مجانيق", "Cannons": "مدافع", "Heavy Artillery": "مدفعية ثقيلة", "Bombers": "قاذفات",
    "Cannon barrage": "قصف المدافع", "Dynamite charges": "شحنات الديناميت", "Rocket strike": "ضربة صاروخية", "Melee line troops": "مشاة الخط الأمامي",
    "Missile troops": "قوات المقذوفات", "Mobile shock force": "قوة صدمة متحركة", "Siege & bombardment": "حصار وقصف",
    # --- buildings, biomes, terrain
    "House": "بيت", "Castle": "قلعة", "Defensive Line": "خط دفاعي", "Market": "سوق", "Workshop": "ورشة", "Port": "ميناء", "University": "جامعة",
    "Administrative Center": "مركز إداري", "Farm": "مزرعة", "BUILDINGS": "المباني", "RECRUITMENT": "التجنيد", "ROADS": "الطرق", "Locked": "مقفل", "Max": "أقصى",
    "Tundra": "التندرا", "Taiga": "التايغا", "Temperate": "معتدل", "Steppe": "سهوب", "Desert": "صحراء", "Savanna": "سافانا", "Jungle": "غابة استوائية", "Alpine": "جبال عالية",
    "Plains": "سهول", "Forest": "غابة", "Hills": "تلال", "Mountains": "جبال", "Settlement": "مستوطنة", "Village": "قرية", "Town": "بلدة", "City": "مدينة", "Major City": "مدينة كبرى",
    "Iron": "حديد", "Horses": "خيول", "Salt": "ملح", "Spices": "توابل", "Gold": "ذهب",
    "Winter": "شتاء", "Spring": "ربيع", "Summer": "صيف", "Autumn": "خريف",
    # --- diplomacy
    "Friendly": "ودود", "Neutral": "محايد", "Suspicious": "متشكك", "Hostile": "عدائي", "At war": "في حرب", "Nations": "الأمم", "ACTIONS": "الإجراءات",
    "Propose Alliance": "اقتراح تحالف", "Propose Trade Agreement": "اقتراح اتفاق تجاري", "Propose Non-Aggression Pact": "اقتراح معاهدة عدم اعتداء",
    "Send Gift (50 gold)": "إرسال هدية (50 ذهباً)", "Dissolve Alliance": "إنهاء التحالف", "Offer White Peace": "عرض سلام أبيض", "WHY THEY FEEL THIS WAY": "لماذا يشعرون بهذا",
    "THE WAR": "الحرب", "Accept": "قبول", "Decline": "رفض", "Much stronger": "أقوى بكثير", "Stronger": "أقوى", "Comparable": "مماثل", "Weaker": "أضعف", "Much weaker": "أضعف بكثير",
    # --- newspaper
    "THE MERIDIAN CHRONICLE": "صحيفة ميريديان", "TRENDS OF THE WEEK": "اتجاهات الأسبوع", "IN BRIEF": "موجز", "Strongest army": "أقوى جيش", "Richest treasury": "أغنى خزينة",
    "Largest empire": "أكبر إمبراطورية", "Rising power": "قوة صاعدة", "War watch": "رصد الحروب", "Balance of power": "توازن القوى",
    "The world is at peace, for now": "العالم في سلام، حتى الآن", "A QUIET SEASON ACROSS THE REALMS": "موسم هادئ في أرجاء الممالك",
    # --- context menu
    "Inspect": "فحص", "Open diplomacy": "فتح الدبلوماسية", "Declare war": "إعلان الحرب", "Develop territory": "تطوير المنطقة", "Recruit 100 infantry": "تجنيد 100 مشاة",
    "Add guard ship": "إضافة سفينة حراسة", "Open sea": "بحر مفتوح", "Select army": "اختيار الجيش", "Split in half": "تقسيم للنصف", "Disband ": "تسريح",
    # --- popups
    "Continue": "متابعة", "VICTORY": "نصر", "DEFEAT": "هزيمة", "CHOOSE YOUR RESPONSE": "اختر ردك",
    # --- misc
    "Real-time": "زمن حقيقي", "Pause (Space)": "إيقاف (مسافة)", "Normal speed": "سرعة عادية", "Double speed": "سرعة مضاعفة", "Four times speed": "أربعة أضعاف",
}

TEMPLATES = [
    (r"^(.+) DECLARES WAR ON (.+)$", "{0} تعلن الحرب على {1}"), (r"^WAR! (.+) MARCHES AGAINST (.+)$", "حرب! {0} تزحف على {1}"),
    (r"^(.+) AND (.+) AT WAR$", "{0} و{1} في حالة حرب"), (r"^(.+) FALLS TO (.+)$", "{0} تسقط بيد {1}"), (r"^(.+) TAKES (.+)$", "{0} تستولي على {1}"),
    (r"^(.+) UNDER SIEGE$", "{0} تحت الحصار"), (r"^(.+) BESIEGES (.+)$", "{0} تحاصر {1}"), (r"^BLOOD AT (.+)$", "دماء في {0}"),
    (r"^PEACE: (.+) AND (.+) LAY DOWN ARMS$", "سلام: {0} و{1} تضعان السلاح"), (r"^(.+) ERASED FROM THE MAP$", "{0} تُمحى من الخريطة"),
    (r"^(.+) IS BORN IN (.+)$", "ولادة {0} في {1}"), (r"^(.+) PLANTS ITS BANNER IN (.+)$", "{0} ترفع رايتها في {1}"), (r"^SETTLERS REACH (.+)$", "المستوطنون يصلون إلى {0}"),
    (r"^(.+) RISES TO (.+)$", "{0} ترتقي إلى {1}"), (r"^FAMINE GRIPS (.+)$", "المجاعة تضرب {0}"), (r"^(.+) STANDS ABOVE ALL RIVALS$", "{0} تتفوق على جميع المنافسين"),
    (r"^Population (.+) / (.+)$", "السكان {0} / {1}"), (r"^(\d+) houses?, (\d+) building types, defence (\d+)$", "{0} بيوت، {1} أنواع مبانٍ، دفاع {2}"),
    (r"^(.+) \((.+)\)$", "{0} ({1})"), (r"^Researching (.+)$", "البحث: {0}"), (r"^Turn (\d+)$", "الدورة {0}"),
    (r"^Edition No\. (\d+)$", "العدد {0}"), (r"^TUTORIAL (\d+)/(\d+)$", "تدريب {0}/{1}"), (r"^Claim for (.+)$", "استيطان بـ {0}"),
    (r"^Attack with (\d+)%$", "هجوم بـ {0}%"), (r"^House (\d+)  -  level (\d+)/(\d+)$", "بيت {0}  -  المستوى {1}/{2}"), (r"^Guard ships: (\d+)$", "سفن الحراسة: {0}"),
    (r"^Upgrade (\d+)g$", "ترقية {0}g"), (r"^Armies? (.+)$", "{0}"),
]
_TPL = [(re.compile(p), t) for p, t in TEMPLATES]
_cache: dict = {}


def set_lang(code: str) -> None:
    global lang
    lang = code if code in ("en", "ar") else "en"
    _cache.clear()


def tr(s: str) -> str:
    if lang != "ar" or not s:
        return s
    hit = AR.get(s)
    if hit is not None:
        return hit
    hit = AR.get(s.strip())
    if hit is not None:
        return hit
    for rx, tpl in _TPL[:15] + _TPL[15:]:
        m = rx.match(s)
        if m:
            return tpl.format(*[AR.get(g, g) for g in m.groups()])
    return s


def shape(s: str) -> str:
    """Join Arabic letters and reorder for right-to-left display (leaves pure English untouched)."""
    if lang != "ar" or not _OK or not _AR_RE.search(s):
        return s
    r = _cache.get(s)
    if r is None:
        r = get_display(arabic_reshaper.reshape(s))
        _cache[s] = r
    return r


def display(s: str) -> str:
    return shape(tr(s))
