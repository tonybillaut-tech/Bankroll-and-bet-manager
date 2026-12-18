import math
import numpy as np

_DEF_GENES_V3 = (1.35, 0.35, 1.35, 0.35, 1.25, 0.25, 0.25, 1.00, 0.45, 0.45, 0.04, -0.05)
_GENE_SCALES_V3 = np.array([0.12, 0.06, 0.12, 0.06, 0.12, 0.06, 0.06, 0.12, 0.08, 0.08, 0.02, 0.04])
_FACTORIALS = np.array([math.factorial(i) for i in range(7)], dtype=float)

def _pad_genes_v3(g):
    if g is None:
        return np.array(_DEF_GENES_V3, dtype=float)
    arr = list(g)
    if len(arr) == 11:
        arr.append(-0.05)
    if len(arr) >= 12:
        return np.array(arr[:12], dtype=float)
    return np.array(_DEF_GENES_V3, dtype=float)

def _extract_v3_features(df_hist, eq1, eq2, elo_dict, c1=2.25, cn=3.30, c2=3.10):
    eh, ea = elo_dict.get(eq1, 1500.0), elo_dict.get(eq2, 1500.0)
    elo_diff = (eh - ea) / 400.0

    def _stats(sub, is_h):
        if len(sub) == 0:
            return 1.35, 1.35, 0.0
        pts, gf, ga = 0.0, 0.0, 0.0
        for _, r in sub.iterrows():
            hg, ag = r.get('FTHG', 0), r.get('FTAG', 0)
            if math.isnan(hg) or math.isnan(ag):
                continue
            g_for, g_ag = (hg, ag) if is_h else (ag, hg)
            gf += g_for; ga += g_ag
            pts += 3.0 if g_for > g_ag else (1.0 if g_for == g_ag else 0.0)
        n = max(1, len(sub))
        return pts / n, gf / n, ga / n

    f_h, gf_h, ga_h = _stats(df_hist[(df_hist['HomeTeam'] == eq1) | (df_hist['AwayTeam'] == eq1)].tail(6), True)
    f_a, gf_a, ga_a = _stats(df_hist[(df_hist['HomeTeam'] == eq2) | (df_hist['AwayTeam'] == eq2)].tail(6), False)
    _, h_gf, h_ga = _stats(df_hist[df_hist['HomeTeam'] == eq1].tail(5), True)
    _, a_gf, a_ga = _stats(df_hist[df_hist['AwayTeam'] == eq2].tail(5), False)

    p_imp_h, p_imp_d, p_imp_a = 1.0 / max(1.01, c1), 1.0 / max(1.01, cn), 1.0 / max(1.01, c2)
    mkt_gap = (p_imp_h - p_imp_a) / (p_imp_h + p_imp_d + p_imp_a)
    return (elo_diff, f_h - f_a, (gf_h + h_gf) / 2.0, (ga_h + h_ga) / 2.0, (gf_a + a_gf) / 2.0, (ga_a + a_ga) / 2.0, mkt_gap)

def _predict_v3_vectorized(pop, feats_arr):
    elo_d, f_d = feats_arr[:, 0][None, :], feats_arr[:, 1][None, :]
    att_h, def_h = feats_arr[:, 2][None, :], feats_arr[:, 3][None, :]
    att_a, def_a = feats_arr[:, 4][None, :], feats_arr[:, 5][None, :]
    mkt = feats_arr[:, 6][None, :]

    g0, g1, g2, g3, g4 = pop[:, 0:1], pop[:, 1:2], pop[:, 2:3], pop[:, 3:4], pop[:, 4:5]
    g5, g6, g7, g8, g9 = pop[:, 5:6], pop[:, 6:7], pop[:, 7:8], pop[:, 8:9], pop[:, 9:10]
    g10, rho = pop[:, 10:11], np.clip(pop[:, 11:12], -0.18, 0.18)

    lam_h = np.clip(g0 + g1 * elo_d + g2 * (att_h - def_a) + g3 * f_d + g4 * mkt, 0.25, 4.5)
    lam_a = np.clip(g5 - g6 * elo_d + g7 * (att_a - def_h) - g8 * f_d - g9 * mkt, 0.25, 4.5)
    draw_boost = np.clip(1.0 + (g10 * 2.0) - np.abs(lam_h - lam_a) * 0.15, 0.6, 1.6)

    goals = np.arange(7)[None, None, :]
    ph = np.exp(-lam_h[:, :, None]) * (lam_h[:, :, None] ** goals) / _FACTORIALS[None, None, :]
    pa = np.exp(-lam_a[:, :, None]) * (lam_a[:, :, None] ** goals) / _FACTORIALS[None, None, :]
    grid = ph[:, :, :, None] * pa[:, :, None, :]

    grid[:, :, 0, 0] *= np.maximum(0.1, 1.0 - lam_h * lam_a * rho)
    grid[:, :, 1, 0] *= np.maximum(0.1, 1.0 + lam_a * rho)
    grid[:, :, 0, 1] *= np.maximum(0.1, 1.0 + lam_h * rho)
    grid[:, :, 1, 1] *= np.maximum(0.1, 1.0 - rho)

    iu_h, il_a, diag = np.triu_indices(7, k=1), np.tril_indices(7, k=-1), np.arange(7)
    p_h = np.sum(grid[:, :, iu_h[0], iu_h[1]], axis=-1)
    p_a = np.sum(grid[:, :, il_a[0], il_a[1]], axis=-1)
    p_d = np.sum(grid[:, :, diag, diag], axis=-1) * draw_boost

    tot = np.maximum(1e-6, p_h + p_d + p_a)
    probs = np.stack([(p_h / tot) * 100.0, (p_d / tot) * 100.0, (p_a / tot) * 100.0], axis=-1)
    return probs, lam_h, lam_a

def _evaluate_v3_population(pop, feats_arr, targets_idx, odds_arr):
    probs, _, _ = _predict_v3_vectorized(pop, feats_arr)
    n_pop, n_m, _ = probs.shape
    fitness, stats_gen = np.zeros(n_pop, dtype=float), []
    p_true = np.maximum(0.05, probs[np.arange(n_pop)[:, None], np.arange(n_m)[None, :], targets_idx[None, :]] / 100.0)
    log_loss_mean = np.mean(np.log(p_true), axis=1)

    for idx in range(n_pop):
        cap, peak, max_dd, mise_tot, bets = 100.0, 100.0, 0.0, 0.0, 0
        e_gate = float(np.clip(1.08 + pop[idx, 10], 1.05, 1.22))
        e_gate_d = float(np.clip(1.12 + pop[idx, 10], 1.08, 1.28))

        for m_i in range(n_m):
            if cap <= 1.0:
                break
            pv, pn, pa = probs[idx, m_i]
            ch, cd, ca = odds_arr[m_i]
            t = targets_idx[m_i]
            ct_h, ct_d, ct_a = 100.0 / max(1.0, pv), 100.0 / max(1.0, pn), 100.0 / max(1.0, pa)

            if pv > 32.0 and ch > ct_h * e_gate and 1.75 <= ch <= 3.80:
                m = min(cap, ((cap / 20.0) / (ch - 1.0)) * (ct_h / ch))
                bets += 1; mise_tot += m
                cap += m * (ch - 1.0) if t == 0 else -m
            elif pa > 32.0 and ca > ct_a * e_gate and 1.75 <= ca <= 3.80:
                m = min(cap, ((cap / 20.0) / (ca - 1.0)) * (ct_a / ca))
                bets += 1; mise_tot += m
                cap += m * (ca - 1.0) if t == 2 else -m
            elif pn > 28.0 and cd > ct_d * e_gate_d and 2.80 <= cd <= 4.20:
                m = min(cap, ((cap / 25.0) / (cd - 1.0)) * (ct_d / cd))
                bets += 1; mise_tot += m
                cap += m * (cd - 1.0) if t == 1 else -m

            peak = max(peak, cap)
            max_dd = max(max_dd, (peak - cap) / max(1.0, peak))

        roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0 if bets >= 6 else -25.0
        fitness[idx] = log_loss_mean[idx] + (roi / 100.0) * 1.4 - (max_dd * 0.45)
        stats_gen.append((roi, bets, round(max_dd * 100.0, 1)))
    return fitness, stats_gen
