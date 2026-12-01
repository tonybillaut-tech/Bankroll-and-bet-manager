import streamlit as st
from datetime import datetime
from database import save_db
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params
from ana_core import pick_opt, eval_match, add_combo, render_combo_box

def render_combo_ia(db, user, u, cap, dd_m):
    st.markdown("### 🤖 Créateur de Ticket Combiné IA")
    st.caption("L'IA Leader sélectionne la meilleure issue mathématique sur chaque match (ou récupère tes Value Bets ajoutés).")

    render_combo_box(db, user, u, cap, dd_m)

    lig = pick_opt("🏟️ Compétition", list(CHAMPIONNATS.keys()), "cia_lig", 0)
    fd = CHAMPIONNATS.get(lig)
    code_fd = next(iter(fd))
    with st.spinner("Chargement des équipes..."):
        df, err = fetch_matches(fd)
    if df.empty:
        st.error(f"⚠️ Flux indisponible ({err})."); return

    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))
    eq1 = pick_opt("🏠 Domicile", eqs, "cia_eq1", 0)
    eq2 = pick_opt("✈️ Extérieur", eqs, "cia_eq2", 1)
    if eq1 == eq2:
        st.warning("Choisis deux équipes différentes."); return

    v4c = get_v4_params(db, fd)
    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5"),
          (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4"),
          (float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, "⚛️ V6"),
          (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, "👑 V7")]
    _, best_m = max(cb)

    t1, tn, t2, _, _, _ = eval_match(best_m, df, eq1, eq2, 2.00, 3.30, 3.30, dg, qc, ac, v4c)
    probs = {"1": (t1, f"Victoire {eq1} (1)"), "N": (tn, "Match Nul (N)"), "2": (t2, f"Victoire {eq2} (2)")}
    fav_k = max(probs, key=lambda k: probs[k])
    fav_p, fav_lbl = probs[fav_k]
    juste = round(100.0 / max(1.0, fav_p), 2)

    st.info(f"🏆 **Choix IA ({best_m}) :** **{fav_lbl}** • Probabilité : **{fav_p:.1f}%** • Juste cote : **{juste:.2f}**")
    cote_bk = st.number_input("Cote bookmaker pour ce choix IA", 1.01, 50.0, value=None, placeholder=f"Ex: {juste:.2f}", step=0.05, key="cia_cote")

    if st.button("➕ Ajouter la sélection IA au Ticket", type="primary", use_container_width=True):
        if not cote_bk:
            st.warning("⚠️ Saisis la cote proposée par ton bookmaker."); return
        add_combo(f"{eq1} vs {eq2}", fav_lbl, float(cote_bk), fav_p / 100.0, code_fd, best_m)
        st.rerun()
      
