import re, difflib, unicodedata

_TEAM_ALIASES = {
    "paris sg": ["paris saint germain", "paris s g", "psg"],
    "psg": ["paris saint germain", "paris sg", "paris s g"],
    "paris saint germain": ["paris sg", "paris s g", "psg"],
    "man utd": ["manchester united", "manchester utd"],
    "manchester utd": ["manchester united"],
    "man city": ["manchester city"],
    "spurs": ["tottenham", "tottenham hotspur"],
    "wolves": ["wolverhampton", "wolverhampton wanderers"],
    "inter": ["inter milan", "internazionale", "fc internazionale"],
    "inter milan": ["inter", "internazionale"],
    "ac milan": ["milan", "milan ac"],
    "atletico": ["atletico madrid", "atl madrid", "club atletico de madrid"],
    "atletico madrid": ["atletico", "atl madrid"],
    "athletic bilbao": ["athletic club", "bilbao"],
    "real sociedad": ["sociedad"],
    "real betis": ["betis", "betis seville"],
    "bayern": ["bayern munich", "bayern munchen", "fc bayern"],
    "bayern munich": ["bayern munchen", "bayern"],
    "dortmund": ["borussia dortmund", "bvb"],
    "leverkusen": ["bayer leverkusen", "bayer 04 leverkusen"],
    "leipzig": ["rb leipzig", "rasenballsport leipzig"],
    "frankfurt": ["eintracht frankfurt", "ein frankfurt"],
    "m gladbach": ["borussia monchengladbach", "monchengladbach", "gladbach"],
    "sporting": ["sporting cp", "sporting lisbonne", "sporting lisbon"],
    "sporting cp": ["sporting", "sporting lisbonne", "sporting lisbon"],
    "porto": ["fc porto"],
    "benfica": ["sl benfica"],
    "ajax": ["afc ajax", "ajax amsterdam"],
    "psv": ["psv eindhoven"],
    "feyenoord": ["feyenoord rotterdam"],
    "celtic": ["celtic glasgow"],
    "rangers": ["glasgow rangers"],
    "shakhtar": ["shakhtar donetsk", "fc shakhtar donetsk"],
    "dynamo kyiv": ["dynamo kiev", "fc dynamo kyiv"],
    "red star": ["crvena zvezda", "etoile rouge", "etoile rouge belgrade"],
    "crvena zvezda": ["red star", "red star belgrade", "etoile rouge"],
    "olympiacos": ["olympiakos", "olympiacos piraeus"],
    "galatasaray": ["galatasaray sk"],
    "fenerbahce": ["fenerbahce sk"],
    "besiktas": ["besiktas jk"],
    "stade brestois": ["brest", "stade brestois 29"],
    "brest": ["stade brestois", "stade brestois 29"],
    "om": ["marseille", "olympique marseille", "olympique de marseille"],
    "ol": ["lyon", "olympique lyon", "olympique lyonnais"],
    "asse": ["saint etienne", "st etienne", "as saint etienne"],
}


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
        if len(cand) >= 5:
            for c, cl, cl_exp in clean_map:
                if cand in cl or cl in cand or cand in cl_exp or cl_exp in cand:
                    return c

    clean_c = [cl_exp for _, _, cl_exp in clean_map]
    m = difflib.get_close_matches(nl_exp, clean_c, n=1, cutoff=cutoff)
    return clean_map[clean_c.index(m[0])][0] if m else None
