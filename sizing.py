def calc_weighted_kelly(cap, r_pct, dd_m, prob_pct, c_th, c_re, edge, is_c):
    c_re_safe = max(1.01, float(c_re))
    mkt_ratio = float(c_th) / c_re_safe
    eff = 0.0 if is_c else (0.5 if edge < 8.0 else 1.0)

    if is_c or cap <= 0:
        return 0.0, mkt_ratio, eff

    base_mise = (float(cap) / 20.0) / (c_re_safe - 1.0)
    mise = round(min(float(cap), base_mise * mkt_ratio), 2)
    return mise, mkt_ratio, eff
    
