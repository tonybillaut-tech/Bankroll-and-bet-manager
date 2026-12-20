import pandas as pd
from tony_v2_features import fit_and_predict_tv2_ml

DEF_TONY_V2 = (11, 6, 1.00, 1.00)

def count_vnd(sub: pd.DataFrame, team: str) -> tuple[int, int, int]:
    v = n = d = 0
    for _, r in sub.iterrows():
        res = r.get("FTR")
        if res not in ("H", "D", "A"):
            continue
        if r.get("HomeTeam") == team:
            if res == "H":
                v += 1
            elif res == "D":
                n += 1
            else:
                d += 1
        elif r.get("AwayTeam") == team:
            if res == "A":
                v += 1
            elif res == "D":
                n += 1
            else:
                d += 1
    return v, n, d

def tony_v2_fast_vnd(sub: pd.DataFrame, eq1: str, eq2: str, params) -> tuple[float, float, float, dict]:
    n_gen = int(round(max(8, min(16, params[0]))))
    n_loc = int(round(max(4, min(8, params[1]))))
    w_ter = float(max(0.50, min(1.30, params[2])))
    w_nul = float(max(0.80, min(1.25, params[3])))

    g1_df = sub[(sub["HomeTeam"] == eq1) | (sub["AwayTeam"] == eq1)].tail(n_gen)
    g2_df = sub[(sub["HomeTeam"] == eq2) | (sub["AwayTeam"] == eq2)].tail(n_gen)
    v1, n1, d1 = count_vnd(g1_df, eq1)
    v2, n2, d2 = count_vnd(g2_df, eq2)

    dom1_df = sub[sub["HomeTeam"] == eq1].tail(n_loc)
    ext2_df = sub[sub["AwayTeam"] == eq2].tail(n_loc)
    vd1, nd1, dd1 = count_vnd(dom1_df, eq1)
    ve2, ne2, de2 = count_vnd(ext2_df, eq2)

    t1_v, t1_n, t1_d = float(v1 + d2), float(n1 + n2), float(v2 + d1)
    t2_v, t2_n, t2_d = float(vd1 + de2), float(nd1 + ne2), float(ve2 + dd1)

    t3_v = max(0.15, (t1_v + w_ter * t2_v) * 0.5)
    t3_n = max(0.15, (t1_n + w_ter * t2_n) * 0.5 * w_nul)
    t3_d = max(0.15, (t1_d + w_ter * t2_d) * 0.5 / max(0.7, w_ter))

    tot3 = max(1e-6, t3_v + t3_n + t3_d)
    p1, pn, p2 = t3_v / tot3, t3_n / tot3, t3_d / tot3

    det = {
        "params": (n_gen, n_loc, round(w_ter, 2), round(w_nul, 2)),
        "general_1": (v1, n1, d1),
        "general_2": (v2, n2, d2),
        "domicile_1": (vd1, nd1, dd1),
        "exterieur_2": (ve2, ne2, de2),
        "total_1": (round(t1_v, 2), round(t1_n, 2), round(t1_d, 2)),
        "total_2": (round(t2_v, 2), round(t2_n, 2), round(t2_d, 2)),
        "total_3": (round(t3_v, 2), round(t3_n, 2), round(t3_d, 2)),
    }
    return p1, pn, p2, det

def tony_v2_raw(sub: pd.DataFrame, eq1: str, eq2: str, params) -> tuple[float, float, float, dict]:
    p1_b, pn_b, p2_b, det = tony_v2_fast_vnd(sub, eq1, eq2, params)
    n_gen, n_loc, w_ter, w_nul = det["params"]
    try:
        p1_ml, pn_ml, p2_ml, mode_tag = fit_and_predict_tv2_ml(sub, eq1, eq2, n_gen, n_loc, w_ter, w_nul)
        if mode_tag != "fallback":
            p1 = 0.75 * p1_ml + 0.25 * p1_b
            pn = 0.75 * pn_ml + 0.25 * pn_b
            p2 = 0.75 * p2_ml + 0.25 * p2_b
            tot = max(1e-6, p1 + pn + p2)
            p1, pn, p2 = p1 / tot, pn / tot, p2 / tot
            det["mode"] = mode_tag
            det["total_3"] = (round(p1 * 10, 2), round(pn * 10, 2), round(p2 * 10, 2))
            return p1, pn, p2, det
    except Exception:
        pass
    det["mode"] = "fallback"
    return p1_b, pn_b, p2_b, det
