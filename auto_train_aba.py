import numpy as np
from apex import evolve_apex
from genesis import evolve_genesis
from oracle import evolve_oracle
from quant import evolve_quant
from sim_utils import eval_darwin, simuler_v4
from tony_v2 import evolve_tony_v2


def eval_candidate_on_sample_a(
    kind: str,
    cand,
    ref_dfs: dict,
    meta_ctx: dict | None = None,
    min_bets_a: int = 12,
    min_leagues_active: int = 2,
) -> tuple[bool, float, int]:
    """
    Évalue un moteur candidat sur l'Échantillon A (ligues disjointes de B).
    Exige un volume minimal de paris, une activation sur au moins 2 ligues
    et un ROI pondéré borné >= -3.0 %.
    """
    if not isinstance(ref_dfs, dict) or not ref_dfs:
        return True, 0.0, 0

    rois_a, weights_a, paris_a = [], [], 0
    for code_a, df_a in ref_dfs.items():
        if df_a is None or len(df_a) < 65:
            continue

        sp_a = max(45, int(len(df_a) * 0.65))
        # Fenêtre d'échauffement stricte avant sp_a pour les moteurs itératifs
        df_oos_a = df_a.iloc[max(0, sp_a - 30) :].reset_index(drop=True)

        try:
            if kind == "v4":
                p, r = simuler_v4(df_a, cand[0], cand[1], start_idx=sp_a)
            elif kind == "v5":
                p, r = eval_darwin(df_a, cand[0], cand[1], start_idx=sp_a)
            elif kind == "v6":
                _, r, p = evolve_quant(df_oos_a, seed_params=cand, n_iter=1)
            elif kind == "v7":
                _, r, p = evolve_apex(
                    df_oos_a,
                    darwin_genes=(meta_ctx or {}).get("darwin_genes"),
                    quant_params=(meta_ctx or {}).get("quant_params"),
                    seed_apex=cand,
                    n_iter=1,
                )
            elif kind == "v8":
                _, r, p = evolve_oracle(
                    df_oos_a, v4c=meta_ctx or {}, seed_oracle=cand, n_iter=1
                )
            elif kind == "v9":
                _, r, p = evolve_genesis(
                    df_oos_a,
                    seed_genes=cand,
                    migrant_pool=[cand],
                    n_pop=4,
                    n_gen=1,
                    mode="v9_adaptive",
                )
            elif kind == "tv2":
                _, r, p = evolve_tony_v2(
                    df_oos_a,
                    seed_params=cand,
                    n_iter=1,
                    n_gen_evo=1,
                    league_code=code_a,
                )
            else:
                continue

            p_int = int(p)
            if p_int >= 1:
                # Bornage du ROI par ligue [-50%, +60%] pour neutraliser les outliers
                r_clamped = float(np.clip(float(r), -50.0, 60.0))
                rois_a.append(r_clamped)
                weights_a.append(p_int)
                paris_a += p_int
        except Exception:
            continue

    # Vérification volume total + polyvalence multi-ligues sur A
    active_req = min(min_leagues_active, len(ref_dfs))
    if len(rois_a) < active_req or paris_a < min_bets_a:
        return False, 0.0, paris_a

    avg_a = round(float(np.average(rois_a, weights=weights_a)), 1)
    ok_a = avg_a >= -3.0
    return ok_a, avg_a, paris_a
