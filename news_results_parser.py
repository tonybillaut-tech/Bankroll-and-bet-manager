import difflib
import html as html_lib
import re
import unicodedata
from datetime import datetime, timedelta
import pandas as pd

_NOISE_WORDS = {
    "women", "feminin", "feminine", "femenino", "feminino", "ladies", "u21", "u19", "u23", "reserves",
    "highlights", "report", "recap", "prediction", "predictions", "odds", "preview", "live", "stream",
    "lineup", "lineups", "flashscore", "sofascore", "espn", "bbc", "skysports", "goalcom", "news", "watch",
    "update", "updates", "table", "standings", "fixtures", "results", "result", "resultat", "resultats",
    "resultado", "resultados", "score", "scores", "fox", "sports", "sky", "canal", "bein", "rmc", "lequipe",
    "eurosport", "dazn", "optus", "paramount", "ten", "abc", "sbs", "guardian", "mirror", "sun", "dailymail",
    "resume", "compos", "composition", "pronostic", "pronostics", "cotes", "direct", "chaine", "heure",
    "cronica", "alineaciones", "apuestas", "cuotas", "envivo", "palpites", "aovivo", "escalacao",
    "antevisao", "onze", "onzas", "mercado", "transferencias", "relato", "direto", "classificacao",
    "dev", "devant", "face", "contre", "match", "matchs", "game", "games", "round", "week", "day",
    "journee", "jornada", "season", "saison", "cup", "coupe", "friendly", "amical", "final", "finale",
}

_GENERIC_CLUB_TOKENS = {
    "fc", "cf", "sc", "afc", "utd", "united", "city", "ac", "as", "us", "rc", "cd", "ud", "sd", "cs",
    "gd", "scu", "ad", "sl", "rs", "rsb", "wac", "rca", "fus", "mas", "mat", "ocs", "husa", "irt", "uts",
    "club", "clube", "sport", "sports", "sportive", "sporting", "athletic", "atletico", "atl", "real",
    "union", "uniao", "olympique", "olympic", "deportivo", "calcio", "association", "rovers", "wanderers",
    "albion", "town", "villa", "hotspur", "saint", "st", "san", "santa", "sao", "el", "al", "la", "le", "les",
    "de", "du", "des", "do", "da", "dos", "das", "del", "della", "di", "hassani", "renaissance", "moghreb",
}

def norm_txt(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(c for c in "".join(ch if ch.isalnum() or ch == " " else " " for ch in s.lower()).split())

def distinctive_tokens(name: str) -> list[str]:
    toks = [t for t in norm_txt(name).split() if len(t) >= 3 and t not in _GENERIC_CLUB_TOKENS]
    return toks if toks else [t for t in norm_txt(name).split() if len(t) >= 3]

def _acronym(name: str) -> str:
    toks = [t for t in norm_txt(name).split() if t not in {"de", "du", "des", "do", "da", "el", "al", "la", "le"}]
    return "".join(t[0] for t in toks) if 2 <= len(toks) <= 5 else ""

def _same_club(a: str, b: str) -> bool:
    na, nb = norm_txt(a), norm_txt(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if na.isalpha() and 2 <= len(na) <= 4 and na == _acronym(b):
        return True
    if nb.isalpha() and 2 <= len(nb) <= 4 and nb == _acronym(a):
        return True
    if difflib.SequenceMatcher(None, na, nb).ratio() >= 0.74:
        return True
    da, db = distinctive_tokens(a), distinctive_tokens(b)
    if not da or not db:
        return False
    for ta in da:
        for tb in db:
            if len(ta) >= 4 and len(tb) >= 4:
                if ta == tb or ta[:5] == tb[:5] or difflib.SequenceMatcher(None, ta, tb).ratio() >= 0.80:
                    return True
    return False

def clean_team(raw: str) -> str:
    s = html_lib.unescape(re.sub(r"<[^>]+>", " ", str(raw or ""))).strip()
    s = re.sub(r"\.[a-z]{2,4}$", "", s, flags=re.I)
    for sep in (" | ", " - ", " : ", " — ", " – ", " / "):
        if sep in s:
            s = s.split(sep)[-1].strip()
    s = re.sub(
        r"^(?:result|results|resultat|resultats|resultado|resultados|score|report|recap|resume|resumo|cronica|highlights|watch|live|direct|direto|ft|full time|line[\s-]*ups?|compos?|botola\s*(?:pro)?|journee\s*\d+|jornada\s*\d+|victoire\s+d[eu]s?|vitoria\s+d[oa]s?|triunfo\s+d[oa]s?|empate\s+d[oa]s?|derrota\s+d[oa]s?|frente\s+a[o]?|ante\s+[o]?|contra\s+[o]?|to|vs|v)\b\s*[:\-–]?\s*",
        "", s, flags=re.I,
    )
    s = re.sub(r"^(?:gd|scu|ud|cd|ad|cf|fc|sc|sl|ac|as|us|rc|sd|cs|uniao|união)\s+", "", s, flags=re.I)
    s = re.sub(r"\s+(?:fc|cf|sc|afc|utd|ac|as|us|rc|cd|ud|sd|sad|1932)$", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip(" .-'|:")

def is_valid_club(name: str) -> bool:
    low = norm_txt(name)
    toks = low.split()
    if len(low) < 3 or len(name) > 32 or name.isdigit() or len(toks) > 3:
        return False
    if "." in name or "http" in low or "www" in low:
        return False
    if any(w in _NOISE_WORDS for w in toks):
        return False
    # Exige au moins un token distinctif (évite "City FC" ou "United Sport")
    return len(distinctive_tokens(name)) >= 1

def extract_scores_from_headline(dt_pub: datetime, text: str) -> list[dict]:
    found = []
    pat_std = re.compile(r"([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,34})\s+(\d{1,2})\s*[-–:]\s*(\d{1,2})\s+([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,34})")
    pat_verb = re.compile(r"([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,30})\s+(?:vence|bate|derrota|goleia|empata\s+com|perde\s+com|empatou\s+com|venceu|bateu|perdeu|bat|domine|s\s*impose\s+face\s+a|vs\.?|[-–])\s+([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,30})\s*[\(\[,]?\s*(\d{1,2})\s*[-–:]\s*(\d{1,2})\s*[\)\]]?")
    match_dt = (dt_pub - timedelta(hours=12)).strftime("%Y-%m-%d")

    for m in pat_std.finditer(text):
        ht, at = clean_team(m.group(1)), clean_team(m.group(4))
        hg, ag = int(m.group(2)), int(m.group(3))
        if is_valid_club(ht) and is_valid_club(at) and not _same_club(ht, at) and hg <= 10 and ag <= 10:
            found.append({"Date": match_dt, "HomeTeam": ht, "AwayTeam": at, "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})

    if not found:
        for m in pat_verb.finditer(text):
            ht, at = clean_team(m.group(1)), clean_team(m.group(2))
            hg, ag = int(m.group(3)), int(m.group(4))
            if is_valid_club(ht) and is_valid_club(at) and not _same_club(ht, at) and hg <= 10 and ag <= 10:
                found.append({"Date": match_dt, "HomeTeam": ht, "AwayTeam": at, "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})

    return found

def unify_team_aliases(df: pd.DataFrame, home_team: str, away_team: str) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    df = df[df["HomeTeam"].map(is_valid_club) & df["AwayTeam"].map(is_valid_club)].copy()
    if df.empty:
        return df

    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    canon = {}
    for t in teams:
        matched = next((c for c in canon.values() if _same_club(t, c)), None)
        canon[t] = matched or t
    df["HomeTeam"] = df["HomeTeam"].map(lambda x: canon.get(x, x))
    df["AwayTeam"] = df["AwayTeam"].map(lambda x: canon.get(x, x))

    teams_u = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    for u_name in (home_team, away_team):
        if u_name and u_name not in teams_u:
            for c in teams_u:
                if _same_club(u_name, c):
                    df["HomeTeam"] = df["HomeTeam"].replace(c, u_name)
                    df["AwayTeam"] = df["AwayTeam"].replace(c, u_name)

    df = df[df["HomeTeam"] != df["AwayTeam"]].copy()
    if df.empty:
        return df

    # Déduplication stricte : 1 seul match max par équipe dans une fenêtre de 3 jours
    df["_dt_parsed"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.sort_values("_dt_parsed", na_position="first").reset_index(drop=True)

    kept_rows = []
    last_played: dict[str, pd.Timestamp] = {}
    seen_pairs_recent: dict[tuple[str, str], pd.Timestamp] = {}

    for _, row in df.iterrows():
        h, a, dt_val = row["HomeTeam"], row["AwayTeam"], row["_dt_parsed"]
        if pd.notna(dt_val):
            # Évite qu'un même club joue 2 fois en moins de 3 jours (articles RSS multiples)
            if (h in last_played and abs((dt_val - last_played[h]).days) < 3) or (
                a in last_played and abs((dt_val - last_played[a]).days) < 3
            ):
                continue
            # Évite la même affiche répétée à moins de 14 jours d'intervalle
            pair_key = (h, a)
            if pair_key in seen_pairs_recent and abs((dt_val - seen_pairs_recent[pair_key]).days) < 14:
                continue
            last_played[h] = dt_val
            last_played[a] = dt_val
            seen_pairs_recent[pair_key] = dt_val

        kept_rows.append(row.drop(labels=["_dt_parsed"]))

    return pd.DataFrame(kept_rows).reset_index(drop=True)
