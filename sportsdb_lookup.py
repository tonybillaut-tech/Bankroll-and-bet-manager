import difflib
import unicodedata
import requests
import pandas as pd
import streamlit as st

SDB_BASE = "https://thesportsdb.com" + "/api/v1/json/3"
HDRS = {"User-Agent": "SmartStake-CSV-Bot/3.5"}

_COUNTRY_ALIASES = {
    "australie": "Australia", "australia": "Australia", "a league": "Australia",
    "galles": "Wales", "wales": "Wales", "cymru": "Wales",
    "eau": "United Arab Emirates", "uae": "United Arab Emirates", "emirats": "United Arab Emirates",
    "saudi": "Saudi Arabia", "arabie": "Saudi Arabia",
    "qatar": "Qatar", "maroc": "Morocco", "botola": "Morocco",
    "algerie": "Algeria", "tunisie": "Tunisia",
    "egypt": "Egypt", "egypte": "Egypt", "coree": "South Korea",
    "colombie": "Colombia", "chili": "Chile", "perou": "Peru", "uruguay": "Uruguay",
}

_KNOWN_LIDS = {
    "australie": ("4356", "Australian A-League"),
    "australia": ("4356", "Australian A-League"),
    "a league": ("4356", "Australian A-League"),
    "galles": ("4482", "Welsh Premier League"),
    "cymru": ("4482", "Welsh Premier League"),
    "saudi": ("4668", "Saudi Pro League"),
    "arabie": ("4668", "Saudi Pro League"),
    "emirats": ("4811", "UAE Pro League"),
    "eau": ("4811", "UAE Pro League"),
    "botola": ("4824", "Moroccan Botola Pro"),
    "maroc": ("4824", "Moroccan Botola Pro"),
}

_WOMEN_MARKERS = ("women", "feminin", "feminine", "ladies", "wfc", "femenino")

def norm_sdb(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return "".join(c for c in s.lower().strip() if c.isalnum() or c == " ").strip()

def is_women_team(name: str) -> bool:
    low = norm_sdb(name)
    return any(w in low.split() for w in _WOMEN_MARKERS)

def sim_score(a: str, b: str) -> float:
    na, nb = norm_sdb(a), norm_sdb(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ratio = difflib.SequenceMatcher(None, na, nb).ratio()
    stop = {"club", "sport", "sporting", "athletic", "united", "city", "real", "football", "melbourne", "sydney", "wanderers", "victory"}
    toks_a = {w for w in na.split() if len(w) >= 4 and w not in stop}
    toks_b = {w for w in nb.split() if len(w) >= 4 and w not in stop}
    if toks_a and toks_b and (toks_a & toks_b):
        ratio = max(ratio, 0.72)
    return ratio

def align_team_label(df: pd.DataFrame, user_team: str, official_name: str = "") -> bool:
    if df.empty or not user_team:
        return False
    all_teams = sorted(set(df["HomeTeam"].dropna().astype(str)).union(set(df["AwayTeam"].dropna().astype(str))))
    if user_team in all_teams:
        return True
    if official_name and official_name in all_teams:
        df["HomeTeam"] = df["HomeTeam"].replace(official_name, user_team)
        df["AwayTeam"] = df["AwayTeam"].replace(official_name, user_team)
        return True
    best_t, best_sc = max(((c, sim_score(user_team, c)) for c in all_teams), key=lambda x: x[1], default=("", 0.0))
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

def _split_alts(val: str) -> list[str]:
    s = str(val or "")
    for sep in (";", "|", "/"):
        s = s.replace(sep, ",")
    return s.split(",")

@st.cache_data(ttl=86400, show_spinner=False)
def search_league_by_country(league_hint: str) -> tuple[str, str]:
    low = norm_sdb(league_hint)
    for k, (lid_k, lname_k) in _KNOWN_LIDS.items():
        if k in low:
            return lid_k, lname_k
    country = next((c for k, c in _COUNTRY_ALIASES.items() if k in low), "")
    if not country:
        return "", ""
    try:
        r = requests.get(f"{SDB_BASE}/search_all_leagues.php", params={"c": country, "s": "Soccer"}, headers=HDRS, timeout=12)
        if r.status_code == 200:
            lgs = (r.json() or {}).get("countries") or (r.json() or {}).get("countrys") or []
            if lgs:
                for lg in lgs:
                    lname = str(lg.get("strLeague") or "")
                    if any(w in norm_sdb(lname) for w in low.split() if len(w) >= 4):
                        return str(lg.get("idLeague") or ""), lname
                return str(lgs[0].get("idLeague") or ""), str(lgs[0].get("strLeague") or "")
    except Exception:
        pass
    return "", ""

@st.cache_data(ttl=3600, show_spinner=False)
def search_team_info(team_name: str) -> dict | None:
    best_team, best_score = None, 0.0
    if not norm_sdb(team_name):
        return None
    want_women = is_women_team(team_name)
    for q in _clean_team_query(team_name):
        try:
            r = requests.get(f"{SDB_BASE}/searchteams.php", params={"t": q}, headers=HDRS, timeout=10)
            if r.status_code != 200:
                continue
            for t in ((r.json() or {}).get("teams") or []):
                if str(t.get("strSport", "")).lower() != "soccer":
                    continue
                t_name = str(t.get("strTeam") or "")
                if is_women_team(t_name) != want_women:
                    continue
                alts = [x.strip() for x in _split_alts(t.get("strAlternate", "")) if x.strip()]
                cand_names = [t_name, t.get("strTeamShort", "")] + alts
                score = max((sim_score(team_name, cn) for cn in cand_names if cn), default=0.0)
                if score > best_score:
                    best_score, best_team = score, t
            if best_score >= 0.80:
                break
        except Exception:
            continue
    return best_team if best_score >= 0.62 else None
