import math
from ana_core import eval_match
from moteur import get_v4_params

LEAGUE_STRENGTH = {}


def pick_cup_algo(v4c, is_pro):
    cb = [
        (float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"),
        (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4 Méta-IA"),
        (float(v4c["tony_v2_roi"]) if v4c.get("tony_v2_roi") is not None else -997.0, "🧬 Tony (v2)"),
    ]
    if is_pro:
        cb.extend([
            (float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, "⚛️ V6 Quant"),
            (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, "🧪 V7 Symbolic"),
            (float(v4c["oracle_roi"]) if v4c.get("oracle_roi") is not None else -999.0, "🌌 V8 Oracle"),
            (float(v4c["genesis_roi"]) if v4c.get("genesis_roi") is not None else -999.0, "🧬 V9 Genesis"),
        ])
    return max(cb)[1]


def short_algo(algo: str) -> str:
    return " ".join(algo.split()[:2])


def load_v4_pair(db, fd1, fd2):
    v4c_1 = dict(get_v4_params(db, fd1))
    v4c_2 = dict(v4c_1) if fd1 == fd2 else dict(get_v4_params(db, fd2))
    meta = db.get("_v4_meta") if isinstance(db, dict) else None
    if isinstance(meta, dict):
        mig = meta.get("_v9_migrants", [])
        v4c_1["_v9_migrants"] = mig
        v4c_2["_v9_migrants"] = mig
    return v4c_1, v4c_2


def _poisson_pmf(lam: float, max_goals: int) -> list[float]:
    probs = [math.exp(-lam)]
    for k in range(1, max_goals + 1):
        probs.append(probs[-1] * lam / k)
    return probs


def poisson_1n2(l1: float, l2: float, max_goals: int = 10) -> tuple[float, float, float]:
    p1 = _poisson_pmf(l1, max_goals)
    p2 = _poisson_pmf(l2, max_goals)
    hw = dr = aw = 0.0
    for i, pi in enumerate(p1):
        for j, pj in enumerate(p2):
            p = pi * pj
            if i > j:
                hw += p
            elif i == j:
                dr += p
            else:
                aw += p
    tot = hw + dr + aw
    return (hw / tot) * 100.0, (dr / tot) * 100.0, (aw / tot) * 100.0


def eval_perspective(algo: str, v4_params: dict, df_ctx, eq1, eq2, c1, cn, c2):
    t1, tn, t2, l1, l2, q_info = eval_match(
        algo, df_ctx, eq1, eq2, c1, cn, c2,
        v4_params.get("darwin_genes"),
        v4_params.get("quant_params"),
        v4_params.get("apex_params"),
        v4_params,
    )
    return {
        "algo": algo,
        "t1": float(t1), "tn": float(tn), "t2": float(t2),
        "l1": float(l1), "l2": float(l2),
        "q_info": q_info,
    }


def compute_cup_consensus(algo_home, algo_away, v4c_1, v4c_2, same_league, df, eq1, eq2, c1, cn, c2, c1_f, c2_f, gap):
    p_home = eval_perspective(algo_home, v4c_1, df, eq1, eq2, c1, cn, c2)
    p_away = p_home if same_league else eval_perspective(algo_away, v4c_2, df, eq1, eq2, c1, cn, c2)
    s1 = LEAGUE_STRENGTH.get(c1_f, 1.0)
    s2 = LEAGUE_STRENGTH.get(c2_f, 1.0)
    ratio = max(0.75, min(1.33, (s1 / s2) ** 0.5))
    l1 = max(0.15, 0.5 * (p_home["l1"] + p_away["l1"]) * ratio)
    l2 = max(0.15, 0.5 * (p_home["l2"] + p_away["l2"]) / ratio)
    t1, tn, t2 = poisson_1n2(l1, l2)
    spread = max(
        abs(p_home["t1"] - p_away["t1"]),
        abs(p_home["tn"] - p_away["tn"]),
        abs(p_home["t2"] - p_away["t2"]),
    )
    q_info = p_home["q_info"] if gap <= 0 else p_away["q_info"]
    return p_home, p_away, t1, tn, t2, l1, l2, spread, ratio, q_info
    
