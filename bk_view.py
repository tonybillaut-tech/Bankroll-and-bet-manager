import streamlit as st
import pandas as pd
from database import save_db
from moteur import CHAMPIONNATS

_CODE_TO_FLAG = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}

def fmt_source(val) -> str:
    s = str(val or "").strip()
    if "Manuel" in s or "Humain" in s: return "👤 Humain"
    if not s or s in ("—", "-", "None", "nan"): return "🤖 IA"
    return s

def net_gain(row) -> float:
    st_p = str(row.get("Statut", ""))
    m = float(row.get("Mise (€)", row.get("Mise", 0.0)) or 0.0)
    c = float(row.get("Cote", 1.0) or 1.0)
    if "✅" in st_p or "Gagné" in st_p: return round(m * (c - 1.0), 2)
    if "❌" in st_p or "Perdu" in st_p: return round(-m, 2)
    return 0.0

def render_bk_table(fresh_db, uid, u_fresh, paris):
    df_p = pd.DataFrame(paris)
    df_p["_ord"] = range(len(df_p))
    df_p["Gain (€)"] = df_p.apply(net_gain, axis=1)
    if "Code" in df_p.columns:
        df_p["Ligue"] = df_p["Code"].map(_CODE_TO_FLAG).fillna(df_p["Code"])
        df_p = df_p.drop(columns=["Code"])
    if "Cote_init" in df_p.columns: df_p = df_p.drop(columns=["Cote_init"])
    raw_m = df_p["Moteur"] if "Moteur" in df_p.columns else (df_p["Algo"] if "Algo" in df_p.columns else pd.Series(["—"] * len(df_p)))
    df_p["Moteur"] = raw_m.map(fmt_source)

    f_opts = ["📋 Tout", "🤖 IA", "👤 Humain"]
    if st.session_state.get("bk_src_flt") not in f_opts: st.session_state["bk_src_flt"] = "📋 Tout"
    fcols = st.columns(3)
    for fi, fl in enumerate(f_opts):
        if fcols[fi].button(fl, key=f"bkf_{fi}", type="primary" if st.session_state["bk_src_flt"] == fl else "secondary", use_container_width=True):
            st.session_state["bk_src_flt"] = fl; st.rerun()

    flt = st.session_state["bk_src_flt"]
    if flt == "🤖 IA": df_p = df_p[df_p["Moteur"] != "👤 Humain"]
    elif flt == "👤 Humain": df_p = df_p[df_p["Moteur"] == "👤 Humain"]

    sc1, sc2 = st.columns(2)
    tri = sc1.selectbox("🔽 Trier par", ["🕒 Récents", "🕰️ Anciens", "💰 Gains +", "📈 Cotes +", "📉 Cotes -", "💵 Mises +"], key="bk_sort")
    st_flt = sc2.selectbox("🎯 Statut", ["Tous", "⏳ En cours", "✅ Gagnés", "❌ Perdus", "📝 Brouillons"], key="bk_st_flt")

    if st_flt == "⏳ En cours": df_p = df_p[df_p["Statut"].astype(str).str.contains("⏳|cours")]
    elif st_flt == "✅ Gagnés": df_p = df_p[df_p["Statut"].astype(str).str.contains("✅|Gagné")]
    elif st_flt == "❌ Perdus": df_p = df_p[df_p["Statut"].astype(str).str.contains("❌|Perdu")]
    elif st_flt == "📝 Brouillons": df_p = df_p[df_p["Statut"].astype(str).str.contains("📝|Brouillon")]

    df_p["_c_num"] = pd.to_numeric(df_p.get("Cote", 1.0), errors="coerce").fillna(1.0)
    df_p["_m_num"] = pd.to_numeric(df_p.get("Mise (€)", df_p.get("Mise", 0.0)), errors="coerce").fillna(0.0)
    sort_map = {"🕒 Récents": ("_ord", False), "🕰️ Anciens": ("_ord", True), "💰 Gains +": ("Gain (€)", False), "📈 Cotes +": ("_c_num", False), "📉 Cotes -": ("_c_num", True), "💵 Mises +": ("_m_num", False)}
    col_s, asc_s = sort_map.get(tri, ("_ord", False))
    df_p = df_p.sort_values(col_s, ascending=asc_s).drop(columns=["_ord", "_c_num", "_m_num"], errors="ignore")

    ordre = [c for c in ("Statut", "Ligue", "Match", "Pronostic", "Cote", "Mise (€)", "Gain (€)", "Moteur", "Date") if c in df_p.columns]
    autres = [c for c in df_p.columns if c not in ordre and c != "Algo"]
    st.dataframe(df_p[ordre + autres].reset_index(drop=True), key=f"df_bk_{flt}_{tri}_{st_flt}", use_container_width=True, hide_index=True)

    en_cours = [(i, p) for i, p in enumerate(paris) if "⏳" in str(p.get("Statut", "")) or "cours" in str(p.get("Statut", ""))]
    if en_cours:
        with st.expander(f"✍️ Valider un pari manuellement ({len(en_cours)} en cours)", expanded=True):
            for idx_p, p in en_cours:
                m_lbl, pr_lbl = p.get("Match", "Match"), p.get("Pronostic") or p.get("Choix") or ""
                ct_val, ms_val = float(p.get("Cote", 1.0) or 1.0), float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
                st.markdown(f"**{m_lbl}** • `{pr_lbl}` *(Cote {ct_val:.2f} • {ms_val:.2f} €)*")
                b1, b2, b3, b4 = st.columns(4)
                for btn, lbl, st_val in ((b1, "✅ Gagné", "✅ Gagné"), (b2, "❌ Perdu", "❌ Perdu"), (b3, "🔄 Remb.", "🔄 Remboursé")):
                    if btn.button(lbl, key=f"st_{st_val}_{idx_p}", use_container_width=True):
                        paris[idx_p]["Statut"], u_fresh["paris"] = st_val, paris
                        if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
                        st.session_state["flash_msg"] = f"📌 Pari validé : {m_lbl} → {st_val}"; st.rerun()
                if b4.button("🗑️ Suppr.", key=f"del_{idx_p}", use_container_width=True):
                    paris.pop(idx_p); u_fresh["paris"] = paris
                    if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
                    st.session_state["flash_msg"] = f"🗑️ Pari supprimé : {m_lbl}"; st.rerun()
  
