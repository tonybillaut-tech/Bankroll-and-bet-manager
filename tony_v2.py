import pandas as pd
import streamlit as st
from sizing import PROB_MIN_PCT
from tony_v2_evo import DEF_TONY_V2, tony_v2_raw, evolve_tony_v2 as _evolve_tony_v2_impl

_DEF_TONY_V2 = DEF_TONY_V2

def evolve_tony_v2(df: pd.DataFrame, seed_params=None, n_iter: int = 24, n_gen_evo: int = 10, seed: int = 42, db=None, league_code: str = None):
    return _evolve_tony_v2_impl(df, seed_params=seed_params, n_iter=n_iter, n_gen_evo=n_gen_evo, seed=seed, db=db, league_code=league_code)

@st.cache_data(ttl=3600, show_spinner=False)
def _evolve_tony_cached(df_hash: str, sub: pd.DataFrame):
    g, _, _ = evolve_tony_v2(sub, n_iter=20, n_gen_evo=8)
    return g

def calc_tony_v2(df: pd.DataFrame, eq1: str, eq2: str, c1: float = 2.25, cn: float = 3.30, c2: float = 3.10, capital: float = 20.0, tony_params=None) -> dict:
    if df is None or len(df) < 10 or not eq1 or not eq2:
        return {
            "p1": 0.34, "pn": 0.33, "p2": 0.33,
            "ct1": 2.94, "ctn": 3.03, "ct2": 3.03,
            "obj_1": 0.0, "mise_1": 0.0, "obj_n": 0.0, "mise_n": 0.0, "obj_2": 0.0, "mise_2": 0.0,
            "detail": {"params": DEF_TONY_V2}
        }

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(200).reset_index(drop=True)
    if tony_params and len(tony_params) == 4:
        p_use = tony_params
    else:
        dh = f"tv2_{len(sub)}_{sub.iloc[-1]['HomeTeam']}_{sub.iloc[-1]['AwayTeam']}"
        p_use = _evolve_tony_cached(dh, sub)

    p1, pn, p2, det = tony_v2_raw(sub, eq1, eq2, p_use)
    ct1 = round(1.0 / max(0.01, p1), 2)
    ctn = round(1.0 / max(0.01, pn), 2)
    ct2 = round(1.0 / max(0.01, p2), 2)

    def _stake(prob: float, odd: float) -> tuple[float, float]:
        odd_f = float(odd or 0.0)
        if odd_f <= 1.01 or (prob * 100.0) < PROB_MIN_PCT:
            return 0.0, 0.0
        ct = 1.0 / max(0.01, prob)
        mkt_ratio = ct / odd_f
        obj = (float(capital) / 20.0) * (odd_f / 2.0)
        mise = min(float(capital), (obj / (odd_f - 1.0)) * mkt_ratio)
        return round(obj, 2), round(mise, 2)

    obj1, m1 = _stake(p1, c1)
    objn, mn = _stake(pn, cn)
    obj2, m2 = _stake(p2, c2)

    return {
        "p1": round(p1, 4), "pn": round(pn, 4), "p2": round(p2, 4),
        "ct1": ct1, "ctn": ctn, "ct2": ct2,
        "obj_1": obj1, "mise_1": m1, "obj_n": objn, "mise_n": mn, "obj_2": obj2, "mise_2": m2,
        "detail": det,
    }
    
