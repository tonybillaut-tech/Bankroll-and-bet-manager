import pandas as pd
from auto_train_helpers import check_polyvalence, pick_rec
from genesis import evolve_genesis
from genesis_core import _DEF_GENES_13
from sim_utils import reliable_score


def run_v9_genesis_step(
    fd,
    df_train,
    df_oos,
    old,
    migrant_pool,
    ref_datasets,
    rec_inc,
    deltas,
    blend_fn,
    ref_dfs=None,
):
    # Amorçage multi-ligues à froid : si le pool de migrants est insuffisant (< 2),
    # on ajoute 1 ligue témoin (via ref_dfs) à df_train, tout en gardant les 3 autres vierges pour A.
    df_evo = df_train
    eval_ref_datasets = ref_datasets
    if (
        len(migrant_pool or []) < 2
        and isinstance(ref_dfs, dict)
        and isinstance(ref_datasets, dict)
        and len(ref_dfs) >= 3
    ):
        common_keys = sorted(set(ref_dfs.keys()) & set(ref_datasets.keys()))
        if len(common_keys) >= 3:
            boot_keys = common_keys[:1]
            eval_ref_datasets = {
                k: v for k, v in ref_datasets.items() if k not in boot_keys
            }
            boot_frames = [df_train] + [
                ref_dfs[k]
                for k in boot_keys
                if isinstance(ref_dfs.get(k), pd.DataFrame)
                and len(ref_dfs[k]) > 0
            ]
            if len(boot_frames) > 1:
                df_evo = pd.concat(boot_frames, ignore_index=True)

    bgn, _, _ = evolve_genesis(
        df_evo,
        seed_genes=old.get("genesis_genes"),
        migrant_pool=migrant_pool,
        n_pop=45,
        n_gen=30,
        mode="v9_adaptive",
    )
    _, rgn_loc, pgn = evolve_genesis(
        df_oos,
        seed_genes=bgn,
        migrant_pool=[bgn],
        n_pop=6,
        n_gen=1,
        mode="v9_adaptive",
    )

    # Sur une fenêtre OOS locale courte (25 matchs), 1 pari suffit ;
    # le filtre multi-ligues strict (>= 2 ligues distinctes) est garanti par check_polyvalence.
    has_enough_v9 = int(pgn) >= 1
    if has_enough_v9:
        poly_ok, avg_cross = check_polyvalence(
            fd, bgn, rgn_loc, eval_ref_datasets
        )
    else:
        poly_ok, avg_cross = False, 0.0

    poly_blocked = int(not poly_ok)
    if has_enough_v9 and not poly_ok:
        print(
            f"🛡️ [{fd}] Champion V9 rejeté par A (local {rgn_loc:+.1f}% vs A {avg_cross:+.1f}%)",
            flush=True,
        )

    rgn = (
        blend_fn(rgn_loc, poly_ok, avg_cross, int(pgn))
        if has_enough_v9
        else 0.0
    )
    fgn, fgnr, fgnp = pick_rec(
        fd,
        old,
        "v9",
        "genesis_genes",
        "genesis_roi",
        "genesis_paris",
        bgn,
        rgn,
        int(pgn),
        rec_inc,
        deltas,
        is_list=True,
        extra_ok=poly_ok,
    )

    if not fgn:
        fb_g = list(migrant_pool[0]) if migrant_pool else list(_DEF_GENES_13)
        _, rgn_fb, pgn_fb = evolve_genesis(
            df_oos,
            seed_genes=fb_g,
            migrant_pool=[fb_g],
            n_pop=4,
            n_gen=1,
            mode="v9_adaptive",
        )
        fb_ok, fb_cross = (
            check_polyvalence(fd, fb_g, rgn_fb, eval_ref_datasets)
            if int(pgn_fb) >= 1
            else (False, 0.0)
        )
        fgn = [round(float(x), 4) for x in fb_g]
        fgnr = (
            blend_fn(rgn_fb, fb_ok, fb_cross, int(pgn_fb))
            if (int(pgn_fb) >= 1 and fb_ok)
            else 0.0
        )
        fgnp = int(pgn_fb) if fb_ok else 0

    v9_champ = (
        (reliable_score(fgnr, fgnp), fgn) if (fgnp >= 1 and poly_ok) else None
    )
    return fgn, fgnr, fgnp, poly_blocked, v9_champ
