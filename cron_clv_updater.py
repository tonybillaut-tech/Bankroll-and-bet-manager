import os
import re
import requests
from database import load_db, save_db
from onglets.panier.calculs import now_paris, parse_kickoff_dt
from clv_bookmaker import _synth_close_odd, _SETTLED_MARKERS

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

_STEAM_THRESHOLD = -4.5
_CODE_TO_ODDS_API = {
    "FL1": "soccer_france_ligue_one", "FL2": "soccer_france_ligue_two", "PL": "soccer_epl",
    "ELC": "soccer_efl_champ", "EL1": "soccer_england_league1", "EL2": "soccer_england_league2",
    "PD": "soccer_spain_la_liga", "SD": "soccer_spain_segunda_division", "SA": "soccer_italy_serie_a",
    "I2": "soccer_italy_serie_b", "BL1": "soccer_germany_bundesliga", "BL2": "soccer_germany_bundesliga2",
    "PPL": "soccer_portugal_primeira_liga", "DED": "soccer_netherlands_eredivisie", "BJL": "soccer_belgium_first_div",
    "TSL": "soccer_turkey_super_league", "SPL": "soccer_spl", "GSL": "soccer_greece_super_league",
    "ASL": "soccer_argentina_primera_division", "ABL": "soccer_austria_bundesliga", "BSA": "soccer_brazil_campeonato",
    "DSU": "soccer_denmark_superliga", "VEI": "soccer_finland_veikkausliiga", "IRP": "soccer_ireland_premier_division",
    "JJL": "soccer_japan_j_league", "LMX": "soccer_mexico_ligamx", "TIP": "soccer_norway_eliteserien",
    "PEK": "soccer_poland_ekstraklasa", "ALL": "soccer_sweden_allsvenskan", "SSL": "soccer_switzerland_superleague",
    "MLS": "soccer_usa_mls", "CL": "soccer_uefa_champs_league", "WC": "soccer_fifa_world_cup",
}


def _fair_odd(c: float, c1: float, cn: float, c2: float) -> float:
    inv = (1.0 / c1) + (1.0 / cn) + (1.0 / c2)
    return (c * inv) if (c > 1.01 and 0.98 <= inv <= 1.25) else c


def _fetch_odds_api(sport_key: str, api_key: str) -> list[dict]:
    if not (sport_key and api_key):
        return []
    try:
        r = requests.get(
            f"https://the-odds-api.com{sport_key}/odds",
            params={"apiKey": api_key, "regions": "fr,eu", "markets": "h2h", "bookmakers": "betclic_fr,pinnacle", "oddsFormat": "decimal"},
            timeout=12,
        )
        if r.status_code != 200:
            return []
        events = []
        for ev in r.json():
            home, away = str(ev.get("home_team") or "").strip(), str(ev.get("away_team") or "").strip()
            parsed = {}
            for bm in (ev.get("bookmakers") or []):
                h2h = next((m for m in (bm.get("markets") or []) if m.get("key") == "h2h"), None)
                if not h2h:
                    continue
                c1 = cn = c2 = 0.0
                for o in (h2h.get("outcomes") or []):
                    nm, pr = str(o.get("name") or "").strip(), float(o.get("price") or 0.0)
                    if nm == home: c1 = pr
                    elif nm == away: c2 = pr
                    elif nm.lower() in ("draw", "nul", "x"): cn = pr
                if c1 > 1.01 and cn > 1.01 and c2 > 1.01:
                    parsed[bm.get("key")] = (c1, cn, c2)
            if parsed:
                events.append({"home": home, "away": away, "betclic": parsed.get("betclic_fr"), "pinnacle": parsed.get("pinnacle")})
        return events
    except Exception:
        return []


def _fetch_api_fb(date_iso: str, api_key: str) -> list[dict]:
    if not (date_iso and api_key):
        return []
    try:
        r = requests.get("https://api-sports.io", headers={"x-apisports-key": api_key}, params={"date": date_iso, "bet": 1}, timeout=15)
        if r.status_code != 200:
            return []
        events = []
        for it in (r.json().get("response") or []):
            t = it.get("teams") or {}
            home, away = str((t.get("home") or {}).get("name") or "").strip(), str((t.get("away") or {}).get("name") or "").strip()
            parsed = {}
            for bm in (it.get("bookmakers") or []):
                bname = str(bm.get("name") or "").lower()
                key = "betclic" if "betclic" in bname else ("pinnacle" if "pinnacle" in bname else "")
                mw = next((b for b in (bm.get("bets") or []) if b.get("id") == 1 or "winner" in str(b.get("name") or "").lower()), None)
                if not (key and mw):
                    continue
                c1 = cn = c2 = 0.0
                for v in (mw.get("values") or []):
                    val, odd = str(v.get("value") or "").strip().lower(), float(v.get("odd") or 0.0)
                    if val in ("home", "1"): c1 = odd
                    elif val in ("draw", "x", "nul"): cn = odd
                    elif val in ("away", "2"): c2 = odd
                if c1 > 1.01 and cn > 1.01 and c2 > 1.01:
                    parsed[key] = (c1, cn, c2)
            if parsed:
                events.append({"home": home, "away": away, **parsed})
        return events
    except Exception:
        return []


def run_clv_updater() -> tuple[bool, str]:
    db = load_db()
    if not isinstance(db, dict):
        return False, "Base Supabase inaccessible"

    now = now_paris()
    targets, sports, dates = [], set(), set()
    for uid, udata in db.items():
        if str(uid).startswith("_") or not isinstance(udata, dict):
            continue
        for p in (udata.get("paris") or []):
            if not isinstance(p, dict) or p.get("clv_locked") or any(k in str(p.get("Statut", "")) for k in _SETTLED_MARKERS):
                continue
            ko = parse_kickoff_dt(p, now)
            if ko and -15.0 <= (ko - now).total_seconds() / 60.0 <= 60.0:
                sk = _CODE_TO_ODDS_API.get(str(p.get("Code") or "").strip(), "")
                if sk: sports.add(sk)
                dates.add(ko.strftime("%Y-%m-%d"))
                targets.append((uid, p, ko, sk))

    if not targets:
        return True, "Aucun pari proche du coup d'envoi (0 crédit API consommé)"

    by_sport = {sk: _fetch_odds_api(sk, os.environ.get("ODDS_API_KEY", "").strip()) for sk in sports}
    fb_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    fb_pool = [ev for d in dates for ev in _fetch_api_fb(d, fb_key)] if (fb_key and any(not by_sport.get(sk) for _, _, _, sk in targets)) else []

    updated, logs = set(), []
    for uid, p, ko, sk in targets:
        m = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
        if " vs " not in m:
            continue
        eq_h, eq_a = [x.strip() for x in m.split(" vs ", 1)]
        if now >= ko:
            p["clv_locked"] = True
            updated.add(uid)

        ev = next((e for e in (by_sport.get(sk) or fb_pool) if _best_match(e["home"], [eq_h], 0.65) and _best_match(e["away"], [eq_a], 0.65)), None)
        if not ev:
            continue

        pr = str(p.get("Pronostic", ""))
        c_init = float(p.get("Cote_init") or p.get("Cote") or 0.0)
        pin_txt = ""

        if ev.get("betclic"):
            b1, bn, b2 = ev["betclic"]
            c_cl = _synth_close_odd(pr, b1, bn, b2)
            if c_cl > 1.01:
                c_init = c_init if c_init > 1.01 else c_cl
                p.update({"Cote_init": round(c_init, 2), "Cote_close": round(c_cl, 2), "clv_percent": round(((c_init / c_cl) - 1.0) * 100.0, 2), "clv_fair_percent": round(((c_init / _fair_odd(c_cl, b1, bn, b2)) - 1.0) * 100.0, 2)})
                updated.add(uid)

        if ev.get("pinnacle"):
            p1, pn, p2 = ev["pinnacle"]
            c_pin = _synth_close_odd(pr, p1, pn, p2)
            if c_pin > 1.01:
                c_init = c_init if c_init > 1.01 else c_pin
                c_pin_init = float(p.get("pinnacle_init_odd") or 0.0) or c_pin
                c_pin_fair = _fair_odd(c_pin, p1, pn, p2)
                clv_pin = round(((c_init / c_pin_fair) - 1.0) * 100.0, 2)
                steam = round(((c_pin / c_pin_init) - 1.0) * 100.0, 2)
                p.update({"Cote_init": round(c_init, 2), "pinnacle_init_odd": round(c_pin_init, 3), "pinnacle_close_odd": round(c_pin, 3), "pinnacle_fair_odd": round(c_pin_fair, 3), "pinnacle_clv_percent": clv_pin, "steam_move_pct": steam, "steam_move_alert": steam <= _STEAM_THRESHOLD})
                updated.add(uid)
                pin_txt = f" | PinFair {c_pin_fair:.2f} (CLV {clv_pin:+.1f}%{' ⚡STEAM' if steam <= _STEAM_THRESHOLD else ''})"

        if uid in updated:
            logs.append(f"{eq_h} vs {eq_a} ({pr}): {c_init:.2f} -> {p.get('Cote_close', c_init):.2f} (CLV {p.get('clv_percent', 0.0):+.1f}%){pin_txt}{' [LOCKED]' if p.get('clv_locked') else ''}")

    if updated:
        save_db({u: db[u] for u in updated})
    return True, (f"{len(logs)} mis à jour : " + " | ".join(logs)) if logs else "Verrouillage vérifié, aucune cote à actualiser"


if __name__ == "__main__":
    ok, msg = run_clv_updater()
    print(f"[SmartStake CLV] ok={ok} | {msg}")
