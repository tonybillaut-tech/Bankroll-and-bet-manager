import unicodedata
import pandas as pd
from federation_bot import fetch_federation_official_df
from sportsdb_bot import auto_fetch_sportsdb_df
from wiki_league_bot import fetch_wiki_league_df

def _norm_key(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii")
    return "".join(ch for ch in s.lower() if ch.isalnum())

def _clean_match_df(df: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(df, pd.DataFrame) or df.empty:
        return pd.DataFrame()
    req = {"HomeTeam", "AwayTeam", "FTHG", "FTAG"}
    if not req.issubset(df.columns):
        return pd.DataFrame()

    out = df.copy()
    out["HomeTeam"] = out["HomeTeam"].astype(str).str.strip()
    out["AwayTeam"] = out["AwayTeam"].astype(str).str.strip()
    out = out[(out["HomeTeam"] != "") & (out["AwayTeam"] != "")]

    out["FTHG"] = pd.to_numeric(out["FTHG"], errors="coerce")
    out["FTAG"] = pd.to_numeric(out["FTAG"], errors="coerce")
    out = out.dropna(subset=["FTHG", "FTAG"]).copy()
    out["FTHG"] = out["FTHG"].astype(int)
    out["FTAG"] = out["FTAG"].astype(int)

    if "FTR" not in out.columns:
        out["FTR"] = "D"
    out.loc[out["FTHG"] > out["FTAG"], "FTR"] = "H"
    out.loc[out["FTHG"] < out["FTAG"], "FTR"] = "A"
    out.loc[out["FTHG"] == out["FTAG"], "FTR"] = "D"

    out["_k_h"] = out["HomeTeam"].map(_norm_key)
    out["_k_a"] = out["AwayTeam"].map(_norm_key)
    out = out[out["_k_h"] != out["_k_a"]]
    dedup_cols = ["Date", "_k_h", "_k_a"] if "Date" in out.columns else ["_k_h", "_k_a", "FTHG", "FTAG"]
    out = out.drop_duplicates(subset=dedup_cols, keep="last").drop(columns=["_k_h", "_k_a"])
    if "Date" in out.columns:
        out = out.sort_values("Date")
    return out.reset_index(drop=True)

def _has_both_teams(df: pd.DataFrame, home_team: str, away_team: str, min_games: int = 2) -> bool:
    if df.empty:
        return False
    kh, ka = _norm_key(home_team), _norm_key(away_team)
    all_teams = pd.concat([df["HomeTeam"], df["AwayTeam"]]).map(_norm_key)
    cnt_h = int(all_teams.apply(lambda t: bool(kh) and (kh in t or t in kh)).sum())
    cnt_a = int(all_teams.apply(lambda t: bool(ka) and (ka in t or t in ka)).sum())
    return cnt_h >= min_games and cnt_a >= min_games

def build_multi_source_csv(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    # 1. Priorité absolue : Calendriers officiels des fédérations / ligues (dates et scores réels)
    df_fed, lg_fed = pd.DataFrame(), ""
    try:
        raw_fed, lg_fed = fetch_federation_official_df(home_team, away_team, league_hint=league_hint)
        df_fed = _clean_match_df(raw_fed)
    except Exception as e:
        lg_fed = f"err Fed ({e})"

    if len(df_fed) >= 8 and _has_both_teams(df_fed, home_team, away_team):
        df_fed.attrs["source"] = f"Fédération ({lg_fed})"
        df_fed.attrs["last_date"] = str(df_fed["Date"].iloc[-1]) if "Date" in df_fed.columns else ""
        return df_fed, lg_fed

    # 2. OpenFootball & TheSportsDB (flux datés réels)
    df_sdb, lg_sdb = pd.DataFrame(), ""
    try:
        raw_sdb, lg_sdb = auto_fetch_sportsdb_df(home_team, away_team, league_hint=league_hint)
        df_sdb = _clean_match_df(raw_sdb)
    except Exception as e:
        lg_sdb = f"err SDB ({e})"

    sdb_ok = len(df_sdb) >= 5 and _has_both_teams(df_sdb, home_team, away_team)
    if sdb_ok and len(df_sdb) >= 40:
        return df_sdb, lg_sdb

    # 3. Repli ultime : grilles officielles Wikipédia
    df_wiki, lg_wiki = pd.DataFrame(), ""
    try:
        raw_wiki, lg_wiki = fetch_wiki_league_df(home_team, away_team, league_hint=league_hint)
        df_wiki = _clean_match_df(raw_wiki)
    except Exception as e:
        lg_wiki = f"err Wiki ({e})"

    wiki_ok = len(df_wiki) >= 5 and _has_both_teams(df_wiki, home_team, away_team)

    if sdb_ok and wiki_ok:
        merged = _clean_match_df(pd.concat([df_wiki, df_sdb], ignore_index=True))
        return merged, f"{lg_sdb} + {lg_wiki}"
    if sdb_ok:
        return df_sdb, lg_sdb
    if wiki_ok:
        return df_wiki, lg_wiki

    best_df = df_fed if len(df_fed) >= max(len(df_sdb), len(df_wiki)) else (df_sdb if len(df_sdb) >= len(df_wiki) else df_wiki)
    if len(best_df) >= 5:
        return best_df, (lg_fed or lg_sdb or lg_wiki)

    return pd.DataFrame(), f"Fédérations + OpenFootball + TheSportsDB + Wiki ({lg_fed or lg_sdb or lg_wiki}) : 0 match"
