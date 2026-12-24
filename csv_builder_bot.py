import difflib, os, requests
import pandas as pd
import streamlit as st
from sportsdb_bot import _fetch_sdb_events, search_team_info, search_league_by_country

_AF_BASE = "https://" + "v3.football." + "api-sports.io"
_KNOWN_AF_LEAGUES = {
    "botola": (200, "Botola Pro (Maroc)"), "maroc": (200, "Botola Pro (Maroc)"),
    "algerie": (186, "Ligue 1 (Algérie)"), "tunisie": (202, "Ligue 1 (Tunisie)"),
    "egypte": (233, "Premier League (Égypte)"), "saudi": (307, "Pro League (Arabie)"),
    "arabie": (307, "Pro League (Arabie)"), "qatar": (305, "Stars League (Qatar)"),
    "emirats": (301, "Pro League (Émirats)"), "coree": (292, "K League 1 (Corée)"),
    "colombie": (239, "Primera A (Colombie)"), "chili": (265, "Primera División (Chili)"),
    "perou": (281, "Primera División (Pérou)"), "uruguay": (268, "Primera División (Uruguay)"),
    "croatie": (210, "HNL (Croatie)"), "serbie": (286, "Super Liga (Serbie)"),
}

def _get_af_key() -> str:
    for k in ("API_FOOTBALL_KEY", "APIFOOTBALL_KEY", "API_SPORTS_KEY"):
        val = os.environ.get(k, "").strip() or str(st.secrets.get(k, "") if hasattr(st, "secrets") else "").strip()
        if val:
            return val
    return ""

def _norm(txt: str) -> str:
    s = "".join(c for c in str(txt or "").lower().strip() if c.isalnum() or c == " ").strip()
    return s.replace("nn", "n").replace("tt", "t").replace("ll", "l")

def _align_names(df: pd.DataFrame, home_user: str, away_user: str):
    teams = sorted(set(df["HomeTeam"].dropna().astype(str)).union(set(df["AwayTeam"].dropna().astype(str))))
    for u_name in (home_user, away_user):
        if u_name and u_name not in teams:
            best_t, best_sc = max(((c, difflib.SequenceMatcher(None, _norm(u_name), _norm(c)).ratio()) for c in teams), key=lambda x: x[1], default=("", 0.0))
            if best_t and best_sc >= 0.38:
                df["HomeTeam"] = df["HomeTeam"].replace(best_t, u_name)
                df["AwayTeam"] = df["AwayTeam"].replace(best_t, u_name)

@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_apifootball_rows(home_team: str, away_team: str, league_hint: str, key_sig: str) -> tuple[list[dict], str, str]:
    api_key = _get_af_key()
    if not api_key:
        return [], "", "Clé API_FOOTBALL_KEY absente"
    hdrs, hint_n = {"x-apisports-key": api_key}, _norm(league_hint)
    lid, lname = next(((v[0], v[1]) for k, v in _KNOWN_AF_LEAGUES.items() if k in hint_n), (None, ""))

    if not lid:
        for q in (home_team, away_team):
            clean_q = q.replace("Al ", "").replace("FUS ", "").strip()
            try:
                r = requests.get(f"{_AF_BASE}/teams", headers=hdrs, params={"search": clean_q}, timeout=10).json()
                tid = ((r.get("response") or [{}])[0].get("team") or {}).get("id")
                if tid:
                    rl = requests.get(f"{_AF_BASE}/leagues", headers=hdrs, params={"team": tid}, timeout=10).json()
                    for it in (rl.get("response") or []):
                        if it.get("league", {}).get("type") == "League":
                            lid, lname = it["league"]["id"], it["league"]["name"]; break
                if lid: break
            except Exception:
                continue
    if not lid:
        return [], "", "Ligue introuvable sur API-Football"

    rows, last_err = [], ""
    for yr in (2025, 2024, 2023, 2022):
        try:
            p = requests.get(f"{_AF_BASE}/fixtures", headers=hdrs, params={"league": lid, "season": yr, "status": "FT"}, timeout=15).json()
            if p.get("errors"):
                e = p["errors"]
                last_err = str(next(iter(e.values())) if isinstance(e, dict) else e)[:80]
                continue
            for fx in (p.get("response") or []):
                hg, ag = (fx.get("goals") or {}).get("home"), (fx.get("goals") or {}).get("away")
                if hg is not None and ag is not None:
                    rows.append({"Date": str(fx["fixture"]["date"])[:10], "HomeTeam": fx["teams"]["home"]["name"].strip(), "AwayTeam": fx["teams"]["away"]["name"].strip(), "FTHG": int(hg), "FTAG": int(ag), "FTR": "H" if int(hg) > int(ag) else ("A" if int(ag) > int(hg) else "D")})
            if len(rows) >= 20: break
        except Exception as exc:
            last_err = str(exc)[:60]
    return rows, lname, last_err

@st.cache_data(ttl=1800, show_spinner=False)
def _build_cached(home_team: str, away_team: str, league_hint: str, key_sig: str) -> tuple[pd.DataFrame, str]:
    rows, srcs, af_rows, af_lg, af_err = [], [], *_fetch_apifootball_rows(home_team, away_team, league_hint, key_sig)
    if af_rows: rows.extend(af_rows); srcs.append("API-Football")

    t1, t2 = search_team_info(home_team), search_team_info(away_team)
    lid_c, lname_c = search_league_by_country(league_hint)
    lid = (t1 or {}).get("idLeague") or (t2 or {}).get("idLeague") or lid_c
    lg_lbl = af_lg or (t1 or {}).get("strLeague") or (t2 or {}).get("strLeague") or lname_c or "Multi-Sources"

    sdb = (_fetch_sdb_events("eventspastleague.php", "id", lid) if lid else []) + sum((_fetch_sdb_events("eventslast.php", "id", t["idTeam"]) for t in (t1, t2) if t and t.get("idTeam")), [])
    sdb_n = 0
    for ev in sdb:
        if isinstance(ev, dict) and str(ev.get("strSport", "Soccer")).lower() == "soccer" and ev.get("intHomeScore") is not None and ev.get("intAwayScore") is not None:
            hg, ag, dt_s = int(ev["intHomeScore"]), int(ev["intAwayScore"]), str(ev.get("dateEvent") or "")[:10]
            if len(dt_s) >= 8:
                rows.append({"Date": dt_s, "HomeTeam": str(ev["strHomeTeam"]).strip(), "AwayTeam": str(ev["strAwayTeam"]).strip(), "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})
                sdb_n += 1
    if sdb_n: srcs.append("TheSportsDB")
    if not rows: return pd.DataFrame(), f"AF: {af_err or '0 match'} | SDB: 0 match"

    df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    _align_names(df, home_team, away_team)
    df.attrs["source"], df.attrs["last_date"] = f"{' + '.join(srcs)} ({lg_lbl})", str(df["Date"].iloc[-1])
    return df, lg_lbl

def build_multi_source_csv(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    return _build_cached(home_team, away_team, league_hint, _get_af_key()[:8] or "nokey")
