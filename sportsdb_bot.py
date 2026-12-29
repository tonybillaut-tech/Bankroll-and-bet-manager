import requests
import pandas as pd
import streamlit as st
from openfootball_bot import fetch_openfootball_df
from sportsdb_lookup import SDB_BASE, HDRS, is_women_team, align_team_label, search_league_by_country, search_team_info

_TEAM_ALIASES = {
    "maccabi tel aviv": "Maccabi Tel Aviv",
    "maccabi haifa": "Maccabi Haifa",
    "hapoel beer sheva": "Hapoel Be'er Sheva",
    "hapoel be'er sheva": "Hapoel Be'er Sheva",
    "hapoel tel aviv": "Hapoel Tel Aviv",
    "beitar jerusalem": "Beitar Jerusalem",
    "bnei sakhnin": "Bnei Sakhnin",
    "maccabi netanya": "Maccabi Netanya",
    "hapoel haifa": "Hapoel Haifa",
    "chaves": "GD Chaves",
    "gd chaves": "GD Chaves",
    "torreense": "SCU Torreense",
    "scu torreense": "SCU Torreense",
    "academico viseu": "Academico Viseu",
    "pacos ferreira": "Pacos de Ferreira",
    "paços de ferreira": "Pacos de Ferreira",
    "feirense": "CD Feirense",
    "penafiel": "FC Penafiel",
    "mafra": "CD Mafra",
    "leixoes": "Leixoes SC",
    "leixões": "Leixoes SC",
    "oliveirense": "UD Oliveirense",
    "tondela": "CD Tondela",
    "maritimo": "CS Maritimo",
    "marítimo": "CS Maritimo",
    "vizela": "FC Vizela",
    "portimonense": "Portimonense SC",
    "felgueiras": "FC Felgueiras 1932",
    "alverca": "FC Alverca",
    "benfica b": "Benfica B",
    "porto b": "FC Porto B",
    "uniao de leiria": "UD Leiria",
    "união de leiria": "UD Leiria",
    "difaa hassani el jadidi": "Difaa El Jadida",
    "difaa el jadida": "Difaa El Jadida",
    "dhj": "Difaa El Jadida",
    "rsb berkane": "RS Berkane",
    "rs berkane": "RS Berkane",
    "renaissance berkane": "RS Berkane",
    "wydad temara": "Wydad Temara",
    "widad temara": "Wydad Temara",
    "wst": "Wydad Temara",
    "raja casablanca": "Raja Casablanca",
    "raja": "Raja Casablanca",
    "rca": "Raja Casablanca",
    "wydad casablanca": "Wydad AC",
    "wydad": "Wydad AC",
    "wac": "Wydad AC",
    "as far": "FAR Rabat",
    "far rabat": "FAR Rabat",
    "fus rabat": "FUS Rabat",
    "codm meknes": "CODM Meknes",
    "union touarga": "Union Touarga",
    "uts": "Union Touarga",
    "olympique safi": "Olympic Safi",
    "ocs": "Olympic Safi",
    "hassania agadir": "Hassania Agadir",
    "husa": "Hassania Agadir",
    "maghreb fes": "MAS Fes",
    "mas fes": "MAS Fes",
    "ittihad tanger": "IR Tanger",
    "irt": "IR Tanger",
    "brisbane roar": "Brisbane Roar",
    "perth glory": "Perth Glory",
    "sydney": "Sydney FC",
    "melbourne victory": "Melbourne Victory",
    "melbourne city": "Melbourne City",
    "adelaide": "Adelaide United",
    "adelaide united": "Adelaide United",
    "cc mariners": "Central Coast Mariners",
    "central coast mariners": "Central Coast Mariners",
    "western sydney": "Western Sydney Wanderers",
    "macarthur": "Macarthur FC",
    "auckland": "Auckland FC",
    "wellington phoenix": "Wellington Phoenix",
    "newcastle jets": "Newcastle Jets",
}

_LEAGUE_HINTS = {
    "israeli premier league": ("4422", "Israeli Premier League"),
    "israel": ("4422", "Israeli Premier League"),
    "israël": ("4422", "Israeli Premier League"),
    "ligat haal": ("4422", "Israeli Premier League"),
    "hapoel": ("4422", "Israeli Premier League"),
    "maccabi": ("4422", "Israeli Premier League"),
    "beitar": ("4422", "Israeli Premier League"),
    "liga portugal 2": ("4388", "Portuguese Segunda Liga"),
    "segunda liga": ("4388", "Portuguese Segunda Liga"),
    "portugal 2": ("4388", "Portuguese Segunda Liga"),
    "ligapro": ("4388", "Portuguese Segunda Liga"),
    "chaves": ("4388", "Portuguese Segunda Liga"),
    "torreense": ("4388", "Portuguese Segunda Liga"),
    "botola": ("4401", "Moroccan Botola Pro"),
    "moroccan": ("4401", "Moroccan Botola Pro"),
    "maroc": ("4401", "Moroccan Botola Pro"),
    "wydad": ("4401", "Moroccan Botola Pro"),
    "raja": ("4401", "Moroccan Botola Pro"),
    "temara": ("4401", "Moroccan Botola Pro"),
    "jadidi": ("4401", "Moroccan Botola Pro"),
    "jadida": ("4401", "Moroccan Botola Pro"),
    "berkane": ("4401", "Moroccan Botola Pro"),
    "a-league": ("4356", "Australian A-League"),
    "a league": ("4356", "Australian A-League"),
    "australie": ("4356", "Australian A-League"),
    "australia": ("4356", "Australian A-League"),
    "brisbane roar": ("4356", "Australian A-League"),
    "perth glory": ("4356", "Australian A-League"),
    "saudi": ("4668", "Saudi Pro League"),
    "arabie": ("4668", "Saudi Pro League"),
    "j-league": ("4633", "Japanese J1 League"),
    "japon": ("4633", "Japanese J1 League"),
    "k-league": ("4689", "South Korean K League 1"),
    "coree": ("4689", "South Korean K League 1"),
}

def _resolve_alias(team_name: str) -> str:
    clean = str(team_name or "").strip()
    return _TEAM_ALIASES.get(clean.lower(), clean)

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
    q_home, q_away = _resolve_alias(home_team), _resolve_alias(away_team)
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

    hint_low = f"{league_hint} {home_team} {away_team}".strip().lower()
    lid_c, lname_c = next((v for k, v in _LEAGUE_HINTS.items() if k in hint_low), (None, None))
    if not lid_c:
        lid_c, lname_c = search_league_by_country(league_hint)

    t1 = search_team_info(q_home) or (search_team_info(home_team) if q_home != home_team else None)
    t2 = search_team_info(q_away) or (search_team_info(away_team) if q_away != away_team else None)
    valid_tids = {str(tm["idTeam"]) for tm in (t1, t2) if isinstance(tm, dict) and tm.get("idTeam")}

    cand_lids = []
    for lid_try in (lid_c, (t1 or {}).get("idLeague"), (t2 or {}).get("idLeague")):
        if lid_try and str(lid_try) not in cand_lids:
            cand_lids.append(str(lid_try))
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

    if len(raw_events) < 15:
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

    df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    align_team_label(df, home_team, (t1 or {}).get("strTeam", q_home))
    align_team_label(df, away_team, (t2 or {}).get("strTeam", q_away))
    df.attrs["source"] = f"TheSportsDB ({league_name})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, league_name
