import re
import pandas as pd
import streamlit as st
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params
from ana_core import pick_opt
from csv_builder_bot import build_multi_source_csv

def try_sportsdb_fallback(t1_raw: str, t2_raw: str, c_lbl: str, league_hint: str = "") -> bool:
    df_csv, lg_csv = build_multi_source_csv(t1_raw, t2_raw, league_hint=league_hint)
    q_score = int((df_csv.attrs or {}).get("quality_score", 0)) if isinstance(df_csv, pd.DataFrame) else 0
    if isinstance(df_csv, pd.DataFrame) and len(df_csv) >= 8 and q_score >= 65:
        st.session_state["custom_df"] = df_csv
        st.session_state["_custom_df_label"] = str((df_csv.attrs or {}).get("source") or lg_csv or "CSV Officiel")
        st.session_state["a_lig"], st.session_state["a_eq1"], st.session_state["a_eq2"] = c_lbl, t1_raw, t2_raw
        st.session_state.pop("_sdb_last_diag", None)
        return True
    st.session_state["_sdb_last_diag"] = str(lg_csv or "Aucune source fiable (≥ 65/100)")
    return False

def load_league_and_bot_ui(db: dict, fr: bool):
    cdf, c_lbl = st.session_state.get("custom_df"), ("📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)")
    opts = ([c_lbl] if isinstance(cdf, pd.DataFrame) and len(cdf) >= 8 else []) + list(CHAMPIONNATS.keys())
    ligue = pick_opt("🏟️ Compétition" if fr else "🏟️ Competition", opts, "a_lig")
    if ligue.startswith("📂"):
        df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), "CUSTOM"
        lg_sub = str(st.session_state.get("_custom_df_label") or "CSV")
        safe_fn = re.sub(r"[^\w\-]+", "_", lg_sub).strip("_")[:48] or "ligue_officielle"
        st.caption(f"🌐 **{lg_sub}** • **{len(df)} matchs réels** chargés" if fr else f"🌐 **{lg_sub}** • **{len(df)} real matches** loaded")
        st.download_button("⬇️ Télécharger ce fichier .csv" if fr else "⬇️ Download this .csv file", data=df.to_csv(index=False).encode("utf-8"), file_name=f"{safe_fn}.csv", mime="text/csv", key="ana_dl_custom_csv", use_container_width=True)
    else:
        fd = CHAMPIONNATS.get(ligue)
        code_fd, v4c = next(iter(fd)), get_v4_params(db, fd)
        with st.spinner("Chargement..." if fr else "Loading..."):
            df, err = fetch_matches(fd)
        if df.empty:
            st.error(f"⚠️ Flux indisponible ({err})." if fr else f"⚠️ Feed unavailable ({err}).")
            return ligue, pd.DataFrame(), {}, "", c_lbl
        st.caption(f"✅ **{len(df)} matchs** • Calibration IA active" if fr else f"✅ **{len(df)} matches** • AI calibration active")

    with st.expander("🌐 Championnat hors liste ? (Collecteur Officiel)" if fr else "🌐 League not listed? (Official Collector)", expanded=False):
        b1, b2 = st.columns(2)
        e1 = b1.text_input("Équipe 1" if fr else "Team 1", placeholder="Melbourne Victory", key="ana_sdb_e1")
        e2 = b2.text_input("Équipe 2" if fr else "Team 2", placeholder="Auckland FC", key="ana_sdb_e2")
        lg_h = st.text_input("Pays ou championnat (recommandé)" if fr else "Country or league (recommended)", placeholder="Australie / A-League", key="ana_sdb_hint")
        if st.button("🔎 Construire le CSV officiel" if fr else "🔎 Build official CSV", key="ana_btn_sdb", disabled=(not e1 or not e2), use_container_width=True):
            with st.spinner("Vérification des sources officielles..." if fr else "Checking official sources..."):
                if try_sportsdb_fallback(e1.strip(), e2.strip(), c_lbl, league_hint=lg_h.strip()):
                    st.rerun()
                st.warning(f"⚠️ Collecte bloquée par l'audit qualité : {st.session_state.get('_sdb_last_diag', '')}")
    return ligue, df, v4c, code_fd, c_lbl
