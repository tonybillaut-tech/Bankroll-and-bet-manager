import difflib
import requests
import pandas as pd
import streamlit as st

_SDB_BASE = "https://thesportsdb.com"
_HDRS = {"User-Agent": "SmartStake-Bot/1.0"}

def _norm(txt: str) -> str:
    return "".join(c for c in str(txt or "").lower().strip() if c.isalnum() or c == " ").strip()

def _clean_team_query(name: str) -> list[str]:
    raw = str(name or "").strip()
    if not raw:
        return []
    variants = [raw]
    for prefix in ("al ", "fc ", "sc ", "as ", "ac ", "club ", "sporting "):
        if raw.lower().startswith(prefix):
            variants.append(raw[len(prefix):].strip())
    parts = [p for p in raw.split() if len(p) >= 4]
    if parts:
        variants.append(parts[-1])
    seen, out = set(), []
    for v in variants:
        k = v.lower()
        if k and k not in seen:
            seen.add(k)
            out.append(v)
    return out

@st.cache_data(ttl=3600, show_spinner=False)
def search_team_info(team_name: str) -> dict | None:
    best_team, best_score = None, 0.0
    target = _norm(team_name)
    for q in _clean_team_query(team_name):
        try:
            r = requests.get(f"{_SDB_BASE}/searchteams.php", params={"t": q}, headers=_HDRS, timeout=10)
            if r.status_code != 200:
                continue
            teams = (r.json() or {}).get("teams") or []
            for t in teams:
                if str(t.get("strSport", "")).lower() != "soccer":
                    continue
                cand_names = [t.get("strTeam", ""), t.get("strAlternate", ""), t.get("strTeamShort", "")]
                score = max(difflib.SequenceMatcher(None, target, _norm(cn)).ratio() for cn in cand_names if cn)
                if score > best_score:
                    best_score = score
                    best_team = t
            if best_score >= 0.78:
                break
        except Exception:
            continue
    return best_team if best_score >= 0.45 else None

@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_events_json(endpoint: str, id_val: str) -> list[dict]:
    try:
        r = requests.get(f"{_SDB_BASE}/{endpoint}", params={"id": str(id_val)}, headers=_HDRS, timeout=12)
        if r.status_code == 200:
            data = r.json() or {}
            return data.get("events") or data.get("results") or []
    except Exception:
        pass
    return []

@st.cache_data(ttl=1800, show_spinner=False)
def auto_fetch_sportsdb_df(home_team: str, away_team: str) -> tuple[pd.DataFrame, str]:
    """
    Recherche automatiquement les 2 équipes sur TheSportsDB, identifie la ligue
    et reconstruit un DataFrame compatible Football-Data (Date, HomeTeam, AwayTeam, FTHG, FTAG, FTR).
    """
    t1 = search_team_info(home_team)
    t2 = search_team_info(away_team)
    if not t1 and not t2:
        return pd.DataFrame(), ""

    league_id = (t1 or {}).get("idLeague") or (t2 or {}).get("idLeague") or ""
    league_name = (t1 or {}).get("strLeague") or (t2 or {}).get("strLeague") or "TheSportsDB"

    raw_events = []
    if league_id:
        raw_events.extend(_fetch_events_json("eventspastleague.php", league_id))
    for tm in (t1, t2):
        if tm and tm.get("idTeam"):
            raw_events.extend(_fetch_events_json("eventslast.php", tm["idTeam"]))

    rows, seen_ids = [], set()
    for ev in raw_events:
        if not isinstance(ev, dict):
            continue
        eid = str(ev.get("idEvent") or "")
        if eid and eid in seen_ids:
            continue
        if eid:
            seen_ids.add(eid)

        hg, ag = ev.get("intHomeScore"), ev.get("intAwayScore")
        ht, at = str(ev.get("strHomeTeam") or "").strip(), str(ev.get("strAwayTeam") or "").strip()
        dt_str = str(ev.get("dateEvent") or "")[:10]
        if hg is None or ag is None or not ht or not at or len(dt_str) < 8:
            continue
        try:
            hg_i, ag_i = int(hg), int(ag)
        except Exception:
            continue

        ftr = "H" if hg_i > ag_i else ("A" if ag_i > hg_i else "D")
        rows.append({
            "Date": dt_str,
            "HomeTeam": ht,
            "AwayTeam": at,
            "FTHG": hg_i,
            "FTAG": ag_i,
            "FTR": ftr,
            "B365H": 2.40,
            "B365D": 3.30,
            "B365A": 2.90,
        })

    if not rows:
        return pd.DataFrame(), league_name

    df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    df.attrs["source"] = f"TheSportsDB ({league_name})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, league_name
