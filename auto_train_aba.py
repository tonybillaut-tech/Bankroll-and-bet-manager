import numpy as np
from sim_utils import simuler_v4, eval_darwin
from quant import evolve_quant
from apex import evolve_apex
from oracle import evolve_oracle
from genesis import evolve_genesis
from tony_v2 import evolve_tony_v2

def eval_candidate_on_sample_a(kind: str, cand, ref_dfs: dict, meta_ctx: dict | None = None) -> tuple[bool, float, int]:
    """
    Évalue n'importe quel moteur candidat sur l'Échantillon A (ligues disjointes de B).
    Retourne (valide_sur_A, roi_moyen_A, paris_total_A).
    """
    if not isinstance(ref_dfs, dict) or not ref_dfs:
        return True, 0.0, 0

    rois_a, paris_a = [], 0
    for code_a, df_a in ref_dfs.items():
        if df_a is None or len(df_a) < 65:
            continue
        sp_a = max(45, int(len(df_a) * 0.65))
        df_oos_a = df_a.iloc[max(0, sp_a - 40):].reset_index(drop=True)
        try:
            if kind == "v4":
                p, r = simuler_v4(df_a, cand[0], cand[1], start_idx=sp_a)
            elif kind == "v5":
                p, r = eval_darwin(df_a, cand[0], cand[1], start_idx=sp_a)
            elif kind == "v6":
                _, r, p = evolve_quant(df_oos_a, seed_params=cand, n_iter=1)
            elif kind == "v7":
                _, r, p = evolve_apex(df_oos_a, darwin_genes=(meta_ctx or {}).get("darwin_genes"), quant_params=(meta_ctx or {}).get("quant_params"), seed_apex=cand, n_iter=1)
            elif kind == "v8":
                _, r, p = evolve_oracle(df_oos_a, v4c=meta_ctx or {}, seed_oracle=cand, n_iter=1)
            elif kind == "v9":
                _, r, p = evolve_genesis(df_oos_a, seed_genes=cand, migrant_pool=[cand], n_pop=4, n_gen=1, mode="v9_adaptive")
            elif kind == "tv2":
                _, r, p = evolve_tony_v2(df_oos_a, seed_params=cand, n_iter=1, n_gen_evo=1, league_code=code_a)
            else:
                continue
            if int(p) >= 2:
                rois_a.append(float(r))
                paris_a += int(p)
        except Exception:
            continue

    if not rois_a:
        return True, 0.0, 0

    avg_a = round(float(np.mean(rois_a)), 1)
    # Rejette tout modèle qui s'effondre (< -4.0% de ROI moyen) sur l'Échantillon A
    ok_a = (avg_a >= -4.0)
    return ok_a, avg_a, paris_a
