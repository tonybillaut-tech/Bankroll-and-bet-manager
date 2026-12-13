import pandas as pd

def _count_vnd(sub: pd.DataFrame, team: str) -> tuple[int, int, int]:
    v, n, d = 0, 0, 0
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

def calc_tony_v1(df: pd.DataFrame, eq1: str, eq2: str, c1: float = 2.25, cn: float = 3.30, c2: float = 3.10, capital: float = 20.0) -> dict:
    if df is None or len(df) < 5 or not eq1 or not eq2:
        return {
            "p1": 0.34, "pn": 0.33, "p2": 0.33,
            "ct1": 2.94, "ctn": 3.03, "ct2": 3.03,
            "mise_1": 0.0, "mise_n": 0.0, "mise_2": 0.0,
            "detail": {}
        }

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).reset_index(drop=True)

    # Général 1 et Général 2 (11 derniers matchs toutes compétitions/terrains)
    g1_df = sub[(sub["HomeTeam"] == eq1) | (sub["AwayTeam"] == eq1)].tail(11)
    g2_df = sub[(sub["HomeTeam"] == eq2) | (sub["AwayTeam"] == eq2)].tail(11)
    v1, n1, d1 = _count_vnd(g1_df, eq1)
    v2, n2, d2 = _count_vnd(g2_df, eq2)

    # Domicile (6 derniers matchs à domicile Eq1) et Extérieur (6 derniers matchs à l'extérieur Eq2)
    dom1_df = sub[sub["HomeTeam"] == eq1].tail(6)
    ext2_df = sub[sub["AwayTeam"] == eq2].tail(6)
    vd1, nd1, dd1 = _count_vnd(dom1_df, eq1)
    ve2, ne2, de2 = _count_vnd(ext2_df, eq2)

    # Total 1 (Global croisé)
    t1_v = v1 + d2
    t1_n = n1 + n2
    t1_d = v2 + d1

    # Total 2 (Domicile / Extérieur croisé)
    t2_v = vd1 + de2
    t2_n = nd1 + ne2
    t2_d = ve2 + dd1

    # Total 3 = Total 1 - Total 2
    t3_v = max(0, t1_v - t2_v)
    t3_n = max(0, t1_n - t2_n)
    t3_d = max(0, t1_d - t2_d)

    tot3 = t3_v + t3_n + t3_d
    if tot3 == 0:
        # Repli de sécurité en tout début de saison si moins de 7 matchs joués
        tot1 = max(1, t1_v + t1_n + t1_d)
        p1, pn, p2 = t1_v / tot1, t1_n / tot1, t1_d / tot1
    else:
        p1 = t3_v / tot3
        pn = t3_n / tot3
        p2 = t3_d / tot3

    ct1 = round(1.0 / max(0.01, p1), 2)
    ctn = round(1.0 / max(0.01, pn), 2)
    ct2 = round(1.0 / max(0.01, p2), 2)

    # Gestion de mise exacte Tony (v1) : Objectif = (Capital / 20) * (Cote / 2), Mise = Objectif / (Cote - 1)
    def _stake(prob: float, odd: float) -> tuple[float, float]:
        odd_f = float(odd or 0.0)
        if odd_f <= 1.01 or prob <= 0.0:
            return 0.0, 0.0
        ct = 1.0 / prob
        if odd_f <= ct:
            return 0.0, 0.0
        obj = (float(capital) / 20.0) * (odd_f / 2.0)
        mise = obj / (odd_f - 1.0)
        return round(obj, 2), round(mise, 2)

    obj1, m1 = _stake(p1, c1)
    objn, mn = _stake(pn, cn)
    obj2, m2 = _stake(p2, c2)

    return {
        "p1": round(p1, 4),
        "pn": round(pn, 4),
        "p2": round(p2, 4),
        "ct1": ct1,
        "ctn": ctn,
        "ct2": ct2,
        "obj_1": obj1, "mise_1": m1,
        "obj_n": objn, "mise_n": mn,
        "obj_2": obj2, "mise_2": m2,
        "detail": {
            "general_1": (v1, n1, d1),
            "general_2": (v2, n2, d2),
            "domicile_1": (vd1, nd1, dd1),
            "exterieur_2": (ve2, ne2, de2),
            "total_1": (t1_v, t1_n, t1_d),
            "total_2": (t2_v, t2_n, t2_d),
            "total_3": (t3_v, t3_n, t3_d),
        }
      }
  
