from datetime import datetime, timedelta
import difflib
import requests
import pandas as pd
from espn_leagues_catalog import _ESPN_LEAGUES
from federation_parse import norm_txt

_HDRS = {"User-Agent": "SmartStake-OfficialFeed/1.6"}

def _rank_candidate_leagues(blob: str) -> list[tuple[str, str]]:
    scored = []
    for kws, (slug, label) in _ESPN_LEAGUES:
        score = 0
        for kw in kws:
            nkw = norm_txt(kw)
            if nkw and nkw in blob:
                score += len(nkw) * (2 if " " in nkw else 1)
        if score > 0:
            scored.append((score, slug, label))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [(slug, label) for _, slug, label in scored]

def _find_team_ids(base_url: str, home_team: str, away_team: str) -> list[str]:
    try:
        r = requests.get(f"{base_url}/teams", params={"limit": 100}, headers=_HDRS, timeout=8)
        if r.status_code != 200:
            return []
        sports = (r.json() or {}).get("sports") or []
        leagues = (sports[0].get("leagues") or []) if sports else []
        teams = (leagues[0].get("teams") or []) if leagues else []
    except Exception:
        return []

    catalog = []
    for item in teams:
        t = item.get("team") or {}
        tid = str(t.get("id") or "").strip()
        names = [t.get("displayName"), t.get("shortDisplayName"), t.get("name"), t.get("location")]
        norm_names = [norm_txt(n) for n in names if n]
        if tid and norm_names:
            catalog.append((tid, norm_names))

    matched_ids = []
    for target in (home_team, away_team):
        nt = norm_txt(target)
        if not nt:
            continue
        best_id, best_sc = "", 0.0
        for tid, n_list in catalog:
            for cand in n_list:
                sc = 1.0 if (nt == cand or nt in cand or cand in nt) else difflib.SequenceMatcher(None, nt, cand).ratio()
                if sc > best_sc:
                    best_sc, best_id = sc, tid
        if best_id and best_sc >= 0.65 and best_id not in matched_ids:
            matched_ids.append(best_id)
    return matched_ids

def _parse_schedule_events(events: list, rows: list, seen: set) -> None:
    for ev in events:
        eid = str(ev.get("id") or "")
        if eid and eid in seen:
            continue
        comp = (ev.get("competitions") or [{}])[0]
        if not ((comp.get("status") or {}).get("type") or {}).get("completed"):
            continue
        dt_str = str(ev.get("date") or "")[:10]
        comps = comp.get("competitors") or []
        hc = next((c for c in comps if c.get("homeAway") == "home"), None)
        ac = next((c for c in comps if c.get("homeAway") == "away"), None)
        if not hc or not ac or len(dt_str) < 10:
            continue
        ht = str((hc.get("team") or {}).get("displayName") or (hc.get("team") or {}).get("shortDisplayName") or "").strip()
        at = str((ac.get("team") or {}).get("displayName") or (ac.get("team") or {}).get("shortDisplayName") or "").strip()
        sc_h, sc_a = hc.get("score"), ac.get("score")
        val_h = sc_h.get("value") if isinstance(sc_h, dict) else sc_h
        val_a = sc_a.get("value") if isinstance(sc_a, dict) else sc_a
        try:
            hg, ag = int(float(val_h)), int(float(val_a))
        except Exception:
            continue
        if ht and at:
            if eid:
                seen.add(eid)
            rows.append({"Date": dt_str, "HomeTeam": ht, "AwayTeam": at, "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})

def fetch_espn_league_df(league_hint: str, home_team: str, away_team: str) -> tuple[pd.DataFrame, str]:
    blob = norm_txt(f"{league_hint} {home_team} {away_team}")
    candidates = _rank_candidate_leagues(blob)
    if not candidates:
        return pd.DataFrame(), ""

    host = "site.api." + "espn.com"
    now = datetime.now()
    windows = [
        f"{(now - timedelta(days=45)).strftime('%Y%m%d')}-{now.strftime('%Y%m%d')}",
        f"{(now - timedelta(days=90)).strftime('%Y%m%d')}-{(now - timedelta(days=46)).strftime('%Y%m%d')}",
        f"{(now - timedelta(days=135)).strftime('%Y%m%d')}-{(now - timedelta(days=91)).strftime('%Y%m%d')}",
    ]

    for slug, label in candidates[:3]:
        base_url = f"https://{host}/apis/site/v2/sports/soccer/{slug}"
        rows, seen = [], set()

        for tid in _find_team_ids(base_url, home_team, away_team):
            try:
                rs = requests.get(f"{base_url}/teams/{tid}/schedule", headers=_HDRS, timeout=8)
                if rs.status_code == 200:
                    _parse_schedule_events((rs.json() or {}).get("events") or [], rows, seen)
            except Exception:
                continue

        if len(rows) < 20:
            for dt_range in windows:
                try:
                    rb = requests.get(f"{base_url}/scoreboard", params={"dates": dt_range, "limit": 200}, headers=_HDRS, timeout=9)
                    if rb.status_code == 200:
                        _parse_schedule_events((rb.json() or {}).get("events") or [], rows, seen)
                    if len(rows) >= 40:
                        break
                except Exception:
                    continue

        if len(rows) >= 8:
            df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
            return df, label

    return pd.DataFrame(), ""
