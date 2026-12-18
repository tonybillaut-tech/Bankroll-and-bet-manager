from moteur import calc_v2, calc_v3_dixon_coles
from algo_v5 import run_evolution
from quant import evolve_quant
from apex import evolve_apex, eval_apex_on_df
from oracle import evolve_oracle
from genesis import evolve_genesis
from genesis_core import _DEF_GENES_13, _eval_single_genome
from tony_v1 import calc_tony_v1
from tony_v2 import evolve_tony_v2
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX
from sim_utils import MIN_BETS_OOS, reliable_score, is_better, simuler_v4, eval_darwin

GRILLE_V4 = [(0.2, 0.70), (0.5, 0.50), (0.5, 0.80), (1.0, 0.70), (1.0, 0.90), (2.0, 0.85)]
MIN_NEW_MATCHES = 4

def match_sig(row) -> str:
    return f"{str(row.get('Date', ''))[:10]}|{str(row.get('HomeTeam', '')).strip()}|{str(row.get('AwayTeam', '')).strip()}"

def get_unseen_split(df, old: dict) -> tuple[int, int, str]:
    latest_sig = match_sig(df.iloc[-1])
    last_sig = str(old.get("last_trained_sig") or "").strip()
    if not last_sig:
        split_idx = max(65, int(len(df) * 0.70))
        return split_idx, len(df) - split_idx, latest_sig
    found_idx = next((i for i in range(len(df) - 1, -1, -1) if match_sig(df.iloc[i]) == last_sig), -1)
    if found_idx == -1:
        split_idx = max(65, int(len(df) * 0.70))
        return split_idx, len(df) - split_idx, latest_sig
    return max(65, found_idx + 1), (len(df) - 1) - found_idx, latest_sig

def _eval_static_oos(df, start_idx: int, kind: str) -> tuple[int, float]:
    has_odds = {"B365H", "B365D", "B365A"}.issubset(df.columns)
    cap, mise_tot, paris = 100.0, 0.0, 0
    for i in range(start_idx, len(df)):
        row = df.iloc[i]
        ftr = row["FTR"]
        if ftr not in ("H", "D", "A"):
            continue
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        sub = df.iloc[:i]
        if kind == "v2":
            t1, tn, t2 = calc_v2(sub, row["HomeTeam"], row["AwayTeam"])[:3]
        elif kind == "v3":
            t1, tn, t2 = calc_v3_dixon_coles(sub.tail(120), row["HomeTeam"], row["AwayTeam"])[:3]
        else:
            tv = calc_tony_v1(sub, row["HomeTeam"], row["AwayTeam"], c1=c1_o, cn=cn_o, c2=c2_o)
            t1, tn, t2 = tv["p1"] * 100.0, tv["pn"] * 100.0, tv["p2"] * 100.0
        tot = max(1.0, t1 + tn + t2)
        side, top_p, c_th, c_re = max([("H", t1, tot / max(1.0, t1), c1_o), ("D", tn, tot / max(1.0, tn), cn_o), ("A", t2, tot / max(1.0, t2), c2_o)], key=lambda x: x[1])
        if top_p >= PROB_MIN_PCT and COTE_MIN <= c_re <= COTE_MAX and cap > 1.0:
            cr_s = max(1.01, c_re)
            m = min(cap, ((cap / 20.0) / (cr_s - 1.0)) * (c_th / cr_s))
            paris += 1; mise_tot += m
            cap += m * (cr_s - 1.0) if ftr == side else -m
    return paris, (round(((cap - 100.0) / max(1.0, mise_tot)) * 100.0, 1) if paris > 0 else 0.0)

def _pick_rec(fd, old, k_rec, k_g, k_r, k_p, new_g, new_r, new_p, rec_inc, deltas, is_list=False, extra_ok=True):
    if (old.get(k_g) and not is_better(new_r, new_p, old.get(k_r), old.get(k_p), True)) or not extra_ok:
        fg, fr, fp = old.get(k_g), float(old.get(k_r, new_r)), int(old.get(k_p, new_p))
    else:
        fg = [round(float(x), 4) for x in new_g] if is_list else (list(new_g) if isinstance(new_g, tuple) else new_g)
        fr, fp = round(float(new_r), 1), int(new_p)
        rec_inc[k_rec] = 1
    if k_r in old and round(fr - float(old[k_r]), 1) != 0:
        deltas[k_rec] = (round(fr - float(old[k_r]), 1), fd, fp - int(old.get(k_p, fp)))
    return fg, fr, fp

def _check_polyvalence(fd, genes, local_roi, ref_datasets: dict) -> tuple[bool, float]:
    others = [ds for k, ds in (ref_datasets or {}).items() if k != fd]
    if not others:
        return True, local_roi
    poly_w = float(genes[12]) if len(genes) >= 13 else 0.35
    cross_rois = [_eval_single_genome(genes, f, t, o)[1] for f, t, o in others[:4]]
    avg_cross = sum(cross_rois) / len(cross_rois)
    if avg_cross < -12.0:
        return False, avg_cross
    blended = (1.0 - poly_w) * local_roi + poly_w * avg_cross
    return blended > 0.0, round(avg_cross, 1)

def _check_v7_polyvalence(fd, cfg: dict, local_roi: float, ref_dfs: dict) -> tuple[bool, float]:
    others = [df_r for k, df_r in (ref_dfs or {}).items() if k != fd]
    if not others:
        return True, local_roi
    res = [eval_apex_on_df(cfg, df_r) for df_r in others[:4]]
    active_rois = [r for r, p in res if p >= 2]
    if not active_rois:
        return True, local_roi
    avg_cross = sum(active_rois) / len(active_rois)
    if avg_cross < -15.0:
        return False, round(avg_cross, 1)
    blended = 0.70 * local_roi + 0.30 * avg_cross
    return blended > 0.0, round(avg_cross, 1)

def process_league(fd, df, old, migrant_pool, split_idx: int, latest_sig: str, db=None, ref_datasets=None, v7_migrants=None, ref_dfs=None):
    df_train = df.iloc[:split_idx].reset_index(drop=True)
    df_oos = df.iloc[max(0, split_idx - 60):].reset_index(drop=True)
    rec_inc = {k: 0 for k in ("v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "tv1", "tv2")}
    deltas = {}

    pv2, rv2 = _eval_static_oos(df, split_idx, "v2")
    pv3, rv3 = _eval_static_oos(df, split_idx, "v3")
    ptv1, rtv1 = _eval_static_oos(df, split_idx, "tv1")

    best_sc, best_r = -9999.0, GRILLE_V4[0]
    for ct, at in GRILLE_V4:
        pt, rt = simuler_v4(df_train, ct, at, start_idx=45)
        sc = reliable_score(rt, pt) if pt >= 8 else (rt - 50.0)
        if sc > best_sc:
            best_sc, best_r = sc, (ct, at)
    bc, ba = best_r
    bp, broi = simuler_v4(df, bc, ba, start_idx=split_idx)
    if old.get("trained") and not is_better(broi, bp, old.get("roi_bt"), old.get("paris_bt"), True):
        bc, ba, bp, broi = old.get("C", bc), old.get("alpha", ba), old.get("paris_bt", bp), float(old.get("roi_bt", broi))
    else:
        rec_inc["v4"] = 1
    if "roi_bt" in old and round(float(broi) - float(old["roi_bt"]), 1) != 0:
        deltas["v4"] = (round(float(broi) - float(old["roi_bt"]), 1), fd, int(bp) - int(old.get("paris_bt", bp)))

    bg, elo = run_evolution(df_train, n_pop=45, n_gen=25, seed_genome=old.get("darwin_genes"))
    pv5, rv5 = eval_darwin(df, bg, elo, start_idx=split_idx)
    fg, fv5, fp5 = _pick_rec(fd, old, "v5", "darwin_genes", "darwin_roi", "darwin_paris", bg, rv5, pv5, rec_inc, deltas, is_list=True)

    bqc, _, _ = evolve_quant(df_train, seed_params=old.get("quant_params"), n_iter=55)
    _, rqc, pqc = evolve_quant(df_oos, seed_params=bqc, n_iter=1)
    fq, fqr, fqp = _pick_rec(fd, old, "v6", "quant_params", "quant_roi", "quant_paris", bqc, rqc, pqc, rec_inc, deltas)

    bax, _, _ = evolve_apex(df_train, darwin_genes=fg, quant_params=fq, seed_apex=old.get("apex_params"), n_iter=45, migrant_pool=v7_migrants)
    _, rax, pax = evolve_apex(df_oos, darwin_genes=fg, quant_params=fq, seed_apex=bax, n_iter=1)
    v7_ok, v7_cross = _check_v7_polyvalence(fd, bax, rax, ref_dfs)
    if not v7_ok:
        print(f"🛡️ [{fd}] Candidat V7 rejeté par polyvalence (local {rax:+.1f}% mais ailleurs {v7_cross:+.1f}%)", flush=True)
    fax, faxr, faxp = _pick_rec(fd, old, "v7", "apex_params", "apex_roi", "apex_paris", bax, rax, pax, rec_inc, deltas, extra_ok=v7_ok)

    mt = {"C": float(bc), "alpha": round(float(ba), 2), "darwin_genes": fg, "quant_params": fq, "apex_params": fax}
    bor, _, _ = evolve_oracle(df_train, v4c=mt, seed_oracle=old.get("oracle_params"), n_iter=40)
    _, ror, por = evolve_oracle(df_oos, v4c=mt, seed_oracle=bor, n_iter=1)
    for_, forr, forp = _pick_rec(fd, old, "v8", "oracle_params", "oracle_roi", "oracle_paris", bor, ror, por, rec_inc, deltas)

    bgn, rgn_tr, pgn_tr = evolve_genesis(df_train, seed_genes=old.get("genesis_genes"), migrant_pool=migrant_pool, n_pop=45, n_gen=30, mode="v9_adaptive")
    _, rgn, pgn = evolve_genesis(df_oos, seed_genes=bgn, migrant_pool=[bgn], n_pop=6, n_gen=1, mode="v9_adaptive")
    if pgn < 4:
        rgn, pgn = rgn_tr, pgn_tr
    poly_ok, avg_cross = _check_polyvalence(fd, bgn, rgn, ref_datasets)
    poly_blocked = int(not poly_ok)
    if not poly_ok:
        print(f"🛡️ [{fd}] Champion V9 rejeté par le gène polyvalence (ROI local {rgn:+.1f}% mais ailleurs {avg_cross:+.1f}%)", flush=True)
    fgn, fgnr, fgnp = _pick_rec(fd, old, "v9", "genesis_genes", "genesis_roi", "genesis_paris", bgn, rgn, pgn, rec_inc, deltas, is_list=True, extra_ok=poly_ok)
    if not fgn:
        fb_g = list(migrant_pool[0]) if migrant_pool else list(_DEF_GENES_13)
        _, rgn_fb, pgn_fb = evolve_genesis(df_oos, seed_genes=fb_g, migrant_pool=[fb_g], n_pop=4, n_gen=1, mode="v9_adaptive")
        fgn, fgnr, fgnp = [round(float(x), 4) for x in fb_g], round(float(rgn_fb), 1), int(pgn_fb)

    btv2, rtv2_tr, ptv2_tr = evolve_tony_v2(df_train, seed_params=old.get("tony_v2_params"), n_iter=28, n_gen_evo=12, db=db, league_code=fd)
    _, rtv2, ptv2 = evolve_tony_v2(df_oos, seed_params=btv2, n_iter=1, n_gen_evo=1, db=db, league_code=fd)
    if ptv2 < 3:
        rtv2, ptv2 = rtv2_tr, ptv2_tr
    ftv2, ftv2r, ftv2p = _pick_rec(fd, old, "tv2", "tony_v2_params", "tony_v2_roi", "tony_v2_paris", btv2, rtv2, ptv2, rec_inc, deltas)

    meta_entry = {
        "C": float(bc), "alpha": round(float(ba), 2), "trained": True, "last_trained_sig": latest_sig,
        "v2_roi": rv2, "v2_paris": int(pv2), "v3_roi": rv3, "v3_paris": int(pv3), "tony_v1_roi": rtv1, "tony_v1_paris": int(ptv1),
        "roi_bt": round(float(broi), 1), "paris_bt": int(bp), "darwin_genes": fg, "darwin_roi": fv5, "darwin_paris": fp5,
        "quant_params": fq, "quant_roi": fqr, "quant_paris": fqp, "apex_params": fax, "apex_roi": faxr, "apex_paris": faxp,
        "oracle_params": for_, "oracle_roi": forr, "oracle_paris": forp, "genesis_genes": fgn, "genesis_roi": fgnr, "genesis_paris": fgnp,
        "tony_v2_params": ftv2, "tony_v2_roi": ftv2r, "tony_v2_paris": ftv2p,
    }
