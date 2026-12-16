import math
import numpy as np
import pandas as pd

VARS = ["v1", "n1", "d1", "v2", "n2", "d2", "vd1", "ve2", "gf1", "ga1", "gf2", "ga2", "1.0", "0.5", "2.0"]
OPS_BIN = ["+", "-", "*", "/", "max", "min"]
OPS_UN = ["abs", "neg", "sqrt"]

def _rand_tree(rng, depth: int = 0, max_d: int = 3):
    if depth >= max_d or (depth > 0 and rng.random() < 0.42):
        return str(VARS[int(rng.integers(0, len(VARS)))])
    if rng.random() < 0.25:
        op = str(OPS_UN[int(rng.integers(0, len(OPS_UN)))])
        return [op, _rand_tree(rng, depth + 1, max_d)]
    op = str(OPS_BIN[int(rng.integers(0, len(OPS_BIN)))])
    return [op, _rand_tree(rng, depth + 1, max_d), _rand_tree(rng, depth + 1, max_d)]

def _copy_tree(node):
    return [node[0]] + [_copy_tree(c) for c in node[1:]] if isinstance(node, list) else str(node)

def tree_size(node) -> int:
    return (1 + sum(tree_size(c) for c in node[1:])) if isinstance(node, list) else 1

def tree_to_str(node) -> str:
    if not isinstance(node, list):
        return str(node)
    op = node[0]
    if len(node) == 2:
        return f"{op}({tree_to_str(node[1])})"
    a, b = tree_to_str(node[1]), tree_to_str(node[2])
    return f"({a} {op} {b})" if op in ("+", "-", "*", "/") else f"{op}({a}, {b})"

def eval_tree(node, env: dict) -> float:
    if not isinstance(node, list):
        try:
            return float(env[node]) if node in env else float(node)
        except (ValueError, TypeError):
            return 0.0
    op = node[0]
    a = eval_tree(node[1], env)
    if len(node) == 2:
        if op == "abs":
            return abs(a)
        if op == "neg":
            return -a
        if op == "sqrt":
            return math.sqrt(abs(a))
        return a
    b = eval_tree(node[2], env)
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return max(-50.0, min(50.0, a * b))
    if op == "/":
        return a / (b if abs(b) > 0.15 else (0.15 if b >= 0 else -0.15))
    if op == "max":
        return max(a, b)
    if op == "min":
        return min(a, b)
    return a

def mutate_tree(node, rng, max_d: int = 3):
    t = _copy_tree(node)
    if not isinstance(t, list) or rng.random() < 0.30:
        return _rand_tree(rng, 0, max_d)
    idx = int(rng.integers(1, len(t)))
    t[idx] = mutate_tree(t[idx], rng, max_d - 1)
    return t

def crossover_tree(t1, t2, rng):
    c1 = _copy_tree(t1)
    if not isinstance(c1, list):
        return _copy_tree(t2)
    idx = int(rng.integers(1, len(c1)))
    if isinstance(t2, list) and len(t2) > 1:
        c1[idx] = _copy_tree(t2[int(rng.integers(1, len(t2)))])
    else:
        c1[idx] = _copy_tree(t2)
    return c1

def extract_match_features(sub: pd.DataFrame, eq1: str, eq2: str, w_gen: int = 10, w_loc: int = 5) -> dict:
    g1 = sub[(sub["HomeTeam"] == eq1) | (sub["AwayTeam"] == eq1)].tail(w_gen)
    g2 = sub[(sub["HomeTeam"] == eq2) | (sub["AwayTeam"] == eq2)].tail(w_gen)
    d1 = sub[sub["HomeTeam"] == eq1].tail(w_loc)
    a2 = sub[sub["AwayTeam"] == eq2].tail(w_loc)

    def _stats(df_t, team):
        v = n = d = gf = ga = 0.0
        for _, r in df_t.iterrows():
            res = r.get("FTR")
            if res not in ("H", "D", "A"):
                continue
            hg, ag = float(r.get("FTHG", 0) or 0), float(r.get("FTAG", 0) or 0)
            if r.get("HomeTeam") == team:
                gf += hg; ga += ag
                if res == "H": v += 1.0
                elif res == "D": n += 1.0
                else: d += 1.0
            else:
                gf += ag; ga += hg
                if res == "A": v += 1.0
                elif res == "D": n += 1.0
                else: d += 1.0
        return v, n, d, gf, ga

    v1, n1, d1_c, gf1, ga1 = _stats(g1, eq1)
    v2, n2, d2_c, gf2, ga2 = _stats(g2, eq2)
    vd1, _, _, _, _ = _stats(d1, eq1)
    ve2, _, _, _, _ = _stats(a2, eq2)
    return {
        "v1": v1, "n1": n1, "d1": d1_c, "v2": v2, "n2": n2, "d2": d2_c,
        "vd1": vd1, "ve2": ve2, "gf1": gf1 * 0.5, "ga1": ga1 * 0.5, "gf2": gf2 * 0.5, "ga2": ga2 * 0.5,
}
  
