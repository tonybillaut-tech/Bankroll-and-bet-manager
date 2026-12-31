import os
import re
import requests
from datetime import timedelta
from database import load_db, save_db
from onglets.panier.calculs import now_paris, parse_kickoff_dt
from clv_bookmaker import _synth_close_odd, _SETTLED_MARKERS

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

# Mapping des codes SmartStake vers les clés sport de The Odds API
_CODE_TO_ODDS_API = {
    "FL1": "soccer_france_ligue_one",
    "FL2": "soccer_france_ligue_two",
    "PL": "soccer_epl",
    "ELC": "soccer_efl_champ",
    "EL1": "soccer_england_league1",
    "EL2": "soccer_england_league2",
    "PD": "soccer_spain_la_liga",
    "SD": "soccer_spain_segunda_division",
    "SA": "soccer_italy_serie_a",
    "I2": "soccer_italy_serie_b",
    "BL1": "soccer_germany_bundesliga",
    "BL2": "soccer_germany_bundesliga2",
    "PPL": "soccer_portugal_primeira_liga",
    "DED": "soccer_netherlands_eredivisie",
    "BJL": "soccer_belgium_first_div",
    "TSL": "soccer_turkey_super_league",
    "SPL": "soccer_spl",
    "GSL": "soccer_greece_super_league",
    "ASL": "soccer_argentina_primera_division",
    "ABL": "soccer_austria_bundesliga",
    "BSA": "soccer_brazil_campeonato",
    "DSU": "soccer_denmark_superliga",
    "VEI": "soccer_finland_veikkausliiga",
    "IRP": "soccer_ireland_premier_division",
    "JJL": "soccer_japan_j_league",
    "LMX": "soccer_mexico_ligamx",
    "TIP": "soccer_norway_eliteserien",
    "PEK": "soccer_poland_ekstraklasa",
    "ALL": "soccer_sweden_allsvenskan",
    "SSL": "soccer_switzerland_superleague",
    "MLS": "soccer_usa_mls",
    "CL": "soccer_uefa_champs_league",
    "WC": "soccer_fifa_world_cup",
}


def _fetch_betclic_odds_api(sport_key: str, api_key: str) -> list[dict]:
    if not (sport_key and api_key):
        return []
    url = f"https://the-odds-api.com{sport_key}/odds"
    params = {
        "apiKey": api_key,
        "regions": "fr",
        "markets": "h2h",
        "bookmakers": "betclic_fr",
        "oddsFormat": "decimal",
    }
    try:
        r = requests.get(url, params=params, timeout=12)
        if r.status_code != 200:
            return []
        events = []
        for ev in r.json():
            home = str(ev.get("home_team") or "").strip()
            away = str(ev.get("away_team") or "").strip()
            bms = ev.get("bookmakers") or []
            if not bms:
                continue
            mkts = bms[0].get("markets") or []
            h2h = next((m for m in mkts if m.get("key") == "h2h"), None)
            if not h2h:
                continue
            c1 = cn = c2 = 0.0
            for out in h2h.get("outcomes") or []:
                name = str(out.get("name") or "").strip()
                price = float(out.get("price") or 0.0)
                if name == home:
                    c1 = price
                elif name == away:
                    c2 = price
                elif name.lower() in ("draw", "nul", "x"):
                    cn = price
            if c1 > 1.01 and cn > 1.01 and c2 > 1.01:
                events.append({"home": home, "away": away, "c1": c1, "cn": cn, "c2": c2})
        return events
    except Exception:
        return []


def _fetch_betclic_api_football(date_iso: str, api_key: str) -> list[dict]:
    if not (date_iso and api_key):
        return []
    headers = {"x-apisports-key": api_key}
    try:
        # Bookmaker ID 6 = Betclic sur API-Football (ou filtrage par nom "Betclic")
        r = requests.get(
            "https://api-sports.io",
            headers=headers,
            params={"date": date_iso, "bet": 1},  # bet=1 => Match Winner (1X2)
            timeout=15,
        )
        if r.status_code != 200:
            return []
        events = []
        for item in (r.json().get("response") or []):
            teams = item.get("teams") or {}
            home = str((teams.get("home") or {}).get("name") or "").strip()
            away = str((teams.get("away") or {}).get("name") or "").strip()
            bms = item.get("bookmakers") or []
            betclic = next((b for b in bms if "betclic" in str(b.get("name") or "").lower()), None)
            if not betclic:
                continue
            bets = betclic.get("bets") or []
            mw = next((b for b in bets if b.get("id") == 1 or "winner" in str(b.get("name") or "").lower()), None)
            if not mw:
                continue
            c1 = cn = c2 = 0.0
            for v in (mw.get("values") or []):
                val = str(v.get("value") or "").strip().lower()
                odd = float(v.get("odd") or 0.0)
                if val in ("home", "1"):
                    c1 = odd
                elif val in ("draw", "x", "nul"):
                    cn = odd
                elif val in ("away", "2"):
                    c2 = odd
            if c1 > 1.01 and cn > 1.01 and c2 > 1.01:
                events.append({"home": home, "away": away, "c1": c1, "cn": cn, "c2": c2})
        return events
    except Exception:
        return []


def run_clv_updater() -> tuple[bool, str]:
    db = load_db()
    if not isinstance(db, dict):
        return False, "Base Supabase inaccessible"

    now = now_paris()
    odds_api_key = os.environ.get("ODDS_API_KEY", "").strip()
    api_fb_key = os.environ.get("API_FOOTBALL_KEY", "").strip()

    # 1. Repérage des paris éligibles (0 appel API si aucun match imminent)
    targets = []
    sports_needed = set()
    dates_needed = set()

    for uid, udata in db.items():
        if str(uid).startswith("_") or not isinstance(udata, dict):
            continue
        for p in (udata.get("paris") or []):
            if not isinstance(p, dict) or p.get("clv_locked"):
                continue
            st_p = str(p.get("Statut", ""))
            if any(k in st_p for k in _SETTLED_MARKERS):
                continue

            ko_dt = parse_kickoff_dt(p, now)
            if ko_dt is None:
                continue

            delta_min = (ko_dt - now).total_seconds() / 60.0
            # Fenêtre : de -15 min (coup d'envoi tout juste passé) à +60 min avant le match
            if -15.0 <= delta_min <= 60.0:
                code = str(p.get("Code") or "").strip()
                sport_key = _CODE_TO_ODDS_API.get(code, "")
                if sport_key:
                    sports_needed.add(sport_key)
                dates_needed.add(ko_dt.strftime("%Y-%m-%d"))
                targets.append((uid, p, ko_dt, sport_key))

    if not targets:
        return True, "Aucun pari proche du coup d'envoi (0 crédit API consommé)"

    # 2. Chargement mutualisé des cotes Betclic FR
    events_by_sport = {sk: _fetch_betclic_odds_api(sk, odds_api_key) for sk in sports_needed}
    fallback_events = []
    if api_fb_key and any(not events_by_sport.get(sk) for _, _, _, sk in targets):
        for d_iso in dates_needed:
            fallback_events.extend(_fetch_betclic_api_football(d_iso, api_fb_key))

    # 3. Mise à jour du CLV et verrouillage au coup d'envoi
    updated_users = set()
    logs = []

    for uid, p, ko_dt, sport_key in targets:
        m_clean = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
        if " vs " not in m_clean:
            continue
        eq_h, eq_a = [x.strip() for x in m_clean.split(" vs ", 1)]

        pool = events_by_sport.get(sport_key) or fallback_events
        matched_ev = next(
            (ev for ev in pool if _best_match(ev["home"], [eq_h], 0.65) and _best_match(ev["away"], [eq_a], 0.65)),
            None,
        )

        # Verrouillage définitif si le coup d'envoi est passé
        if now >= ko_dt:
            p["clv_locked"] = True
            updated_users.add(uid)

        if not matched_ev:
            continue

        c1, cn, c2 = matched_ev["c1"], matched_ev["cn"], matched_ev["c2"]
        pr = str(p.get("Pronostic", ""))
        c_close = _synth_close_odd(pr, c1, cn, c2)

        if c_close > 1.01:
            c_init = float(p.get("Cote_init") or p.get("Cote") or c_close)
            clv = round(((c_init / c_close) - 1.0) * 100.0, 2)
            inv_sum = (1.0 / c1) + (1.0 / cn) + (1.0 / c2)
            c_fair = c_close * inv_sum if 0.98 <= inv_sum <= 1.25 else c_close
            clv_fair = round(((c_init / c_fair) - 1.0) * 100.0, 2)

            p["Cote_init"] = round(c_init, 2)
            p["Cote_close"] = round(c_close, 2)
            p["clv_percent"] = clv
            p["clv_fair_percent"] = clv_fair
            updated_users.add(uid)
            logs.append(f"{eq_h} vs {eq_a} ({pr}): {c_init:.2f} -> {c_close:.2f} (CLV {clv:+.1f}%{' [LOCKED]' if p.get('clv_locked') else ''})")

    if updated_users:
        save_db({u: db[u] for u in updated_users})

    return True, (f"{len(logs)} CLV mis à jour : " + " | ".join(logs)) if logs else "Verrouillage vérifié, aucune cote à actualiser"


if __name__ == "__main__":
    ok, msg = run_clv_updater()
    print(f"[SmartStake CLV] ok={ok} | {msg}")
