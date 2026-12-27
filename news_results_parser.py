import difflib
import html as html_lib
import re
import unicodedata
from datetime import datetime, timedelta
import pandas as pd

_NOISE_WORDS = (
    "women", "feminin", "feminine", "femenino", "feminino", "ladies", "u21", "u19", "u23", "reserves",
    "highlights", "report", "recap", "prediction", "predictions", "odds", "preview", "live", "stream",
    "lineup", "lineups", "flashscore", "sofascore", "espn", "bbc", "skysports", "goalcom", "news", "watch",
    "update", "updates", "table", "standings", "fixtures", "results", "score", "scores",
    "resume", "compos", "composition", "pronostic", "pronostics", "cotes", "direct", "chaine", "heure",
    "cronica", "alineaciones", "apuestas", "cuotas", "envivo", "palpites", "aovivo", "escalacao",
    "antevisao", "onze", "onzas", "mercado", "transferencias", "relato", "direto", "classificacao",
)

def norm_txt(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(c for c in "".join(ch if ch.isalnum() or ch == " " else " " for ch in s.lower()).split())

def clean_team(raw: str) -> str:
    s = html_lib.unescape(re.sub(r"<[^>]+>", " ", str(raw or ""))).strip()
    s = re.sub(r"\.[a-z]{2,4}$", "", s, flags=re.I)
    for sep in (" | ", " - ", " : ", " — ", " – ", " / "):
        if sep in s:
            s = s.split(sep)[-1].strip()
    s = re.sub(
        r"^(?:result|results|resultat|resultado|resultados|score|report|recap|resume|resumo|cronica|highlights|watch|live|direct|direto|ft|full time|line[\s-]*ups?|compos?|jornada\s*\d+|vitoria\s+d[oa]s?|triunfo\s+d[oa]s?|empate\s+d[oa]s?|derrota\s+d[oa]s?|frente\s+a[o]?|ante\s+[o]?|contra\s+[o]?|to|vs|v)\b\s*[:\-–]?\s*",
        "", s, flags=re.I,
    )
    s = re.sub(r"^(?:gd|scu|ud|cd|ad|cf|fc|sc|sl|ac|as|us|rc|sd|cs|uniao|união)\s+", "", s, flags=re.I)
    s = re.sub(r"\s+(?:fc|cf|sc|afc|utd|ac|as|us|rc|cd|ud|sd|sad|1932)$", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip(" .-'|:")

def is_valid_club(name: str) -> bool:
    low = norm_txt(name)
    toks = low.split()
    if len(low) < 3 or len(name) > 32 or name.isdigit() or len(toks) > 4:
        return False
    if "." in name or "http" in low or "www" in low:
        return False
    return not any(w in toks for w in _NOISE_WORDS)

def extract_scores_from_headline(dt_pub: datetime, text: str) -> list[dict]:
    found = []
    pat_std = re.compile(r"([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,34})\s+(\d{1,2})\s*[-–:]\s*(\d{1,2})\s+([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,34})")
    pat_verb = re.compile(r"([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,30})\s+(?:vence|bate|derrota|goleia|empata\s+com|perde\s+com|empatou\s+com|venceu|bateu|perdeu|bat|domine|vs\.?|[-–])\s+([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,30})\s*[\(\[,]?\s*(\d{1,2})\s*[-–:]\s*(\d{1,2})\s*[\)\]]?")
    match_dt = (dt_pub - timedelta(hours=12)).strftime("%Y-%m-%d")

    for m in pat_std.finditer(text):
        ht, at = clean_team(m.group(1)), clean_team(m.group(4))
        hg, ag = int(m.group(2)), int(m.group(3))
        if is_valid_club(ht) and is_valid_club(at) and norm_txt(ht) != norm_txt(at) and hg <= 10 and ag <= 10:
            found.append({"Date": match_dt, "HomeTeam": ht, "AwayTeam": at, "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})

    if not found:
        for m in pat_verb.finditer(text):
            ht, at = clean_team(m.group(1)), clean_team(m.group(2))
            hg, ag = int(m.group(3)), int(m.group(4))
            if is_valid_club(ht) and is_valid_club(at) and norm_txt(ht) != norm_txt(at) and hg <= 10 and ag <= 10:
                found.append({"Date": match_dt, "HomeTeam": ht, "AwayTeam": at, "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})

    return found

def unify_team_aliases(df: pd.DataFrame, home_team: str, away_team: str) -> pd.DataFrame:
    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    canon = {}
    for t in teams:
        nt = norm_txt(t)
        matched = next(
            (c for c in canon.values() if difflib.SequenceMatcher(None, nt, norm_txt(c)).ratio() >= 0.72 or (len(nt) >= 5 and (nt in norm_txt(c) or norm_txt(c) in nt))),
            None,
        )
        canon[t] = matched or t
    df["HomeTeam"] = df["HomeTeam"].map(lambda x: canon.get(x, x))
    df["AwayTeam"] = df["AwayTeam"].map(lambda x: canon.get(x, x))

    teams_u = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    for u_name in (home_team, away_team):
        if u_name and u_name not in teams_u:
            nu = norm_txt(u_name)
            sub_match = next((c for c in teams_u if len(nu) >= 5 and (nu in norm_txt(c) or norm_txt(c) in nu)), None)
            if sub_match:
                df["HomeTeam"] = df["HomeTeam"].replace(sub_match, u_name)
                df["AwayTeam"] = df["AwayTeam"].replace(sub_match, u_name)
                continue
            best_t, best_sc = max(
                ((c, difflib.SequenceMatcher(None, nu, norm_txt(c)).ratio()) for c in teams_u),
                key=lambda x: x[1],
                default=("", 0.0),
            )
            if best_t and best_sc >= 0.55:
                df["HomeTeam"] = df["HomeTeam"].replace(best_t, u_name)
                df["AwayTeam"] = df["AwayTeam"].replace(best_t, u_name)
    return df[df["HomeTeam"] != df["AwayTeam"]].reset_index(drop=True)
