from datetime import datetime
import requests
import pandas as pd
import streamlit as st

_HDRS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
    "Accept": "application/json",
}
_BASE = "https://fotmob.com"

def _search_team_id(team_name: str) -> tuple[str, str]:
    try:
        r = requests.get(f"{_BASE}/search/suggest", params={"term": team_name}, headers=_HDRS, timeout=8)
        if r.status_code != 200:
            return "", ""
        for group in r.json() or []:
            for sug in group.get("suggestions") or []:
                if sug.get("type") == "team" and sug.get("id"):
                    return str(sug["id"]), str(sug.get("name") or team_name)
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
            fixtures = ((data.get("overview") or {}).get("teamForm") or [])
        return fixtures
    except Exception:
        return []

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_fotmob_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    id1, name1 = _search_team_id(home_team)
    id2, name2 = _search_team_id(away_team)
    if not id1 or not id2:
        return pd.DataFrame(), "Équipe introuvable sur FotMob"

    rows, seen = [], set()
    now_iso = datetime.now().strftime("%Y-%m-%d")

    for tid, canonical, user_lbl in ((id1, name1, home_team), (id2, name2, away_team)):
        for m in _fetch_team_fixtures(tid):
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

            if ht.lower() == canonical.lower():
                ht = user_lbl
            if at.lower() == canonical.lower():
                at = user_lbl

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
        return pd.DataFrame(), "Aucun match terminé sur FotMob"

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
