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

_RSS_HDRS = {"User-Agent": "SmartStake-PressBot/1.1 (Sports News RSS Parser)"}

def _norm(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(c for c in "".join(ch if ch.isalnum() or ch == " " else " " for ch in s.lower()).split())

def _clean_team(raw: str) -> str:
    s = html_lib.unescape(re.sub(r"<[^>]+>", " ", str(raw or ""))).strip()
    s = re.sub(r"^[\W_]+|[\W_]+$", "", s)
    for sep in (" | ", " - ", " : ", " — ", " – "):
        if sep in s:
            s = s.split(sep)[-1].strip()
    s = re.sub(r"^(?:result|results|score|report|recap|highlights|watch|live|ft|full time)\s*[:\-–]\s*", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()

def _is_valid_club(name: str) -> bool:
    low = _norm(name)
    if len(low) < 3 or len(name) > 34 or name.isdigit():
        return False
    bad = ("women", "feminin", "u21", "u19", "u23", "reserves", "highlights", "report", "recap", "prediction", "odds", "preview", "live", "stream")
    return not any(w in low.split() for w in bad)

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
            desc = str(item.findtext("description") or "").strip()
            pub_raw = str(item.findtext("pubDate") or "").strip()
            if not pub_raw:
                continue
            try:
                dt_pub = parsedate_to_datetime(pub_raw)
            except Exception:
                continue
            clean_desc = html_lib.unescape(re.sub(r"<[^>]+>", " ", desc))
            out.append((dt_pub, f"{title} | {clean_desc}"))
    except Exception:
        pass
    return out

def _extract_score_from_headline(dt_pub: datetime, text: str) -> dict | None:
    pat = re.compile(r"([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,30})\s+(\d{1,2})\s*[-–:]\s*(\d{1,2})\s+([A-ZÀ-ÿ][A-Za-zÀ-ÿ0-9 .'-]{2,30})")
    for m in pat.finditer(text):
        ht = _clean_team(m.group(1))
        at = _clean_team(m.group(4))
        hg, ag = int(m.group(2)), int(m.group(3))
        if not _is_valid_club(ht) or not _is_valid_club(at) or _norm(ht) == _norm(at):
            continue
        if hg > 12 or ag > 12:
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

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_news_results_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    queries = []
    for tm in (home_team, away_team):
        if str(tm or "").strip():
            queries.append(f'"{tm.strip()}" match report OR result OR score')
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

    df = pd.DataFrame(rows).drop_duplicates(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).sort_values("Date").reset_index(drop=True)
    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    for u_name in (home_team, away_team):
        if u_name and u_name not in teams:
            best_t, best_sc = max(
                ((c, difflib.SequenceMatcher(None, _norm(u_name), _norm(c)).ratio()) for c in teams),
                key=lambda x: x[1],
                default=("", 0.0),
            )
            if best_t and best_sc >= 0.65:
                df["HomeTeam"] = df["HomeTeam"].replace(best_t, u_name)
                df["AwayTeam"] = df["AwayTeam"].replace(best_t, u_name)

    lbl = f"Presse Sportive RSS ({league_hint or home_team})"
    df.attrs["source"] = lbl
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, lbl
