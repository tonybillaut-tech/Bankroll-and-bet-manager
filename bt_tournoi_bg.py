import re, copy
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, get_v4_params, fetch_matches
from bt_core import fetch_odds_df, simuler_duel_rapide
from bt_tournoi_view import show_tournoi_res
from ana_core import eval_match
from tony_v1 import calc_tony_v1
from tony_v2 import calc_tony_v2
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

_CODE_TO_FD = {str(next(iter(v))): v for v in CHAMPIONNATS.values() if v}

def get_user_settled_bets(db: dict) -> list[dict]:
    if not isinstance(db, dict): return []
    vu = {k.lower(): k for k in db if k != "_v4_meta"}
    ukey = next((vu[str(st.session_state.get(k)).strip().lower()] for k in ("user_id", "user", "username", "pseudo", "login") if isinstance(st.session_state.get(k), str) and str(st.session_state.get(k)).strip().lower() in vu), next(iter(vu.values())) if len(vu) == 1 else None)
    paris = (db.get(ukey, {}) if ukey else {}).get("paris") or []
    return [p for p in paris if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu")) and str(p.get("Code", "")) not in ("CUP", "MIX", "") and isinstance(p.get("Cotes3"), (list, tuple)) and len(p["Cotes3"]) >= 3]

def _build_snapshot(zone: str, dnb: bool, jouees: list, pending: list, moteurs: list, scores: dict, journees: list, hist_caps: dict) -> dict:
    sc_clean = {str(k): {"nom": str(d["nom"]), "pts": int(d["pts"]), "cap": round(float(d["cap"]), 2), "rois": [round(float(x), 1) for x in d["rois"]], "paris": int(d["paris"])} for k, d in scores.items()}
    cl = sorted([{"nom": d["nom"], "pts": d["pts"], "cap": d["cap"], "roi": round(sum(d["rois"]) / max(1, len(d["rois"])), 1), "paris": d["paris"]} for d in sc_clean.values()], key=lambda x: (x["pts"], x["cap"]), reverse=True)
    return {"zone": str(zone), "date": datetime.now().strftime("%d/%m/%Y à %H:%M"), "dnb": bool(dnb), "ligues": list(jouees), "pending_ligs": list(pending), "moteurs": [list(m) for m in moteurs], "scores": sc_clean, "classement": cl, "journees": list(journees), "hist_caps": copy.deepcopy(hist_caps), "in_progress": bool(pending)}

def run_bankroll_tournoi(db: dict, moteurs: list, sel_bets: list) -> dict:
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    migrants = meta.get("_v9_migrants", [])
    scores = {k: {"nom": n, "pts": 0, "cap": 100.0, "rois": [], "paris": 0, "mise": 0.0} for k, n, _ in moteurs}
    hist_caps, cache, valid_n = {n: [0.0] for _, n, _ in moteurs}, {}, 0

    for p in sel_bets:
        clean = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
        if " vs " not in clean: continue
        eq1, eq2 = [x.strip() for x in clean.split(" vs ", 1)]
        code = str(p.get("Code", ""))
        if code not in _CODE_TO_FD: continue
        if code not in cache:
            try: cache[code] = fetch_matches(_CODE_TO_FD[code])[0]
            except Exception: cache[code] = None
        df_l = cache[code]
        if df_l is None or len(df_l) < 15: continue

        sub = df_l[(df_l["HomeTeam"] == eq1) & (df_l["AwayTeam"] == eq2)]
        actual = str(sub.iloc[-1].get("FTR", "")).strip() if not sub.empty else ""
        if actual not in ("H", "D", "A") and ("✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", ""))):
            pr = str(p.get("Pronostic", ""))
            actual = "H" if ("(1)" in pr or f"Victoire {eq1}" in pr) else ("A" if ("(2)" in pr or f"Victoire {eq2}" in pr) else ("D" if ("(N)" in pr or "Nul" in pr) else ""))
        if actual not in ("H", "D", "A"): continue

        cut_idx = int(sub.index[-1]) if not sub.empty else len(df_l)
        df_b = df_l.iloc[:max(15, cut_idx)].reset_index(drop=True)
        c1_o, cn_o, c2_o = float(p["Cotes3"][0]), float(p["Cotes3"][1]), float(p["Cotes3"][2])
        valid_n += 1
        v4c = {**meta.get(code, {}), "_v9_migrants": migrants}
        dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")

        for k, n, _ in moteurs:
            if k == "TONY2":
                tv2 = calc_tony_v2(df_b, eq1, eq2, c1=c1_o, cn=cn_o, c2=c2_o, capital=scores[k]["cap"], tony_params=v4c.get("tony_v2_params"))
                t1, tn, t2 = tv2["p1"] * 100.0, tv2["pn"] * 100.0, tv2["p2"] * 100.0
            elif k == "TONY":
                tv = calc_tony_v1(df_b, eq1, eq2, c1=c1_o, cn=cn_o, c2=c2_o, capital=scores[k]["cap"])
                t1, tn, t2 = tv["p1"] * 100.0, tv["pn"] * 100.0, tv["p2"] * 100.0
            else:
                t1, tn, t2, _, _, _ = eval_match(k, df_b, eq1, eq2, c1_o, cn_o, c2_o, dg, qc, ac, v4c)

            tot = max(1.0, t1 + tn + t2)
            top_side, top_p, c_th, c_re = max([("H", t1, tot / max(1.0, t1), c1_o), ("D", tn, tot / max(1.0, tn), cn_o), ("A", t2, tot / max(1.0, t2), c2_o)], key=lambda x: x[1])
            if top_p >= PROB_MIN_PCT and COTE_MIN <= c_re <= COTE_MAX and scores[k]["cap"] > 1.0:
                cr_safe = max(1.01, c_re)
                m = min(scores[k]["cap"], ((scores[k]["cap"] / 20.0) / (cr_safe - 1.0)) * (float(c_th) / cr_safe))
                scores[k]["paris"] += 1
                scores[k]["mise"] += m
                scores[k]["cap"] += m * (cr_safe - 1.0) if actual == top_side else -m
            hist_caps[n].append(round(scores[k]["cap"] - 100.0, 2))

    if valid_n == 0: return {}
    pts_bar = [len(moteurs) - 1 - i for i in range(len(moteurs))]
    res_j = sorted([(scores[k]["cap"], ((scores[k]["cap"] - 100.0) / max(1.0, scores[k]["mise"])) * 100.0, scores[k]["paris"], k, n, sh) for k, n, sh in moteurs], key=lambda x: (x[0], x[1]), reverse=True)
    for pos, (cf, rf, _, k, _, _) in enumerate(res_j):
        scores[k]["pts"], scores[k]["rois"] = pts_bar[pos], [round(rf, 1)]
    j_txt = [f"**1. Bankroll ({valid_n} matchs)** : " + " | ".join(f"{sh} **{cf:.1f}€** (+{pts_bar[pos]}pt)" for pos, (cf, _, _, _, _, sh) in enumerate(res_j))]
    return _build_snapshot(f"📋 Bankroll ({valid_n} matchs)", False, ["Bankroll"], [], moteurs, scores, j_txt, hist_caps)
                         
