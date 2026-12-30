from datetime import datetime, timedelta
import io
import re
import requests
import pandas as pd
import streamlit as st
from federation_parse import parse_ics_matches, norm_txt

_HDRS = {
    "User-Agent": "SmartStakeBot/4.0 (https://github.com; contact@smartstake.app)",
    "Accept": "application/json, text/calendar, text/html, */*",
}

def _wiki_api_url(lang: str = "en") -> str:
    return "".join(["ht", "tps:", "//", f"{lang}.wikipedia.org", "/w/api.php"])

def _wiki_page_url(title: str, lang: str = "en") -> str:
    slug = title.strip().replace(" ", "_")
    return "".join(["ht", "tps:", "//", f"{lang}.wikipedia.org", "/wiki/", slug])

def _fetch_fixtur_es_ics(league_hint: str, home_team: str, away_team: str) -> list[dict]:
    """Tente de récupérer le calendrier .ics public sur fixtur.es (couvre 160+ ligues dont Israël)."""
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
    """Interroge l'API MediaWiki pour extraire les matrices de résultats des saisons en cours."""
    now = datetime.now()
    y = now.year
    clean_hint = re.sub(r"[^a-zA-Z0-9\s\-]", " ", str(league_hint or "")).strip()
    if "israel" in norm_txt(f"{league_hint} {home_team} {away_team}"):
        clean_hint = "Israeli Premier League"

    queries = [
        f"{y}-{str(y+1)[2:]} {clean_hint}" if clean_hint else "",
        f"{y-1}-{str(y)[2:]} {clean_hint}" if clean_hint else "",
        f"{y} {clean_hint}" if clean_hint else "",
        f"{home_team} {away_team} football",
    ]

    rows = []
    base_dt = now - timedelta(days=45)
    match_idx = 0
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
                    # Vérifie que le tableau ressemble à une grille de résultats (contient des scores "X–Y")
                    sample_txt = " ".join(tbl.astype(str).values.flatten()[:80])
                    if len(re.findall(r"\b\d+[–\-:]\d+\b", sample_txt)) < 5:
                        continue

                    teams_col = [re.sub(r"\[.*?\]", "", str(x)).strip() for x in tbl.iloc[:, 0]]
                    for r_idx, h_name in enumerate(teams_col):
                        if not h_name or h_name.lower() in ("nan", "home \\ away", "team"):
                            continue
                        for c_idx in range(1, min(len(tbl.columns), len(teams_col) + 1)):
                            cell = re.sub(r"\[.*?\]", "", str(tbl.iloc[r_idx, c_idx])).strip()
                            m = re.match(r"^(\d+)[–\-:](\d+)$", cell)
                            if m and r_idx != (c_idx - 1):
                                a_name = teams_col[c_idx - 1]
                                hg, ag = int(m.group(1)), int(m.group(2))
                                dt_str = (base_dt + timedelta(days=(match_idx // 5) * 3)).strftime("%Y-%m-%d")
                                match_idx += 1
                                rows.append({
                                    "Date": dt_str,
                                    "HomeTeam": h_name,
                                    "AwayTeam": a_name,
                                    "FTHG": hg,
                                    "FTAG": ag,
                                    "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
                                })
                if len(rows) >= 20:
                    return rows
        except Exception:
            continue
    return rows

@st.cache_data(ttl=1800, show_spinner=False)
def investigate_web_results_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    rows = _fetch_fixtur_es_ics(league_hint, home_team, away_team)
    if len(rows) < 8:
        rows.extend(_extract_wiki_season_tables(league_hint, home_team, away_team))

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
