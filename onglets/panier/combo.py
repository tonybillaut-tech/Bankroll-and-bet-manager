import re, math
import streamlit as st
from database import save_db
from onglets.panier.calculs import now_paris
from sizing import calc_weighted_kelly, check_signal_rules


def apply_panier_pick(pb: dict, choice_idx: int, cap: float, r_cur: float, dd_m: float):
    pts = re.sub(r"\s*\([^)]*\)\s*$", "", str(pb.get("Match") or "")).strip().split(" vs ", 1)
    eq1, eq2 = (pts[0] if pts else "Dom."), (pts[1] if len(pts) > 1 else "Ext.")
    c3, p3 = pb.get("Cotes3") or [1.0, 1.0, 1.0], pb.get("Probs3") or [0.0, 0.0, 0.0]
    labels = [f"Victoire {eq1} (1)", "Match Nul (N)", f"Victoire {eq2} (2)"]
    c_re, pr_c = float(c3[choice_idx] or 1.0), float(p3[choice_idx] or 0.0)
    pb.update({"Pronostic": labels[choice_idx], "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Proba": round(pr_c, 1)})
    if pr_c > 0 and c_re > 1.0:
        c_th = 100.0 / pr_c
        edge = ((c_re / c_th) - 1.0) * 100.0
        ok_sig, _ = check_signal_rules(pr_c, c_th, c_re, edge_pct=edge, is_c=False)
        mise, _, _ = calc_weighted_kelly(cap, r_cur, dd_m, pr_c, c_th, c_re, edge, False) if ok_sig else (0.0, 0.0, 0.0)
        pb.update({"Edge": round(edge, 1), "Mise (€)": mise})
    else:
        pb.update({"Edge": 0.0, "Mise (€)": 0.0})


def _match_key(pb: dict) -> str:
    if (mid := str(pb.get("MatchId") or "").strip()):
        return mid
    m = re.sub(r"\s*\([^)]*\)\s*$", "", str(pb.get("Match") or "")).strip().lower()
    return f"{m}|{str(pb.get('Kickoff') or '').strip()}"


def _valid_proba(pb: dict):
    try:
        pr = float(pb.get("Proba"))
        return pr if 0.0 < pr < 100.0 else None
    except (TypeError, ValueError):
        return None


def _calc_combo_kelly(sel_cb: list, c_tot: float, cap: float, r_cur: float, dd_m: float):
    if cap <= 0 or c_tot <= 1.01:
        return 0.0, 0.0, 0.0
    p_prod = 1.0
    for _, pb, _, _ in sel_cb:
        if (pr := _valid_proba(pb)) is None:
            return 0.0, 0.0, 0.0
        p_prod *= max(0.01, min(0.99, pr / 100.0))
    c_th = 1.0 / max(0.0001, p_prod)
    edge = ((c_tot / c_th) - 1.0) * 100.0
    if edge < 5.0:
        return 0.0, round(edge, 1), round(min(1.0, c_th / max(1.01, c_tot)) * 100.0, 0)
    mise, mkt_ratio, _ = calc_weighted_kelly(cap, r_cur, dd_m, p_prod * 100.0, c_th, c_tot, edge, False)
    return min(float(cap), mise), round(edge, 1), round(mkt_ratio * 100.0, 0)


def render_combo_section(sel_cb: list, paris: list, db: dict, uid: str, u: dict, cap: float, r_cur: float, dd_m: float, fr: bool):
    st.divider()
    c_calc = round(math.prod(x[2] for x in sel_cb), 2)
    no_val = [x[1].get("Match", "Match") for x in sel_cb if (not x[3] or bool(x[1].get("HorsCadre")))]
    no_proba = [x[1].get("Match", "Match") for x in sel_cb if _valid_proba(x[1]) is None]
    st.markdown(f"### 🎫 Combiné ({len(sel_cb)}) • Cote théorique : **{c_calc:.2f}**" if fr else f"### 🎫 Accumulator ({len(sel_cb)}) • Theoretical odds: **{c_calc:.2f}**")
    if len({_match_key(x[1]) for x in sel_cb}) < len(sel_cb):
        st.warning("🛡️ **Bloqué** : deux sélections portent sur le même match." if fr else "🛡️ **Locked**: two selections belong to the same match.")
    elif no_val:
        st.warning(f"🛡️ **Bloqué** : **{', '.join(no_val)}** sans cote avantageuse." if fr else f"🛡️ **Locked**: **{', '.join(no_val)}** has no Value Bet.")
    elif no_proba:
        st.warning(f"🛡️ **Bloqué** : probabilité manquante ou invalide sur **{', '.join(no_proba)}**." if fr else f"🛡️ **Locked**: missing or invalid `Proba` on **{', '.join(no_proba)}**.")
    else:
        sel_sig = "_".join(str(x[0]) for x in sel_cb) + f"_{c_calc:.2f}"
        col_c, col_m = st.columns(2)
        c_tot = round(float(col_c.number_input("Cote totale" if fr else "Bookmaker odds", 1.01, 10000.0, float(c_calc), step=0.01, key=f"pn_cb_cote_{sel_sig}")), 2)
        k_cb, edge_cb, align_cb = _calc_combo_kelly(sel_cb, c_tot, cap, r_cur, dd_m)
        diff_str = f" (`{c_tot - c_calc:+.2f}`)" if abs(c_tot - c_calc) >= 0.01 else ""
        st.caption(f"💎 Mise conseillée : **{k_cb:.2f} €** (Avantage **{edge_cb:+.1f}%** • Align. **{align_cb:.0f}%**){diff_str}" if fr else f"💎 Weighted Kelly: **{k_cb:.2f} €** (Edge **{edge_cb:+.1f}%** • Align. **{align_cb:.0f}%**){diff_str}")
        m_cb = col_m.number_input("Mise validée (€)" if fr else "Suggested stake (€)", 0.0, max(1.0, float(cap)), float(k_cb), step=0.10, key=f"pn_cb_mise_{sel_sig}_{c_tot:.2f}")
        if m_cb <= 0.0:
            st.button("🛑 Mise nulle (0.00 €)" if fr else "🛑 Zero stake (0.00 €)", key="pn_cb_blk", disabled=True, use_container_width=True)
        elif st.button(f"📥 {'Valider' if fr else 'Place'} ({m_cb:.2f} € → {round(m_cb * c_tot, 2):.2f} €)", key="pn_cb_go", type="primary", use_container_width=True):
            legs = []
            for _, pb, c_cur, _ in sel_cb:
                leg = {
                    "Match": pb.get("Match", ""),
                    "Pronostic": pb.get("Pronostic", ""),
                    "Code": str(pb.get("Code") or "").strip(),
                    "Moteur": str(pb.get("Moteur") or "").strip(),
                    "Proba": _valid_proba(pb),
                    "Cote": c_cur,
                }
                for pin_k in ("pinnacle_fair_odd", "pinnacle_init_odd", "pinnacle_clv_percent", "steam_move_alert", "steam_move_pct"):
                    if pb.get(pin_k) is not None:
                        leg[pin_k] = pb.get(pin_k)
                legs.append(leg)

            codes = sorted({leg["Code"] for leg in legs if leg["Code"]})
            sources = sorted({"humain" if "Humain" in leg["Moteur"] else "ia" for leg in legs})
            mot = "👤 Humain" if sources == ["humain"] else ("🎫 Combiné" if sources == ["ia"] else "🎫 Mix IA+Humain")

            combo_bet = {
                "Date": now_paris().strftime("%d/%m/%Y %H:%M"),
                "Kickoff": min((str(pb.get("Kickoff") or "").strip() for _, pb, _, _ in sel_cb if str(pb.get("Kickoff") or "").strip()), default=""),
                "Code": "+".join(codes) if codes else "COMBO",
                "Moteur": mot,
                "Match": " + ".join(leg["Match"] for leg in legs),
                "Pronostic": " | ".join(f"{leg['Pronostic']} @{leg['Cote']:.2f}" for leg in legs),
                "Cote": round(c_tot, 2),
                "Cote_init": round(c_calc, 2),
                "Proba": round(math.prod((leg["Proba"] or 50.0) / 100.0 for leg in legs) * 100.0, 1),
                "Mise (€)": round(float(m_cb), 2),
                "Statut": "⏳ En cours",
                "Legs": legs,
            }

            pin_fairs = [float(leg.get("pinnacle_fair_odd") or 0.0) for leg in legs]
            if pin_fairs and all(pf > 1.0 for pf in pin_fairs):
                cb_pin_fair = round(math.prod(pin_fairs), 2)
                combo_bet["pinnacle_fair_odd"] = cb_pin_fair
                combo_bet["pinnacle_clv_percent"] = round(((c_tot / cb_pin_fair) - 1.0) * 100.0, 2)

            steam_legs = [abs(float(leg.get("steam_move_pct") or 0.0)) for leg in legs if leg.get("steam_move_alert")]
            if steam_legs:
                combo_bet["steam_move_alert"] = True
                combo_bet["steam_move_pct"] = round(max(steam_legs), 1)

            paris.append(combo_bet)
            for idx_b, _, _, _ in sorted(sel_cb, key=lambda x: x[0], reverse=True):
                if 0 <= idx_b < len(paris):
                    paris.pop(idx_b)
            u["paris"] = paris
            if uid:
                db[uid] = u
                save_db(db)
            st.session_state["flash_msg"] = f"🎫 Combiné validé ({len(sel_cb)} sélections • {m_cb:.2f} € @ {c_tot:.2f})" if fr else f"🎫 Accumulator placed ({len(sel_cb)} legs • €{m_cb:.2f} @ {c_tot:.2f})"
            st.rerun()
