from datetime import datetime, timedelta
import io
import re
from urllib.parse import unquote
import requests
import pandas as pd
import streamlit as st
from federation_parse import parse_dated_html_matches

_HDRS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9,fr;q=0.8",
}

def _search_duckduckgo_urls(query: str, max_urls: int = 5) -> list[str]:
    urls = []
    try:
        r = requests.post("https://duckduckgo.com", data={"q": query}, headers=_HDRS, timeout=10)
        if r.status_code != 200:
            return []
        for raw in re.findall(r'href="([^"]+)"', r.text):
            if "uddg=" in raw:
                target = unquote(raw.split("uddg=", 1)[1].split("&", 1)[0])
            elif raw.startswith("http") and "duckduckgo.com" not in raw:
                target = raw
            else:
                continue
            if target.startswith("http") and target not in urls:
                urls.append(target)
                if len(urls) >= max_urls:
                    break
    except Exception:
        pass
    return urls

def _extract_wiki_season_tables(league_hint: str, home_team: str, away_team: str) -> list[dict]:
    """Explore les pages Wikipedia de la saison en cours (ex: 2025–26 Israeli Premier League)."""
    y = datetime.now().year
    queries = [
        f"{y}-{str(y+1)[2:]} {league_hint}" if league_hint else "",
        f"{y-1}-{str(y)[2:]} {league_hint}" if league_hint else "",
        f"{home_team} {away_team} football",
    ]
    rows = []
    base_dt = datetime.now() - timedelta(days=30)
    match_idx = 0

    for q in [x.strip() for x in queries if x.strip()]:
        try:
            sr = requests.get(
                "https://wikipedia.org",
                params={"action": "query", "list": "search", "srsearch": q, "srlimit": 2, "format": "json"},
                headers=_HDRS,
                timeout=8,
            )
            for hit in ((sr.json() or {}).get("query") or {}).get("search") or []:
                title = hit.get("title", "")
                if not title:
                    continue
                pg = requests.get(f"https://wikipedia.org{title.replace(' ', '_')}", headers=_HDRS, timeout=9)
                if pg.status_code != 200:
                    continue
                for tbl in pd.read_html(io.StringIO(pg.text)):
                    if tbl.shape[0] >= 6 and tbl.shape[1] >= 6:
                        teams_col = [str(x).strip() for x in tbl.iloc[:, 0]]
                        for r_idx, h_name in enumerate(teams_col):
                            if not h_name or h_name.lower() == "nan":
                                continue
                            for c_idx in range(1, min(len(tbl.columns), len(teams_col) + 1)):
                                cell = str(tbl.iloc[r_idx, c_idx]).strip()
                                m = re.match(r"^(\d+)[–\-:](\d+)$", cell)
                                if m and r_idx != (c_idx - 1):
                                    a_name = teams_col[c_idx - 1]
                                    hg, ag = int(m.group(1)), int(m.group(2))
                                    dt_str = (base_dt + timedelta(days=match_idx // 6)).strftime("%Y-%m-%d")
                                    match_idx += 1
                                    rows.append({
                                        "Date": dt_str,
                                        "HomeTeam": h_name,
                                        "AwayTeam": a_name,
                                        "FTHG": hg,
                                        "FTAG": ag,
                                        "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
                                    })
        except Exception:
            continue
    return rows

@st.cache_data(ttl=1800, show_spinner=False)
def investigate_web_results_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    pages = []
    queries = [
        f'"{home_team}" results fixtures soccer',
        f'"{away_team}" results fixtures soccer',
        f'"{league_hint}" results standings' if league_hint else f'"{home_team}" "{away_team}" score',
    ]
    seen_urls = set()
    for q in queries:
        for url in _search_duckduckgo_urls(q, max_urls=3):
            if url in seen_urls:
                continue
            seen_urls.add(url)
            try:
                r = requests.get(url, headers=_HDRS, timeout=9)
                if r.status_code == 200 and len(r.text) > 500:
                    pages.append((url, r.text))
            except Exception:
                continue

    rows = parse_dated_html_matches(pages) if pages else []
    if len(rows) < 8:
        rows.extend(_extract_wiki_season_tables(league_hint, home_team, away_team))

    if not rows:
        return pd.DataFrame(), "Investigation Web sans résultat exploitable"

    df = (
        pd.DataFrame(rows)
        .drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"])
        .sort_values("Date")
        .reset_index(drop=True)
    )
    lbl = league_hint or "Enquête Web Autonome"
    df.attrs["source"] = f"Web Investigator ({lbl})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, lbl
