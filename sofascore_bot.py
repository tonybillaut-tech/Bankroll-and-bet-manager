import difflib
import unicodedata
from datetime import datetime, timezone
import requests
import pandas as pd
import streamlit as st

_SS_BASE = "https://sofascore.com"
_SS_HDRS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Origin": "https://sofascore.com",
    "Referer": "https://sofascore.com",
}

def _norm(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(c for c in "".join(ch if ch.isalnum() or ch == " " else " " for ch in s.lower()).split())

def _is_women(name: str) -> bool:
    low = _norm(name).split()
    return any(w in low for w in ("women", "feminin", "feminine", "w", "femenino", "ladies"))

def _ss_get(path: str) -> dict:
    try:
        r = requests.get(f"{_SS_BASE}/{path.lstrip('/')}", headers=_SS_HDRS, timeout=10)
        if r.status_code == 200:
            return r.json() or {}
    except Exception:
        pass
    return {}

@st.cache_data(ttl=3600, show_spinner=False)
def _find_ss_team(team_name: str) -> dict | None:
    clean = str(team_name or "").strip()
    if not clean:
        return None
    want_w = _is_women(clean)
    data = _ss_get(f"search/all?q={requests.utils.quote(clean)}")
    best, best_sc = None, 0.0
    for item in (data.get("results") or []):
        if item.get("type") != "team":
            continue
        ent = item.get("entity") or {}
        if str((ent.get("sport") or {}).get("slug") or "") != "football":
            continue
        nm = str(ent.get("name") or "")
        if _is_women(nm) != want_w:
            continue
        sc = difflib.SequenceMatcher(None, _norm(clean), _norm(nm)).ratio()
        if _norm(clean) in _norm(nm) or _norm(nm) in _norm(clean):
            sc = max(sc, 0.85)
        if sc > best_sc:
            best, best_sc = ent, sc
    return best if best_sc >= 0.62 else None

def _extract_ss_events(events: list[dict], target_ut_id: int | None = None) -> list[dict]:
    rows = []
    for ev in (events or []):
        if not isinstance(ev, dict):
            continue
        st_type = str((ev.get("status") or {}).get("type") or "")
        if st_type != "finished":
            continue
        ut = (ev.get("tournament") or {}).get("uniqueTournament") or {}
        ut_id = ut.get("id")
        if target_ut_id and ut_id != target_ut_id:
            continue
        ts = ev.get("startTimestamp")
        hs = (ev.get("homeScore") or {}).get("current")
        as_ = (ev.get("awayScore") or {}).get("current")
        ht = str((ev.get("homeTeam") or {}).get("name") or "").strip()
        at = str((ev.get("awayTeam") or {}).get("name") or "").strip()
        if ts is None or hs is None or as_ is None or not ht or not at:
            continue
        dt_s = datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d")
        hg, ag = int(hs), int(as_)
        rows.append({
            "Date": dt_s,
            "HomeTeam": ht,
            "AwayTeam": at,
            "FTHG": hg,
            "FTAG": ag,
            "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
            "_ut_id": ut_id,
            "_ut_name": str(ut.get("name") or ""),
        })
    return rows

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_sofascore_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    t1 = _find_ss_team(home_team)
    t2 = _find_ss_team(away_team)
    if not t1 and not t2:
        return pd.DataFrame(), "SofaScore: équipes non trouvées"

    raw_evs = []
    for tm in (t1, t2):
        if tm and tm.get("id"):
            for page in (0, 1):
                d = _ss_get(f"team/{tm['id']}/events/last/{page}")
                raw_evs.extend(d.get("events") or [])

    all_parsed = _extract_ss_events(raw_evs)
    if not all_parsed:
        return pd.DataFrame(), "SofaScore: aucun match terminé (ou blocage réseau)"

    # Détecter automatiquement le championnat principal commun (exclut les coupes comme le 03/12)
    ut_counts = {}
    for r in all_parsed:
        uid = r.get("_ut_id")
        if uid:
            ut_counts[uid] = ut_counts.get(uid, 0) + 1
    main_ut_id = max(ut_counts.items(), key=lambda x: x[1])[0] if ut_counts else None
    league_events = [r for r in all_parsed if r.get("_ut_id") == main_ut_id] if main_ut_id else all_parsed

    # Récupérer aussi toute la saison du tournoi principal si disponible
    if main_ut_id:
        s_data = _ss_get(f"unique-tournament/{main_ut_id}/seasons")
        seasons = s_data.get("seasons") or []
        if seasons and seasons[0].get("id"):
            sid = seasons[0]["id"]
            for pg in (0, 1):
                t_evs = _ss_get(f"unique-tournament/{main_ut_id}/season/{sid}/events/last/{pg}")
                league_events.extend(_extract_ss_events(t_evs.get("events") or [], target_ut_id=main_ut_id))

    lg_name = next((r["_ut_name"] for r in league_events if r.get("_ut_name")), "SofaScore")
    df = pd.DataFrame(league_events)[["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"]]
    df = df.drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)

    for u_nm, ent in ((home_team, t1), (away_team, t2)):
        off_nm = str((ent or {}).get("name") or "")
        if u_nm and off_nm and off_nm != u_nm:
            df["HomeTeam"] = df["HomeTeam"].replace(off_nm, u_nm)
            df["AwayTeam"] = df["AwayTeam"].replace(off_nm, u_nm)

    df.attrs["source"] = f"SofaScore ({lg_name})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, lg_name
