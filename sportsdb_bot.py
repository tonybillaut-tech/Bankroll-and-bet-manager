import difflib
import unicodedata
import requests
import pandas as pd
import streamlit as st
from openfootball_bot import fetch_openfootball_df

_SDB_BASE = "https://thesportsdb.com" + "/api/v1/json/3"
_HDRS = {"User-Agent": "SmartStake-CSV-Bot/3.4"}

_COUNTRY_ALIASES = {
    "eau": "United Arab Emirates",
    "uae": "United Arab Emirates",
    "emirats": "United Arab Emirates",
    "saudi": "Saudi Arabia",
    "arabie": "Saudi Arabia",
    "qatar": "Qatar",
    "maroc": "Morocco",
    "botola": "Morocco",
    "algerie": "Algeria",
    "tunisie": "Tunisia",
    "egypt": "Egypt",
    "egypte": "Egypt",
    "coree": "South Korea",
    "colombie": "Colombia",
    "chili": "Chile",
    "perou": "Peru",
    "uruguay": "Uruguay",
}

_WOMEN_MARKERS = ("women", "feminin", "feminine", "ladies", "wfc", "femenino")

def _norm(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return "".join(c for c in s.lower().strip() if c.isalnum() or c == " ").strip()

def _is_women_team(name: str) -> bool:
    low = _norm(name)
    return any(w in low.split() for w in _WOMEN_MARKERS)

def _sim_score(a: str, b: str) -> float:
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ratio = difflib.SequenceMatcher(None, na, nb).ratio()
    toks_a = {w for w in na.split() if len(w) >= 4 and w not in ("club", "sport", "sporting", "athletic", "united", "city", "real")}
    toks_b = {w for w in nb.split() if len(w) >= 4 and w not in ("club", "sport", "sporting", "athletic", "united", "city", "real")}
    if toks_a and toks_b and (toks_a & toks_b):
        ratio = max(ratio, 0.72)
    return ratio

def _align_team_label(df: pd.DataFrame, user_team: str, official_name: str = "") -> bool:
    if df.empty or not user_team:
        return False
    all_teams = sorted(set(df["HomeTeam"].dropna().astype(str)).union(set(df["AwayTeam"].dropna().astype(str))))
    if user_team in all_teams:
        return True
    if official_name and official_name in all_teams:
        df["HomeTeam"] = df["HomeTeam"].replace(official_name, user_team)
        df["AwayTeam"] = df["AwayTeam"].replace(official_name, user_team)
        return True
    best_t, best_sc = max(
        ((c, _sim_score(user_team, c)) for c in all_teams),
        key=lambda x: x[1],
        default=("", 0.0),
    )
    if best_t and best_sc >= 0.62:
        df["HomeTeam"] = df["HomeTeam"].replace(best_t, user_team)
        df["AwayTeam"] = df["AwayTeam"].replace(best_t, user_team)
        return True
    return False

def _clean_team_query(name: str) -> list[str]:
    raw = str(name or "").strip()
    if not raw:
        return []
    variants = [raw, raw.replace(" ", "")]
    for prefix in ("al ", "al-", "fc ", "sc ", "as ", "ac ", "club ", "sporting ", "athletic ", "real ", "fus "):
        if raw.lower().startswith(prefix):
            sub = raw[len(prefix):].strip()
            variants.extend([sub, sub.replace(" ", "")])
    parts = [p for p in raw.split() if len(p) >= 4]
    if parts:
        variants.append(parts[-1])
    seen, out = set(), []
    for v in variants:
        if v.lower() and v.lower() not in seen:
            seen.add(v.lower())
            out.append(v)
    return out

@st.cache_data(ttl=86400, show_spinner=False)
def search_league_by_country(league_hint: str) -> tuple[str, str]:
    low = _norm(league_hint)
    country = next((c for k, c in _COUNTRY_ALIASES.items() if k in low), "")
    if not country:
        return "", ""
    try:
        r = requests.get(f"{_SDB_BASE}/search_all_leagues.php", params={"c": country, "s": "Soccer"}, headers=_HDRS, timeout=12)
        if r.status_code == 200:
            lgs = (r.json() or {}).get("countries") or (r.json() or {}).get("countrys") or []
            if lgs:
                for lg in lgs:
                    lname = str(lg.get("strLeague") or "")
                    if any(w in _norm(lname) for w in low.split() if len(w) >= 4):
                        return str(lg.get("idLeague") or ""), lname
                return str(lgs[0].get("idLeague") or ""), str(lgs[0].get("strLeague") or "")
    except Exception:
        pass
    return "", ""

@st.cache_data(ttl=3600, show_spinner=False)
def search_team_info(team_name: str) -> dict | None:
    best_team, best_score = None, 0.0
    if not _norm(team_name):
        return None
    want_women = _is_women_team(team_name)
    for q in _clean_team_query(team_name):
        try:
            r = requests.get(f"{_SDB_BASE}/searchteams.php", params={"t": q}, headers=_HDRS, timeout=10)
            if r.status_code != 200:
                continue
            for t in ((r.json() or {}).get("teams") or []):
                if str(t.get("strSport", "")).lower() != "soccer":
                    continue
                t_name = str(t.get("strTeam") or "")
                if _is_women_team(t_name) != want_women:
                    continue
                alts = [x.strip() for x in re_split_alts(t.get("strAlternate", "")) if x.strip()]
                cand_names = [t_name, t.get("strTeamShort", "")] + alts
                score = max((_sim_score(team_name, cn) for cn in cand_names if cn), default=0.0)
                if score > best_score:
                    best_score, best_team = score, t
            if best_score >= 0.80:
                break
        except Exception:
            continue
    return best_team if best_score >= 0.62 else None

def re_split_alts(val: str) -> list[str]:
    s = str(val or "")
    for sep in (";", "|", "/"):
        s = s.replace(sep, ",")
    return s.split(",")

@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_sdb_events(endpoint: str, **params) -> list[dict]:
    try:
        r = requests.get(f"{_SDB_BASE}/{endpoint}", params={k: str(v) for k, v in params.items()}, headers=_HDRS, timeout=12)
        if r.status_code == 200:
            d = r.json() or {}
            return d.get("events") or d.get("results") or d.get("event") or []
    except Exception:
        pass
    return []

@st.cache_data(ttl=1800, show_spinner=False)
def auto_fetch_sportsdb_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    try:
        df_of, lg_of = fetch_openfootball_df(league_hint)
        if isinstance(df_of, pd.DataFrame) and len(df_of) >= 5:
            df_of = df_of.copy()
            ok_h = _align_team_label(df_of, home_team)
            ok_a = _align_team_label(df_of, away_team)
            if ok_h and ok_a:
                df_of.attrs["source"] = f"OpenFootball ({lg_of})"
                df_of.attrs["last_date"] = str(df_of["Date"].iloc[-1])
                return df_of, lg_of
    except Exception:
        pass

    lid_c, lname_c = search_league_by_country(league_hint)
    t1, t2 = search_team_info(home_team), search_team_info(away_team)
    valid_tids = {str(tm["idTeam"]) for tm in (t1, t2) if isinstance(tm, dict) and tm.get("idTeam")}

    cand_lids = []
    for lid_try in ((t1 or {}).get("idLeague"), (t2 or {}).get("idLeague"), lid_c):
        if lid_try and str(lid_try) not in cand_lids:
            cand_lids.append(str(lid_try))
    league_name = (t1 or {}).get("strLeague") or (t2 or {}).get("strLeague") or lname_c or "TheSportsDB"

    raw_events = []
    for lid in cand_lids:
        raw_events.extend(_fetch_sdb_events("eventspastleague.php", id=lid))
        for sz in ("2026-2027", "2025-2026", "2024-2025", "2026", "2025", "2024"):
            raw_events.extend(_fetch_sdb_events("eventsseason.php", id=lid, s=sz))
            if len(raw_events) >= 30:
                break

    for tm in (t1, t2):
        if tm and tm.get("idTeam"):
            raw_events.extend(_fetch_sdb_events("eventslast.php", id=tm["idTeam"]))

    if len(raw_events) < 20:
        for q_ev in (home_team, away_team):
            if not q_ev:
                continue
            for ev in _fetch_sdb_events("searchevents.php", e=q_ev):
                if valid_tids and str(ev.get("idHomeTeam") or "") not in valid_tids and str(ev.get("idAwayTeam") or "") not in valid_tids:
                    continue
                raw_events.append(ev)

    rows, seen_ids = [], set()
    want_women = _is_women_team(home_team) or _is_women_team(away_team)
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
        if (_is_women_team(ht) or _is_women_team(at)) != want_women:
            continue
        dt_str = str(ev.get("dateEvent") or "")[:10]
        if hg is None or ag is None or not ht or not at or len(dt_str) < 8:
            continue
        try:
            hg_i, ag_i = int(hg), int(ag)
        except Exception:
            continue
        rows.append({
            "Date": dt_str,
            "HomeTeam": ht,
            "AwayTeam": at,
            "FTHG": hg_i,
            "FTAG": ag_i,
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

