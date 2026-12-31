import pandas as pd
from algo_studio_loader import list_local_datasets, load_dataset_df
from cloud_io import LIGUES, fetch_data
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
    last_dt = str(df["Date"].iloc[-1]) if n > 0 and "Date" in df.columns else "—"
    return {
        "Source": source_lbl,
        "Matchs": n,
        "Clubs": clubs,
        "Dernier": last_dt,
        "Cotes 1N2": f"{odds_pct}%",
        "Score Qualité": f"{rep['score']}/100",
        "Verdict": "✅ Valide" if rep["valid"] else f"❌ {', '.join(rep['reasons'][:2])}",
    }

def check_dataset_quality_benchmark(fr: bool) -> tuple:
    ds_list, _ = list_local_datasets()
    bot_item = next(((l, p) for l, p in ds_list if l.startswith(("🗄️", "☁️"))), None)
    fd_code = "FL1"
    if bot_item:
        df_bot = load_dataset_df(bot_item[1])
        clean_lbl = bot_item[0].split(" ", 1)[-1]
        lbl_bot = f"SmartStake ({clean_lbl})"
        for c in LIGUES:
            if c in clean_lbl:
                fd_code = c
                break
    else:
        df_bot, lg_b = build_multi_source_csv("PSG", "Marseille", league_hint="Ligue 1")
        lbl_bot = f"SmartStake Bot ({lg_b})"

    try:
        df_at, is_real = fetch_data(fd_code, LIGUES.get(fd_code, "F1"))
        tag_at = "Live/CSV" if is_real else "Synthétique/Secours"
        lbl_at = f"Auto-Train {fd_code} ({tag_at})"
    except Exception as e:
        df_at = pd.DataFrame()
        lbl_at = f"Auto-Train {fd_code} (Err: {e})"

    r_bot = _metrics_row(lbl_bot, df_bot)
    r_at = _metrics_row(lbl_at, df_at)
    sc_bot = int(r_bot["Score Qualité"].split("/")[0])
    ok = sc_bot >= 65
    detail = f"{r_bot['Source']} : {r_bot['Score Qualité']} (cotes {r_bot['Cotes 1N2']}) vs {r_at['Source']} : {r_at['Score Qualité']} (cotes {r_at['Cotes 1N2']})"
    return ("🔬 Qualité Datasets (SmartStake vs Auto-Train)" if fr else "🔬 Dataset Quality (SmartStake vs Auto-Train)", ok, detail, [r_bot, r_at])
