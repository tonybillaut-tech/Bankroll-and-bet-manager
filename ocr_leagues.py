import re
from moteur import CHAMPIONNATS

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

_DIV2_HINTS = {
    "bundesliga 2": "🇩🇪 2. Bundesliga", "2 bundesliga": "🇩🇪 2. Bundesliga", "2eme bundesliga": "🇩🇪 2. Bundesliga",
    "ligue 2": "🇫🇷 Ligue 2", "serie b": "🇮🇹 Serie B",
    "segunda division": "🇪🇸 Segunda División", "segunda división": "🇪🇸 Segunda División",
    "laliga 2": "🇪🇸 Segunda División", "la liga 2": "🇪🇸 Segunda División", "hypermotion": "🇪🇸 Segunda División",
    "championship": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship", "league one": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League One", "league two": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League Two",
}

_UNSUPPORTED_DIV_HINTS = (
    "segunda liga", "liga portugal 2", "liga 2 cabovisao", "sabseg",
    "national 1", "national 2", "serie c", "3 liga", "3. liga",
    "eerste divisie", "challenger pro", "1. lig", "super league 2",
)

_EXTERNAL_COUNTRY_TOKENS = (
    "galles", "wales", "welsh", "cymru", "🏴󠁧󠁢󠁷󠁬󠁳󠁿",
    "irlande du nord", "northern ireland", "nifl",
    "eau", "uae", "emirats", "émirats", "emirates", "arabian gulf", "adnoc",
    "saudi", "arabie", "roshn", "qatar", "stars league",
    "maroc", "morocco", "botola", "tunisie", "tunisia", "algerie", "algérie", "algeria",
    "egypte", "égypte", "egypt", "coree", "corée", "korea", "k league",
    "australie", "australia", "a league", "a-league", "nouvelle zelande", "new zealand",
    "afrique du sud", "south africa", "psl",
    "inde", "india", "isl", "thailand", "vietnam", "malaysia", "indonesia",
    "colombia", "chile", "peru", "uruguay", "paraguay", "ecuador",
    "🇦🇪", "🇸🇦", "🇶🇦", "🇲🇦", "🇹🇳", "🇩🇿", "🇪🇬", "🇰🇷", "🇦🇺", "🇳🇿", "🇿🇦", "🇮🇳", "🇨🇴", "🇨🇱", "🇺🇾",
)

_COUNTRY_KEYWORDS = {
    "🇧🇪": ("belgique", "belgium", "division 1a", "jupiler", "lommel", "louviere", "louvière", "anderlecht", "brugge", "bruges", "standard", "genk", "gent", "antwerp", "charleroi", "mechelen", "westerlo", "kortrijk", "cercle", "sint truiden", "st truiden", "union sg", "saint gilloise", "dender", "beerschot", "ohl", "leuven"),
    "🇨🇭": ("suisse", "swiss", "sse super", "lausanne", "st gall", "st. gall", "gallen", "young boys", "servette", "lugano", "basel", "bale", "zurich", "zürich", "sion", "luzern", "lucerne", "winterthur", "grasshopper", "yverdon", "thun", "aarau"),
    "🇬🇷": ("grece", "grèce", "greece", "aek", "paok", "olympiakos", "olympiacos", "panathinaikos", "aris", "asteras", "ofi", "volos", "lamia", "panserraikos", "levadiakos", "kallithea"),
    "🇳🇱": ("pays bas", "pays-bas", "netherlands", "holland", "eredivisie", "ajax", "psv", "feyenoord", "az alkmaar", "twente", "utrecht", "heerenveen", "groningen", "sparta rotterdam", "nec", "go ahead", "fortuna sittard", "pec zwolle", "heracles", "waalwijk", "almere", "nac breda", "willem ii"),
    "🇵🇹": ("portugal", "liga portugal", "primeira", "benfica", "porto", "sporting", "braga", "vitoria", "guimaraes", "famalicao", "rio ave", "boavista", "gil vicente", "moreirense", "estoril", "arouca", "casa pia", "farense", "nacional", "santa clara", "avs", "estrela"),
    "🇹🇷": ("turquie", "turkey", "super lig", "süper lig", "galatasaray", "fenerbahce", "besiktas", "trabzonspor", "basaksehir", "kasimpasa", "sivasspor", "alanyaspor", "antalyaspor", "konyaspor", "rizespor", "gaziantep", "kayserispor", "hatayspor", "adana", "samsunspor", "eyupspor", "goztepe", "bodrum"),
    "🏴󠁧󠁢󠁳󠁣󠁴󠁿": ("ecosse", "écosse", "scotland", "celtic", "rangers", "aberdeen", "hearts", "hibernian", "motherwell", "kilmarnock", "st mirren", "dundee", "ross county", "st johnstone"),
}

def is_unsupported_div(txt_l: str) -> bool:
    return any(u in txt_l for u in _UNSUPPORTED_DIV_HINTS)

def has_external_country(txt: str) -> bool:
    low = f" {str(txt or '').lower()} "
    for tok in _EXTERNAL_COUNTRY_TOKENS:
        if len(tok) <= 3 and tok.isalpha():
            if re.search(rf"\b{re.escape(tok)}\b", low):
                return True
        elif tok in low:
            return True
    return False

def resolve_by_country_or_club(raw_lig: str, home_raw: str, away_raw: str) -> str | None:
    txt_l = f"{raw_lig} {home_raw} {away_raw}".lower()
    if is_unsupported_div(txt_l) or has_external_country(txt_l) or any(k in txt_l for k in _DIV2_HINTS):
        return None
    for flag, keywords in _COUNTRY_KEYWORDS.items():
        if any(kw in txt_l for kw in keywords):
            for k_champ in CHAMPIONNATS:
                if flag in k_champ and not re.search(r"\b2\b", k_champ):
                    return k_champ
    return None

def match_league(raw_val: str, cutoff: float = 0.65):
    val = str(raw_val or "").strip()
    if not val or val.lower() in ("null", "none") or has_external_country(val):
        return None
    vl = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", val).strip().lower())
    if is_unsupported_div(vl):
        return None
    for k_hint, target_l in _DIV2_HINTS.items():
        if k_hint in vl and target_l in CHAMPIONNATS:
            return target_l
    ligues = list(CHAMPIONNATS.keys())
    has_2 = bool(re.search(r"\b2\b", vl))
    for l in ligues:
        ll = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", l).strip().lower())
        if has_2 != bool(re.search(r"\b2\b", ll)):
            continue
        if vl and (vl == ll or (len(vl) >= 5 and (vl in ll or ll in vl))):
            return l
    return _best_match(val, ligues, cutoff=cutoff)

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.62), _best_match(away_raw, eqs, 0.62)
