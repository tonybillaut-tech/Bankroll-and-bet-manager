# ==========================================
# RÈGLES GLOBALES DE DISCIPLINE & SIZING
# Appliquées à tous les modèles (V2 à V9 + Tony v1)
# ==========================================
PROB_MIN_PCT = 50.01   # Issue strictement > 50 %
COTE_MIN = 1.50        # Cote minimale autorisée
COTE_MAX = 2.35        # Cote maximale autorisée (cohérente avec > 50 %)
EDGE_MIN_PCT = 5.0     # Avantage mathématique minimal (+5 %)

def check_signal_rules(prob_pct: float, c_th: float, c_re: float, edge_pct: float = None, is_c: bool = False) -> tuple[bool, str]:
    p = float(prob_pct)
    cr = float(c_re)
    ct = float(c_th)
    ed = ((cr / max(1.01, ct)) - 1.0) * 100.0 if edge_pct is None else float(edge_pct)

    if is_c:
        return False, "Contradiction détectée"
    if p < PROB_MIN_PCT:
        return False, f"Probabilité insuffisante ({p:.1f}% < {PROB_MIN_PCT:.0f}%)"
    if not (COTE_MIN <= cr <= COTE_MAX):
        return False, f"Cote hors plage ({cr:.2f} hors [{COTE_MIN:.2f} - {COTE_MAX:.2f}])"
    if ed < EDGE_MIN_PCT:
        return False, f"Marge insuffisante ({ed:+.1f}% < +{EDGE_MIN_PCT:.0f}%)"
    return True, "OK"

def calc_weighted_kelly(cap, r_pct, dd_m, prob_pct, c_th, c_re, edge, is_c):
    c_re_safe = max(1.01, float(c_re))
    mkt_ratio = float(c_th) / c_re_safe
    ok, _ = check_signal_rules(prob_pct, c_th, c_re_safe, edge_pct=edge, is_c=is_c)
    eff = 0.0 if not ok else (0.5 if float(edge) < 8.0 else 1.0)

    if not ok or float(cap) <= 0:
        return 0.0, mkt_ratio, eff

    base_mise = (float(cap) / 20.0) / (c_re_safe - 1.0)
    mise = round(min(float(cap), base_mise * mkt_ratio * float(dd_m)), 2)
    return mise, mkt_ratio, eff
    
