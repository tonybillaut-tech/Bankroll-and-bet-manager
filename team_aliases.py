import re, difflib, unicodedata

try:
    from team_aliases_data import _EXTRA_ALIASES
except ImportError:
    _EXTRA_ALIASES = {}

_CORE_ALIASES = {
    "paris sg": ["paris saint germain", "psg"], "psg": ["paris saint germain", "paris sg"],
    "om": ["marseille", "olympique marseille"], "marseille": ["om"],
    "ol": ["lyon", "olympique lyonnais"], "lyon": ["ol"],
    "asse": ["saint etienne", "st etienne"], "saint etienne": ["asse"],
    "inter": ["inter milan", "internazionale"], "ac milan": ["milan"], "milan": ["ac milan"],
    "roma": ["as roma", "as rome"], "as rome": ["roma"], "naples": ["napoli"],
    "florence": ["fiorentina"], "bologne": ["bologna"], "turin": ["torino"],
    "genes": ["genoa"], "parme": ["parma"], "come": ["como"], "venise": ["venezia"],
    "palerme": ["palermo"], "pise": ["pisa"], "cremone": ["cremonese"], "modene": ["modena"],
    "mantoue": ["mantova"], "padoue": ["padova"], "perouse": ["perugia"], "vicence": ["vicenza"],
    "verone": ["verona", "hellas verona"], "aek athenes": ["aek", "aek athens"],
    "olympiacos": ["olympiakos"], "paok salonique": ["paok"], "aris salonique": ["aris"],
}
_CORE_ALIASES.update(_EXTRA_ALIASES)

_STOP = {
    "fc", "cf", "cd", "ud", "sd", "ad", "rc", "rcd", "ca", "ac", "as", "us", "ss", "sc", "sv",
    "vfb", "vfl", "tsg", "fk", "sk", "bk", "if", "ik", "club", "deportivo", "dep", "real",
    "sporting", "sp", "racing", "atletico", "atl", "athletic", "ath", "united", "utd", "city",
    "town", "rovers", "wanderers", "albion", "hotspur", "saint", "st", "stade", "olympique",
    "de", "del", "la", "las", "los", "el", "le", "les", "du", "des", "04", "05", "96", "29", "1907"
}

def _norm_team(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", s.lower())).strip()

def _core_tokens(s: str) -> tuple[str, set[str]]:
    words = [w for w in _norm_team(s).split() if len(w) > 1]
    core = [w for w in words if w not in _STOP] or words
    return " ".join(core), set(core)

def best_team_match(name: str, choices: list, cutoff: float = 0.50):
    if not name or not choices:
        return None
    nl = _norm_team(name)
    if len(nl) < 2:
        return None

    variants = {nl}
    for al in _CORE_ALIASES.get(nl, []):
        variants.add(_norm_team(al))
    var_cores = [_core_tokens(v) for v in variants if v]

    best_c, best_sc = None, 0.0
    for c in choices:
        cl = _norm_team(c)
        if cl in variants:
            return c
        c_str, c_tok = _core_tokens(c)
        if not c_str:
            continue
        for v_str, v_tok in var_cores:
            if v_str == c_str:
                return c
            inter = len(v_tok & c_tok)
            tok_sc = (inter / max(1, min(len(v_tok), len(c_tok)))) * 0.95 if inter else 0.0
            sub_sc = 0.88 if (len(v_str) >= 4 and (v_str in c_str or c_str in v_str)) else 0.0
            seq_sc = difflib.SequenceMatcher(None, v_str, c_str).ratio()
            sc = max(tok_sc, sub_sc, seq_sc)
            if sc > best_sc:
                best_sc, best_c = sc, c

    return best_c if best_sc >= cutoff else None
    
