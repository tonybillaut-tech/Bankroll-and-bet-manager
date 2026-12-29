import datetime
import pandas as pd

def audit_dataframe(df: pd.DataFrame, home_team: str, away_team: str, max_age_days: int = 90) -> tuple[bool, str]:
    """
    Exerce un 'esprit critique' sur les données récupérées.
    Retourne (True, "OK") si fiable, sinon (False, "Raison du rejet").
    """
    if not isinstance(df, pd.DataFrame) or len(df) < 5:
        return False, "Volume de matchs insuffisant (< 5)"

    required_cols = {"Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"}
    if not required_cols.issubset(df.columns):
        return False, "Colonnes manquantes"

    # 1. Vérification de la présence réelle des deux équipes
    all_teams = set(df["HomeTeam"].str.lower()).union(set(df["AwayTeam"].str.lower()))
    h_low, a_low = home_team.strip().lower(), away_team.strip().lower()
    
    home_found = any(h_low in t or t in h_low for t in all_teams)
    away_found = any(a_low in t or t in a_low for t in all_teams)
    
    if not (home_found and away_found):
        return False, f"Équipes introuvables dans cette ligue ({home_team} vs {away_team})"

    # 2. Vérification de la fraîcheur des données
    try:
        last_date = pd.to_datetime(df["Date"]).max()
        days_old = (pd.Timestamp.now() - last_date).days
        if days_old > max_age_days:
            return False, f"Données périmées (dernier match il y a {days_old} jours)"
    except Exception:
        return False, "Format de date invalide"

    return True, "OK"
