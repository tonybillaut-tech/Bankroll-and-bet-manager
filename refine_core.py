import streamlit as st
from ana_core import eval_match
from algo_v5 import run_evolution
from quant import evolve_quant
from apex import evolve_apex
from oracle import evolve_oracle
from genesis import evolve_genesis
from tony_v2 import evolve_tony_v2

def get_refine_factor(res, dnb, target_lbl=None):
    ref = res.get("ref")
    if not ref:
        return 1.0, ""
    eq1, eq2, c1, cn, c2 = res["eq1"], res["eq2"], res["c1"], res["cn"], res["c2"]
    tot_b = max(1.0, res["t1"] + res["tn"] + res["t2"])
    base_c = [(f"1 DNB ({eq1})", 1.0 + res["t2"]/max(1.0, res["t1"]), c1*(cn-1)/cn), (f"2 DNB ({eq2})", 1.0 + res["t1"]/max(1.0, res["t2"]), c2*(cn-1)/cn)] if dnb else [(f"Victoire {eq1} (1)", tot_b/max(1.0, res["t1"]), c1), ("Match Nul (N)", tot_b/max(1.0, res["tn"]), cn), (f"Victoire {eq2} (2)", tot_b/max(1.0, res["t2"]), c2)]
    base_edges = {lbl: ((cr / ct) - 1.0) * 100.0 for lbl, ct, cr in base_c if ((cr / ct) - 1.0) * 100.0 >= 5.0 and cr >= 1.40}
    inv_s = (1.0 / c1) + (1.0 / cn) + (1.0 / c2)
    mkt = {"1": round((1.0 / c1) * 100 / inv_s, 1), "N": round((1.0 / cn) * 100 / inv_s, 1), "2": round((1.0 / c2) * 100 / inv_s, 1)}
    votes = {it["vb"][1]: 0 for it in ref if it["vb"]}
    for it in ref:
        if it["vb"]:
            votes[it["vb"][1]] += 1
    if not votes:
        return 0.0, "Abstention 3/3"
    top_lbl, nb_v = max(votes.items(), key=lambda x: x[1])
    if (target_lbl and top_lbl != target_lbl) or (base_edges and top_lbl not in base_edges):
        return 0.0, f"Contradiction → {top_lbl}"
    side_k = "1" if "(1)" in top_lbl or "1 DNB" in top_lbl else ("2" if "(2)" in top_lbl or "2 DNB" in top_lbl else "N")
    avg_p = sum(it[f"p{side_k.lower()}"] for it in ref) / len(ref)
    if mkt[side_k] < avg_p * 0.65 or base_edges.get(top_lbl, 0.0) >= 45.0:
        return 0.50, "Cote Fraîche 50%"
    return (1.0, "Confirmé 3/3") if nb_v == 3 else ((0.75, "Confirmé 2/3 (75%)") if nb_v == 2 else (0.50, "Isolé 1/3 (50%)"))

def _norm_mot(name: str) -> str:
    s = str(name or "").lower()
    for tag, key in (("v4", "v4"), ("v5", "v5"), ("darwin", "v5"), ("v6", "v6"), ("quant", "v6"), ("v7", "v7"), ("symbolic", "v7"), ("apex", "v7"), ("v8", "v8"), ("oracle", "v8"), ("v9", "v9"), ("genesis", "v9"), ("tv2", "tv2"), ("tony (v2)", "tv2"), ("tony 2", "tv2")):
        if tag in s:
            return key
    return s.replace("🛠️", "").strip()

def _extract_custom_meta(ccfg) -> tuple[float, str]:
    if not isinstance(ccfg, dict):
        return 0.0, "🏦 Calibré Bankroll"

    score = 0.0
    for k in ("roi_bt", "roi", "note_20", "score_20", "win_rate", "taux_reussite"):
        if ccfg.get(k) is not None:
            try:
                score = float(ccfg[k])
                break
            except (TypeError, ValueError):
                pass

    parts = ["🏦 Calibré Bankroll"]
    for wk in ("win_rate", "taux_reussite", "acc", "accuracy"):
        if ccfg.get(wk) is not None:
            try:
                wr = float(ccfg[wk])
                if 0 < wr <= 1.0:
                    wr *= 100.0
                if wr > 0:
                    parts.append(f"Réussite {wr:.1f}%")
                break
            except (TypeError, ValueError):
                pass

    for nk in ("note_20", "score_20", "note"):
        if ccfg.get(nk) is not None:
            try:
                n20 = float(ccfg[nk])
                if n20 > 0:
                    parts.append(f"Note {n20:.1f}/20")
                break
            except (TypeError, ValueError):
                pass

    for rk in ("roi_bt", "roi"):
        if ccfg.get(rk) is not None:
            try:
                rv = float(ccfg[rk])
                if abs(rv) > 0.01:
                    parts.append(f"ROI {rv:+.1f}%")
                break
            except (TypeError, ValueError):
                pass

    return score, " • ".join(parts)

def run_top3_refine(df, eq1, eq2, c1, cn, c2, dnb, v4c, bar, selected_moteur=None):
    sub = df[(df["HomeTeam"].isin([eq1, eq2])) | (df["AwayTeam"].isin([eq1, eq2]))].reset_index(drop=True)
    df_fit = sub if len(sub) >= 16 else df
    dg, qc, ac, oc = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params"), v4c.get("oracle_params")
    gn, tv2 = v4c.get("genesis_genes"), v4c.get("tony_v2_params")

    cands_m = [
        (float(v4c.get("roi_bt") or -999), "🤖 V4", None),
        (float(v4c.get("darwin_roi") or -998), "🦖 V5", None),
        (float(v4c.get("quant_roi") or -997), "⚛️ V6", None),
        (float(v4c.get("apex_roi") or -996), "🧪 V7", None),
        (float(v4c.get("oracle_roi") or -995), "🌌 V8", None),
        (float(v4c.get("genesis_roi") or -994), "🧬 V9", None),
        (float(v4c.get("tony_v2_roi") or -993), "🎯 Tv2", None),
    ]
    custom_algos = v4c.get("_user_custom_algos") if isinstance(v4c.get("_user_custom_algos"), dict) else {}
    for cname, ccfg in custom_algos.items():
        c_score, c_badge = _extract_custom_meta(ccfg)
        cands_m.append((c_score, f"🛠️ {cname}", c_badge))

    sel_mot = selected_moteur or st.session_state.get("ana_moteur")
    sel_key = _norm_mot(sel_mot) if sel_mot else ""

    top3 = []
    used_keys = set()
    if sel_mot:
        matched = next(((r, m, b) for r, m, b in cands_m if _norm_mot(m) == sel_key), None)
        if matched:
            top3.append(matched)
        else:
            is_cust = "🛠️" in str(sel_mot)
            top3.append((0.0, str(sel_mot), "🏦 Calibré Bankroll" if is_cust else None))
        used_keys.add(sel_key)

    for r, m, b in sorted(cands_m, key=lambda x: x[0], reverse=True):
        k = _norm_mot(m)
        if k not in used_keys:
            top3.append((r, m, b))
            used_keys.add(k)
        if len(top3) == 3:
            break

    names = [m for _, m, _ in top3]
    if any(x in n for n in names for x in ("V5", "V7", "V8")):
        bar.progress(0.20, text="🦖 V5 Darwin...")
        try:
            dg, _ = run_evolution(df_fit, n_pop=16, n_gen=10, seed_genome=dg)
        except Exception:
            pass
    if any(x in n for n in names for x in ("V6", "V7", "V8")):
        bar.progress(0.38, text="⚛️ V6 Quant...")
        try:
            qc, _, _ = evolve_quant(df_fit, seed_params=qc, n_iter=10)
        except Exception:
            pass
    if any(x in n for n in names for x in ("V7", "V8")):
        bar.progress(0.55, text="🧪 V7 Symbolic...")
        try:
            ac, _, _ = evolve_apex(df_fit, darwin_genes=dg, quant_params=qc, seed_apex=ac, n_iter=10)
        except Exception:
            pass
    if any("V9" in n for n in names):
        bar.progress(0.70, text="🧬 V9 Genesis...")
        try:
            gn, _, _ = evolve_genesis(df_fit, seed_genes=gn, n_pop=16, n_gen=10, mode="v9_adaptive")
        except Exception:
            pass
    if any(x in n for n in names for x in ("Tv2", "Tony (v2)", "Tony 2")):
        bar.progress(0.82, text="🎯 Tony v2...")
        try:
            tv2, _, _ = evolve_tony_v2(df_fit, seed_params=tv2, n_iter=10, n_gen_evo=5)
        except Exception:
            pass

    meta_loc = {**v4c, "darwin_genes": dg, "quant_params": qc, "apex_params": ac, "oracle_params": oc, "genesis_genes": gn, "tony_v2_params": tv2}
    if any("V8" in n for n in names):
        bar.progress(0.90, text="🌌 V8 Oracle...")
        try:
            if not isinstance(oc, dict) or not oc:
                oc, _, _ = evolve_oracle(df_fit, v4c=meta_loc, seed_oracle=oc, n_iter=4)
                meta_loc["oracle_params"] = oc
        except Exception:
            pass

    bar.progress(0.96, text="⚖️ Synthèse Top 3...")
    out = []
    for roi_m, name_m, badge_m in top3:
        try:
            t1, tn, t2, _, _, _ = eval_match(name_m, df, eq1, eq2, c1, cn, c2, dg, qc, ac, meta_loc)
        except Exception:
            continue
        tot = max(1.0, t1 + tn + t2)
        cands = [(f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1*(cn-1)/cn), (f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2*(cn-1)/cn)] if dnb else [(f"Victoire {eq1} (1)", tot/max(1.0, t1), c1), ("Match Nul (N)", tot/max(1.0, tn), cn), (f"Victoire {eq2} (2)", tot/max(1.0, t2), c2)]
        vbs = [(round(((cr / ct) - 1.0) * 100.0, 1), lbl) for lbl, ct, cr in cands if ((cr / ct) - 1.0) * 100.0 >= 5.0 and cr >= 1.40]
        out.append({
            "mot": name_m,
            "roi": roi_m,
            "roi_lbl": badge_m or f"ROI {roi_m:+.1f}%",
            "p1": round(t1, 1),
            "pn": round(tn, 1),
            "p2": round(t2, 1),
            "vb": max(vbs, default=None),
            "n": len(df_fit),
        })
    return out

