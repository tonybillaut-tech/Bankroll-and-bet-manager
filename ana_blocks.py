import math
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from i18n import get_lang

def _resolve_uid(fresh: dict, fallback: str = "") -> str:
    if fallback and fallback in fresh and fallback != "_v4_meta":
        return fallback
    vu = {k.lower(): k for k in fresh if k != "_v4_meta"}
    for val in st.session_state.values():
        if isinstance(val, str):
            s = val.strip().lower()
            if s in vu:
                return vu[s]
            if f"user_{s}" in vu:
                return vu[f"user_{s}"]
    return fallback

def _do_add_bet(db, user, u, entry, msg, stake_key: str = ""):
    if stake_key and stake_key in st.session_state:
        try:
            live_m = round(float(st.session_state[stake_key]), 2)
            if live_m > 0:
                entry = dict(entry)
                entry["Mise (€)"] = live_m
        except Exception:
            pass
    fresh = load_db() or db or {}
    uid = _resolve_uid(fresh, user)
    if uid and isinstance(fresh.get(uid), dict):
        fresh[uid].setdefault("paris", []).append(entry)
        save_db(fresh)
    else:
        u.setdefault("paris", []).append(entry)
        if uid:
            fresh[uid] = u
            save_db(fresh)
    st.session_state["flash_msg"] = msg

def manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, code_fd, kickoff="", probs=(0.0, 0.0, 0.0)):
    fr = (get_lang() == "fr")
    match_lbl = f"{eq1} vs {eq2} ({kickoff})" if kickoff else f"{eq1} vs {eq2}"
    with st.expander("👤 Pari humain simple (panier ou validation)" if fr else "👤 Manual single bet (slip or confirm)", expanded=False):
        opts = {
            f"1 • {eq1} @{c1_b:.2f}": (f"Victoire {eq1} (1)", f"{eq1} Win (1)", c1_b, probs[0]),
            f"N • {'Nul' if fr else 'Draw'} @{cn_b:.2f}": ("Match Nul (N)", "Draw (X)", cn_b, probs[1]),
            f"2 • {eq2} @{c2_b:.2f}": (f"Victoire {eq2} (2)", f"{eq2} Win (2)", c2_b, probs[2]),
        }
        ch = st.selectbox("Choix" if fr else "Selection", list(opts.keys()), key=f"m_ch_{eq1}_{eq2}")
        sk_key = f"m_v_{eq1}_{eq2}"
        m_val = st.number_input("Mise (€)" if fr else "Stake (€)", 0.50, max(1.0, float(cap)), min(max(0.50, round(cap * 0.02, 2)), max(0.50, float(cap))), step=0.05, key=sk_key)
        lbl_db, lbl_ui, cote_m, pr_m = opts[ch]
        disp = lbl_db if fr else lbl_ui
        edge_m = round(((float(cote_m) * float(pr_m) / 100.0) - 1.0) * 100.0, 1) if pr_m > 0 else 0.0
        b1, b2 = st.columns(2)
        e_pan = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": kickoff, "Code": code_fd, "Moteur": "👤 Humain", "Match": match_lbl, "Pronostic": lbl_db, "Cote": round(float(cote_m), 2), "Cote_init": round(float(cote_m), 2), "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)], "Proba": round(float(pr_m), 1), "Edge": edge_m, "Mise (€)": round(float(m_val), 2), "Statut": "🛒 Panier"}
        e_val = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": kickoff, "Code": code_fd, "Moteur": "👤 Humain", "Match": match_lbl, "Pronostic": lbl_db, "Cote": round(float(cote_m), 2), "Mise (€)": round(float(m_val), 2), "Statut": "⏳ En cours"}
        b1.button("🛒 Panier" if fr else "🛒 Bet Slip", key=f"m_br_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_pan, f"🛒 Ajouté au panier : {disp} @ {cote_m:.2f}" if fr else f"🛒 Added to slip: {disp} @ {cote_m:.2f}", sk_key))
        b2.button(f"📥 {'Valider' if fr else 'Bet'} ({m_val:.2f} €)", key=f"m_ok_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_val, f"✅ Pari humain validé : {disp} @ {cote_m:.2f}" if fr else f"✅ Manual bet placed: {disp} @ {cote_m:.2f}", sk_key))

def score_exact_box(l1: float, l2: float, cap: float, r_pct: float, dd_m: float, fr: bool):
    gs = sorted([((math.exp(-l1)*(l1**g1)/math.factorial(g1))*(math.exp(-l2)*(l2**g2)/math.factorial(g2))*100.0, f"{g1}-{g2}") for g1 in range(5) for g2 in range(5)], reverse=True)
    top_p, top_s = next(iter(gs))
    exp_title = f"🎯 Score Exact : {top_s} ({top_p:.1f}%) • Buts : {l1:.2f} - {l2:.2f}" if fr else f"🎯 Correct Score: {top_s} ({top_p:.1f}%) • Exp. Goals: {l1:.2f} - {l2:.2f}"
    with st.expander(exp_title, expanded=True):
        for prob, sc in gs[:3]:
            st.write(f"• **{sc}** : **{prob:.1f}%** *({'Mise' if fr else 'Stake'} : {round(min(cap*0.025, cap*r_pct/250.0)*dd_m, 2):.2f} €)*")
        st.caption(f"🛡️ Risque max : **{r_pct:.1f} %** *(réglable dans 📜 Bankroll)*" if fr else f"🛡️ Max risk: **{r_pct:.1f}%** *(adjustable in 📜 Bankroll)*")
        
