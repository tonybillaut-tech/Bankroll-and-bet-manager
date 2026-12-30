from datetime import datetime
import requests
import pandas as pd
import streamlit as st

_HDRS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://fotmob.com",
}
_BASE = "https://fotmob.com"

def _search_fotmob(term: str, kind: str = "team") -> tuple[str, str]:
    try:
        r = requests.get(f"{_BASE}/search/suggest", params={"term": term}, headers=_HDRS, timeout=8)
        if r.status_code != 200:
            return "", ""
        for group in r.json() or []:
            for sug in group.get("suggestions") or []:
                if sug.get("type") == kind and sug.get("id"):
                    return str(sug["id"]), str(sug.get("name") or term)
    except Exception:
        pass
    return "", ""

def _fetch_team_fixtures(team_id: str) -> list[dict]:
    try:
        r = requests.get(f"{_BASE}/teams", params={"id": team_id}, headers=_HDRS, timeout=10)
        if r.status_code != 200:
            return []
        data = r.json() or {}
        fixtures = ((data.get("fixtures") or {}).get("allFixtures") or {}).get("fixtures") or []
        if not fixtures:
            fixtures = (data.get("overview") or {}).get("teamForm") or []
        return fixtures
    except Exception:
        return []

def _fetch_league_fixtures(league_id: str) -> list[dict]:
    try:
        r = requests.get(f"{_BASE}/leagues", params={"id": league_id}, headers=_HDRS, timeout=10)
        if r.status_code != 200:
            return []
        data = r.json() or {}
        return ((data.get("matches") or {}).get("allMatches") or [])
    except Exception:
        return []

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_fotmob_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    raw_matches = []
    id1, name1 = _search_fotmob(home_team, "team")
    id2, name2 = _search_fotmob(away_team, "team")

    if id1:
        raw_matches.extend(_fetch_team_fixtures(id1))
    if id2:
        raw_matches.extend(_fetch_team_fixtures(id2))

    # Initiative : si une équipe manque, cherche directement toute la ligue sur FotMob
    if (not id1 or not id2) and league_hint:
        lid, _ = _search_fotmob(league_hint, "league")
        if lid:
            raw_matches.extend(_fetch_league_fixtures(lid))

    if not raw_matches:
        return pd.DataFrame(), f"FotMob bloqué ou introuvable ({home_team} / {away_team})"

    rows, seen = [], set()
    now_iso = datetime.now().strftime("%Y-%m-%d")

    for m in raw_matches:
        status = m.get("status") or {}
        if not status.get("finished"):
            continue
        mid = str(m.get("id") or "")
        if mid and mid in seen:
            continue

        ht = str((m.get("home") or {}).get("name") or "").strip()
        at = str((m.get("away") or {}).get("name") or "").strip()
        score_str = str(status.get("scoreStr") or "")
        if "-" not in score_str:
            continue
        parts = [p.strip() for p in score_str.split("-")]
        if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
            continue

        dt_raw = str((status.get("utcTime") or m.get("time") or ""))[:10]
        if len(dt_raw) < 10 or dt_raw > now_iso:
            continue

        if name1 and ht.lower() == name1.lower():
            ht = home_team
        if name2 and at.lower() == name2.lower():
            at = away_team
        if name1 and at.lower() == name1.lower():
            at = home_team
        if name2 and ht.lower() == name2.lower():
            ht = away_team

        hg, ag = int(parts[0]), int(parts[1])
        if mid:
            seen.add(mid)
        rows.append({
            "Date": dt_raw,
            "HomeTeam": ht,
            "AwayTeam": at,
            "FTHG": hg,
            "FTAG": ag,
            "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
        })

    if not rows:
        return pd.DataFrame(), "Aucun match terminé exploitable sur FotMob"

    df = (
        pd.DataFrame(rows)
        .drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"])
        .sort_values("Date")
        .reset_index(drop=True)
    )
    lbl = league_hint or "FotMob Global"
    df.attrs["source"] = f"FotMob ({lbl})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, lbl
