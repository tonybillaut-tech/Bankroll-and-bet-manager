import re

_ARABIC_CLUB_MAP = {
    "وداد تمارة": "Wydad Temara",
    "الوداد الرياضي تمارة": "Wydad Temara",
    "الوداد الرياضي": "Wydad AC",
    "الوداد البيضاوي": "Wydad AC",
    "الوداد": "Wydad AC",
    "الرجاء الرياضي": "Raja Casablanca",
    "الرجاء البيضاوي": "Raja Casablanca",
    "الرجاء": "Raja Casablanca",
    "الجيش الملكي": "FAR Rabat",
    "الفتح الرباطي": "FUS Rabat",
    "نهضة بركان": "RS Berkane",
    "الدفاع الحسني الجديدي": "Difaa El Jadida",
    "حسنية أكادير": "Hassania Agadir",
    "حسنية اكادير": "Hassania Agadir",
    "أولمبيك آسفي": "Olympic Safi",
    "اولمبيك اسفي": "Olympic Safi",
    "المغرب الفاسي": "MAS Fes",
    "اتحاد طنجة": "IR Tanger",
    "اتحاد تواركة": "Union Touarga",
    "النادي المكناسي": "CODM Meknes",
    "شباب المحمدية": "SCC Mohammedia",
    "المغرب التطواني": "Moghreb Tetouan",
    "أولمبيك خريبكة": "OC Khouribga",
    "الكوكب المراكشي": "KAC Marrakech",
    "نهضة الزمامرة": "RCA Zemamra",
    "شباب السوالم": "JS Soualem",
    "الهلال": "Al Hilal",
    "النصر": "Al Nassr",
    "الاتحاد": "Al Ittihad",
    "الأهلي": "Al Ahly",
    "الزمالك": "Zamalek",
    "الترجي": "Esperance Tunis",
    "مولودية الجزائر": "MC Alger",
    "شباب بلوزداد": "CR Belouizdad",
}

_ARABIC_VERBS_RE = re.compile(
    r"\b(?:يفوز على|فاز على|يهزم|هزم|يتغلب على|تغلب على|يتعادل مع|تعادل مع|يسحق|سحق|ضد|أمام)\b"
)

def transliterate_arabic_sports(text: str) -> str:
    """Convertit les noms de clubs et verbes sportifs arabes en équivalents latins."""
    s = str(text or "")
    if not re.search(r"[\u0600-\u06FF]", s):
        return s
    for ar_name in sorted(_ARABIC_CLUB_MAP.keys(), key=len, reverse=True):
        if ar_name in s:
            s = s.replace(ar_name, f" {_ARABIC_CLUB_MAP[ar_name]} ")
    s = _ARABIC_VERBS_RE.sub(" vs ", s)
    return re.sub(r"\s+", " ", s).strip()
