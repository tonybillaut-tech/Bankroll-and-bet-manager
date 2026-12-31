import os
import pandas as pd
from algo_studio_loader import list_local_datasets, load_dataset_df
from csv_builder_bot import build_multi_source_csv
from data_quality_guard import audit_match_df

def _metrics_row(source_lbl: str, df: pd.DataFrame) -> dict:
    rep = audit_match_df(df, source_name=source_lbl)
    n = len(df) if isinstance(df, pd.DataFrame) else 0
    odds_pct = 0
    if isinstance(df, pd.DataFrame) and n > 0 and {"B365H", "B365D", "B365A"}.issubset(df.columns):
        oh = pd.to_numeric(df["B365H"], errors="coerce")
        od = pd.to_numeric(df["B365D"], errors="coerce")
        oa = pd.to_numeric(df["B365A"], errors="coerce")
        odds_pct = int(((oh > 1.01) & (od > 1.01) & (oa > 1.01)).mean() * 100)
    clubs = len(set(df["HomeTeam"].astype(str)).union(set(df["AwayTeam"].astype(str)))) if n > 0 and {"HomeTeam", "AwayTeam"}.issubset(df.columns) else 0
    return {
        "Source": source_lbl,
        "Matchs": n,
        "Clubs": clubs,
        "Cotes 1N2": f"{odds_pct}%",
        "Score Qualité": f"{rep['score']}/100",
        "Verdict": "✅ Valide" if rep["valid"] else f"❌ {', '.join(rep['reasons'][:2])}",
    }

def check_dataset_quality_benchmark(fr: bool) -> tuple:
    ds_list, _ = list_local_datasets()
    bot_item = next(((l, p) for l, p in ds_list if l.startswith(("🗄️", "☁️"))), None)
    if bot_item:
        df_bot = load_dataset_df(bot_item[1])
        lbl_bot = f"SmartStake ({bot_item[0].split(' ', 1)[-1]})"
    else:
        df_bot, lg_b = build_multi_source_csv("PSG", "Marseille", league_hint="Ligue 1")
        lbl_bot = f"SmartStake Bot ({lg_b})"

    ext_item = next(((l, p) for l, p in ds_list if l.startswith("📄")), None)
    if ext_item and os.path.exists(ext_item[1]):
        df_ext = load_dataset_df(ext_item[1])
        lbl_ext = f"CSV Externe ({ext_item[0].split(' ', 1)[-1]})"
    else:
        df_ext = pd.DataFrame([{"Date": "01/01/2026", "HomeTeam": f"Club{i}", "AwayTeam": f"Club{i+1}", "FTHG": i % 3, "FTAG": (i + 1) % 3} for i in range(25)])
        lbl_ext = "CSV Tiers Brut (sans cotes)"

    r_bot = _metrics_row(lbl_bot, df_bot)
    r_ext = _metrics_row(lbl_ext, df_ext)
    sc_bot = int(r_bot["Score Qualité"].split("/")[0])
    sc_ext = int(r_ext["Score Qualité"].split("/")[0])
    ok = sc_bot >= 65
    detail = f"{r_bot['Source']} : {r_bot['Score Qualité']} (cotes {r_bot['Cotes 1N2']}) vs {r_ext['Source']} : {r_ext['Score Qualité']} (cotes {r_ext['Cotes 1N2']})"
    return ("🔬 Qualité Datasets (Bot vs Tiers)" if fr else "🔬 Dataset Quality (Bot vs External)", ok, detail)
