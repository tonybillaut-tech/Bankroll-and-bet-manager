import math
import numpy as np

_DEF_GENES_13 = (
    1.35, 0.35, 1.35, 0.35, 1.25, 0.25, 0.25, 1.00, 0.45, 0.45, 0.04, 0.15, 0.35
)
_GENE_SCALES_13 = np.array(
    [0.12, 0.06, 0.12, 0.06, 0.12, 0.06, 0.06, 0.12, 0.08, 0.08, 0.02, 0.08, 0.12]
)


def _normalize_genes(genes, target_len=13):
    if genes is None:
        return _DEF_GENES_13
    g = tuple(float(x) for x in genes)
    if len(g) == 11:
        g = g + (0.15, 0.35)
    elif len(g) == 12:
        g = g + (0.35,)
    return g[:13] if len(g) >= 13 else _DEF_GENES_13


def _extract_v9_features(df_hist, eq1, eq2, elo_dict, c1=2.25, cn=3.30, c2=3.10):
    eh, ea = elo_dict.get(eq1, 1500.0), elo_dict.get(eq2, 1500.0)
    elo_diff = (eh - ea) / 400.0

    def _stats(sub, is_h):
        if len(sub) == 0:
            return 1.35, 1.35, 0.0
        pts, gf, ga = 0.0, 0.0, 0.0
        for _, r in sub.iterrows():
            hg, ag = r.get("FTHG", 0), r.get("FTAG", 0)
            if math.isnan(hg) or math.isnan(ag):
                continue
            g_for, g_ag = (hg, ag) if is_h else (ag, hg)
            gf += g_for
            ga += g_ag
            pts += 3.0 if g_for > g_ag else (1.0 if g_for == g_ag else 0.0)
        n = max(1, len(sub))
        return pts / n, gf / n, ga / n

    f_h, gf_h, ga_h = _stats(
        df_hist[(df_hist["HomeTeam"] == eq1) | (df_hist["AwayTeam"] == eq1)].tail(6),
        True,
    )
    f_a, gf_a, ga_a = _stats(
        df_hist[(df_hist["HomeTeam"] == eq2) | (df_hist["AwayTeam"] == eq2)].tail(6),
        False,
    )
    _, h_gf, h_ga = _stats(df_hist[df_hist["HomeTeam"] == eq1].tail(5), True)
    _, a_gf, a_ga = _stats(df_hist[df_hist["AwayTeam"] == eq2].tail(5), False)

    p_imp_h, p_imp_d, p_imp_a = (
        1.0 / max(1.01, c1),
        1.0 / max(1.01, cn),
        1.0 / max(1.01, c2),
    )
    mkt_gap = (p_imp_h - p_imp_a) / (p_imp_h + p_imp_d + p_imp_a)
    return (
        elo_diff,
        f_h - f_a,
        (gf_h + h_gf) / 2.0,
        (ga_h + h_ga) / 2.0,
        (gf_a + a_gf) / 2.0,
        (ga_a + a_ga) / 2.0,
        mkt_gap,
    )


def _predict_v9_raw(genes, feat):
    g = genes
    elo_d, f_d, att_h, def_h, att_a, def_a, mkt = feat
    lam_h = max(
        0.25,
        min(
            4.5,
            g[0] + g[1] * elo_d + g[2] * (att_h - def_a) + g[3] * f_d + g[4] * mkt,
        ),
    )
    lam_a = max(
        0.25,
        min(
            4.5,
            g[5] - g[6] * elo_d + g[7] * (att_a - def_h) - g[8] * f_d - g[9] * mkt,
        ),
    )
    draw_boost = max(
        0.6, min(1.6, 1.0 + (g[10] * 2.0) - abs(lam_h - lam_a) * 0.15)
    )

    p_h, p_d, p_a = 0.0, 0.0, 0.0
    for i in range(7):
        ph_i = (math.exp(-lam_h) * (lam_h**i)) / math.factorial(i)
        for j in range(7):
            prob = ph_i * ((math.exp(-lam_a) * (lam_a**j)) / math.factorial(j))
            if i > j:
                p_h += prob
            elif i == j:
                p_d += prob * draw_boost
            else:
                p_a += prob
    tot = max(1e-6, p_h + p_d + p_a)
    return (
        (p_h / tot) * 100.0,
        (p_d / tot) * 100.0,
        (p_a / tot) * 100.0,
        lam_h,
        lam_a,
    )


def _build_eval_dataset(df_sub):
    feats, targets, odds, elo_run = [], [], [], {}
    start = max(15, len(df_sub) - 165)
    for i, r in df_sub.iterrows():
        c1o, cno, c2o = (
            r.get("B365H", 2.25),
            r.get("B365D", 3.30),
            r.get("B365A", 3.10),
        )
        if i >= start and r["FTR"] in ("H", "D", "A"):
            feats.append(
                _extract_v9_features(
                    df_sub.iloc[max(0, i - 40) : i],
                    r["HomeTeam"],
                    r["AwayTeam"],
                    elo_run,
                    c1o,
                    cno,
                    c2o,
                )
            )
            targets.append(r["FTR"])
            odds.append((c1o, cno, c2o))
        h, a = r["HomeTeam"], r["AwayTeam"]
        eh, ea = elo_run.get(h, 1500.0), elo_run.get(a, 1500.0)
        exp_h = 1.0 / (1.0 + 10.0 ** ((ea - (eh + 65.0)) / 400.0))
        res_h = 1.0 if r["FTR"] == "H" else (0.5 if r["FTR"] == "D" else 0.0)
        elo_run[h] = eh + 24.0 * (res_h - exp_h)
        elo_run[a] = ea + 24.0 * ((1.0 - res_h) - (1.0 - exp_h))
    return feats, targets, odds


def _build_initial_pop_and_dataset(
    df_sub, seed_genes, migrant_pool, n_pop, rng, n_genes=13
):
    pop = rng.normal(
        loc=list(_DEF_GENES_13), scale=_GENE_SCALES_13, size=(n_pop, 13)
    )
    seeded = 0
    if seed_genes is not None and len(seed_genes) in (11, 12, 13):
        pop[0] = np.array(_normalize_genes(seed_genes, 13), dtype=float)
        seeded += 1
    for mg in (migrant_pool or []):
        if len(mg) in (11, 12, 13) and seeded < n_pop - 5:
            pop[seeded] = np.array(_normalize_genes(mg, 13), dtype=float)
            seeded += 1
    for idx in range(seeded, n_pop):
        if idx % 3 == 0:
            pop[idx] = np.array(_DEF_GENES_13) + rng.normal(0, 0.05, size=13)
    feats, targets, odds = _build_eval_dataset(df_sub)
    return pop, feats, targets, odds


def _eval_single_genome(ind, feats, targets, odds):
    if not feats:
        return -999.0, 0.0, 0
    cap, mise_tot, bets, log_loss = 100.0, 0.0, 0, 0.0
    e_gate = max(1.04, min(1.20, 1.06 + float(ind[10])))
    kelly_mult = float(np.clip(ind[11], 0.05, 0.40)) if len(ind) >= 12 else 0.20

    for f, t, (ch, cd, ca) in zip(feats, targets, odds):
        pv, pn, pd_p, _, _ = _predict_v9_raw(ind, f)
        p_map = {"H": pv / 100.0, "D": pn / 100.0, "A": pd_p / 100.0}
        log_loss += math.log(max(0.05, p_map[t]))
        ct_h, ct_a = 100.0 / max(1.0, pv), 100.0 / max(1.0, pd_p)

        if (
            pv > 32.0
            and ch > ct_h * e_gate
            and 1.75 <= ch <= 3.80
            and cap > 1.0
        ):
            ch_safe = max(1.01, ch)
            m = min(
                cap,
                ((cap * (kelly_mult / 4.0)) / (ch_safe - 1.0)) * (ct_h / ch_safe),
            )
            bets += 1
            mise_tot += m
            cap += m * (ch - 1.0) if t == "H" else -m
        elif (
            pd_p > 32.0
            and ca > ct_a * e_gate
            and 1.75 <= ca <= 3.80
            and cap > 1.0
        ):
            ca_safe = max(1.01, ca)
            m = min(
                cap,
                ((cap * (kelly_mult / 4.0)) / (ca_safe - 1.0)) * (ct_a / ca_safe),
            )
            bets += 1
            mise_tot += m
            cap += m * (ca - 1.0) if t == "A" else -m

    true_roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0 if bets > 0 else 0.0
    fit_roi = true_roi if bets >= 6 else (true_roi - 25.0)
    fit = (log_loss / len(feats)) + (fit_roi / 100.0) * 1.4
    return fit, true_roi, bets


def _evaluate_population(pop, feats, targets, odds):
    fitness, stats_gen = [], []
    for ind in pop:
        fit, roi, bets = _eval_single_genome(ind, feats, targets, odds)
        fitness.append(fit)
        stats_gen.append((roi, bets))
    return np.array(fitness), stats_gen


def _notify_progress(progress_cb, step, total):
    if progress_cb is not None:
        try:
            progress_cb(step, total)
        except TypeError:
            progress_cb(step / max(1, total))
