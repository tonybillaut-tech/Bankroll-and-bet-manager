import math
import numpy as np
import streamlit as st
from database import load_db
from moteur import calc_v4_meta, calc_v5_darwin
from genesis import predict_v9_genesis
from tony_v2 import calc_tony_v2
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

def _weighted_median(values: list, weights: list) -> float:
    if not values:
        return 0.0
    pairs = sorted(zip(values, weights), key=lambda x: x[0])
    tot_w = sum(max(1e-6, w) for _, w in pairs)
    acc = 0.0
    for val, w in pairs:
        acc += max(1e-6, w)
        if acc >= 0.5 * tot_w:
            return float(val)
    return float(pairs[-1][0])

@st.cache_data(ttl=1800, show_spinner=False)
def _extract_universal_constants() -> dict:
    db = load_db() or {}
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}

    v9_rows, v9_w = [], []
    v5_rows, v5_w = [], []
    tv2_rows, tv2_w = [], []
    v4_rows, v4_w = [], []

    for key, entry in meta.items():
        if str(key).startswith("_") or not isinstance(entry, dict):
            continue

        # 1. Champions V9 Genesis rentables OOS
        g9 = entry.get("genesis_genes")
        r9 = float(entry.get("genesis_roi") or 0.0)
        p9 = int(entry.get("genesis_paris") or 0)
        if isinstance(g9, list) and len(g9) >= 11 and r9 > 0.0 and p9 >= 4:
            v9_rows.append([float(x) for x in g9[:11]])
            v9_w.append(r9 * math.sqrt(p9))

        # 2. Champions V5 Darwin rentables OOS
        g5 = entry.get("darwin_genes")
        r5 = float(entry.get("darwin_roi") or 0.0)
        p5 = int(entry.get("darwin_paris") or 0)
        if isinstance(g5, list) and len(g5) >= 8 and r5 > 0.0 and p5 >= 4:
            v5_rows.append([float(x) for x in g5[:8]])
            v5_w.append(r5 * math.sqrt(p5))

        # 3. Champions Tony v2 rentables OOS
        gt2 = entry.get("tony_v2_params")
        rt2 = float(entry.get("tony_v2_roi") or 0.0)
        pt2 = int(entry.get("tony_v2_paris") or 0)
        if isinstance(gt2, list) and len(gt2) == 4 and rt2 > 0.0 and pt2 >= 3:
            tv2_rows.append([float(x) for x in gt2])
            tv2_w.append(rt2 * math.sqrt(pt2))

        # 4. Constantes V4 Méta-IA rentables OOS
        r4 = float(entry.get("roi_bt") or 0.0)
        p4 = int(entry.get("paris_bt") or 0)
        if entry.get("trained") and r4 > 0.0 and p4 >= 5:
            v4_rows.append([float(entry.get("C", 0.5)), float(entry.get("alpha", 0.80))])
            v4_w.append(r4 * math.sqrt(p4))

    const_v9 = [round(_weighted_median([r[i] for r in v9_rows], v9_w), 4) for i in range(11)] if v9_rows else None
    const_v5 = [round(_weighted_median([r[i] for r in v5_rows], v5_w), 4) for i in range(8)] if v5_rows else None
    const_tv2 = (
        int(round(_weighted_median([r[0] for r in tv2_rows], tv2_w))),
        int(round(_weighted_median([r[1] for r in tv2_rows], tv2_w))),
        round(_weighted_median([r[2] for r in tv2_rows], tv2_w), 3),
        round(_weighted_median([r[3] for r in tv2_rows], tv2_w), 3),
    ) if tv2_rows else (11, 6, 1.0, 1.0)
    const_v4 = (
        round(_weighted_median([r[0] for r in v4_rows], v4_w), 2),
        round(_weighted_median([r[1] for r in v4_rows], v4_w), 2),
    ) if v4_rows else (0.5, 0.80)

    return {
        "mode": "universal_constants",
        "v9_const": const_v9,
        "v5_const": const_v5,
        "tv2_const": list(const_tv2),
        "v4_const": list(const_v4),
        "n_sources": len(v9_rows) + len(v5_rows) + len(tv2_rows) + len(v4_rows),
    }

def predict_v7_apex(df, home_team, away_team, darwin_genes=None, quant_params=None, apex_params=None, pre_v5=None, pre_v6=None):
    if df is None or len(df) < 10 or not home_team or not away_team:
        return None

    cfg = apex_params if (isinstance(apex_params, dict) and apex_params.get("mode") == "universal_constants") else _extract_universal_constants()
    c_v9 = cfg.get("v9_const")
    c_v5 = cfg.get("v5_const") or darwin_genes
    c_tv2 = cfg.get("tv2_const") or (11, 6, 1.0, 1.0)
    c_v4 = cfg.get("v4_const") or (0.5, 0.80)

    # 1. V4 Méta-IA avec constantes universelles
    p4_1, p4_n, p4_2, l4_1, l4_2 = calc_v4_meta(df, home_team, away_team, C_val=float(c_v4[0]), alpha=float(c_v4[1]))
    s4 = max(1.0, p4_1 + p4_n + p4_2)
    vec_v4 = np.array([p4_1 / s4, p4_n / s4, p4_2 / s4], dtype=float)

    # 2. V5 Darwin avec constantes universelles
    p5_1, p5_n, p5_2, l5_1, l5_2 = calc_v5_darwin(df, home_team, away_team, cloud_genome=c_v5)
    s5 = max(1.0, p5_1 + p5_n + p5_2)
    vec_v5 = np.array([p5_1 / s5, p5_n / s5, p5_2 / s5], dtype=float)

    # 3. Tony v2 avec constantes universelles
    tv2_res = calc_tony_v2(df, home_team, away_team, tony_params=c_tv2)
    vec_tv2 = np.array([tv2_res["p1"], tv2_res["pn"], tv2_res["p2"]], dtype=float)

    # 4. V9 Genesis avec constantes universelles (si disponibles)
    gn_res = predict_v9_genesis(df, home_team, away_team, genesis_genes=c_v9) if c_v9 else None
    if gn_res:
        vec_v9 = np.array([gn_res["p1"], gn_res["pn"], gn_res["p2"]], dtype=float)
        lam_h = 0.35 * float(gn_res["lam_h"]) + 0.35 * float(l5_1) + 0.30 * float(l4_1)
        lam_a = 0.35 * float(gn_res["lam_a"]) + 0.35 * float(l5_2) + 0.30 * float(l4_2)
        p_blend = 0.35 * vec_v9 + 0.25 * vec_v5 + 0.20 * vec_v4 + 0.20 * vec_tv2
        vecs = [vec_v9, vec_v5, vec_v4, vec_tv2]
    else:
        lam_h = 0.55 * float(l5_1) + 0.45 * float(l4_1)
        lam_a = 0.55 * float(l5_2) + 0.45 * float(l4_2)
        p_blend = 0.40 * vec_v5 + 0.35 * vec_v4 + 0.25 * vec_tv2
        vecs = [vec_v5, vec_v4, vec_tv2]

    p_blend = p_blend / max(1e-6, p_blend.sum())

    # Mesure l'accord entre les 4 familles exécutées avec les constantes universelles
    diffs = [0.5 * float(np.abs(vecs[i] - vecs[j]).sum()) for i in range(len(vecs)) for j in range(i + 1, len(vecs))]
    consensus = float(np.clip(1.0 - (sum(diffs) / max(1, len(diffs))), 0.0, 1.0))

    return {
        "p1": round(float(p_blend.item(0)), 4),
        "pn": round(float(p_blend.item(1)), 4),
        "p2": round(float(p_blend.item(2)), 4),
        "lam_h": round(float(lam_h), 2),
        "lam_a": round(float(lam_a), 2),
        "w_d": round(float(cfg.get("n_sources", 0)) / 100.0, 2),
        "consensus": round(consensus, 2),
        "rest_days": (None, None),
    }

def evolve_apex(df, darwin_genes=None, quant_params=None, seed_apex=None, n_iter=70):
    # Apex n'évolue pas par lui-même : il hérite directement des constantes universelles des aînés
    cfg = _extract_universal_constants()
    if df is None or len(df) < 65:
        return cfg, 0.0, 0

    has_odds = {"B365H", "B365D", "B365A"}.issubset(df.columns)
    cap, mise_tot, paris = 100.0, 0.0, 0

    for i in range(60, len(df)):
        row = df.iloc[i]
        ftr = row["FTR"]
        if ftr not in ("H", "D", "A"):
            continue
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        res = predict_v7_apex(df.iloc[:i], row["HomeTeam"], row["AwayTeam"], apex_params=cfg)
        if not res:
            continue

        cands = [
            ("H", res["p1"] * 100.0, 1.0 / max(0.01, res["p1"]), c1_o),
            ("D", res["pn"] * 100.0, 1.0 / max(0.01, res["pn"]), cn_o),
            ("A", res["p2"] * 100.0, 1.0 / max(0.01, res["p2"]), c2_o),
        ]
        top_side, top_p, c_th, c_re = max(cands, key=lambda x: x[1])

        if top_p >= PROB_MIN_PCT and COTE_MIN <= c_re <= COTE_MAX and cap > 1.0:
            cr_safe = max(1.01, float(c_re))
            mkt_ratio = float(c_th) / cr_safe
            mise = min(cap, ((cap / 20.0) / (cr_safe - 1.0)) * mkt_ratio)
            paris += 1
            mise_tot += mise
            if ftr == top_side:
                cap += mise * (cr_safe - 1.0)
            else:
                cap -= mise

    roi = round(((cap - 100.0) / max(1.0, mise_tot)) * 100.0, 1) if paris > 0 else 0.0
    return cfg, roi, paris
        
