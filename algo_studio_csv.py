import random
import pandas as pd
from moteur import CHAMPIONNATS, fetch_matches

def normalize_custom_csv(df: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise ValueError("Le fichier CSV est vide.")
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    col_map = {
        "Domicile": "HomeTeam", "Home": "HomeTeam", "EquipeDom": "HomeTeam",
        "Exterieur": "AwayTeam", "Extérieur": "AwayTeam", "Away": "AwayTeam", "EquipeExt": "AwayTeam",
        "ButsDom": "FTHG", "HG": "FTHG", "ScoreDom": "FTHG",
        "ButsExt": "FTAG", "AG": "FTAG", "ScoreExt": "FTAG",
        "Resultat": "FTR", "Résultat": "FTR", "Res": "FTR",
        "Cote1": "B365H", "Odds1": "B365H", "AvgH": "B365H", "PSH": "B365H",
        "CoteN": "B365D", "CoteX": "B365D", "OddsX": "B365D", "AvgD": "B365D", "PSD": "B365D",
        "Cote2": "B365A", "Odds2": "B365A", "AvgA": "B365A", "PSA": "B365A",
    }
    for src, dst in col_map.items():
        if src in out.columns and dst not in out.columns:
            out[dst] = out[src]

    req = ["HomeTeam", "AwayTeam", "FTHG", "FTAG"]
    missing = [c for c in req if c not in out.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans le CSV : {', '.join(missing)}")

    out["FTHG"] = pd.to_numeric(out["FTHG"], errors="coerce")
    out["FTAG"] = pd.to_numeric(out["FTAG"], errors="coerce")
    out = out.dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).copy()
    if len(out) < 20:
        raise ValueError("Pas assez de matchs valides dans le CSV (minimum 20 requis).")

    if "FTR" not in out.columns:
        out["FTR"] = out.apply(
            lambda r: "H" if r["FTHG"] > r["FTAG"] else ("A" if r["FTAG"] > r["FTHG"] else "D"),
            axis=1,
        )
    if "Date" in out.columns:
        out["Date"] = pd.to_datetime(out["Date"], dayfirst=True, errors="coerce")
        out = out.sort_values("Date", na_position="last")
    return out.reset_index(drop=True)

def load_benchmark_leagues(n_leagues: int = 4) -> tuple[dict, str]:
    cup_words = ("champions", "europa", "conference", "coupe", "cup", "trophy")
    all_keys = [k for k in CHAMPIONNATS.keys() if not any(w in k.lower() for w in cup_words)]
    picked = random.sample(all_keys, k=min(n_leagues, len(all_keys)))
    bench_dfs = {}
    for k_l in picked:
        try:
            df_b, _ = fetch_matches(CHAMPIONNATS[k_l])
            if isinstance(df_b, pd.DataFrame) and len(df_b) >= 65:
                bench_dfs[k_l] = df_b
        except Exception:
            continue
    return bench_dfs, "🎲 " + " + ".join(bench_dfs.keys())

