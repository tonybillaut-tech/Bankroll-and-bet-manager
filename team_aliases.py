import re, difflib, unicodedata

try:
    from team_aliases_data import _EXTRA_ALIASES
except ImportError:
    _EXTRA_ALIASES = {}

_TEAM_ALIASES = {
    "paris sg": ["paris saint germain", "paris s g", "psg"],
    "psg": ["paris saint germain", "paris sg"],
    "om": ["marseille", "olympique marseille", "olympique de marseille"],
    "marseille": ["om", "olympique marseille"],
    "ol": ["lyon", "olympique lyon", "olympique lyonnais"],
    "lyon": ["ol", "olympique lyonnais"],
    "asse": ["saint etienne", "st etienne", "as saint etienne"],
    "saint etienne": ["asse", "st etienne"],
    "stade brestois": ["brest", "stade brestois 29"],
    "brest": ["stade brestois"],
    "stade rennais": ["rennes"],
    "rennes": ["stade rennais"],
    "rc lens": ["lens"],
    "losc": ["lille", "losc lille"],
    "ogc nice": ["nice"],
    "as monaco": ["monaco"],
    "hellas verone": ["verona", "hellas verona", "verone"],
    "verone": ["verona", "hellas verone"],
    "verona": ["hellas verone", "hellas verona"],
    "inter": ["inter milan", "internazionale"],
    "inter milan": ["inter", "internazionale"],
    "ac milan": ["milan", "milan ac"],
    "milan": ["ac milan", "milan ac"],
    "juventus": ["juve", "juventus turin"],
    "napoli": ["naples", "ssc napoli"],
    "naples": ["napoli"],
    "roma": ["as roma", "as rome"],
    "as rome": ["roma", "as roma"],
    "lazio": ["ss lazio", "lazio rome"],
    "atalanta": ["atalanta bergame", "atalanta bergamo"],
    "atalanta bergame": ["atalanta"],
    "fiorentina": ["acf fiorentina", "florence"],
    "florence": ["fiorentina"],
    "bologna": ["bologne", "bologna fc"],
    "bologne": ["bologna"],
    "torino": ["turin", "torino fc"],
    "turin": ["torino"],
    "genoa": ["genes", "genoa cfc"],
    "genes": ["genoa"],
    "parma": ["parme", "parma calcio"],
    "parme": ["parma"],
    "como": ["come", "como 1907"],
    "come": ["como"],
    "venezia": ["venise", "venezia fc"],
    "venise": ["venezia"],
    "palermo": ["palerme", "palermo fc"],
    "palerme": ["palermo"],
    "pisa": ["pise", "pisa sc"],
    "pise": ["pisa"],
    "spezia": ["la spezia"],
    "la spezia": ["spezia"],
    "cremonese": ["cremone"],
    "cremone": ["cremonese"],
    "modena": ["modene"],
    "modene": ["modena"],
    "mantova": ["mantoue"],
    "mantoue": ["mantova"],
    "padova": ["padoue"],
    "padoue": ["padova"],
    "perugia": ["perouse"],
    "perouse": ["perugia"],
    "vicenza": ["vicence"],
    "vicence": ["vicenza"],
    "aek athenes": ["aek", "aek athens"],
    "aek athens": ["aek", "aek athenes"],
    "aek": ["aek athenes", "aek athens"],
    "olympiacos": ["olympiakos", "olympiacos piraeus"],
    "olympiakos": ["olympiacos"],
    "panathinaikos": ["panathinaikos athenes", "pao"],
    "paok": ["paok salonique", "paok thessaloniki"],
    "paok salonique": ["paok"],
    "aris": ["aris salonique", "aris thessaloniki"],
    "aris salonique": ["aris"],
    "galatasaray": ["galatasaray sk", "galatasaray istanbul"],
    "fenerbahce": ["fenerbahce sk", "fenerbahce istanbul"],
    "besiktas": ["besiktas jk", "besiktas istanbul"],
    "basaksehir": ["istanbul basaksehir"],
    "istanbul basaksehir": ["basaksehir"],
    "rizespor": ["caykur rizespor"],
}
_TEAM_ALIASES.update(_EXTRA_ALIASES)

def _norm_team(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9\s]", " ", s.lower()).strip()
    return re.sub(r"\s+", " ", s)

def _expand_abbr(s: str) -> str:
    mapping = {"sg": "saint germain", "st": "saint", "utd": "united", "atl": "atletico", "olymp": "olympique"}
    return " ".join(mapping.get(tok, tok) for tok in s.split())

def best_team_match(name: str, choices: list, cutoff: float = 0.55):
    if not name or not choices:
        return None
    nl = _norm_team(name)
    if len(nl) < 2:
        return None
    nl_exp = _expand_abbr(nl)
    candidates = {nl, nl_exp}
    for al in _TEAM_ALIASES.get(nl, []) + _TEAM_ALIASES.get(nl_exp, []):
        candidates.add(_norm_team(al))
    clean_map = [(c, _norm_team(c), _expand_abbr(_norm_team(c))) for c in choices]
    for c, cl, cl_exp in clean_map:
        if cl in candidates or cl_exp in candidates:
            return c
    for cand in candidates:
        if len(cand) >= 4:
            for c, cl, cl_exp in clean_map:
                if cand in cl or cl in cand or cand in cl_exp or cl_exp in cand:
                    return c
    clean_c = [cl_exp for _, _, cl_exp in clean_map]
    for cand in sorted(candidates, key=len, reverse=True):
        hits = difflib.get_close_matches(cand, clean_c, n=1, cutoff=cutoff)
        if hits:
            idx = clean_c.index(hits[0])
            return clean_map[idx][0]
    return None
