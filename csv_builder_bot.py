import difflib, os
import requests
import pandas as pd
import streamlit as st
from sportsdb_bot import _fetch_sdb_events, search_team_info, search_league_by_country

_P_HTTPS = "ht" + "tps:" + "//"
_AF_BASE = _P_HTTPS + "v3" + "." + "football" + "." + "api-sports" + "." + "io"

# Correspondances directes API-Football pour les championnats hors Football-Data
_KNOWN_AF_LEAGUES = {
    "botola": (200, "Botola Pro (Maroc)"),
    "maroc": (200, "Botola Pro (Maroc)"),
    "algerie": (186, "Ligue 1 (Algérie)"),
    "tunisie": (202, "Ligue 1 (Tunisie)"),
    "egypte": (233, "Premier League (Égypte)"),
    "saudi": (307, "Pro League (Arabie Saoudite)"),
    "arabie": (307, "Pro League (Arabie Saoudite)"),
    "qatar": (305, "Stars League (Qatar)"),
    "emirats": (301, "Pro League (Émirats)"),
    "coree": (292, "K League 1 (Corée du Sud)"),
    "colombie": (239, "Primera A (Colombie)"),
    "chili": (265, "Primera División (Chili)"),
    "perou": (281, "Primera División (Pérou)"),
    "uruguay": (268, "Primera División (Uruguay)"),
    "croatie": (210, "HNL (Croatie)"),
    "serbie": (286, "Super Liga (Serbie)"),
    "republique tcheque": (345, "First League (Rép. Tchèque)"),
    "ukraine": (333, "Premier League (Ukraine)"),
    "hongrie": (271, "NB I (Hongrie)"),
}

def _get_af_key() -> str:
    k = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if k:
        return k
    try:
        return str(st.secrets.get("API_FOOTBALL_KEY", "")).strip()
    except Exception:
        return ""

def _norm(txt: str) -> str:
    s = "".join(c for c in str(txt or "").lower().strip() if c.isalnum() or c == " ").strip()
    return s.replace("nn", "n").replace("tt", "t").replace("ll", "l")

def _align_names(df: pd.DataFrame, home_user: str, away_user: str):
    teams = sorted(set(df["HomeTeam"].dropna().astype(str)).union(set(df["AwayTeam"].dropna().astype(str))))
    for u_name in (home_user, away_user):
        if not u_name or u_name in teams:
            continue
        best_t, best_sc = "", 0.0
        for cand in teams:
            sc = difflib.SequenceMatcher(None, _norm(u_name), _norm(cand)).ratio()
            if sc > best_sc:
                best_sc, best_t = sc, cand
        if best_t and best_sc >= 0.38:
            df["HomeTeam"] = df["HomeTeam"].replace(best_t, u_name)
            df["AwayTeam"] = df["AwayTeam"].replace(best_t, u_name)

@st.cache_data(ttl=3600, show_spinner=False)
def _fetch_apifootball_rows(
    home_team: str, away_team: str, league_hint: str, key_sig: str
) -> tuple[list[dict], str]:
    api_key = _get_af_key()
    if not api_key:
        return [], ""
    hdrs = {"x-apisports-key": api_key}
    league_id, avail_seasons, league_name = None, [], ""

    # 1. Résolution directe via league_hint (ex: "Maroc Botola Pro")
    hint_norm = _norm(league_hint)
    for kw, (lid_known, lname_known) in _KNOWN_AF_LEAGUES.items():
        if kw in hint_norm:
            league_id, league_name = lid_known, lname_known
            break

    # 2. Sinon recherche par mot-clé de ligue sur /leagues
    if not league_id and hint_norm:
        for w in [w for w in hint_norm.split() if len(w) >= 4]:
            try:
                r_l = requests.get(f"{_AF_BASE}/leagues", headers=hdrs, params={"search": w}, timeout=10)
                if r_l.status_code == 200:
                    for item in ((r_l.json() or {}).get("response") or []):
                        if item.get("league", {}).get("type") == "League":
                            league_id = item["league"]["id"]
                            league_name = item["league"]["name"]
                            avail_seasons = sorted(
                                [int(s["year"]) for s in (item.get("seasons") or []) if s.get("year")],
                                reverse=True,
                            )
                            break
                if league_id:
                    break
            except Exception:
                continue

    # 3. Sinon repli par recherche d'équipe
    if not league_id:
        for q_team in (home_team, away_team):
            clean_q = q_team.replace("Al ", "").replace("FUS ", "").replace("Banni", "Bani").strip()
            for q_try in (clean_q, clean_q.split()[-1] if clean_q.split() else ""):
                if len(q_try) < 3:
                    continue
                try:
                    r = requests.get(f"{_AF_BASE}/teams", headers=hdrs, params={"search": q_try}, timeout=10)
                    if r.status_code != 200:
                        continue
                    resp_t = (r.json() or {}).get("response") or []
                    if not resp_t:
                        continue
                    tid = resp_t[0]["team"]["id"]
                    r_lg = requests.get(f"{_AF_BASE}/leagues", headers=hdrs, params={"team": tid}, timeout=10)
                    if r_lg.status_code == 200:
                        for item in ((r_lg.json() or {}).get("response") or []):
                            if item.get("league", {}).get("type") == "League":
                                league_id = item["league"]["id"]
                                league_name = item["league"]["name"]
                                avail_seasons = sorted(
                                    [int(s["year"]) for s in (item.get("seasons") or []) if s.get("year")],
                                    reverse=True,
                                )
                                break
                    if league_id:
                        break
                except Exception:
                    continue
            if league_id:
                break

    if not league_id:
        return [], ""

    # Essaie les saisons disponibles puis 2024, 2023, 2022 (plan Free API-Football)
    cand_seasons = []
    for yr in (avail_seasons[:2] + [2024, 2023, 2022]):
        if yr not in cand_seasons:
            cand_seasons.append(yr)

    rows = []
    for yr in cand_seasons:
        try:
            r_fx = requests.get(
                f"{_AF_BASE}/fixtures",
                headers=hdrs,
                params={"league": league_id, "season": yr, "status": "FT"},
                timeout=15,
            )
            if r_fx.status_code != 200:
                continue
            payload = r_fx.json() or {}
            if payload.get("errors"):
                continue
            for fx in (payload.get("response") or []):
                goals = fx.get("goals") or {}
                hg, ag = goals.get("home"), goals.get("away")
                if hg is None or ag is None:
                    continue
                ht = str(fx["teams"]["home"]["name"]).strip()
                at = str(fx["teams"]["away"]["name"]).strip()
                dt_s = str(fx["fixture"]["date"])[:10]
                hg_i, ag_i = int(hg), int(ag)
                rows.append({
                    "Date": dt_s, "HomeTeam": ht, "AwayTeam": at,
                    "FTHG": hg_i, "FTAG": ag_i,
                    "FTR": "H" if hg_i > ag_i else ("A" if ag_i > hg_i else "D"),
                })
            if len(rows) >= 65:
                break
        except Exception:
            continue
    return rows, league_name

@st.cache_data(ttl=1800, show_spinner=False)
def _build_cached(home_team: str, away_team: str, league_hint: str, key_sig: str) -> tuple[pd.DataFrame, str]:
    all_rows, sources_used, lg_label = [], [], ""

    af_rows, af_lg = _fetch_apifootball_rows(home_team, away_team, league_hint, key_sig)
    if af_rows:
        all_rows.extend(af_rows)
        sources_used.append("API-Football")
        lg_label = af_lg

    t1, t2 = search_team_info(home_team), search_team_info(away_team)
    lid_c, lname_c = search_league_by_country(league_hint)
    lid = (t1 or {}).get("idLeague") or (t2 or {}).get("idLeague") or lid_c
    lg_label = lg_label or (t1 or {}).get("strLeague") or (t2 or {}).get("strLeague") or lname_c or "Multi-Sources"

    sdb_raw = _fetch_sdb_events("eventspastleague.php", "id", lid) if lid else []
    for tm in (t1, t2):
        if tm and tm.get("idTeam"):
            sdb_raw.extend(_fetch_sdb_events("eventslast.php", "id", tm["idTeam"]))
    for q_ev in (home_team, away_team):
        if q_ev:
            sdb_raw.extend(_fetch_sdb_events("searchevents.php", "e", q_ev))

    sdb_added = 0
    for ev in sdb_raw:
        if not isinstance(ev, dict) or str(ev.get("strSport", "Soccer")).lower() != "soccer":
            continue
        hg, ag = ev.get("intHomeScore"), ev.get("intAwayScore")
        ht, at = str(ev.get("strHomeTeam") or "").strip(), str(ev.get("strAwayTeam") or "").strip()
        dt_s = str(ev.get("dateEvent") or "")[:10]
        if hg is None or ag is None or not ht or not at or len(dt_s) < 8:
            continue
        try:
            hg_i, ag_i = int(hg), int(ag)
            all_rows.append({
                "Date": dt_s, "HomeTeam": ht, "AwayTeam": at,
                "FTHG": hg_i, "FTAG": ag_i,
                "FTR": "H" if hg_i > ag_i else ("A" if ag_i > hg_i else "D"),
            })
            sdb_added += 1
        except Exception:
            continue
    if sdb_added > 0:
        sources_used.append("TheSportsDB")

    if not all_rows:
        return pd.DataFrame(), lg_label

    df = pd.DataFrame(all_rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    _align_names(df, home_team, away_team)
    src_str = " + ".join(sources_used)
    df.attrs["source"] = f"{src_str} ({lg_label})"
    df.attrs["last_date"] = str(df["Date"].iloc[-1])
    return df, lg_label

def build_multi_source_csv(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    key_sig = _get_af_key()[:8] or "nokey"
    return _build_cached(home_team, away_team, league_hint, key_sig)

