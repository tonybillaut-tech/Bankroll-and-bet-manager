import random
import pandas as pd
from custom_algo import backtest_custom_algo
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

def load_benchmark_leagues(n_leagues: int = 4, exclude: list | None = None, fixed_keys: list | None = None) -> tuple[dict, str]:
    cup_words = ("champions", "europa", "conference", "coupe", "cup", "trophy")
    excl_set = set(exclude or [])
    if fixed_keys:
        picked = [k for k in fixed_keys if k in CHAMPIONNATS]
    else:
        pool = [k for k in CHAMPIONNATS.keys() if not any(w in k.lower() for w in cup_words) and k not in excl_set]
        if len(pool) < n_leagues:
            pool = [k for k in CHAMPIONNATS.keys() if not any(w in k.lower() for w in cup_words)]
        picked = random.sample(pool, k=min(n_leagues, len(pool)))

    bench_dfs = {}
    for k_l in picked:
        try:
            df_b, _ = fetch_matches(CHAMPIONNATS[k_l])
            if isinstance(df_b, pd.DataFrame) and len(df_b) >= 65:
                bench_dfs[k_l] = df_b
        except Exception:
            continue
    return bench_dfs, " + ".join(bench_dfs.keys())

def eval_sample_a(dfs_map: dict, genes: dict, label_a: str) -> dict:
    """Évalue un jeu de gènes sur l'Échantillon A (sans entraînement) au format compatible Avant/Après."""
    tot_p, tot_g, tot_m, tot_gain, tot_matches = 0, 0, 0.0, 0.0, 0
    curve = [20.0]
    is_single_csv = len(dfs_map or {}) == 1 and str(label_a).startswith("📄")
    for df in (dfs_map or {}).values():
        if not isinstance(df, pd.DataFrame) or len(df) < 30:
            continue
        clean = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).reset_index(drop=True)
        sub = clean if is_single_csv else clean.tail(120).reset_index(drop=True)
        tot_matches += max(1, len(sub) - 20)
        r = backtest_custom_algo(sub, genes)
        p = int(r.get("paris", 0))
        wr = float(r.get("wr", 0.0))
        roi = float(r.get("roi", 0.0))
        gain = float(r.get("gain", 0.0))
        tot_p += p
        tot_g += round(p * wr / 100.0)
        mise_est = (gain / (roi / 100.0)) if abs(roi) > 0.1 else float(p)
        tot_m += max(0.0, mise_est)
        tot_gain += gain
        curve.append(round(curve[-1] + gain, 2))

    wr_tot = round((tot_g / max(1, tot_p)) * 100.0, 1) if tot_p > 0 else 0.0
    roi_tot = round((tot_gain / tot_m) * 100.0, 1) if tot_m > 0 else 0.0
    cu_stats = {"paris": tot_p, "wr": wr_tot, "roi": roi_tot, "gain": round(tot_gain, 2), "curve": curve}
    return {
        "is_sample_a": True,
        "sample_label": label_a,
        "valid_matches": max(1, tot_matches),
        "custom": cu_stats,
        "tony1": {"paris": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0, "curve": []},
        "v4": {"paris": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0, "curve": []},
    }
