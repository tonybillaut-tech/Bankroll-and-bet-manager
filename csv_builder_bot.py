import pandas as pd
from sportsdb_bot import auto_fetch_sportsdb_df

def build_multi_source_csv(home_team: str, away_team: str, league_hint: str = "") -> tuple[pd.DataFrame, str]:
    df, lg_lbl = auto_fetch_sportsdb_df(home_team, away_team, league_hint=league_hint)
    if isinstance(df, pd.DataFrame) and len(df) >= 5:
        return df, lg_lbl
    return pd.DataFrame(), f"OpenFootball + TheSportsDB ({lg_lbl}) : {len(df)} match"
    
