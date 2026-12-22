from algo_v5 import run_evolution
from quant import evolve_quant
from apex import evolve_apex
from oracle import evolve_oracle
from genesis import evolve_genesis
from genesis_core import _DEF_GENES_13
from tony_v2 import evolve_tony_v2
from sim_utils import MIN_BETS_OOS, reliable_score, is_better, simuler_v4, eval_darwin
from auto_train_helpers import (
    GRILLE_V4, MIN_NEW_MATCHES, match_sig, get_unseen_split,
    eval_static_oos, pick_rec, check_polyvalence, check_v7_polyvalence,
)
from auto_train_aba import eval_candidate_on_sample_a

def _blend_local_and_a(roi_loc: float, ok_a: bool, roi_a: float, paris_a: int) -> float:
    if paris_a <= 0:
        return round(float(roi_loc), 1)
    return round(0.55 * float(roi_loc) + 0.45 * float(roi_a), 1)

def process_league(fd, df, old, migrant_pool, split_idx: int, latest_sig: str, db=None, ref_datasets=None, v7_migrants=None, ref_dfs=None):
    df_train = df.iloc[:split_idx].reset_index(drop=True)
    df_oos = df.iloc[max(0, split_idx - 25):].reset_index(drop=True)
    rec_inc = {k: 0 for k in ("v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "tv1", "tv2")}
    deltas = {}

    pv2, rv2 = eval_static_oos(df, split_idx, "v2")
    pv3, rv3 = eval_static_oos(df, split_idx, "v3")
    ptv1, rtv1 = eval_static_oos(df, split_idx, "tv1")

    # 1. V4 (Grille paramétrique B -> Verdict A)
    best_sc, best_r = -9999.0, GRILLE_V4[0]
    for ct, at in GRILLE_V4:
        pt, rt = simuler_v4(df_train, ct, at, start_idx=45)
        sc = reliable_score(rt, pt) if pt >= 8 else (rt - 50.0)
        if sc > best_sc:
            best_sc, best_r = sc, (ct, at)
    bc, ba = best_r
    bp, broi_loc = simuler_v4(df, bc, ba, start_idx=split_idx)
    ok_v4_a, roi_v4_a, pa_v4 = eval_candidate_on_sample_a("v4", (bc, ba), ref_dfs)
    broi = _blend_local_and_a(broi_loc, ok_v4_a, roi_v4_a, pa_v4)
    if (not ok_v4_a) or (old.get("trained") and not is_better(broi, bp, old.get("roi_bt"), old.get("paris_bt"), True)):
        bc, ba, bp, broi = old.get("C", bc), old.get("alpha", ba), old.get("paris_bt", bp), float(old.get("roi_bt", broi))
    else:
        rec_inc["v4"] = 1
    if "roi_bt" in old and round(float(broi) - float(old["roi_bt"]), 1) != 0:
        deltas["v4"] = (round(float(broi) - float(old["roi_bt"]), 1), fd, int(bp) - int(old.get("paris_bt", bp)))

    # 2. V5 Darwin (Évolution B -> Verdict A)
    bg, elo = run_evolution(df_train, n_pop=45, n_gen=25, seed_genome=old.get("darwin_genes"))
    pv5, rv5_loc = eval_darwin(df, bg, elo, start_idx=split_idx)
    ok_v5_a, roi_v5_a, pa_v5 = eval_candidate_on_sample_a("v5", (bg, elo), ref_dfs)
    rv5 = _blend_local_and_a(rv5_loc, ok_v5_a, roi_v5_a, pa_v5)
    fg, fv5, fp5 = pick_rec(fd, old, "v5", "darwin_genes", "darwin_roi", "darwin_paris", bg, rv5, pv5, rec_inc, deltas, is_list=True, extra_ok=ok_v5_a)

    # 3. V6 Quant (Évolution B -> Verdict A)
    bqc, _, _ = evolve_quant(df_train, seed_params=old.get("quant_params"), n_iter=55)
    _, rqc_loc, pqc = evolve_quant(df_oos, seed_params=bqc, n_iter=1)
    ok_v6_a, roi_v6_a, pa_v6 = eval_candidate_on_sample_a("v6", bqc, ref_dfs)
    rqc = _blend_local_and_a(rqc_loc, ok_v6_a, roi_v6_a, pa_v6)
    fq, fqr, fqp = pick_rec(fd, old, "v6", "quant_params", "quant_roi", "quant_paris", bqc, rqc, pqc, rec_inc, deltas, extra_ok=ok_v6_a)

    # 4. V7 Symbolic Apex (Évolution B -> Verdict A harmonisé)
    bax, _, _ = evolve_apex(df_train, darwin_genes=fg, quant_params=fq, seed_apex=old.get("apex_params"), n_iter=45, migrant_pool=v7_migrants)
    _, rax_loc, pax = evolve_apex(df_oos, darwin_genes=fg, quant_params=fq, seed_apex=bax, n_iter=1)
    v7_ok, v7_cross = check_v7_polyvalence(fd, bax, rax_loc, ref_dfs)
    if not v7_ok:
        print(f"🛡️ [{fd}] Candidat V7 rejeté par Échantillon A (local {rax_loc:+.1f}% vs A {v7_cross:+.1f}%)", flush=True)
    rax = _blend_local_and_a(rax_loc, v7_ok, v7_cross, pax)
    fax, faxr, faxp = pick_rec(fd, old, "v7", "apex_params", "apex_roi", "apex_paris", bax, rax, pax, rec_inc, deltas, extra_ok=v7_ok)

    # 5. V9 Genesis (Évolution B -> Verdict A harmonisé sans fuite in-sample)
    bgn, _, _ = evolve_genesis(df_train, seed_genes=old.get("genesis_genes"), migrant_pool=migrant_pool, n_pop=45, n_gen=30, mode="v9_adaptive")
    _, rgn_loc, pgn = evolve_genesis(df_oos, seed_genes=bgn, migrant_pool=[bgn], n_pop=6, n_gen=1, mode="v9_adaptive")
    has_enough_v9 = int(pgn) >= max(4, int(MIN_BETS_OOS))
    if has_enough_v9:
        poly_ok, avg_cross = check_polyvalence(fd, bgn, rgn_loc, ref_datasets)
    else:
        poly_ok, avg_cross = False, 0.0
    poly_blocked = int(not poly_ok)
    if has_enough_v9 and not poly_ok:
        print(f"🛡️ [{fd}] Champion V9 rejeté par Échantillon A (local {rgn_loc:+.1f}% vs A {avg_cross:+.1f}%)", flush=True)
    rgn = _blend_local_and_a(rgn_loc, poly_ok, avg_cross, int(pgn)) if has_enough_v9 else 0.0
    fgn, fgnr, fgnp = pick_rec(fd, old, "v9", "genesis_genes", "genesis_roi", "genesis_paris", bgn, rgn, int(pgn), rec_inc, deltas, is_list=True, extra_ok=poly_ok)
    if not fgn:
        fb_g = list(migrant_pool[0]) if migrant_pool else list(_DEF_GENES_13)
        _, rgn_fb, pgn_fb = evolve_genesis(df_oos, seed_genes=fb_g, migrant_pool=[fb_g], n_pop=4, n_gen=1, mode="v9_adaptive")
        fb_ok, fb_cross = check_polyvalence(fd, fb_g, rgn_fb, ref_datasets) if int(pgn_fb) >= 4 else (False, 0.0)
        fgn = [round(float(x), 4) for x in fb_g]
        fgnr = _blend_local_and_a(rgn_fb, fb_ok, fb_cross, int(pgn_fb)) if int(pgn_fb) >= 4 else 0.0
        fgnp = int(pgn_fb)

    # 6. V8 Oracle (Évolution B -> Verdict A)
    mt = {"C": float(bc), "alpha": round(float(ba), 2), "darwin_genes": fg, "quant_params": fq, "apex_params": fax, "genesis_genes": fgn, "_v7_migrants": v7_migrants or [], "_v9_migrants": migrant_pool or []}
    bor, _, _ = evolve_oracle(df_train, v4c=mt, seed_oracle=old.get("oracle_params"), n_iter=40)
    _, ror_loc, por = evolve_oracle(df_oos, v4c=mt, seed_oracle=bor, n_iter=1)
    ok_v8_a, roi_v8_a, pa_v8 = eval_candidate_on_sample_a("v8", bor, ref_dfs, meta_ctx=mt)
    ror = _blend_local_and_a(ror_loc, ok_v8_a, roi_v8_a, pa_v8)
    for_, forr, forp = pick_rec(fd, old, "v8", "oracle_params", "oracle_roi", "oracle_paris", bor, ror, por, rec_inc, deltas, extra_ok=ok_v8_a)

    # 7. Tony v2 (Évolution B -> Verdict A)
    btv2, _, _ = evolve_tony_v2(df_train, seed_params=old.get("tony_v2_params"), n_iter=28, n_gen_evo=12, db=db, league_code=fd)
    _, rtv2_loc, ptv2 = evolve_tony_v2(df_oos, seed_params=btv2, n_iter=1, n_gen_evo=1, db=db, league_code=fd)
    ok_tv2_a, roi_tv2_a, pa_tv2 = eval_candidate_on_sample_a("tv2", btv2, ref_dfs)
    rtv2 = _blend_local_and_a(rtv2_loc, ok_tv2_a, roi_tv2_a, pa_tv2) if int(ptv2) >= 3 else 0.0
    ftv2, ftv2r, ftv2p = pick_rec(fd, old, "tv2", "tony_v2_params", "tony_v2_roi", "tony_v2_paris", btv2, rtv2, int(ptv2), rec_inc, deltas, extra_ok=(ok_tv2_a and int(ptv2) >= 3))

    meta_entry = {
        "C": float(bc), "alpha": round(float(ba), 2), "trained": True, "last_trained_sig": latest_sig,
        "v2_roi": rv2, "v2_paris": int(pv2), "v3_roi": rv3, "v3_paris": int(pv3), "tony_v1_roi": rtv1, "tony_v1_paris": int(ptv1),
        "roi_bt": round(float(broi), 1), "paris_bt": int(bp), "darwin_genes": fg, "darwin_roi": fv5, "darwin_paris": fp5,
        "quant_params": fq, "quant_roi": fqr, "quant_paris": fqp, "apex_params": fax, "apex_roi": faxr, "apex_paris": faxp,
        "oracle_params": for_, "oracle_roi": forr, "oracle_paris": forp, "genesis_genes": fgn, "genesis_roi": fgnr, "genesis_paris": fgnp,
        "tony_v2_params": ftv2, "tony_v2_roi": ftv2r, "tony_v2_paris": ftv2p,
    }
    rois = {"v2": rv2, "v3": rv3, "v4": round(float(broi), 1), "v5": fv5, "v6": fqr, "v7": faxr, "v8": forr, "v9": fgnr, "tv1": rtv1, "tv2": ftv2r}
    paris = int(pv2) + int(pv3) + int(bp) + int(fp5) + int(fqp) + int(faxp) + int(forp) + int(fgnp) + int(ptv1) + int(ftv2p)
    v7_champ = (reliable_score(faxr, faxp), fax) if (faxp >= MIN_BETS_OOS and v7_ok and isinstance(fax, dict)) else None
    v9_champ = (reliable_score(fgnr, fgnp), fgn) if (fgnp >= MIN_BETS_OOS and poly_ok) else None
    return meta_entry, rois, paris, rec_inc, deltas, v9_champ, poly_blocked, v7_champ
