import difflib
import io
import unicodedata
import urllib3
from datetime import datetime
import pandas as pd
import streamlit as st
from database import HTTP_SESS
from data_quality_guard import audit_match_df
from persistent_df_cache import save_cached_df

urllib3.disable_warnings()
FD_TOKEN = str(st.secrets.get("FD_TOKEN", "")).strip()
_HDRS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
    "Accept": "text/csv,text/plain,*/*",
    "Referer": "".join(["ht", "tps:", "//", "football-data.co.uk"]),
}
_DEFAULT_TIER1_FD = {"FL1", "PL", "ELC", "PD", "SA", "BL1", "DED", "PPL", "BSA", "CL", "WC", "EC"}

@st.cache_data(ttl=86400, show_spinner=False)
def get_available_fd_competitions() -> dict[str, str]:
    """Découvre dynamiquement les compétitions accessibles avec le FD_TOKEN actif."""
    if not FD_TOKEN:
        return {}
    url = "".join(["ht", "tps:", "//", "api.football-data.org/v4/competitions"])
    try:
        r = HTTP_SESS.get(url, headers={"X-Auth-Token": FD_TOKEN}, timeout=10, verify=False)
        if r.status_code == 200:
            comps = r.json().get("competitions") or []
            return {
                str(c["code"]): f"{c.get('area', {}).get('name', '')} - {c.get('name', '')}".strip(" -")
                for c in comps
                if c.get("code") and c.get("plan") == "TIER_ONE"
            }
    except Exception:
        pass
    return {code: code for code in _DEFAULT_TIER1_FD}

def _saisons_auto() -> tuple[str, str]:
    now = datetime.now()
    y = now.year % 100 if now.month >= 8 else (now.year - 1) % 100
    return (f"{y:02d}{y+1:02d}", f"{y-1:02d}{y:02d}")

def _fix_txt(val) -> str:
    s = str(val or "").strip()
    if any(m in s for m in ("Ã", "Â", "â€")):
        for enc in ("cp1252", "latin-1"):
            try:
                fixed = s.encode(enc).decode("utf-8")
                if fixed != s:
                    return fixed
            except Exception:
                pass
    return s

def _norm_team_key(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii").lower()
    for p in ("fc ", "cf ", "ac ", "as ", "sc ", "us ", "rc ", "real ", "sporting ", "athletic ", "olympique "):
        if s.startswith(p):
            s = s[len(p):]
    return "".join(c for c in s if c.isalnum())

def _parse_csv_df(txt: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(txt))
    ren = {
        "Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG", "Res": "FTR",
        "PSCH": "B365H", "PSCD": "B365D", "PSCA": "B365A",
        "AvgH": "B365H", "AvgD": "B365D", "AvgA": "B365A",
        "MaxH": "B365H", "MaxD": "B365D", "MaxA": "B365A",
    }
    df = df.rename(columns={k: v for k, v in ren.items() if k in df.columns and v not in df.columns})
    if not {"HomeTeam", "AwayTeam", "FTR"}.issubset(df.columns):
        return pd.DataFrame()
    df = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).copy()
    df["HomeTeam"] = df["HomeTeam"].map(_fix_txt)
    df["AwayTeam"] = df["AwayTeam"].map(_fix_txt)
    return df.reset_index(drop=True)

def fetch_csv_tier(csv_code: str, home_team: str = "", away_team: str = "") -> pd.DataFrame:
    base_csv = "".join(["ht", "tps:", "//", "www.football-data.co.uk/"])
    df_out = pd.DataFrame()

    if str(csv_code).startswith("NEW:"):
        cc = csv_code.split(":", 1)[1]
        rc = HTTP_SESS.get(f"{base_csv}new/{cc}.csv", headers=_HDRS, timeout=12, verify=False)
        if rc.status_code == 200:
            df_out = _parse_csv_df(rc.content.decode("utf-8", errors="replace")).tail(380).reset_index(drop=True)
    elif csv_code and csv_code not in ("CL", "WC"):
        s_cur, s_prev = _saisons_auto()
        rc = HTTP_SESS.get(f"{base_csv}mmz4281/{s_cur}/{csv_code}.csv", headers=_HDRS, timeout=12, verify=False)
        df_cur = _parse_csv_df(rc.content.decode("cp1252", errors="replace")) if rc.status_code == 200 else pd.DataFrame()
        if len(df_cur) >= 120:
            df_out = df_cur.tail(380).reset_index(drop=True)
        else:
            rp = HTTP_SESS.get(f"{base_csv}mmz4281/{s_prev}/{csv_code}.csv", headers=_HDRS, timeout=12, verify=False)
            df_prev = _parse_csv_df(rp.content.decode("cp1252", errors="replace")) if rp.status_code == 200 else pd.DataFrame()
            dfs = [d for d in (df_prev, df_cur) if not d.empty]
            if dfs:
                df_out = pd.concat(dfs, ignore_index=True).tail(380).reset_index(drop=True)

    if df_out.empty:
        return pd.DataFrame()

    verdict = audit_match_df(df_out, home_team=home_team, away_team=away_team, source_name=f"CSV ({csv_code})")
    if not verdict["valid"]:
        return pd.DataFrame()

    df_out.attrs["source"] = f"Football-Data CSV ({csv_code}) — {verdict['summary']}"
    df_out.attrs["quality_score"] = verdict["score"]
    save_cached_df(df_out, f"LEAGUE_{csv_code}", "ALL", str(csv_code), f"CSV {csv_code}")
    return df_out

def fetch_fd_live(fd_code: str, home_team: str = "", away_team: str = "") -> tuple[pd.DataFrame, str]:
    if not FD_TOKEN:
        return pd.DataFrame(), "FD_TOKEN manquant"

    available = get_available_fd_competitions()
    if available and fd_code not in available:
        return pd.DataFrame(), f"Code {fd_code} hors plan API actif"

    base_fd = "".join(["ht", "tps:", "//", "api.football-data.org/v4/competitions/"])
    r = HTTP_SESS.get(f"{base_fd}{fd_code}/matches?status=FINISHED", headers={"X-Auth-Token": FD_TOKEN}, timeout=12, verify=False)
    if r.status_code != 200:
        return pd.DataFrame(), f"HTTP {r.status_code}"

    rows = []
    for m in r.json().get("matches", []):
        ft = m.get("score", {}).get("fullTime", {})
        if ft.get("home") is None or ft.get("away") is None:
            continue
        h, a = int(ft["home"]), int(ft["away"])
        dt_s = str(m.get("utcDate", ""))[:10]
        dt_fr = f"{dt_s[8:10]}/{dt_s[5:7]}/{dt_s[:4]}" if len(dt_s) == 10 else ""
        rows.append({
            "Date": dt_fr,
            "HomeTeam": _fix_txt(m["homeTeam"].get("shortName") or m["homeTeam"]["name"]),
            "AwayTeam": _fix_txt(m["awayTeam"].get("shortName") or m["awayTeam"]["name"]),
            "FTHG": h,
            "FTAG": a,
            "FTR": "H" if h > a else ("A" if a > h else "D"),
        })

    df_live = pd.DataFrame(rows)
    verdict = audit_match_df(df_live, home_team=home_team, away_team=away_team, source_name=f"FD-Live ({fd_code})")
    if not verdict["valid"]:
        return pd.DataFrame(), verdict["summary"]

    df_live.attrs["source"] = f"Football-Data Live ({fd_code}) — {verdict['summary']}"
    df_live.attrs["quality_score"] = verdict["score"]
    save_cached_df(df_live, f"LEAGUE_{fd_code}", "ALL", str(fd_code), f"Live {fd_code}")
    return df_live, ""

def attach_csv_odds(df_live: pd.DataFrame, df_csv: pd.DataFrame) -> pd.DataFrame:
    if df_csv.empty or not {"B365H", "B365D", "B365A"}.issubset(df_csv.columns):
        return df_live
    exact_map = {}
    norm_entries = []
    for _, r in df_csv.iterrows():
        kh, ka = _norm_team_key(r["HomeTeam"]), _norm_team_key(r["AwayTeam"])
        triple = (r["B365H"], r["B365D"], r["B365A"])
        exact_map[(kh, ka)] = triple
        norm_entries.append((kh, ka, triple))

    od = []
    for _, r in df_live.iterrows():
        kh, ka = _norm_team_key(r["HomeTeam"]), _norm_team_key(r["AwayTeam"])
        hit = exact_map.get((kh, ka))
        if hit is None:
            best_sc, best_tr = 0.0, (None, None, None)
            for ch, ca, tr in norm_entries:
                sc_h = difflib.SequenceMatcher(None, kh, ch).ratio()
                sc_a = difflib.SequenceMatcher(None, ka, ca).ratio()
                if sc_h >= 0.72 and sc_a >= 0.72 and (sc_h + sc_a) > best_sc:
                    best_sc, best_tr = (sc_h + sc_a), tr
            hit = best_tr
        od.append(hit)

    df_live["B365H"], df_live["B365D"], df_live["B365A"] = [x[0] for x in od], [x[1] for x in od], [x[2] for x in od]
    return df_live
