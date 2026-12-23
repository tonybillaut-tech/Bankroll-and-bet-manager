import difflib
import requests
import pandas as pd
import streamlit as st
from openfootball_bot import fetch_openfootball_df

_SDB_BASE = "".join(["ht", "tps:", "//", "https://thesportsdb.com"])
_HDRS = {"User-Agent": "SmartStake-CSV-Bot/3.0"}

_LEAGUE_ALIASES = {
    "eau premier league": "UAE Pro League",
    "uae premier league": "UAE Pro League",
    "arabian gulf league": "UAE Pro League",
    "saudi pro league": "Saudi Professional League",
    "qatar stars league": "Qatari Stars League",
    "botola pro": "Moroccan Botola Pro",
}

def _norm(txt: str) -> str:
    s = "".join(c for c in str(txt or "").lower().strip() if c.isalnum() or c == " ").strip()
    return s.replace("nn", "n").replace("tt", "t").replace("ll", "l")

def _align_team_label(df: pd.DataFrame, user_team: str, official_name: str = "") -> str:
    if df.empty or not user_team:
        return user_team
    all_teams = sorted(set(df["HomeTeam"].dropna().astype(str)).union(set(df["AwayTeam"].dropna().astype(str))))
    if user_team in all_teams:
        return user_team
    if official_name and official_name in all_teams:
        df["HomeTeam"] = df["HomeTeam"].replace(official_name, user_team)
        df["AwayTeam"] = df["AwayTeam"].replace(official_name, user_team)
        return user_team
    target = _norm(user_team)
    best_t, best_sc = "", 0.0
    for cand in all_teams:
        sc = difflib.SequenceMatcher(None, target, _norm(cand)).ratio()
        if sc > best_sc:
            best_sc, best_t = sc, cand
    if best_t and best_sc >= 0.42:
        df["HomeTeam"] = df["HomeTeam"].replace(best_t, user_team)
        df["AwayTeam"] = df["AwayTeam"].replace(best_t, user_team)
    return user_team

def _clean_team_query(name: str) -> list[str]:
    raw = str(name or "").strip()
    if not raw:
        return []
    variants = [raw, raw.replace(" ", "")]
    for prefix in ("al ", "al-", "fc ", "sc ", "as ", "ac ", "club ", "sporting ", "athletic ", "real "):
        if raw.lower().startswith(prefix):
            sub = raw[len(prefix):].strip()
            variants.extend([sub, sub.replace(" ", "")])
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

@st.cache_data(ttl=86400, show_spinner=False)
def _all_soccer_leagues() -> list[dict]:
    try:
        r = requests.get(f"{_SDB_BASE}/all_leagues.php", headers=_HDRS, timeout=12)
        if r.status_code == 200:
            return [lg for lg in ((r.json() or {}).get("leagues") or []) if str(lg.get("strSport", "")).lower() == "soccer"]
    except Exception:
        pass
    return []

def search_league_id(league_hint: str) -> tuple[str, str]:
    clean_hint = str(league_hint or "").split("•")[0].replace("🌐", "").strip()
    if not clean_hint:
        return "", ""
    low = clean_hint.lower()
    for k_al, v_al in _LEAGUE_ALIASES.items():
        if k_al in low:
            clean_hint = v_al
            break
    target = _norm(clean_hint)
    best_id, best_name, best_sc = "", "", 0.0
    for lg in _all_soccer_leagues():
        names = [lg.get("strLeague", ""), lg.get("strLeagueAlternate", "")]
        sc = max(difflib.SequenceMatcher(None, target, _norm(n)).ratio() for n in names if n)
        if sc > best_sc:
            best_sc, best_id, best_name = sc, str(lg.get("idLeague") or ""), str(lg.get("strLeague") or "")
    return (best_id, best_name) if best_sc >= 0.55 else ("", "")

@st.cache_data(ttl=3600, show_spinner=False)
def search_team_info(team_name: str) -> dict | None:
    best_team, best_score = None, 0.0
    target = _norm(team_name)
    if not target:
        return None
    for q in _clean_team_query(team_name):
        try:
            r = requests.get(f"{_SDB_BASE}/searchteams.php", params={"t": q}, headers=_HDRS, timeout=10)
            if r.status_code != 200:
                continue
            for t in ((r.json() or {}).get("teams") or []):
                if str(t.get("strSport", "")).lower() != "soccer":
                    continue
                cand_names = [t.get("strTeam", ""), t.get("strAlternate", ""), t.get("strTeamShort", "")]
                score = max(difflib.SequenceMatcher(None, target, _norm(cn)).ratio() for cn in cand_names if cn)
                if score > best_score:
                    best_score, best_team = score, t
            if best_score >= 0.72:
                break
        except Exception:
            continue
    return best_team if best_score >= 0.42 else None

@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_sdb_events(endpoint: str, p_key: str, p_val: str) -> list[dict]:
    try:
        r = requests.get(f"{_SDB_BASE}/{endpoint}", params={p_key: str(p_val)}, headers=_HDRS, timeout=12)
        if r.status_code == 200:
            d = r.json() or {}
            return d.get("events") or d.get("results") or d.get("event") or []
    except Exception:
        pass
    return []

@st.cache_data(ttl=1800, show_spinner=False)
def auto_fetch_sportsdb_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    df_of, lg_of = fetch_openfootball_df(league_hint)
    if len(df_of) >= 5:
        _align_team_label(df_of, home_team)
        _align_team_label(df_of, away_team)
        df_of.attrs["source"] = f"OpenFootball ({lg_of})"
        df_of.attrs["last_date"] = str(df_of["Date"].iloc[-1])
        return df_of, lg_of

    t1, t2 = search_team_info(home_team), search_team_info(away_team)
    lid_hint, lname_hint = search_league_id(league_hint)
    league_id = (t1 or {}).get("idLeague") or (t2 or {}).get("idLeague") or lid_hint
    league_name = (t1 or {}).get("strLeague") or (t2 or {}).get("strLeague") or lname_hint or "TheSportsDB"

    raw_events = _fetch_sdb_events("eventspastleague.php", "id", league_id) if league_id else []
    for tm in (t1, t2):
        if tm and tm.get("idTeam"):
            raw_events.extend(_fetch_sdb_events("eventslast.php", "id", tm["idTeam"]))
    for q_ev in (home_team, away_team):
        if q_ev:
            raw_events.extend(_fetch_sdb_events("searchevents.php", "e", q_ev))

    rows, seen_ids = [], set()
    for ev in raw_events:
        if not isinstance(ev, dict) or str(ev.get("strSport", "Soccer")).lower() != "soccer":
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
        rows.append({
            "Date": dt_str, "HomeTeam": ht, "AwayTeam": at,
            "FTHG": hg_i, "FTAG": ag_i,
            "FTR": "H" if hg_i > ag_i else ("A" if ag_i > hg_i else "D"),
        })

    if not rows:
        return pd.DataFrame(), league_name

    df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    _align_team_label(df, home_team, (t1 or {}).get("strTeam", ""))
    _align_team_label(df, away_team, (t2 or {}).get("strTeam", ""))
    df.attrs["source"] = f"TheSportsDB ({league_name})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, league_name
