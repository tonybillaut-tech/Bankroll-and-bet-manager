import re, difflib, unicodedata

_TEAM_ALIASES = {
    # --- FRANCE ---
    "paris sg": ["paris saint germain", "paris s g", "psg"],
    "psg": ["paris saint germain", "paris sg", "paris s g"],
    "paris saint germain": ["paris sg", "paris s g", "psg"],
    "om": ["marseille", "olympique marseille", "olympique de marseille"],
    "marseille": ["om", "olympique marseille", "olympique de marseille"],
    "ol": ["lyon", "olympique lyon", "olympique lyonnais"],
    "lyon": ["ol", "olympique lyon", "olympique lyonnais"],
    "asse": ["saint etienne", "st etienne", "as saint etienne"],
    "stade brestois": ["brest", "stade brestois 29"],
    "brest": ["stade brestois", "stade brestois 29"],
    "stade rennais": ["rennes"],
    "rennes": ["stade rennais"],
    "rc lens": ["lens"],
    "losc": ["lille", "losc lille"],
    "ogc nice": ["nice"],
    "as monaco": ["monaco"],

    # --- GRÈCE ---
    "aek athenes": ["aek", "aek athens"],
    "aek athens": ["aek", "aek athenes"],
    "aek": ["aek athenes", "aek athens"],
    "olympiacos": ["olympiakos", "olympiacos piraeus", "olympiakos piree"],
    "olympiakos": ["olympiacos", "olympiacos piraeus"],
    "panathinaikos": ["panathinaikos athenes", "panathinaikos athens", "pao"],
    "paok": ["paok salonique", "paok thessaloniki", "paok thessalonique"],
    "paok salonique": ["paok", "paok thessaloniki"],
    "aris": ["aris salonique", "aris thessaloniki"],
    "aris salonique": ["aris", "aris thessaloniki"],
    "asteras tripolis": ["asteras"],
    "ofi crete": ["ofi", "ofi crete"],
    "atromitos": ["atromitos athenes", "atromitos athens"],
    "panetolikos": ["panaitolikos"],
    "volos": ["volos nps"],
    "lamia": ["pas lamia"],
    "panserraikos": ["panserraikos fc"],
    "kallithea": ["athens kallithea"],

    # --- TURQUIE ---
    "galatasaray": ["galatasaray sk", "galatasaray istanbul"],
    "fenerbahce": ["fenerbahce sk", "fenerbahce istanbul"],
    "besiktas": ["besiktas jk", "besiktas istanbul"],
    "trabzonspor": ["trabzonspor as"],
    "basaksehir": ["istanbul basaksehir", "medipol basaksehir"],
    "istanbul basaksehir": ["basaksehir"],
    "kasimpasa": ["kasimpasa sk"],
    "sivasspor": ["sivasspor kulubu"],
    "antalyaspor": ["antalyaspor as"],
    "alanyaspor": ["alanyaspor kulubu"],
    "konyaspor": ["torku konyaspor"],
    "kayserispor": ["kayserispor kulubu"],
    "rizespo": ["caykur rizespor", "rizespor"],
    "rizespor": ["caykur rizespor"],
    "adana demirspor": ["demirspor"],
    "gaziantep": ["gaziantep fk"],
    "samsunspor": ["yilport samsunspor"],
    "hatayspor": ["atakas hatayspor"],
    "eyupspor": ["eyup"],
    "goztepe": ["goztepe izmir", "goztepe sk"],
    "bodrum": ["bodrum fk", "bodrumspor"],

    # --- ANGLETERRE ---
    "man utd": ["manchester united", "manchester utd"],
    "manchester utd": ["manchester united"],
    "man city": ["manchester city"],
    "spurs": ["tottenham", "tottenham hotspur"],
    "wolves": ["wolverhampton", "wolverhampton wanderers"],
    "newcastle": ["newcastle united", "newcastle utd"],
    "west ham": ["west ham united", "west ham utd"],
    "nottm forest": ["nottingham forest", "nottingham"],
    "nottingham": ["nottingham forest", "nottm forest"],
    "brighton": ["brighton and hove albion", "brighton hove albion"],
    "leicester": ["leicester city"],
    "ipswich": ["ipswich town"],

    # --- ESPAGNE ---
    "atletico": ["atletico madrid", "atl madrid", "club atletico de madrid"],
    "atletico madrid": ["atletico", "atl madrid"],
    "athletic bilbao": ["athletic club", "bilbao"],
    "real sociedad": ["sociedad"],
    "real betis": ["betis", "betis seville"],
    "celta vigo": ["celta", "rc celta"],
    "rayo vallecano": ["rayo"],
    "deportivo alaves": ["alaves"],
    "espanyol": ["espanyol barcelone", "rcd espanyol"],
    "mallorca": ["majorque", "rcd mallorca"],
    "majorque": ["mallorca", "rcd mallorca"],
    "sevilla": ["seville", "fc seville"],
    "seville": ["sevilla", "fc seville"],

    # --- ITALIE ---
    "inter": ["inter milan", "internazionale", "fc internazionale"],
    "inter milan": ["inter", "internazionale"],
    "ac milan": ["milan", "milan ac"],
    "milan": ["ac milan", "milan ac"],
    "juventus": ["juve", "juventus turin"],
    "napoli": ["naples", "ssc napoli"],
    "naples": ["napoli", "ssc napoli"],
    "roma": ["as roma", "as rome"],
    "as rome": ["roma", "as roma"],
    "lazio": ["ss lazio", "lazio rome"],
    "atalanta": ["atalanta bergame", "atalanta bergamo"],
    "fiorentina": ["acf fiorentina", "florence"],
    "bologna": ["bologne", "bologna fc"],
    "bologne": ["bologna", "bologna fc"],
    "torino": ["turin", "torino fc"],

    # --- ALLEMAGNE ---
    "bayern": ["bayern munich", "bayern munchen", "fc bayern"],
    "bayern munich": ["bayern munchen", "bayern"],
    "dortmund": ["borussia dortmund", "bvb"],
    "leverkusen": ["bayer leverkusen", "bayer 04 leverkusen"],
    "leipzig": ["rb leipzig", "rasenballsport leipzig"],
    "frankfurt": ["eintracht frankfurt", "ein frankfurt", "francfort"],
    "francfort": ["eintracht frankfurt", "frankfurt"],
    "m gladbach": ["borussia monchengladbach", "monchengladbach", "gladbach"],
    "stuttgart": ["vfb stuttgart"],
    "freiburg": ["fribourg", "sc freiburg"],
    "fribourg": ["freiburg", "sc freiburg"],
    "wolfsburg": ["vfl wolfsburg"],
    "hoffenheim": ["tsg hoffenheim"],
    "mainz": ["mayence", "fsv mainz 05", "mainz 05"],
    "mayence": ["mainz", "mainz 05"],
    "cologne": ["koln", "fc koln"],
    "koln": ["cologne", "fc koln"],

    # --- AUTRES LIGUES EUROPÉENNES (PORTUGAL, PAYS-BAS, BELGIQUE, ÉCOSSE, EUROPE EST/NORD) ---
    "sporting": ["sporting cp", "sporting lisbonne", "sporting lisbon"],
    "sporting cp": ["sporting", "sporting lisbonne", "sporting lisbon"],
    "porto": ["fc porto"],
    "benfica": ["sl benfica"],
    "braga": ["sporting braga", "sc braga"],
    "vitoria guimaraes": ["guimaraes", "vitoria sc"],
    "ajax": ["afc ajax", "ajax amsterdam"],
    "psv": ["psv eindhoven"],
    "feyenoord": ["feyenoord rotterdam"],
    "az alkmaar": ["az"],
    "twente": ["fc twente"],
    "club brugge": ["fc bruges", "club bruges", "brugge"],
    "fc bruges": ["club brugge", "brugge"],
    "anderlecht": ["rsc anderlecht"],
    "union sg": ["union saint gilloise", "royale union sg", "saint gilloise"],
    "gent": ["la gantoise", "kaa gent"],
    "la gantoise": ["gent", "kaa gent"],
    "genk": ["krc genk"],
    "standard liege": ["standard"],
    "antwerp": ["royal antwerp", "anvers"],
    "celtic": ["celtic glasgow"],
    "rangers": ["glasgow rangers"],
    "hearts": ["heart of midlothian"],
    "shakhtar": ["shakhtar donetsk", "fc shakhtar donetsk"],
    "dynamo kyiv": ["dynamo kiev", "fc dynamo kyiv"],
    "red star": ["crvena zvezda", "etoile rouge", "etoile rouge belgrade"],
    "crvena zvezda": ["red star", "red star belgrade", "etoile rouge"],
    "partizan": ["partizan belgrade", "fk partizan"],
    "dinamo zagreb": ["gnk dinamo zagreb", "zagreb"],
    "hajduk split": ["hajduk"],
    "slavia prague": ["slavia praha", "sk slavia praha"],
    "sparta prague": ["sparta praha", "ac sparta praha"],
    "viktoria plzen": ["plzen", "fc viktoria plzen"],
    "legia varsovie": ["legia warszawa", "legia"],
    "lech poznan": ["lech"],
    "rakow": ["rakow czestochowa"],
    "jagiellonia": ["jagiellonia bialystok"],
    "ferencvaros": ["ferencvarosi tc"],
    "qarabag": ["qarabag fk", "karabagh"],
    "slovan bratislava": ["slovan"],
    "young boys": ["bsc young boys", "young boys berne"],
    "basel": ["bale", "fc basel", "fc bale"],
    "bale": ["basel", "fc basel"],
    "zurich": ["fc zurich"],
    "servette": ["servette geneve", "servette fc"],
    "lugano": ["fc lugano"],
    "salzburg": ["salzbourg", "rb salzburg", "red bull salzburg"],
    "salzbourg": ["salzburg", "rb salzburg"],
    "sturm graz": ["sk sturm graz"],
    "rapid vienne": ["rapid wien", "sk rapid wien"],
    "lask": ["lask linz"],
    "copenhague": ["fc copenhagen", "fc kobenhavn", "kobenhavn"],
    "fc copenhagen": ["copenhague", "kobenhavn"],
    "midtjylland": ["fc midtjylland"],
    "brondby": ["brondby if"],
    "bodo glimt": ["fk bodo glimt", "bodo"],
    "molde": ["molde fk"],
    "rosenborg": ["rosenborg bk"],
    "malmo": ["malmo ff"],
    "djurgarden": ["djurgardens if"],
    "hjk helsinki": ["hjk"],
    "ludogorets": ["ludogorets razgrad"],
    "fcsb": ["steaua bucarest", "steaua bucharest"],
    "cfr cluj": ["cluj"],
    "maccabi tel aviv": ["maccabi ta"],
    "maccabi haifa": ["m haifa"],
    "apoel": ["apoel nicosie", "apoel nicosia"],
    "omonia": ["omonia nicosie", "omonia nicosia"],
    "pafos": ["pafos fc"],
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
        if len(cand) >= 4:
            for c, cl, cl_exp in clean_map:
                if cand in cl or cl in cand or cand in cl_exp or cl_exp in cand:
                    return c

    clean_c = [cl_exp for _, _, cl_exp in clean_map]
