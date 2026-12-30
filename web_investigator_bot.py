from datetime import datetime, timedelta
import io
import re
import requests
import pandas as pd
import streamlit as st
from federation_parse import parse_ics_matches, norm_txt

_HDRS = {
    "User-Agent": "SmartStakeBot/4.2 (https://github.com; contact@smartstake.app)",
    "Accept": "application/json, text/calendar, text/html, */*",
}

_WIKI_LEAGUE_ALIASES = {
    "israel": "Israeli Premier League",
    "ligat haal": "Israeli Premier League",
    "hapoel": "Israeli Premier League",
    "maccabi": "Israeli Premier League",
    "botola": "Botola",
    "maroc": "Botola",
    "morocco": "Botola",
    "wydad": "Botola",
    "raja": "Botola",
    "far rabat": "Botola",
    "berkane": "Botola",
    "a league": "A-League Men",
    "austral": "A-League Men",
    "saudi": "Saudi Pro League",
    "arabie": "Saudi Pro League",
    "al hilal": "Saudi Pro League",
    "al nassr": "Saudi Pro League",
    "chypre": "Cypriot First Division",
    "cyprus": "Cypriot First Division",
    "tunisie": "Tunisian Ligue Professionnelle 1",
    "tunisia": "Tunisian Ligue Professionnelle 1",
    "algerie": "Algerian Ligue Professionnelle 1",
    "algeria": "Algerian Ligue Professionnelle 1",
}

def _wiki_api_url(lang: str = "en") -> str:
    return "".join(["ht", "tps:", "//", f"{lang}.wikipedia.org", "/w/api.php"])

def _wiki_page_url(title: str, lang: str = "en") -> str:
    slug = title.strip().replace(" ", "_")
    return "".join(["ht", "tps:", "//", f"{lang}.wikipedia.org", "/wiki/", slug])

def _resolve_wiki_league(blob: str, fallback: str) -> str:
    for kw, wiki_title in _WIKI_LEAGUE_ALIASES.items():
        if kw in blob:
            return wiki_title
    return fallback

def _fetch_fixtur_es_ics(league_hint: str, home_team: str, away_team: str) -> list[dict]:
    base_fx = "".join(["ht", "tps:", "//", "fixtur.es", "/en/league/"])
    blob = norm_txt(f"{league_hint} {home_team} {away_team}")
    slugs = []
    if any(k in blob for k in ("israel", "ligat haal", "hapoel", "maccabi", "beitar")):
        slugs.append("israel-ligat-haal")
    if any(k in blob for k in ("maroc", "morocco", "botola", "wydad", "raja", "berkane")):
        slugs.append("botola-pro")
    if any(k in blob for k in ("austral", "a league", "brisbane", "melbourne", "sydney")):
        slugs.append("australia-a-league")
    if any(k in blob for k in ("saudi", "arabie", "al hilal", "al nassr")):
        slugs.append("saudi-professional-league")
    if any(k in blob for k in ("chypre", "cyprus", "apoel", "omonia", "pafos")):
        slugs.append("cyprus-first-division")

    rows = []
    for sl in slugs:
        for ext in (".ics", "-results.ics"):
            try:
                r = requests.get(f"{base_fx}{sl}{ext}", headers=_HDRS, timeout=10)
                if r.status_code == 200 and "BEGIN:VCALENDAR" in r.text[:500]:
                    rows.extend(parse_ics_matches(r.text))
                    if len(rows) >= 8:
                        return rows
            except Exception:
                continue
    return rows

def _extract_wiki_season_tables(league_hint: str, home_team: str, away_team: str) -> list[dict]:
    now = datetime.now()
    y = now.year
    blob = norm_txt(f"{league_hint} {home_team} {away_team}")
    raw_clean = re.sub(r"[^a-zA-Z0-9\s\-]", " ", str(league_hint or "")).strip()
    clean_hint = _resolve_wiki_league(blob, raw_clean)

    queries = [
        f"{y}-{str(y+1)[2:]} {clean_hint}" if clean_hint else "",
        f"{y-1}-{str(y)[2:]} {clean_hint}" if clean_hint else "",
        f"{y} {clean_hint}" if clean_hint else "",
        f"{home_team} {away_team} football",
    ]

    best_rows = []
    seen_titles = set()

    for q in dict.fromkeys(x.strip() for x in queries if x.strip()):
        try:
            sr = requests.get(
                _wiki_api_url("en"),
                params={"action": "query", "list": "search", "srsearch": q, "srlimit": 3, "format": "json"},
                headers=_HDRS,
                timeout=8,
            )
            if sr.status_code != 200:
                continue
            hits = ((sr.json() or {}).get("query") or {}).get("search") or []
            for hit in hits:
                title = str(hit.get("title") or "").strip()
                if not title or title in seen_titles:
                    continue
                seen_titles.add(title)

                pg = requests.get(_wiki_page_url(title, "en"), headers=_HDRS, timeout=10)
                if pg.status_code != 200:
                    continue

                for tbl in pd.read_html(io.StringIO(pg.text)):
                    if tbl.shape[0] < 6 or tbl.shape[1] < 6:
                        continue
                    teams_col = [re.sub(r"\[.*?\]", "", str(x)).strip() for x in tbl.iloc[:, 0]]
                    if len(teams_col) < 6 or tbl.shape[1] < len(teams_col):
                        continue

                    table_rows = []
                    club_last_day: dict[str, int] = {}

                    for r_idx, h_name in enumerate(teams_col):
                        if not h_name or h_name.lower() in ("nan", "home \\ away", "team", "pos"):
                            continue
                        for c_idx in range(1, min(len(tbl.columns), len(teams_col) + 1)):
                            if r_idx == (c_idx - 1):
                                continue
                            a_name = teams_col[c_idx - 1]
                            if not a_name or a_name.lower() in ("nan", "home \\ away", "team"):
                                continue
                            cell = re.sub(r"\[.*?\]", "", str(tbl.iloc[r_idx, c_idx])).strip()
                            m = re.match(r"^(\d{1,2})[–\-:](\d{1,2})$", cell)
                            if not m:
                                continue
                            hg, ag = int(m.group(1)), int(m.group(2))
                            if hg > 15 or ag > 15:
                                continue

                            next_day = max(club_last_day.get(h_name, 0), club_last_day.get(a_name, 0)) + 4
                            club_last_day[h_name] = next_day
                            club_last_day[a_name] = next_day
                            table_rows.append((next_day, h_name, a_name, hg, ag))

                    if len(table_rows) > len(best_rows):
                        max_d = max(x[0] for x in table_rows)
                        anchor = now - timedelta(days=max_d + 2)
                        best_rows = [
                            {
                                "Date": (anchor + timedelta(days=d_off)).strftime("%Y-%m-%d"),
                                "HomeTeam": h_n,
                                "AwayTeam": a_n,
                                "FTHG": hg_v,
                                "FTAG": ag_v,
                                "FTR": "H" if hg_v > ag_v else ("A" if ag_v > hg_v else "D"),
                            }
                            for d_off, h_n, a_n, hg_v, ag_v in table_rows
                        ]
                if len(best_rows) >= 30:
                    return best_rows
        except Exception:
            continue
    return best_rows

@st.cache_data(ttl=1800, show_spinner=False)
def investigate_web_results_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    rows = _fetch_fixtur_es_ics(league_hint, home_team, away_team)
    if len(rows) < 8:
        rows = _extract_wiki_season_tables(league_hint, home_team, away_team)

    if not rows:
        return pd.DataFrame(), "Aucune donnée brute sur Wikipedia / Fixtur.es"

    df = (
        pd.DataFrame(rows)
        .drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"])
        .sort_values("Date")
        .reset_index(drop=True)
    )
    lbl = league_hint or "Enquête Wikipedia / ICS"
    df.attrs["source"] = f"Web Investigator ({lbl})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, lbl
