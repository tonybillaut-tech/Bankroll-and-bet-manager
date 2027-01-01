def eval_panier_item(pb: dict, fr: bool) -> dict:
    match_full = str(pb.get("Match", "Match"))
    match_short = match_full.split(" (")[0]
    prono = str(pb.get("Pronostic") or "").strip()
    c = float(pb.get("Cote", 0.0) or 0.0)
    ms = float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
    pr = float(pb.get("Proba", 0.0) or 0.0)
    c3, p3 = pb.get("Cotes3"), pb.get("Probs3")

    has_steam = bool(pb.get("steam_move_alert"))
    steam_pct = abs(float(pb.get("steam_move_pct") or 0.0))
    pin_fair = float(pb.get("pinnacle_fair_odd") or 0.0)

    if (not prono or c <= 1.0) and isinstance(c3, list) and len(c3) == 3 and isinstance(p3, list) and len(p3) == 3:
        pts = match_short.split(" vs ", 1)
        eq1 = pts[0].strip() if pts else "1"
        eq2 = pts[1].strip() if len(pts) > 1 else "2"
        lbls = [f"⚪ 1 ({eq1})", "⚪ Nul", f"⚪ 2 ({eq2})"] if fr else [f"⚪ 1 ({eq1})", "⚪ Draw", f"⚪ 2 ({eq2})"]
        cands = []
        for idx_o in range(3):
            ci, pi = float(c3[idx_o] or 0.0), float(p3[idx_o] or 0.0)
            if ci > 1.0 and pi > 0.0:
                ev, edge_pct, conf_pct, q_score = score_single_outcome(ci, pi, False)
                cands.append({
                    "match": match_full, "prono": lbls[idx_o], "cote": ci, "proba": pi,
                    "ev": ev, "edge": edge_pct, "conf": conf_pct, "score": q_score, "is_open": True,
                    "has_steam": has_steam, "steam_pct": steam_pct, "pin_fair": pin_fair,
                })
        if cands:
            cands.sort(key=lambda x: (x["score"], x["ev"], x["proba"]), reverse=True)
            return cands[0]

    c = max(1.0, c)
    if pr <= 0.0 and c > 1.0:
        pr = round(min(85.0, (100.0 / c) * (1.08 if ms > 0 else 0.96)), 1)
    is_blocked = (pb.get("Conf") == 0 and ms <= 0.0 and ((c * max(0.01, pr / 100.0)) > 1.0))
    ev, edge_pct, conf_pct, q_score = score_single_outcome(c, pr, is_blocked)
    return {
        "match": match_full, "prono": prono or ("⚪ Ouverte" if fr else "⚪ Open"), "cote": c,
        "proba": pr, "ev": ev, "edge": edge_pct, "conf": conf_pct, "score": q_score, "is_open": not bool(prono),
        "has_steam": has_steam, "steam_pct": steam_pct, "pin_fair": pin_fair,
    }
