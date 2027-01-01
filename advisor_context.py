from onglets.panier.calculs import eval_panier_item, is_kickoff_expired, now_paris
from onglets.panier_actions import dd_factor, is_p
from stats_motors_filter import clean_motor_label


def _pin_tag(p: dict) -> str:
    """Formate les indicateurs Pinnacle (Fair Odd, CLV Pinnacle, Steam Move) s'ils existent."""
    parts = []
    pf = p.get("pinnacle_fair_odd")
    pc = p.get("pinnacle_clv_percent")
    if pf not in (None, ""):
        try:
            clv_s = f" CLV {float(pc):+.1f}%" if pc not in (None, "") else ""
            parts.append(f"PinFair {float(pf):.2f}{clv_s}")
        except (TypeError, ValueError):
            pass
    if p.get("steam_move_alert"):
        sp = p.get("steam_move_pct")
        sp_s = f" {float(sp):+.1f}%" if sp not in (None, "") else ""
        parts.append(f"⚡STEAM{sp_s}")
    return f" [{', '.join(parts)}]" if parts else ""


def build_advisor_context(ud: dict, cap_actuel: float, active_tab: str, fr: bool) -> str:
    if not isinstance(ud, dict):
        return "Aucune donnée utilisateur disponible."

    cap_dep = float(ud.get("capital_depart") or 20.0)
    paris = ud.get("paris") if isinstance(ud.get("paris"), list) else []
    dd_mult = dd_factor(ud)
    now = now_paris()

    panier_items, encours = [], []
    par_moteur: dict[str, dict] = {}

    for p in paris:
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        if is_p(p):
            if not is_kickoff_expired(p, now):
                ev_d = eval_panier_item(p, fr=fr)
                mise_p = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
                panier_items.append(
                    f"- {ev_d['match']} | {ev_d['prono']} @ {ev_d['cote']:.2f} "
                    f"(Proba IA {ev_d['proba']:.1f}%, Edge {ev_d['edge']:+.1f}%, Mise {mise_p:.2f}€){_pin_tag(p)}"
                )
            continue

        is_win = "✅" in st_p or "Gagné" in st_p
        is_loss = "❌" in st_p or "Perdu" in st_p
        mise = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
        cote = float(p.get("Cote", 1.0) or 1.0)

        if not (is_win or is_loss or "🔄" in st_p or "Remboursé" in st_p):
            encours.append(f"- {p.get('Match', '?')} ({p.get('Pronostic', '?')}) @ {cote:.2f} • Mise {mise:.2f}€{_pin_tag(p)}")
            continue

        if is_win or is_loss:
            raw_m = str(p.get("Moteur") or p.get("Algo") or "IA")
            mot = clean_motor_label("IA" if raw_m in ("—", "-", "None", "nan", "") else raw_m)
            d = par_moteur.setdefault(mot, {"P": 0, "G": 0, "B": 0.0, "M": 0.0, "CLV": [], "PIN_CLV": []})
            d["P"] += 1
            d["M"] += mise
            if is_win:
                d["G"] += 1
                d["B"] += mise * (cote - 1.0)
            else:
                d["B"] -= mise
            for key_src, key_dst in (("clv_percent", "CLV"), ("pinnacle_clv_percent", "PIN_CLV")):
                val = p.get(key_src)
                if val not in (None, ""):
                    try:
                        d[key_dst].append(float(val))
                    except (TypeError, ValueError):
                        pass

    moteurs_lines = []
    for mot, d in sorted(par_moteur.items(), key=lambda x: x[1]["B"], reverse=True):
        roi = (d["B"] / d["M"] * 100.0) if d["M"] > 0 else 0.0
        clv_s = f", CLV Betclic {sum(d['CLV'])/len(d['CLV']):+.1f}%" if d["CLV"] else ""
        pin_s = f", CLV Pin {sum(d['PIN_CLV'])/len(d['PIN_CLV']):+.1f}%" if d["PIN_CLV"] else ""
        moteurs_lines.append(f"- {mot} : {d['P']} paris, ROI {roi:+.1f}% ({d['B']:+.2f}€{clv_s}{pin_s})")

    ca = ud.get("custom_algos") if isinstance(ud.get("custom_algos"), dict) else {}
    custom_names = [k for k in ca.keys() if not str(k).startswith("__")]

    return (
        f"Onglet actif : {active_tab}\n"
        f"Capital de départ : {cap_dep:.2f} € | Solde actuel : {cap_actuel:.2f} € ({cap_actuel - cap_dep:+.2f} €)\n"
        f"Protection Anti-Drawdown : {'ACTIVE (mises divisées par 2 après 3 pertes)' if dd_mult < 1.0 else 'Normale (x1.0)'}\n"
        f"Modèles perso actifs : {', '.join(custom_names) if custom_names else 'Aucun'}\n"
        f"Paris en cours ({len(encours)}) :\n" + ("\n".join(encours[:6]) if encours else "- Aucun") + "\n"
        f"Sélections dans le Panier ({len(panier_items)}) :\n" + ("\n".join(panier_items[:8]) if panier_items else "- Panier vide") + "\n"
        f"Bilan par Moteur IA :\n" + ("\n".join(moteurs_lines) if moteurs_lines else "- Aucun historique réglé")
    )
