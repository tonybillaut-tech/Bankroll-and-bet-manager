from auto_train_aba import eval_candidate_on_sample_a
from auto_train_helpers import pick_rec
from auto_train_v9 import run_v9_genesis_step
from genesis_core import _DEF_GENES_13
from oracle import evolve_oracle
from quant import evolve_quant

TRAIN_ARCHIVED_ENGINES = False


def run_archived_engines_step(
    fd,
    df_train,
    df_oos,
    old,
    migrant_pool,
    ref_datasets,
    rec_inc,
    deltas,
    blend_fn,
    gate_fn,
    ref_dfs,
    v7_migrants,
    bc,
    ba,
    fg,
    fax,
    min_a_bets: int,
    min_a_roi: float,
):
    if not TRAIN_ARCHIVED_ENGINES:
        return {
            "fq": old.get("quant_params"),
            "fqr": float(old.get("quant_roi", 0.0) or 0.0),
            "fqp": int(old.get("quant_paris", 0) or 0),
            "fgn": old.get("genesis_genes") or list(_DEF_GENES_13),
            "fgnr": float(old.get("genesis_roi", 0.0) or 0.0),
            "fgnp": int(old.get("genesis_paris", 0) or 0),
            "poly_blocked": False,
            "v9_champ": None,
            "for_": old.get("oracle_params"),
            "forr": float(old.get("oracle_roi", 0.0) or 0.0),
            "forp": int(old.get("oracle_paris", 0) or 0),
        }

    # 3. V6 Quant
    bqc, _, _ = evolve_quant(df_train, seed_params=old.get("quant_params"), n_iter=55)
    _, rqc_loc, pqc = evolve_quant(df_oos, seed_params=bqc, n_iter=1)
    ok_v6_a, roi_v6_a, pa_v6 = eval_candidate_on_sample_a(
        "v6", bqc, ref_dfs, min_bets_a=min_a_bets, min_roi_a=min_a_roi
    )
    gate_v6 = gate_fn(ok_v6_a, roi_v6_a, pa_v6)
    rqc = blend_fn(rqc_loc, gate_v6, roi_v6_a, pa_v6)
    fq, fqr, fqp = pick_rec(
        fd, old, "v6", "quant_params", "quant_roi", "quant_paris",
        bqc, rqc, pqc, rec_inc, deltas, extra_ok=gate_v6,
    )

    # 5. V9 Genesis
    fgn, fgnr, fgnp, poly_blocked, v9_champ = run_v9_genesis_step(
        fd, df_train, df_oos, old, migrant_pool, ref_datasets,
        rec_inc, deltas, blend_fn, ref_dfs=ref_dfs,
    )

    # 6. V8 Oracle
    mt = {
        "C": float(bc),
        "alpha": round(float(ba), 2),
        "darwin_genes": fg,
        "quant_params": fq,
        "apex_params": fax,
        "genesis_genes": fgn,
        "_v7_migrants": v7_migrants or [],
        "_v9_migrants": migrant_pool or [],
    }
    bor, _, _ = evolve_oracle(df_train, v4c=mt, seed_oracle=old.get("oracle_params"), n_iter=40)
    _, ror_loc, por = evolve_oracle(df_oos, v4c=mt, seed_oracle=bor, n_iter=1)
    ok_v8_a, roi_v8_a, pa_v8 = eval_candidate_on_sample_a(
        "v8", bor, ref_dfs, meta_ctx=mt, min_bets_a=min_a_bets, min_roi_a=min_a_roi
    )
    gate_v8 = gate_fn(ok_v8_a, roi_v8_a, pa_v8)
    ror = blend_fn(ror_loc, gate_v8, roi_v8_a, pa_v8)
    for_, forr, forp = pick_rec(
        fd, old, "v8", "oracle_params", "oracle_roi", "oracle_paris",
        bor, ror, por, rec_inc, deltas, extra_ok=gate_v8,
    )

    return {
        "fq": fq, "fqr": fqr, "fqp": fqp,
        "fgn": fgn, "fgnr": fgnr, "fgnp": fgnp,
        "poly_blocked": poly_blocked, "v9_champ": v9_champ,
        "for_": for_, "forr": forr, "forp": forp,
    }
