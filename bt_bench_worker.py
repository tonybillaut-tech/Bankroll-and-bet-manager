import streamlit as st
from moteur import CHAMPIONNATS
from bt_core import fetch_odds_df
from genesis_bench import run_ab_benchmark
from database import load_db, save_db

def _pad12(g):
    arr = [float(x) for x in g]
    if len(arr) == 11:
        arr.append(-0.05)
    return arr[:12]

def _compute_universal_profile(champions_map: dict):
    valid = [info for info in champions_map.values() if isinstance(info.get("genes"), (list, tuple)) and len(info["genes"]) in (11, 12)]
    if not valid:
        return None
    min_f = min(float(x.get("fit", 0.0)) for x in valid)
    weights = [max(0.05, float(x.get("fit", 0.0)) - min_f + 0.10) for x in valid]
    tot_w = sum(weights)
    padded_list = [_pad12(info["genes"]) for info in valid]
    univ_genes = [round(sum(w * g[i] for w, g in zip(weights, padded_list)) / tot_w, 4) for i in range(12)]
    avg_fit = round(sum(float(x.get("fit", 0.0)) for x in valid) / len(valid), 4)
    avg_roi = round(sum(float(x.get("roi", 0.0)) for x in valid) / len(valid), 1)
    return {"genes": univ_genes, "fit": avg_fit, "roi": avg_roi, "n_ligues": len(valid)}

def _save_champions_to_supabase(champions_map: dict, univ_profile: dict = None):
    fresh_db = load_db()
    meta = dict(fresh_db.get("_v4_meta", {}))
    migrants = [list(m) for m in meta.get("_v9_migrants", []) if isinstance(m, (list, tuple)) and len(m) in (11, 12)]

    ranked = sorted(champions_map.items(), key=lambda x: x[1]["fit"], reverse=True)
    for lig_name, info in ranked:
        if str(lig_name).startswith("📂"):
            meta_key = "CUSTOM_CSV"
        else:
            fd_val = CHAMPIONNATS.get(lig_name, lig_name)
            meta_key = next(iter(fd_val)) if isinstance(fd_val, (dict, list, tuple, set)) else str(fd_val)
        entry = dict(meta.get(meta_key, {}))
        entry["genesis_genes"] = [round(float(x), 4) for x in info["genes"]]
        entry["genesis_algo"] = info.get("algo", "abc_test")
        entry["genesis_fit"] = round(float(info.get("fit", 0.0)), 4)
        if "roi" in info:
            entry["genesis_roi"] = round(float(info["roi"]), 1)
        if "paris" in info:
            entry["genesis_paris"] = int(info["paris"])
        meta[meta_key] = entry

    if isinstance(univ_profile, dict) and len(univ_profile.get("genes", [])) in (11, 12):
        u_genes = [round(float(x), 4) for x in univ_profile["genes"]]
        for u_key in ("GLOBAL_UNIVERSAL", "CUSTOM_CSV"):
            u_entry = dict(meta.get(u_key, {}))
            u_entry["genesis_genes"] = u_genes
            u_entry["genesis_algo"] = "Global_38"
            u_entry["genesis_fit"] = float(univ_profile.get("fit", 0.0))
            u_entry["genesis_roi"] = float(univ_profile.get("roi", 0.0))
            meta[u_key] = u_entry

    top_new = [[round(float(x), 4) for x in info["genes"]] for _, info in ranked[:6]]
    merged = top_new + [m for m in migrants if m not in top_new]
    meta["_v9_migrants"] = merged[:10]

    save_db({"_v4_meta": meta})
    st.cache_data.clear()
    return len(ranked), len(meta["_v9_migrants"])

def _run_bench_bg_worker(job: dict, mode_scope: str, lig: str, cdf, n_pop: int, n_gen: int, meta: dict):
    try:
        migrants = [list(m) for m in meta.get("_v9_migrants", []) if isinstance(m, (list, tuple)) and len(m) in (11, 12)]
        if mode_scope == "single":
            job["pct"] = 5
            job["txt"] = f"⏳ Chargement des cotes ({lig})..."
            is_c = lig.startswith("📂")
            df_target = cdf.copy() if is_c else fetch_odds_df(CHAMPIONNATS[lig])
            if job.get("stop"):
                job["status"] = "stopped"
                return
            fd_val = CHAMPIONNATS.get(lig, lig)
            meta_key = "CUSTOM_CSV" if is_c else (next(iter(fd_val)) if isinstance(fd_val, (dict, list, tuple, set)) else str(fd_val))
            seed_g = meta.get(meta_key, meta.get("GLOBAL_UNIVERSAL", {})).get("genesis_genes")

            def _cb(*args):
                if job.get("stop"):
                    raise InterruptedError("stopped")
                if len(args) == 3:
                    algo_name, g, tot = args
                    base = 10 if "V9.0" in str(algo_name) else 40
                    job["pct"] = min(98, base + int((g / max(1, tot)) * 30))
                    job["txt"] = f"⏳ {algo_name} • Génération {g}/{tot} ({lig})..."
                elif len(args) == 2:
                    g, tot = args
                    job["pct"] = min(98, 70 + int((g / max(1, tot)) * 28))
                    job["txt"] = f"⏳ Genesis V3 • Génération {g}/{tot} ({lig})..."

            res = run_ab_benchmark(df_target, seed_genes=seed_g, migrant_pool=migrants, n_pop=n_pop, n_gen=n_gen, progress_cb=_cb)
            job["result"] = {"scope": "single", "lig": lig, "res": res}
        else:
            ligues_list = list(CHAMPIONNATS.items())
            tot_l = len(ligues_list)
            rows, sum_fit_c, sum_fit_a, sum_fit_3 = [], [], [], []
            sum_roi_c, sum_roi_a, sum_roi_3 = [], [], []
            champions = {}
            wins_c = wins_a = wins_3 = 0

            for idx, (l_name, l_code) in enumerate(ligues_list, 1):
                if job.get("stop"):
                    job["status"] = "stopped"
                    return
                job["pct"] = max(2, int(((idx - 1) / tot_l) * 96))
                job["txt"] = f"⏳ [{idx}/{tot_l}] Benchmark {l_name} ({len(migrants)} migrants)..."
                df_l = fetch_odds_df(l_code)
                if len(df_l) < 65:
                    continue
                fd_key = next(iter(l_code)) if isinstance(l_code, (dict, list, tuple, set)) else str(l_code)
                seed_g = meta.get(fd_key, meta.get(l_name, {})).get("genesis_genes")
                res = run_ab_benchmark(df_l, seed_genes=seed_g, migrant_pool=migrants, n_pop=n_pop, n_gen=n_gen)
                c_d = res["Classic (V9.0)"]
                a_d = res["Adaptive (V9.1)"]
                v3_d = res["Genesis V3 (DE+DC)"]

                contenders = [("V9.0", c_d), ("V9.1", a_d), ("V3", v3_d)]
                win_tag, win_obj = max(contenders, key=lambda x: x[1]["Fitness"])

                wins_c += int(win_tag == "V9.0")
                wins_a += int(win_tag == "V9.1")
                wins_3 += int(win_tag == "V3")

                sum_fit_c.append(c_d["Fitness"])
                sum_fit_a.append(a_d["Fitness"])
                sum_fit_3.append(v3_d["Fitness"])
                sum_roi_c.append(c_d["ROI (%)"])
                sum_roi_a.append(a_d["ROI (%)"])
                sum_roi_3.append(v3_d["ROI (%)"])

                champions[l_name] = {
                    "genes": win_obj["Genes"],
                    "fit": win_obj["Fitness"],
                    "roi": win_obj["ROI (%)"],
                    "paris": win_obj["Paris"],
                    "algo": win_tag,
                }
                rows.append({
                    "Ligue": l_name,
                    "Fit V9.0": c_d["Fitness"],
                    "Fit V9.1": a_d["Fitness"],
                    "Fit V3": v3_d["Fitness"],
                    "ROI V9.0 (%)": c_d["ROI (%)"],
                    "ROI V9.1 (%)": a_d["ROI (%)"],
                    "ROI V3 (%)": v3_d["ROI (%)"],
                    "Gagnant": win_tag,
                })

            univ_profile = _compute_universal_profile(champions)
            job["result"] = {
                "scope": "all",
                "rows": rows,
                "champions": champions,
                "universal": univ_profile,
                "wins_c": wins_c,
                "wins_a": wins_a,
                "wins_3": wins_3,
                "n_migrants": len(migrants),
                "avg_fit_c": round(sum(sum_fit_c) / max(1, len(sum_fit_c)), 4),
                "avg_fit_a": round(sum(sum_fit_a) / max(1, len(sum_fit_a)), 4),
                "avg_fit_3": round(sum(sum_fit_3) / max(1, len(sum_fit_3)), 4),
                "avg_roi_c": round(sum(sum_roi_c) / max(1, len(sum_roi_c)), 1),
                "avg_roi_a": round(sum(sum_roi_a) / max(1, len(sum_roi_a)), 1),
                "avg_roi_3": round(sum(sum_roi_3) / max(1, len(sum_roi_3)), 1),
            }

        job["pct"] = 100
        job["txt"] = "✅ Terminé !"
        job["status"] = "done"
    except InterruptedError:
        job["status"] = "stopped"
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)
  
