from datetime import datetime
import streamlit as st
import pandas as pd
import requests, io
from moteur import fetch_matches
from bt_sim import simuler_duel_rapide, entrainer_csv

LIGUES_EU = (
    "🇫🇷 Ligue 1", "🇫🇷 Ligue 2", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League One",
    "🇪🇸 La Liga", "🇪🇸 Segunda División", "🇮🇹 Serie A", "🇮🇹 Serie B", "🇩🇪 Bundesliga",
    "🇩🇪 2. Bundesliga", "🇵🇹 Primeira Liga", "🇳🇱 Eredivisie", "🇧🇪 Jupiler Pro League",
    "🇹🇷 Süper Lig", "🏴󠁧󠁢󠁳󠁣󠁴󠁿 Scottish Premiership", "🇬🇷 Super League"
)
_HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36", "Accept": "text/csv,text/plain,*/*", "Referer": "https://football-data.co.uk"}

def _saisons_auto():
    now = datetime.now()
    y = now.year % 100 if now.month >= 8 else (now.year - 1) % 100
    return (f"{y:02d}{y+1:02d}", f"{y-1:02d}{y:02d}")

def _prep_odds_df(txt: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(txt))
    ren = {"Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG", "Res": "FTR", "PSCH": "B365H", "PSCD": "B365D", "PSCA": "B365A", "AvgH": "B365H", "AvgD": "B365D", "AvgA": "B365A", "MaxH": "B365H", "MaxD": "B365D", "MaxA": "B365A"}
    df = df.rename(columns={k: v for k, v in ren.items() if k in df.columns and v not in df.columns})
    req = [c for c in ("HomeTeam", "AwayTeam", "FTR", "B365H", "B365D", "B365A") if c in df.columns]
    return df.dropna(subset=req).tail(380).reset_index(drop=True) if {"HomeTeam", "AwayTeam", "FTR"}.issubset(df.columns) else pd.DataFrame()

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_odds_df(codes):
    fd_code, csv_code = codes
    if str(csv_code).startswith("NEW:"):
        cc = csv_code.split(":", 1)[1]
        try:
            r = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/new/", cc, ".csv"]), headers=_HDRS, timeout=10)
            if r.status_code == 200:
                df = _prep_odds_df(r.content.decode("utf-8", errors="replace"))
                if len(df) >= 30: return df
        except Exception: pass
    elif csv_code not in ("CL", "WC"):
        dfs = []
        for s in _saisons_auto():
            try:
                r = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/mmz4281/", s, "/", csv_code, ".csv"]), headers=_HDRS, timeout=10)
                if r.status_code == 200:
                    d_s = _prep_odds_df(r.content.decode("cp1252", errors="replace"))
                    if not d_s.empty: dfs.append(d_s)
            except Exception: pass
        if dfs:
            df_all = pd.concat(dfs[::-1], ignore_index=True).tail(380).reset_index(drop=True)
            if len(df_all) >= 30: return df_all
    df, _ = fetch_matches(codes)
    return df.reset_index(drop=True)
            
