import pandas as pd
from sportsdb_bot import auto_fetch_sportsdb_df
from wiki_league_bot import fetch_wiki_league_df

def build_multi_source_csv(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    # 1. OpenFootball & TheSportsDB
    df_sdb, lg_sdb = auto_fetch_sportsdb_df(home_team, away_team, league_hint=league_hint)
    if isinstance(df_sdb, pd.DataFrame) and len(df_sdb) >= 5:
        return df_sdb, lg_sdb

    # 2. Repli autonome sur les grilles officielles Wikipedia (sans clé API)
    df_wiki, lg_wiki = fetch_wiki_league_df(home_team, away_team, league_hint=league_hint)
    if isinstance(df_wiki, pd.DataFrame) and len(df_wiki) >= 5:
        return df_wiki, lg_wiki

    return pd.DataFrame(), f"OpenFootball + TheSportsDB + Wiki ({lg_wiki or lg_sdb}) : 0 match"

