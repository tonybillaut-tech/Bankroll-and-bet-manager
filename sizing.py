# ==========================================
# RÈGLES GLOBALES DE DISCIPLINE & SIZING
# Appliquées à tous les modèles (V2 à V9 + Tony v1)
# Règle unique : Probabilité > 50 %, quelle que soit la cote.
# Garde-fou : Rapport cote juste / cote bookmaker (Kelly pondéré).
# ==========================================
PROB_MIN_PCT = 50.01   # Issue strictement > 50 %
COTE_MIN = 1.01        # Aucune restriction de cote minimale
COTE_MAX = 50.0        # Aucune restriction de cote maximale
EDGE_MIN_PCT = 0.0     # Garde-fou géré par le ratio cote juste / cote bookmaker

def check_signal_rules(prob_pct: float, c_th: float, c_re: float, edge_pct: float = None, is_c: bool = False) -> tuple[bool, str]:
    p = float(prob_pct)
    cr = float(c_re)

    if is_c:
        return False, "Contradiction détectée"
    if p < PROB_MIN_PCT:
        return False, f"Probabilité insuffisante ({p:.1f}% ≤ 50%)"
    if cr <= 1.01:
        return False, f"Cote invalide ({cr:.2f})"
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
    
