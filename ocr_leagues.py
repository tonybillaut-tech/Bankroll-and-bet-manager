import re
import unicodedata
from moteur import CHAMPIONNATS

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

def _norm(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()

def _has_token(txt_norm: str, token: str) -> bool:
    t = _norm(token)
    if not t:
        return False
    if len(t) <= 5 and " " not in t:
        return bool(re.search(rf"\b{re.escape(t)}\b", txt_norm))
    return t in txt_norm

_DIV2_HINTS = {
    "bundesliga 2": "🇩🇪 2. Bundesliga", "2 bundesliga": "🇩🇪 2. Bundesliga", "2eme bundesliga": "🇩🇪 2. Bundesliga",
    "ligue 2": "🇫🇷 Ligue 2", "serie b": "🇮🇹 Serie B",
    "segunda division": "🇪🇸 Segunda División",
    "laliga 2": "🇪🇸 Segunda División", "la liga 2": "🇪🇸 Segunda División", "hypermotion": "🇪🇸 Segunda División",
    "championship": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship", "league one": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League One", "league two": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League Two",
}

_UNSUPPORTED_DIV_HINTS = (
    "segunda liga", "liga portugal 2", "liga 2 cabovisao", "sabseg", "liga 3",
    "national 1", "national 2", "serie c", "3 liga", "3. liga",
    "eerste divisie", "challenger pro", "division 1b", "pro league 1b",
    "challenge league", "2. liga", "erste liga", "1. lig", "super league 2",
    "superettan", "obos-ligaen",
)

_EXTERNAL_COUNTRY_TOKENS = (
    "pays de galles", "galles", "wales", "welsh", "welsh premier", "cymru", "cymru premier", "🏴󠁧󠁢󠁷󠁬󠁳󠁿",
    "cardiff met", "barry town", "new saints", "connah", "bala town", "caernarfon", "penybont", "newtown", "haverfordwest", "aberystwyth",
    "irlande du nord", "northern ireland", "nifl", "linfield", "glentoran", "crusaders", "larne", "cliftonville",
    "israel", "israël", "ligat haal", "ligat ha al", "hapoel", "maccabi", "beitar", "🇮🇱",
    "eau", "uae", "emirats arabes", "uae pro", "arabian gulf", "adnoc",
    "saudi", "arabie", "roshn", "qatar", "stars league",
    "maroc", "morocco", "botola", "tunisie", "tunisia", "algerie", "algeria",
    "egypte", "egypt", "coree", "korea", "k league", "japon", "japan", "j league", "j1 league",
    "australie", "australia", "a league", "a-league", "nouvelle zelande", "new zealand",
    "afrique du sud", "south africa", "psl", "ghana", "nigeria", "kenya", "tanzania", "zambia",
    "inde", "india", "indian super", "thailand", "vietnam", "malaysia", "indonesia", "chine", "china",
    "colombia", "chile", "peru", "uruguay", "paraguay", "ecuador", "bolivia", "venezuela",
    "ukraine", "russie", "russia", "serbie", "serbia", "croatie", "croatia", "bosnie", "bosnia",
    "slovenie", "slovenia", "slovaquie", "slovakia", "hongrie", "hungary", "bulgarie", "bulgaria",
    "kazakhstan", "azerbaidjan", "azerbaijan", "armenie", "armenia", "georgie", "georgia",
    "chypre", "cyprus", "malte", "malta", "islande", "iceland", "irlande", "ireland",
    "🇦🇪", "🇸🇦", "🇶🇦", "🇲🇦", "🇹🇳", "🇩🇿", "🇪🇬", "🇰🇷", "🇯🇵", "🇦🇺", "🇳🇿", "🇿🇦", "🇮🇳", "🇨🇴", "🇨🇱", "🇺🇾", "🇺🇦", "🇷🇸", "🇭🇷", "🇨🇾", "🇮🇪",
)

_COUNTRY_KEYWORDS = {
    "🇧🇪": ("belgique", "belgium", "division 1a", "jupiler", "lommel", "louviere", "anderlecht", "brugge", "bruges", "standard", "genk", "gent", "antwerp", "charleroi", "mechelen", "westerlo", "kortrijk", "cercle", "sint truiden", "st truiden", "union sg", "saint gilloise", "dender", "beerschot", "ohl", "leuven"),
    "🇨🇭": ("suisse", "swiss", "sse super", "lausanne", "st gall", "st. gall", "gallen", "young boys", "servette", "lugano", "basel", "bale", "zurich", "sion", "luzern", "lucerne", "winterthur", "grasshopper", "yverdon", "thun", "aarau"),
    "🇬🇷": ("grece", "greece", "aek", "paok", "olympiakos", "olympiacos", "panathinaikos", "aris", "asteras", "ofi", "volos", "lamia", "panserraikos", "levadiakos", "kallithea"),
    "🇳🇱": ("pays bas", "pays-bas", "netherlands", "holland", "eredivisie", "ajax", "psv", "feyenoord", "az alkmaar", "twente", "utrecht", "heerenveen", "groningen", "sparta rotterdam", "nec", "go ahead", "fortuna sittard", "pec zwolle", "heracles", "waalwijk", "almere", "nac breda", "willem ii"),
    "🇵🇹": ("portugal", "liga portugal", "primeira", "benfica", "porto", "sporting", "braga", "vitoria", "guimaraes", "famalicao", "rio ave", "boavista", "gil vicente", "moreirense", "estoril", "arouca", "casa pia", "farense", "nacional", "santa clara", "avs", "estrela"),
    "🇹🇷": ("turquie", "turkey", "super lig", "galatasaray", "fenerbahce", "besiktas", "trabzonspor", "basaksehir", "kasimpasa", "sivasspor", "alanyaspor", "antalyaspor", "konyaspor", "rizespor", "gaziantep", "kayserispor", "hatayspor", "adana", "samsunspor", "eyupspor", "goztepe", "bodrum"),
    "🏴󠁧󠁢󠁳󠁣󠁴󠁿": ("ecosse", "scotland", "celtic", "rangers", "aberdeen", "hearts", "hibernian", "motherwell", "kilmarnock", "st mirren", "dundee", "ross county", "st johnstone"),
}

def is_unsupported_div(txt: str) -> bool:
    tn = _norm(txt)
    return any(_has_token(tn, u) for u in _UNSUPPORTED_DIV_HINTS)

def has_external_country(txt: str) -> bool:
    raw = str(txt or "")
    tn = _norm(raw)
    for tok in _EXTERNAL_COUNTRY_TOKENS:
        if any(ord(ch) > 127 for ch in tok):
            if tok in raw:
                return True
        elif _has_token(tn, tok):
            return True
    return False

def resolve_by_country_or_club(raw_lig: str, home_raw: str, away_raw: str) -> str | None:
    raw_all = f"{raw_lig} {home_raw} {away_raw}"
    tn = _norm(raw_all)
    if is_unsupported_div(tn) or has_external_country(raw_all) or any(_has_token(tn, k) for k in _DIV2_HINTS):
        return None
    for flag, keywords in _COUNTRY_KEYWORDS.items():
        if any(_has_token(tn, kw) for kw in keywords):
            for k_champ in CHAMPIONNATS:
                if flag in k_champ and not re.search(r"\b2\b", k_champ):
                    return k_champ
    return None

def match_league(raw_val: str, cutoff: float = 0.65):
    val = str(raw_val or "").strip()
    if not val or val.lower() in ("null", "none") or has_external_country(val):
        return None
    vl = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", _norm(val))).strip()
    if is_unsupported_div(vl):
        return None
    for k_hint, target_l in _DIV2_HINTS.items():
        if _has_token(vl, k_hint) and target_l in CHAMPIONNATS:
            return target_l
    ligues = list(CHAMPIONNATS.keys())
    has_2 = bool(re.search(r"\b2\b", vl))
    for l in ligues:
        ll = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", _norm(l))).strip()
        if has_2 != bool(re.search(r"\b2\b", ll)):
            continue
        if vl and (vl == ll or (len(vl) >= 5 and (vl in ll or ll in vl))):
            return l
    return _best_match(val, ligues, cutoff=cutoff)

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    h = _best_match(home_raw, eqs, 0.62)
    a = _best_match(away_raw, eqs, 0.62)
    if h and a and h == a and len(eqs) > 1:
        rem = [e for e in eqs if e != h]
        a = _best_match(away_raw, rem, 0.62)
    return h, a
