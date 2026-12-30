import requests
import pandas as pd
import streamlit as st
from openfootball_bot import fetch_openfootball_df
from sportsdb_catalog import resolve_alias, rank_league_hints
from sportsdb_lookup import SDB_BASE, HDRS, is_women_team, align_team_label, search_league_by_country, search_team_info

@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_sdb_events(endpoint: str, **params) -> list[dict]:
    try:
        r = requests.get(f"{SDB_BASE}/{endpoint}", params={k: str(v) for k, v in params.items()}, headers=HDRS, timeout=12)
        if r.status_code == 200:
            d = r.json() or {}
            return d.get("events") or d.get("results") or d.get("event") or []
    except Exception:
        pass
    return []

@st.cache_data(ttl=1800, show_spinner=False)
def auto_fetch_sportsdb_df(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    q_home, q_away = resolve_alias(home_team), resolve_alias(away_team)

    # 1. Tentative OpenFootball
    try:
        df_of, lg_of = fetch_openfootball_df(league_hint)
        if isinstance(df_of, pd.DataFrame) and len(df_of) >= 5:
            df_of = df_of.copy()
            if align_team_label(df_of, home_team, q_home) and align_team_label(df_of, away_team, q_away):
                df_of.attrs["source"] = f"OpenFootball ({lg_of})"
                df_of.attrs["last_date"] = str(df_of["Date"].iloc[-1])
                return df_of, lg_of
    except Exception:
        pass

    # 2. Classement des ligues candidates & recherche des équipes sur TheSportsDB
    hint_low = f"{league_hint} {home_team} {away_team}".strip().lower()
    ranked = rank_league_hints(hint_low)
    lid_c, lname_c = ranked[0] if ranked else search_league_by_country(league_hint)

    t1 = search_team_info(q_home) or (search_team_info(home_team) if q_home != home_team else None)
    t2 = search_team_info(q_away) or (search_team_info(away_team) if q_away != away_team else None)
    valid_tids = {str(tm["idTeam"]) for tm in (t1, t2) if isinstance(tm, dict) and tm.get("idTeam")}

    cand_lids = list(dict.fromkeys([str(x) for x in (lid_c, (t1 or {}).get("idLeague"), (t2 or {}).get("idLeague")) if x]))
    league_name = lname_c or (t1 or {}).get("strLeague") or (t2 or {}).get("strLeague") or "TheSportsDB"

    raw_events = []
    for lid in cand_lids[:2]:
        raw_events.extend(_fetch_sdb_events("eventspastleague.php", id=lid))
        for sz in ("2026-2027", "2025-2026", "2026", "2025"):
            raw_events.extend(_fetch_sdb_events("eventsseason.php", id=lid, s=sz))
            if len(raw_events) >= 80:
                break

    for tm in (t1, t2):
        if tm and tm.get("idTeam"):
            raw_events.extend(_fetch_sdb_events("eventslast.php", id=tm["idTeam"]))

    if len(raw_events) < 20:
        for q_ev in dict.fromkeys([q_home, home_team, q_away, away_team]):
            if not q_ev:
                continue
            for ev in _fetch_sdb_events("searchevents.php", e=q_ev):
                if valid_tids and str(ev.get("idHomeTeam") or "") not in valid_tids and str(ev.get("idAwayTeam") or "") not in valid_tids:
                    continue
                raw_events.append(ev)

    rows, seen_ids = [], set()
    want_women = is_women_team(home_team) or is_women_team(away_team)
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
        if (is_women_team(ht) or is_women_team(at)) != want_women:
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

    df_clean = (
        pd.DataFrame(rows)
        .drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"])
        .sort_values("Date")
        .reset_index(drop=True)
    )
    align_team_label(df_clean, home_team, (t1 or {}).get("strTeam", q_home))
    align_team_label(df_clean, away_team, (t2 or {}).get("strTeam", q_away))
    df_clean.attrs["source"] = f"TheSportsDB ({league_name})"
    df_clean.attrs["last_date"] = str(df_clean["Date"].iloc[-1])
    return df_clean, league_name
