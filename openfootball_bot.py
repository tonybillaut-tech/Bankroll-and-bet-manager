import requests
import pandas as pd
import streamlit as st

_GH_RAW = "".join(["ht", "tps://", "raw", ".", "githubusercontent", ".", "com/openfootball/football.json/master"])
_HDRS = {"User-Agent": "SmartStake-CSV-Bot/3.1"}

_OPENFOOTBALL_PATHS = {
    "uae": ["2026-27/ae.1.json", "2025-26/ae.1.json"],
    "eau": ["2026-27/ae.1.json", "2025-26/ae.1.json"],
    "emirats": ["2026-27/ae.1.json", "2025-26/ae.1.json"],
    "saudi": ["2026-27/sa.1.json", "2025-26/sa.1.json"],
    "arabie": ["2026-27/sa.1.json", "2025-26/sa.1.json"],
    "qatar": ["2026-27/qa.1.json", "2025-26/qa.1.json"],
    "maroc": ["2026-27/ma.1.json", "2025-26/ma.1.json"],
    "botola": ["2026-27/ma.1.json", "2025-26/ma.1.json"],
    "egypt": ["2026-27/eg.1.json", "2025-26/eg.1.json"],
    "egypte": ["2026-27/eg.1.json", "2025-26/eg.1.json"],
    "korea": ["2026/kr.1.json", "2025/kr.1.json"],
    "coree": ["2026/kr.1.json", "2025/kr.1.json"],
    "colombia": ["2026/co.1.json", "2025/co.1.json"],
    "chile": ["2026/cl.1.json", "2025/cl.1.json"],
    "uruguay": ["2026/uy.1.json", "2025/uy.1.json"],
}

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_openfootball_df(league_hint: str) -> tuple[pd.DataFrame, str]:
    low = str(league_hint or "").lower()
    paths = next((plist for k, plist in _OPENFOOTBALL_PATHS.items() if k in low), [])
    if not paths:
        return pd.DataFrame(), ""

    rows, lg_title = [], ""
    for rel in paths:
        try:
            r = requests.get(f"{_GH_RAW}/{rel}", headers=_HDRS, timeout=10)
            if r.status_code != 200:
                continue
            data = r.json() or {}
            lg_title = lg_title or str(data.get("name") or rel)
            for m in (data.get("matches") or []):
                sc = (m.get("score") or {}).get("ft")
                if not isinstance(sc, list) or len(sc) < 2 or sc[0] is None or sc[1] is None:
                    continue
                ht, at = str(m.get("team1") or "").strip(), str(m.get("team2") or "").strip()
                dt_s = str(m.get("date") or "")[:10]
                if ht and at and len(dt_s) >= 8:
                    hg_i, ag_i = int(sc[0]), int(sc[1])
                    rows.append({
                        "Date": dt_s, "HomeTeam": ht, "AwayTeam": at,
                        "FTHG": hg_i, "FTAG": ag_i,
                        "FTR": "H" if hg_i > ag_i else ("A" if ag_i > hg_i else "D"),
                    })
        except Exception:
            continue

    if not rows:
        return pd.DataFrame(), ""
    df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    return df, lg_title
