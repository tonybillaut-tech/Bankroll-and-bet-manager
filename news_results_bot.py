import difflib
import html as html_lib
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus
import requests
import pandas as pd
import streamlit as st

_RSS_HDRS = {"User-Agent": "SmartStake-PressBot/2.1 (Universal Sports RSS Parser)"}

_NOISE_WORDS = (
    "women", "feminin", "feminine", "femenino", "feminino", "ladies", "u21", "u19", "u23", "reserves",
    "highlights", "report", "recap", "prediction", "predictions", "odds", "preview", "live", "stream",
    "lineup", "lineups", "flashscore", "sofascore", "espn", "bbc", "skysports", "goalcom", "news", "watch",
    "update", "updates", "table", "standings", "fixtures", "results", "score", "scores",
    "resume", "compos", "composition", "pronostic", "pronostics", "cotes", "direct", "chaine", "heure",
    "cronica", "alineaciones", "apuestas", "cuotas", "envivo", "palpites", "aovivo", "escalacao",
    "antevisao", "onze", "onzas", "mercado", "transferencias", "relato", "direto", "classificacao",
)

_REGION_LOCALES = [
    (("portug", "chaves", "torreense", "benfica", "porto", "sporting", "braga", "guimaraes", "boavista", "famalicao", "estoril", "arouca", "moreirense", "farense", "gil vicente", "rio ave", "vizela", "tondela", "maritimo", "leixoes", "penafiel", "feirense", "mafra", "alverca", "felgueiras", "oliveirense", "portimonense", "academico", "leiria"), ("pt-PT", "PT", "PT:pt-150")),
    (("austral", "melbourne", "sydney", "adelaide", "auckland", "perth", "brisbane", "new zealand"), ("en-AU", "AU", "AU:en")),
    (("maroc", "botola", "casablanca", "rabat", "tanger", "berkane", "agadir", "alger", "tunisie", "tunis", "afrique", "senegal", "cote d ivoire"), ("fr-MA", "MA", "MA:fr")),
    (("saudi", "arabie", "riyadh", "hilal", "nassr", "ittihad", "ahli", "emirats", "eau", "uae", "dubai", "abu dhabi", "qatar", "doha"), ("en-AE", "AE", "AE:en")),
    (("colomb", "bogota", "medellin", "chili", "chile", "santiago", "perou", "peru", "lima", "argentin", "boca", "river", "mexi", "liga mx"), ("es-419", "AR", "AR:es-419")),
    (("bresil", "brazil", "brasileirao", "flamengo", "palmeiras", "corinthians", "sao paulo"), ("pt-BR", "BR", "BR:pt-419")),
    (("japon", "japan", "j league", "tokyo", "osaka", "coree", "korea", "k league", "seoul"), ("en-SG", "SG", "SG:en")),
]

def _norm(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(c for c in "".join(ch if ch.isalnum() or ch == " " else " " for ch in s.lower()).split())

def _pick_locales(hint_blob: str) -> list[tuple[str, str, str]]:
    low = _norm(hint_blob)
    picked = []
    for kws, loc in _REGION_LOCALES:
        if any(k in low for k in kws) and loc not in picked:
            picked.append(loc)
    for fallback in (("en-GB", "GB", "GB:en"), ("fr", "FR", "FR:fr")):
        if fallback not in picked:
            picked.append(fallback)
    return picked[:3]

def _clean_team(raw: str) -> str:
    s = html_lib.unescape(re.sub(r"<[^>]+>", " ", str(raw or ""))).strip()
    s = re.sub(r"\.[a-z]{2,4}$", "", s, flags=re.I)
    for sep in (" | ", " - ", " : ", " — ", " – ", " / "):
        if sep in s:
            s = s.split(sep)[-1].strip()
    s = re.sub(
        r"^(?:result|results|resultat|resultado|resultados|score|report|recap|resume|resumo|cronica|highlights|watch|live|direct|direto|ft|full time|line[\s-]*ups?|compos?|jornada\s*\d+|to|vs|v)\b\s*[:\-–]?\s*",
        "", s, flags=re.I,
    )
    # Préfixes et suffixes de clubs (incluant sigles portugais GD, SCU, UD, CD, AD, CF, SL, etc.)
    s = re.sub(r"^(?:gd|scu|ud|cd|ad|cf|fc|sc|sl|ac|as|us|rc|sd|cs)\s+", "", s, flags=re.I)
    s = re.sub(r"\s+(?:fc|cf|sc|afc|utd|ac|as|us|rc|cd|ud|sd|sad|1932)$", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip(" .-'|:")

def _is_valid_club(name: str) -> bool:
    low = _norm(name)
    toks = low.split()
    if len(low) < 3 or len(name) > 32 or name.isdigit() or len(toks) > 4:
        return False
    if "." in name or "http" in low or "www" in low:
        return False
    return not any(w in toks for w in _NOISE_WORDS)

def _query_google_news_rss(query: str, hl: str, gl: str, ceid: str) -> list[tuple[datetime, str]]:
    host = "news.google." + "com"
    url = f"https://{host}/rss/search?q={quote_plus(query)}&hl={hl}&gl={gl}&ceid={ceid}"
    out = []
    try:
        r = requests.get(url, headers=_RSS_HDRS, timeout=10)
        if r.status_code != 200 or "<item>" not in r.text:
            return []
        root = ET.fromstring(r.text)
        for item in root.findall(".//item"):
            title = str(item.findtext("title") or "").strip()
            title_main = title.rsplit(" - ", 1)[0].strip()
            desc = str(item.findtext("description") or "").strip()
            pub_raw = str(item.findtext("pubDate") or "").strip()
            if not pub_raw:
                continue
            try:
                dt_pub = parsedate_to_datetime(pub_raw)
            except Exception:
                continue
            clean_desc = html_lib.unescape(re.sub(r"<[^>]+>", " ", desc))
            out.append((dt_pub, f"{title_main} | {clean_desc}"))
    except Exception:
        pass
    return out

def _extract_scores_from_headline(dt_pub: datetime, text: str) -> list[dict]:
    found = []
    # Format 1 : Equipe A 2-1 Equipe B / GD Chaves 2 - 1 SCU Torreense
    pat_std = re.compile(r"([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,32})\s+(\d{1,2})\s*[-–:]\s*(\d{1,2})\s+([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,32})")
    # Format 2 (presse PT/ES/FR) : Chaves vence/bat Torreense (2-1) ou Chaves - Torreense (2-1)
    pat_verb = re.compile(r"([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,28})\s+(?:vence|bate|derrota|goleia|empata\s+com|bat|domine|vs\.?|[-–])\s+([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,28})\s*[\(\[,]?\s*(\d{1,2})\s*[-–:]\s*(\d{1,2})\s*[\)\]]?")

    match_dt = (dt_pub - timedelta(hours=12)).strftime("%Y-%m-%d")

    for m in pat_std.finditer(text):
        ht, at = _clean_team(m.group(1)), _clean_team(m.group(4))
        hg, ag = int(m.group(2)), int(m.group(3))
        if _is_valid_club(ht) and _is_valid_club(at) and _norm(ht) != _norm(at) and hg <= 10 and ag <= 10:
            found.append({"Date": match_dt, "HomeTeam": ht, "AwayTeam": at, "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})

    if not found:
        for m in pat_verb.finditer(text):
            ht, at = _clean_team(m.group(1)), _clean_team(m.group(2))
            hg, ag = int(m.group(3)), int(m.group(4))
            if _is_valid_club(ht) and _is_valid_club(at) and _norm(ht) != _norm(at) and hg <= 10 and ag <= 10:
                found.append({"Date": match_dt, "HomeTeam": ht, "AwayTeam": at, "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})

    return found

def _unify_team_aliases(df: pd.DataFrame, home_team: str, away_team: str) -> pd.DataFrame:
    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    canon = {}
    for t in teams:
        nt = _norm(t)
        matched = next(
            (c for c in canon.values() if difflib.SequenceMatcher(None, nt, _norm(c)).ratio() >= 0.72 or (len(nt) >= 5 and (nt in _norm(c) or _norm(c) in nt))),
            None,
        )
        canon[t] = matched or t
    df["HomeTeam"] = df["HomeTeam"].map(lambda x: canon.get(x, x))
    df["AwayTeam"] = df["AwayTeam"].map(lambda x: canon.get(x, x))

    teams_u = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    for u_name in (home_team, away_team):
        if u_name and u_name not in teams_u:
            best_t, best_sc = max(
                ((c, difflib.SequenceMatcher(None, _norm(u_name), _norm(c)).ratio()) for c in teams_u),
                key=lambda x: x[1],
                default=("", 0.0),
            )
            if best_t and best_sc >= 0.58:
                df["HomeTeam"] = df["HomeTeam"].replace(best_t, u_name)
                df["AwayTeam"] = df["AwayTeam"].replace(best_t, u_name)
    return df[df["HomeTeam"] != df["AwayTeam"]].reset_index(drop=True)

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_news_results_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    hint_clean = str(league_hint or "").strip()
    locales = _pick_locales(f"{hint_clean} {home_team} {away_team}")
    is_pt = any(loc[0].startswith("pt") for loc in locales)

    kw_res = "resultado OR resumo OR jornada OR vence" if is_pt else "result OR score OR resultat OR resultado"
    queries = []
    for tm in (home_team, away_team):
        if str(tm or "").strip():
            queries.append(f'"{tm.strip()}" ({kw_res})')
    if is_pt:
        queries.append('"Liga Portugal 2" (resultado OR jornada OR resumo)')
    elif hint_clean:
        queries.append(f'"{hint_clean}" ({kw_res})')

    if not queries:
        return pd.DataFrame(), "Presse RSS: requête vide"

    articles = []
    for q in queries[:3]:
        for hl, gl, ceid in locales[:2]:
            articles.extend(_query_google_news_rss(q, hl=hl, gl=gl, ceid=ceid))

    rows = []
    for dt_pub, blob in articles:
        rows.extend(_extract_scores_from_headline(dt_pub, blob))

    if len(rows) < 3:
        return pd.DataFrame(), f"Presse RSS ({len(rows)} score(s))"

    df = pd.DataFrame(rows)
    df = _unify_team_aliases(df, home_team, away_team)
    df = df.drop_duplicates(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).sort_values("Date").reset_index(drop=True)

    counts = pd.concat([df["HomeTeam"], df["AwayTeam"]]).value_counts()
    valid_clubs = set(counts[counts >= 2].index)
    if len(valid_clubs) >= 6:
        df = df[df["HomeTeam"].isin(valid_clubs) & df["AwayTeam"].isin(valid_clubs)].reset_index(drop=True)

    lbl = f"Presse Sportive RSS ({hint_clean or home_team})"
    df.attrs["source"] = lbl
    df.attrs["last_date"] = str(df["Date"].iloc[-1]) if len(df) > 0 else ""
    return df, lbl
