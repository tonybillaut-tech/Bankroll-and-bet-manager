def calc_weighted_kelly(cap, r_pct, dd_m, prob_pct, c_th, c_re, edge, is_c):
    p_win = min(0.99, max(0.01, float(prob_pct) / 100.0))
    kelly_frac = max(0.0, ((p_win * float(c_re)) - 1.0) / max(0.05, float(c_re) - 1.0))
    kelly_base = min(float(cap) * (float(r_pct) / 100.0), float(cap) * kelly_frac) * float(dd_m)
    mkt_ratio = min(1.0, float(c_th) / max(1.01, float(c_re)))
    eff = 0.0 if is_c else (0.5 if edge < 8.0 else 1.0)
    mise = 0.0 if (is_c or cap <= 0) else round(kelly_base * mkt_ratio * eff, 2)
    return mise, mkt_ratio, eff
  
