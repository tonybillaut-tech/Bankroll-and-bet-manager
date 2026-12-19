import re
import numpy as np
from moteur import CHAMPIONNATS, fetch_matches, calc_v4_meta
from custom_algo import DEFAULT_GENES, FORMULA_LABELS, eval_custom_algo
from tony_v1 import calc_tony_v1
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

_CODE_TO_FD = {str(next(iter(v))): v for v in CHAMPIONNATS.values() if v}
_FORMULAS = list(FORMULA_LABELS.keys())

def _bk_score(res: dict, min_bets: int = 3) -> float:
    paris = int(res.get("paris", 0))
    if paris < min_bets:
        return -100.0 + paris * 5.0
    return float(res.get("roi", 0.0)) * 1.15 + (float(res.get("wr", 0.0)) - 50.0) * 0.45 + float(res.get("gain", 0.0)) * 0.25 + min(12.0, paris * 0.35)

def prepare_bankroll_dataset(u_data: dict) -> tuple[float, list[dict]]:
    paris_raw = (u_data or {}).get("paris") or []
    settled = [
        p for p in paris_raw
        if isinstance(p, dict)
        and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))
        and str(p.get("Code", "")) not in ("CUP", "MIX", "")
        and isinstance(p.get("Cotes3"), (list, tuple))
        and len(p["Cotes3"]) >= 3
    ]
    cap_init = float((u_data or {}).get("capital_depart") or 20.0)
    if not settled:
        return cap_init, []

    cache_l = {}
    items = []
    for p in settled:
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

        items.append({
            "df_bef": df_l.iloc[:max(15, cut_idx)].reset_index(drop=True),
            "eq1": eq1, "eq2": eq2, "code": code, "actual": actual,
            "odds": (float(p["Cotes3"][0]), float(p["Cotes3"][1]), float(p["Cotes3"][2])),
            "match_label": str(p.get("Match", ""))[:24],
        })
    return cap_init, items

def eval_custom_on_items(cap_init: float, items: list[dict], genes: dict) -> dict:
    cap, mise, paris, gagnes = cap_init, 0.0, 0, 0
    p_req = float((genes or {}).get("min_prob", PROB_MIN_PCT))
    for it in items:
        c1_o, cn_o, c2_o = it["odds"]
        probs = eval_custom_algo(it["df_bef"], it["eq1"], it["eq2"], genes)[:3]
        tot = max(1.0, sum(probs))
        cands = [("H", probs[0], tot / max(1.0, probs[0]), c1_o), ("D", probs[1], tot / max(1.0, probs[1]), cn_o), ("A", probs[2], tot / max(1.0, probs[2]), c2_o)]
        side, top_p, c_th, c_re = max(cands, key=lambda x: x[1])
        if top_p >= p_req and COTE_MIN <= c_re <= COTE_MAX and cap > 1.0:
            cr_s = max(1.01, c_re)
            m = min(cap, ((cap / 20.0) / (cr_s - 1.0)) * (c_th / cr_s))
            paris += 1
            mise += m
            if it["actual"] == side:
                gagnes += 1
                cap += m * (cr_s - 1.0)
            else:
                cap -= m
    roi = ((cap - cap_init) / max(1.0, mise)) * 100.0 if mise > 0 else 0.0
    wr = (gagnes / paris * 100.0) if paris > 0 else 0.0
    return {"paris": paris, "wr": round(wr, 1), "roi": round(roi, 1), "gain": round(cap - cap_init, 2)}

def optimize_on_bankroll(u_data: dict, base_genes: dict, on_progress=None) -> tuple[dict, dict]:
    cap_init, items = prepare_bankroll_dataset(u_data)
    cur = {**DEFAULT_GENES, **(base_genes or {})}
    if len(items) < 6:
        return cur, {"valid_matches": len(items), "paris": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0}

    rng = np.random.default_rng()
    candidates = [dict(cur)] + [{**cur, "formula": f} for f in _FORMULAS]
    for _ in range(36):
        candidates.append({
            "formula": str(rng.choice(_FORMULAS)),
            "window": int(rng.integers(5, 17)),
            "vnd_weight": round(float(rng.uniform(0.0, 1.0)), 2),
            "home_boost": round(float(rng.uniform(0.85, 1.45)), 2),
            "draw_sens": round(float(rng.uniform(0.75, 1.30)), 2),
            "decay": round(float(rng.uniform(0.86, 1.00)), 2),
            "min_prob": round(float(rng.choice(np.arange(46.0, 62.0, 1.0))), 1),
        })

    best_g = dict(cur)
    best_res = eval_custom_on_items(cap_init, items, cur)
    best_sc = _bk_score(best_res)
    for idx, c in enumerate(candidates):
        if on_progress:
            f_lbl = FORMULA_LABELS.get(c["formula"], "").split(" ", 1)[-1]
            on_progress(min(0.98, (idx + 1) / len(candidates)), f"Bankroll {f_lbl} ({idx + 1}/{len(candidates)})")
        r = eval_custom_on_items(cap_init, items, c)
        sc = _bk_score(r)
        if sc > best_sc:
            best_sc, best_g, best_res = sc, c, r

    best_res["valid_matches"] = len(items)
    return best_g, best_res

def replay_custom_on_bankroll(db: dict, u_data: dict, genes: dict, on_progress=None) -> dict | None:
    cap_init, items = prepare_bankroll_dataset(u_data)
    if not items:
        return None
    res_map = {k: {"cap": cap_init, "mise": 0.0, "paris": 0, "gagnes": 0} for k in ("custom", "tony1", "v4")}
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    for idx_p, it in enumerate(items):
        if on_progress:
            on_progress((idx_p + 1) / len(items), f"Match {idx_p + 1}/{len(items)} : {it['match_label']}")
        c1_o, cn_o, c2_o = it["odds"]
        v4c = meta.get(it["code"], {}) if isinstance(meta.get(it["code"]), dict) else {}
        p_cu = eval_custom_algo(it["df_bef"], it["eq1"], it["eq2"], genes)[:3]
        tv = calc_tony_v1(it["df_bef"], it["eq1"], it["eq2"], c1=c1_o, cn=cn_o, c2=c2_o)
        p_t1 = (tv["p1"] * 100.0, tv["pn"] * 100.0, tv["p2"] * 100.0)
        p_v4 = calc_v4_meta(it["df_bef"], it["eq1"], it["eq2"], C_val=v4c.get("C", 0.5), alpha=v4c.get("alpha", 0.8))[:3]

        for key_m, probs, p_req in (("custom", p_cu, float(genes.get("min_prob", PROB_MIN_PCT))), ("tony1", p_t1, PROB_MIN_PCT), ("v4", p_v4, PROB_MIN_PCT)):
            tot = max(1.0, sum(probs))
            cands = [("H", probs[0], tot / max(1.0, probs[0]), c1_o), ("D", probs[1], tot / max(1.0, probs[1]), cn_o), ("A", probs[2], tot / max(1.0, probs[2]), c2_o)]
            side, top_p, c_th, c_re = max(cands, key=lambda x: x[1])
            if top_p >= p_req and COTE_MIN <= c_re <= COTE_MAX and res_map[key_m]["cap"] > 1.0:
                cr_s = max(1.01, c_re)
                mise = min(res_map[key_m]["cap"], ((res_map[key_m]["cap"] / 20.0) / (cr_s - 1.0)) * (c_th / cr_s))
                res_map[key_m]["paris"] += 1
                res_map[key_m]["mise"] += mise
                if it["actual"] == side:
                    res_map[key_m]["gagnes"] += 1
                    res_map[key_m]["cap"] += mise * (cr_s - 1.0)
                else:
                    res_map[key_m]["cap"] -= mise

    out = {"valid_matches": len(items)}
    for k, v in res_map.items():
        roi = ((v["cap"] - cap_init) / max(1.0, v["mise"])) * 100.0 if v["mise"] > 0 else 0.0
        wr = (v["gagnes"] / v["paris"] * 100.0) if v["paris"] > 0 else 0.0
        out[k] = {"paris": v["paris"], "wr": round(wr, 1), "roi": round(roi, 1), "gain": round(v["cap"] - cap_init, 2)}
    return out
