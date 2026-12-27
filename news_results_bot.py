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

_RSS_HDRS = {"User-Agent": "SmartStake-PressBot/1.2 (Sports News RSS Parser)"}

_NOISE_WORDS = (
    "women", "feminin", "u21", "u19", "u23", "reserves", "highlights", "report",
    "recap", "prediction", "odds", "preview", "live", "stream", "lineup", "lineups",
    "flashscore", "sofascore", "espn", "bbc", "skysports", "goalcom", "news", "watch",
    "update", "updates", "table", "standings", "fixtures", "results", "score", "scores",
)

def _norm(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(c for c in "".join(ch if ch.isalnum() or ch == " " else " " for ch in s.lower()).split())

def _clean_team(raw: str) -> str:
    s = html_lib.unescape(re.sub(r"<[^>]+>", " ", str(raw or ""))).strip()
    s = re.sub(r"\.[a-z]{2,4}$", "", s, flags=re.I)
    for sep in (" | ", " - ", " : ", " — ", " – ", " / "):
        if sep in s:
            s = s.split(sep)[-1].strip()
    s = re.sub(r"^(?:result|results|score|report|recap|highlights|watch|live|ft|full time|line[\s-]*ups?|to|vs|v)\b\s*[:\-–]?\s*", "", s, flags=re.I)
    s = re.sub(r"\b(?:fc|cf|sc|afc|utd)\b$", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip(" .-'|:")

def _is_valid_club(name: str) -> bool:
    low = _norm(name)
    toks = low.split()
    if len(low) < 3 or len(name) > 28 or name.isdigit() or len(toks) > 4:
        return False
    if "." in name or "http" in low or "www" in low:
        return False
    return not any(w in toks for w in _NOISE_WORDS)

def _query_google_news_rss(query: str, hl: str = "en-AU", gl: str = "AU", ceid: str = "AU:en") -> list[tuple[datetime, str]]:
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

def _extract_score_from_headline(dt_pub: datetime, text: str) -> dict | None:
    pat = re.compile(r"([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,28})\s+(\d{1,2})\s*[-–:]\s*(\d{1,2})\s+([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,28})")
    for m in pat.finditer(text):
        ht = _clean_team(m.group(1))
        at = _clean_team(m.group(4))
        hg, ag = int(m.group(2)), int(m.group(3))
        if not _is_valid_club(ht) or not _is_valid_club(at) or _norm(ht) == _norm(at):
            continue
        if hg > 10 or ag > 10:
            continue
        match_dt = dt_pub - timedelta(hours=12)
        return {
            "Date": match_dt.strftime("%Y-%m-%d"),
            "HomeTeam": ht,
            "AwayTeam": at,
            "FTHG": hg,
            "FTAG": ag,
            "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
        }
    return None

def _unify_team_aliases(df: pd.DataFrame, home_team: str, away_team: str) -> pd.DataFrame:
    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    canon = {}
    for t in teams:
        nt = _norm(t)
        matched = next((c for c in canon.values() if difflib.SequenceMatcher(None, nt, _norm(c)).ratio() >= 0.72 or (len(nt) >= 6 and (nt in _norm(c) or _norm(c) in nt))), None)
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
    queries = []
    for tm in (home_team, away_team):
        if str(tm or "").strip():
            queries.append(f'"{tm.strip()}" {league_hint.strip()} result OR score'.strip())
    if str(league_hint or "").strip():
        queries.append(f'"{league_hint.strip()}" results OR match report')

    if not queries:
        return pd.DataFrame(), "Presse RSS: requête vide"

    locales = [("en-GB", "GB", "GB:en"), ("fr", "FR", "FR:fr")]
    low_hint = _norm(f"{league_hint} {home_team} {away_team}")
    if any(k in low_hint for k in ("austral", "melbourne", "sydney", "adelaide", "auckland", "perth", "brisbane")):
        locales.insert(0, ("en-AU", "AU", "AU:en"))

    articles = []
    for q in queries[:3]:
        for hl, gl, ceid in locales[:2]:
            articles.extend(_query_google_news_rss(q, hl=hl, gl=gl, ceid=ceid))

    rows = []
    for dt_pub, blob in articles:
        parsed = _extract_score_from_headline(dt_pub, blob)
        if parsed:
            rows.append(parsed)

    if len(rows) < 4:
        return pd.DataFrame(), f"Presse RSS ({len(rows)} score(s))"

    df = pd.DataFrame(rows)
    df = _unify_team_aliases(df, home_team, away_team)
    df = df.drop_duplicates(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).sort_values("Date").reset_index(drop=True)

    # Garder uniquement les clubs qui apparaissent au moins 2 fois (élimine coupes/amicaux ponctuels)
    counts = pd.concat([df["HomeTeam"], df["AwayTeam"]]).value_counts()
    valid_clubs = set(counts[counts >= 2].index)
    if len(valid_clubs) >= 4:
        df = df[df["HomeTeam"].isin(valid_clubs) & df["AwayTeam"].isin(valid_clubs)].reset_index(drop=True)

    lbl = f"Presse Sportive RSS ({league_hint or home_team})"
    df.attrs["source"] = lbl
    df.attrs["last_date"] = str(df["Date"].iloc[-1]) if len(df) > 0 else ""
    return df, lbl

