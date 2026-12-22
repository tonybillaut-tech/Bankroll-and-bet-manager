import os, io, requests
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st
from database import load_db, SUPABASE_URL, _sb_headers

def _get_fd_token() -> str:
    tok = os.environ.get("FD_TOKEN", "").strip()
    if tok:
        return tok
    try:
        return str(st.secrets.get("FD_TOKEN", "")).strip()
    except Exception:
        return ""

FD_TOKEN = _get_fd_token()
_BASE_FD = "".join(["ht", "tps:", "//", "www.football-data.co.uk"])
_BASE_API = "".join(["ht", "tps:", "//", "api.football-data.org/v4/competitions/"])

_HDRS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
    "Accept": "text/csv,text/plain,*/*",
    "Referer": _BASE_FD,
}
LIGUES = {
    "FL1": "F1", "FL2": "F2", "PL": "E0", "ELC": "E1", "EL1": "E2", "EL2": "E3", "ENL": "EC",
    "PD": "SP1", "SD": "SP2", "SA": "I1", "SB": "I2", "BL1": "D1", "BL2": "D2",
    "PPL": "P1", "DED": "N1", "BJL": "B1", "TSL": "T1", "SPL": "SC0", "SC1": "SC1", "GSL": "G1",
    "ASL": "NEW:ARG", "ABL": "NEW:AUT", "BSA": "NEW:BRA", "CSL": "NEW:CHN", "DSU": "NEW:DNK",
    "VEI": "NEW:FIN", "IRP": "NEW:IRL", "JJL": "NEW:JPN", "LMX": "NEW:MEX", "TIP": "NEW:NOR",
    "PEK": "NEW:POL", "RL1": "NEW:ROU", "ALL": "NEW:SWE", "SSL": "NEW:SWZ", "MLS": "NEW:USA",
    "CL": "CL", "WC": "WC"
}

def _saisons_auto():
    now = datetime.now()
    y = now.year % 100 if now.month >= 8 else (now.year - 1) % 100
    return (f"{y:02d}{y+1:02d}", f"{y-1:02d}{y:02d}")

def _prep_df(txt):
    df = pd.read_csv(io.StringIO(txt))
    ren = {"Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG", "Res": "FTR"}
    df = df.rename(columns={k: v for k, v in ren.items() if k in df.columns and v not in df.columns})
    if not {"HomeTeam", "AwayTeam", "FTR"}.issubset(df.columns):
        return pd.DataFrame()

    for target, cands in (
        ("B365H", ("PSCH", "AvgH", "B365H", "MaxH")),
        ("B365D", ("PSCD", "AvgD", "B365D", "MaxD")),
        ("B365A", ("PSCA", "AvgA", "B365A", "MaxA")),
    ):
        for src in cands:
            if src in df.columns:
                s_num = pd.to_numeric(df[src], errors="coerce")
                if target not in df.columns:
                    df[target] = s_num
                else:
                    df[target] = s_num.fillna(pd.to_numeric(df[target], errors="coerce"))

    req = [c for c in ("HomeTeam", "AwayTeam", "FTR", "B365H", "B365D", "B365A") if c in df.columns]
    df_clean = df.dropna(subset=req).copy()

    if "Date" in df_clean.columns:
        dt_parsed = pd.to_datetime(df_clean["Date"], dayfirst=True, errors="coerce")
        cutoff = datetime.now() - timedelta(days=550)
        df_recent = df_clean[dt_parsed.isna() | (dt_parsed >= cutoff)]
        if len(df_recent) >= 65:
            df_clean = df_recent

    return df_clean.tail(140).reset_index(drop=True)

def fetch_data(fd_code, csv_code):
    if str(csv_code).startswith("NEW:"):
        cc = csv_code.split(":", 1)[1]
        try:
            url_new = f"{_BASE_FD}/new/{cc}.csv"
            r = requests.get(url_new, headers=_HDRS, timeout=(8, 25))
            if r.status_code == 200:
                df = _prep_df(r.content.decode("utf-8", errors="replace"))
                if len(df) >= 65:
                    return df, True
        except Exception as e:
            print(f"  err NEW {cc}: {e}", flush=True)
    elif csv_code not in ("CL", "WC"):
        dfs = []
        for s in _saisons_auto():
            try:
                url_csv = f"{_BASE_FD}/mmz4281/{s}/{csv_code}.csv"
                r = requests.get(url_csv, headers=_HDRS, timeout=(8, 25))
                if r.status_code == 200:
                    d_s = _prep_df(r.content.decode("cp1252", errors="replace"))
                    if not d_s.empty:
                        dfs.append(d_s)
            except Exception as e:
                print(f"  err CSV {s}/{csv_code}: {e}", flush=True)
        if dfs:
            df_all = pd.concat(dfs[::-1], ignore_index=True).tail(140).reset_index(drop=True)
            if len(df_all) >= 65:
                return df_all, True

    if not FD_TOKEN:
        return pd.DataFrame(), False

    rows = []
    try:
        url_api = f"{_BASE_API}{fd_code}/matches?status=FINISHED"
        r = requests.get(url_api, headers={"X-Auth-Token": FD_TOKEN}, timeout=(8, 20))
        if r.status_code == 200:
            for m in r.json().get("matches", []):
                ft = m.get("score", {}).get("fullTime", {})
                hg, ag = ft.get("home"), ft.get("away")
                if hg is not None and ag is not None:
                    rows.append({
                        "Date": str(m.get("utcDate", ""))[:10],
                        "HomeTeam": m["homeTeam"].get("shortName") or m["homeTeam"]["name"],
                        "AwayTeam": m["awayTeam"].get("shortName") or m["awayTeam"]["name"],
                        "FTHG": int(hg),
                        "FTAG": int(ag),
                        "FTR": "H" if hg > ag else ("A" if ag > hg else "D"),
                    })
        else:
            print(f"  API {fd_code} HTTP {r.status_code}", flush=True)
    except Exception as e:
        print(f"  err API {fd_code}: {e}", flush=True)
    return pd.DataFrame(rows).tail(140).reset_index(drop=True), False

def push_sb(meta_dict):
    r = requests.post(
        f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id",
        headers=_sb_headers(),
        json={"user_id": "_v4_meta", "v4_meta": meta_dict},
        timeout=(8, 25),
    )
    print(f"Supabase HTTP {r.status_code}", flush=True)
    if r.status_code not in (200, 201, 204):
        raise RuntimeError(f"SB {r.status_code}: {r.text[:150]}")

