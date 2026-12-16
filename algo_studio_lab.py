import re
import numpy as np
import pandas as pd
from moteur import CHAMPIONNATS, fetch_matches, calc_v4_meta
from custom_algo import DEFAULT_GENES, eval_custom_algo, backtest_custom_algo
from tony_v1 import calc_tony_v1
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

_CODE_TO_FD = {str(next(iter(v))): v for v in CHAMPIONNATS.values() if v}

def optimize_custom_algo(df: pd.DataFrame, base_genes: dict, n_iter: int = 32, on_progress=None) -> tuple[dict, dict]:
    if df is None or len(df) < 65:
        return dict(base_genes), {"paris": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0}

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(180).reset_index(drop=True)
    split_idx = max(45, int(len(sub) * 0.70))
    df_tr = sub.iloc[:split_idx].reset_index(drop=True)
    df_oos = sub.iloc[max(0, split_idx - 40):].reset_index(drop=True)

    rng = np.random.default_rng(42)
    cur = {**DEFAULT_GENES, **(base_genes or {})}
    candidates = [dict(cur)]

    for _ in range(max(8, int(n_iter))):
        cand = {
            "window": int(np.clip(cur["window"] + int(rng.choice([-3, -2, -1, 0, 1, 2, 3])), 5, 16)),
            "vnd_weight": round(float(np.clip(cur["vnd_weight"] + rng.normal(0.0, 0.14), 0.0, 1.0)), 2),
            "home_boost": round(float(np.clip(cur["home_boost"] + rng.normal(0.0, 0.08), 0.80, 1.50)), 2),
            "draw_sens": round(float(np.clip(cur["draw_sens"] + rng.normal(0.0, 0.08), 0.70, 1.35)), 2),
            "decay": round(float(np.clip(cur["decay"] + rng.normal(0.0, 0.025), 0.85, 1.00)), 2),
            "min_prob": round(float(np.clip(cur["min_prob"] + rng.choice([-2.0, -1.0, 0.0, 1.0, 2.0]), 45.0, 65.0)), 1),
        }
        candidates.append(cand)

    tot_steps = len(candidates) + 6
    scored = []
    for idx_c, c in enumerate(candidates):
        if on_progress:
            on_progress(min(0.85, (idx_c + 1) / tot_steps), f"Exploration ({idx_c + 1}/{len(candidates)})")
        r_tr = backtest_custom_algo(df_tr, c)
        sc = (r_tr["roi"] + (r_tr["wr"] - 50.0) * 0.3) if r_tr["paris"] >= 3 else -50.0
        scored.append((sc, c))
    scored.sort(key=lambda x: x[0], reverse=True)

    best_g = dict(cur)
    best_oos_sc = -999.0
    best_oos_res = backtest_custom_algo(df_oos, cur)

    for idx_v, (_, c) in enumerate(scored[:6]):
        if on_progress:
            on_progress(min(0.99, (len(candidates) + idx_v + 1) / tot_steps), f"Validation OOS ({idx_v + 1}/6)")
        r_val = backtest_custom_algo(df_oos, c)
        sc_v = (r_val["roi"] + (r_val["wr"] - 50.0) * 0.3) if r_val["paris"] >= 2 else -50.0
        if sc_v > best_oos_sc:
            best_oos_sc = sc_v
            best_g = c
            best_oos_res = r_val

    return best_g, best_oos_res

def replay_custom_on_bankroll(db: dict, u_data: dict, genes: dict, on_progress=None) -> dict | None:
    paris_raw = (u_data or {}).get("paris") or []
    settled = [
        p for p in paris_raw
        if isinstance(p, dict)
        and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))
        and str(p.get("Code", "")) not in ("CUP", "MIX", "")
        and isinstance(p.get("Cotes3"), (list, tuple))
        and len(p["Cotes3"]) >= 3
    ]
    if not settled:
        return None

    cap_init = float((u_data or {}).get("capital_depart") or 20.0)
    res_map = {
        "custom": {"cap": cap_init, "mise": 0.0, "paris": 0, "gagnes": 0},
        "tony1": {"cap": cap_init, "mise": 0.0, "paris": 0, "gagnes": 0},
        "v4": {"cap": cap_init, "mise": 0.0, "paris": 0, "gagnes": 0},
    }
    cache_l = {}
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    valid_m = 0
    n_tot = len(settled)

    for idx_p, p in enumerate(settled):
        if on_progress:
            on_progress((idx_p + 1) / max(1, n_tot), f"Match {idx_p + 1}/{n_tot} : {p.get('Match', '')[:24]}")
        clean_m = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
        if " vs " not in clean_m:
            continue
        eq1, eq2 = [x.strip() for x in clean_m.split(" vs ", 1)]
        code = str(p.get("Code", ""))
        if code not in _CODE_TO_FD:
            continue
        if code not in cache_l:
            df_l, _ = fetch_matches(_CODE_TO_FD[code])
            cache_l[code] = df_l
        df_l = cache_l[code]
        if df_l is None or len(df_l) < 15:
            continue

        actual = ""
        m_hist = df_l[(df_l["HomeTeam"] == eq1) & (df_l["AwayTeam"] == eq2)]
        cut_idx = len(df_l)
        if not m_hist.empty:
            cut_idx = int(m_hist.index[-1])
            ftr = str(m_hist.iloc[-1].get("FTR", "")).strip()
            if ftr in ("H", "D", "A"):
                actual = ftr
        if not actual and ("✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", ""))):
            pr = str(p.get("Pronostic", ""))
            actual = "H" if ("(1)" in pr or f"Victoire {eq1}" in pr) else ("A" if ("(2)" in pr or f"Victoire {eq2}" in pr) else ("D" if "(N)" in pr else ""))
        if actual not in ("H", "D", "A"):
            continue

        df_bef = df_l.iloc[:max(15, cut_idx)].reset_index(drop=True)
        c1_o, cn_o, c2_o = float(p["Cotes3"][0]), float(p["Cotes3"][1]), float(p["Cotes3"][2])
        valid_m += 1
        v4c = meta.get(code, {}) if isinstance(meta.get(code), dict) else {}

        p_cu = eval_custom_algo(df_bef, eq1, eq2, genes)[:3]
        tv = calc_tony_v1(df_bef, eq1, eq2, c1=c1_o, cn=cn_o, c2=c2_o)
        p_t1 = (tv["p1"] * 100.0, tv["pn"] * 100.0, tv["p2"] * 100.0)
        p_v4 = calc_v4_meta(df_bef, eq1, eq2, C_val=v4c.get("C", 0.5), alpha=v4c.get("alpha", 0.8))[:3]

        p_req_cu = float(genes.get("min_prob", PROB_MIN_PCT))
        for key_m, probs, p_req in (("custom", p_cu, p_req_cu), ("tony1", p_t1, PROB_MIN_PCT), ("v4", p_v4, PROB_MIN_PCT)):
            tot = max(1.0, sum(probs))
            cands = [("H", probs[0], tot / max(1.0, probs[0]), c1_o), ("D", probs[1], tot / max(1.0, probs[1]), cn_o), ("A", probs[2], tot / max(1.0, probs[2]), c2_o)]
            side, top_p, c_th, c_re = max(cands, key=lambda x: x[1])
            if top_p >= p_req and COTE_MIN <= c_re <= COTE_MAX and res_map[key_m]["cap"] > 1.0:
                cr_s = max(1.01, c_re)
                mise = min(res_map[key_m]["cap"], ((res_map[key_m]["cap"] / 20.0) / (cr_s - 1.0)) * (c_th / cr_s))
                res_map[key_m]["paris"] += 1
                res_map[key_m]["mise"] += mise
                if actual == side:
                    res_map[key_m]["gagnes"] += 1
                    res_map[key_m]["cap"] += mise * (cr_s - 1.0)
                else:
                    res_map[key_m]["cap"] -= mise

    out = {"valid_matches": valid_m}
    for k, v in res_map.items():
        roi = ((v["cap"] - cap_init) / max(1.0, v["mise"])) * 100.0 if v["mise"] > 0 else 0.0
        wr = (v["gagnes"] / v["paris"] * 100.0) if v["paris"] > 0 else 0.0
        out[k] = {"paris": v["paris"], "wr": round(wr, 1), "roi": round(roi, 1), "gain": round(v["cap"] - cap_init, 2)}
    return out
            
