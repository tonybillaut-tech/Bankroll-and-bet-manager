from datetime import datetime, timezone
import random
import time
from auto_train_report import KEYS_10, LABELS_10
from cloud_io import LIGUES, fetch_data
from genesis_core import _build_eval_dataset
from sim_utils import reliable_score


def pick_nightly_ab_samples(
    all_codes: list, prev_sample_a: list, n_sample: int = 5
) -> tuple[set, list, int]:
    """Tire chaque nuit un échantillon A (5 ligues) et B (le reste) strictement disjoints."""
    cup_tags = ("CUP", "CL", "EL", "ECL", "CHAMPIONS", "EUROPA")
    clean_pool = [
        c for c in all_codes if not any(t in str(c).upper() for t in cup_tags)
    ]
    if len(clean_pool) < n_sample:
        clean_pool = list(all_codes)

    nightly_seed = int(datetime.now(timezone.utc).strftime("%Y%m%d%H"))
    rng = random.Random(nightly_seed)

    prev_set = set(prev_sample_a or [])
    fresh_pool = [c for c in clean_pool if c not in prev_set]
    if len(fresh_pool) < n_sample:
        fresh_pool = clean_pool

    sample_a = set(rng.sample(fresh_pool, k=min(n_sample, len(fresh_pool))))
    sample_b = [c for c in clean_pool if c not in sample_a]
    rng.shuffle(sample_b)

    return sample_a, sample_b, nightly_seed


def prefetch_sample_a(
    sample_a_codes: set,
) -> tuple[dict, dict, dict, dict]:
    """Pré-charge les données et datasets d'évaluation des 5 ligues étalons A."""
    prefetched, fetched_dfs, ref_datasets, ref_dfs = {}, {}, {}, {}

    for fd_a in sorted(sample_a_codes):
        df_a, real_a = fetch_data(fd_a, LIGUES[fd_a])
        prefetched[fd_a] = (df_a, real_a)
        if len(df_a) >= 65:
            fetched_dfs[fd_a] = df_a
            sub_ref = (
                df_a.dropna(subset=["HomeTeam", "AwayTeam", "FTR"])
                .tail(180)
                .reset_index(drop=True)
            )
            ref_datasets[fd_a] = _build_eval_dataset(sub_ref)
            ref_dfs[fd_a] = sub_ref
        if not real_a:
            time.sleep(6.1)

    return prefetched, fetched_dfs, ref_datasets, ref_dfs


def extract_locked_league_metrics(fd: str, old: dict) -> tuple[dict, int, tuple | None, tuple]:
    """Récupère les métriques en cache d'une ligue B verrouillée."""
    rois = {
        "v2": round(float(old.get("v2_roi", 0.0)), 1),
        "v3": round(float(old.get("v3_roi", 0.0)), 1),
        "v4": round(float(old.get("roi_bt", 0.0)), 1),
        "v5": round(float(old.get("darwin_roi", 0.0)), 1),
        "v6": round(float(old.get("quant_roi", 0.0)), 1),
        "v7": round(float(old.get("apex_roi", 0.0)), 1),
        "v8": round(float(old.get("oracle_roi", 0.0)), 1),
        "v9": round(float(old.get("genesis_roi", 0.0)), 1),
        "tv1": round(float(old.get("tony_v1_roi", 0.0)), 1),
        "tv2": round(float(old.get("tony_v2_roi", 0.0)), 1),
    }
    paris_keys = (
        "v2_paris", "v3_paris", "paris_bt", "darwin_paris", "quant_paris",
        "apex_paris", "oracle_paris", "genesis_paris", "tony_v1_paris", "tony_v2_paris",
    )
    paris = sum(int(old.get(pk, 0)) for pk in paris_keys)

    v7_champ = None
    if isinstance(old.get("apex_params"), dict) and int(old.get("apex_paris", 0)) >= 4:
        v7_champ = (reliable_score(rois["v7"], int(old.get("apex_paris", 0))), old["apex_params"])

    ts, tn = max([(rois[k], lbl) for lbl, k in LABELS_10])
    top_info = (ts, f"{fd} ({tn} {ts:+.1f}%)")

    return rois, paris, v7_champ, top_info
