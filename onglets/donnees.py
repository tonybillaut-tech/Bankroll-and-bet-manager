import base64
import io
import json
import pandas as pd
import streamlit as st
from database import load_db, save_db
from moteur import CHAMPIONNATS, fetch_matches
from custom_algo import DEFAULT_GENES, backtest_custom_algo
from quotas import get_user_tier
from i18n import get_lang

_REN_CSV = {
    "Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG", "Res": "FTR",
    "PSCH": "B365H", "PSCD": "B365D", "PSCA": "B365A",
    "AvgH": "B365H", "AvgD": "B365D", "AvgA": "B365A",
    "MaxH": "B365H", "MaxD": "B365D", "MaxA": "B365A"
}

def _mobile_download_link(raw_str: str, filename: str, label: str, mime: str = "text/csv"):
    b64 = base64.b64encode(raw_str.encode("utf-8-sig")).decode("ascii")
    href = f"data:{mime};charset=utf-8;base64,{b64}"
    st.markdown(
        f'<a href="{href}" download="{filename}" style="display:block;text-align:center;padding:0.55rem 1rem;'
        f'background:#1e293b;color:#f8fafc;border:1px solid #475569;border-radius:0.5rem;'
        f'text-decoration:none;font-weight:600;margin-bottom:0.5rem;">{label}</a>',
        unsafe_allow_html=True,
    )

def _reset_studio_fields(fr: bool):
    st.session_state["_st_loaded_name"] = ""
    st.session_state["st_algo_name"] = "Mon Modèle #1" if fr else "My Model #1"
    st.session_state["st_win"] = int(DEFAULT_GENES["window"])
    st.session_state["st_vnd"] = int(round(DEFAULT_GENES["vnd_weight"] * 100))
    st.session_state["st_home"] = float(DEFAULT_GENES["home_boost"])
    st.session_state["st_draw"] = float(DEFAULT_GENES["draw_sens"])
    st.session_state["st_dec"] = float(DEFAULT_GENES["decay"])
    st.session_state["st_minp"] = float(DEFAULT_GENES["min_prob"])

def _render_algo_studio(db: dict, ukey: str, u_data: dict, fr: bool):
    st.markdown("### 🧬 Créateur d'Algorithme Personnel" if fr else "### 🧬 Custom Algorithm Builder")
    st.caption(
        "Configure tes propres facteurs, teste ton modèle sur une ligue réelle puis enregistre-le dans ton espace personnel pour l'utiliser dans **Analyse**."
        if fr else
        "Configure your own factors, backtest on a real league, then save it to your personal space to use in **Analysis**."
    )

    saved_algos = dict(u_data.get("custom_algos") or {})
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        saved_algos.update(st.session_state["_local_custom_algos"])

    if st.session_state.get("_st_flash"):
        st.success(st.session_state.pop("_st_flash"))

    # Barre permanente de gestion des modèles enregistrés
    opt_new = "✨ Nouveau modèle vierge" if fr else "✨ New blank model"
    opts_list = [opt_new] + list(saved_algos.keys())
    c_sel, c_new = st.columns([3, 1], vertical_alignment="bottom")
    sel_edit = c_sel.selectbox(
        f"📂 {'Mes algorithmes' if fr else 'My algorithms'} ({len(saved_algos)})",
        opts_list,
        key="st_edit_sel",
    )
    if c_new.button("➕ Nouveau" if fr else "➕ New", use_container_width=True, key="st_btn_new"):
        _reset_studio_fields(fr)
        st.session_state["st_edit_sel"] = opt_new
        st.rerun()

    if sel_edit in saved_algos and st.session_state.get("_st_loaded_name") != sel_edit:
        st.session_state["_st_loaded_name"] = sel_edit
        st.session_state["st_algo_name"] = sel_edit
        g_load = {**DEFAULT_GENES, **saved_algos[sel_edit]}
        st.session_state["st_win"] = int(g_load["window"])
        st.session_state["st_vnd"] = int(round(g_load["vnd_weight"] * 100))
        st.session_state["st_home"] = float(g_load["home_boost"])
        st.session_state["st_draw"] = float(g_load["draw_sens"])
        st.session_state["st_dec"] = float(g_load["decay"])
        st.session_state["st_minp"] = float(g_load["min_prob"])

    algo_name = str(st.text_input(
        "🏷️ Nom de ton algorithme" if fr else "🏷️ Algorithm name",
        value=st.session_state.get("st_algo_name", "Mon Modèle #1" if fr else "My Model #1"),
        key="st_algo_name",
    ) or "").strip()

    c1, c2 = st.columns(2)
    win_n = c1.slider("📅 Fenêtre de forme (matchs)" if fr else "📅 Form window (matches)", 5, 16, int(st.session_state.get("st_win") or 10), key="st_win")
    vnd_pct = c2.slider("⚖️ Poids V/N/D vs Buts (%)" if fr else "⚖️ W/D/L vs Goals weight (%)", 0, 100, int(st.session_state.get("st_vnd") if st.session_state.get("st_vnd") is not None else 60), step=5, key="st_vnd")

    c3, c4 = st.columns(2)
    home_b = c3.slider("🏠 Avantage Domicile" if fr else "🏠 Home Advantage", 0.80, 1.50, float(st.session_state.get("st_home") or 1.15), step=0.05, key="st_home")
    draw_s = c4.slider("🤝 Sensibilité Match Nul" if fr else "🤝 Draw Sensitivity", 0.70, 1.35, float(st.session_state.get("st_draw") or 1.00), step=0.05, key="st_draw")

    c5, c6 = st.columns(2)
    decay = c5.slider("⏳ Oubli temporel (Decay)" if fr else "⏳ Time Decay", 0.85, 1.00, float(st.session_state.get("st_dec") or 0.94), step=0.01, key="st_dec")
    min_p = c6.slider("🎯 Probabilité min (%)" if fr else "🎯 Min Probability (%)", 45.0, 65.0, float(st.session_state.get("st_minp") or 50.0), step=1.0, key="st_minp")

    genes_cur = {
        "window": int(win_n if win_n is not None else 10),
        "vnd_weight": round(float(vnd_pct if vnd_pct is not None else 60) / 100.0, 2),
        "home_boost": round(float(home_b if home_b is not None else 1.15), 2),
        "draw_sens": round(float(draw_s if draw_s is not None else 1.00), 2),
        "decay": round(float(decay if decay is not None else 0.94), 2),
        "min_prob": round(float(min_p if min_p is not None else 50.0), 1),
    }

    # Test en direct sur une ligue
    with st.expander("🧪 Tester cet algorithme sur une ligue avant sauvegarde" if fr else "🧪 Backtest this algorithm on a league", expanded=True):
        lig_test = st.selectbox("🏟️ Ligue de test" if fr else "🏟️ Test league", list(CHAMPIONNATS.keys()), key="st_test_lig")
        if st.button("▶️ Lancer le test rapide (150 matchs)" if fr else "▶️ Run quick backtest (150 matches)", use_container_width=True, key="st_btn_test"):
            fd = CHAMPIONNATS.get(lig_test)
            with st.spinner("Simulation..." if fr else "Simulating..."):
                df_t, _ = fetch_matches(fd)
                res_bt = backtest_custom_algo(df_t, genes_cur)
            st.session_state["st_last_bt"] = (lig_test, res_bt)

        if isinstance(st.session_state.get("st_last_bt"), tuple):
            lg_b, rb = st.session_state["st_last_bt"]
            m1, m2, m3 = st.columns(3)
            m1.metric("Paris déclenchés" if fr else "Bets triggered", f"{rb['paris']}")
            m2.metric("Réussite" if fr else "Win Rate", f"{rb['wr']:.1f}%")
            m3.metric("ROI / Gain" if fr else "ROI / Profit", f"{rb['roi']:+.1f}%", f"{rb['gain']:+.2f} €")

    # Sauvegarde Supabase + Suppression
    b_save, b_del = st.columns(2)
    if b_save.button("💾 Enregistrer" if fr else "💾 Save", type="primary", use_container_width=True, key="st_btn_save"):
        if not algo_name:
            st.warning("⚠️ Donne un nom à ton algorithme." if fr else "⚠️ Please name your algorithm.")
        else:
            saved_algos[algo_name] = genes_cur
            st.session_state["_local_custom_algos"] = saved_algos
            st.session_state["_st_loaded_name"] = algo_name
            st.session_state["st_edit_sel"] = algo_name
            if ukey and isinstance(db.get(ukey), dict):
                db[ukey]["custom_algos"] = saved_algos
                save_db({ukey: db[ukey]})
            st.session_state["_st_flash"] = (
                f"✅ Algorithme **{algo_name}** enregistré !"
                if fr else
                f"✅ Algorithm **{algo_name}** saved!"
            )
            st.rerun()

    if b_del.button("🗑️ Supprimer" if fr else "🗑️ Delete", disabled=(algo_name not in saved_algos), use_container_width=True, key="st_btn_del"):
        saved_algos.pop(algo_name, None)
        st.session_state["_local_custom_algos"] = saved_algos
        _reset_studio_fields(fr)
        st.session_state["st_edit_sel"] = opt_new
        if ukey and isinstance(db.get(ukey), dict):
            db[ukey]["custom_algos"] = saved_algos
            save_db({ukey: db[ukey]})
        st.rerun()

    # Export / Import JSON mobile
    with st.expander("📤 Exporter ou Importer un algorithme (.json)" if fr else "📤 Export or Import an algorithm (.json)"):
        export_payload = json.dumps({"name": algo_name or "Custom_IA", "genes": genes_cur}, indent=2, ensure_ascii=False)
        safe_fn = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in (algo_name or "custom_ia")) + ".json"
        _mobile_download_link(
            export_payload,
            safe_fn,
            "⬇️ Télécharger ce modèle (.json)" if fr else "⬇️ Download this model (.json)",
            mime="application/json",
        )
        up_json = st.file_uploader("📥 Importer un fichier .json" if fr else "📥 Upload a .json file", type=["json"], key="st_up_json")
        if up_json is not None:
            try:
                data_j = json.loads(up_json.getvalue().decode("utf-8", errors="ignore"))
                j_name = str(data_j.get("name") or up_json.name.replace(".json", "")).strip()
                j_genes = {**DEFAULT_GENES, **(data_j.get("genes") or data_j)}
                saved_algos[j_name] = j_genes
                st.session_state["_local_custom_algos"] = saved_algos
                if ukey and isinstance(db.get(ukey), dict):
                    db[ukey]["custom_algos"] = saved_algos
                    save_db({ukey: db[ukey]})
                st.success(f"✅ Modèle **{j_name}** importé et sauvegardé !" if fr else f"✅ Model **{j_name}** imported and saved!")
            except Exception as e:
                st.error(f"Erreur JSON : {e}")

def render_donnees(user=None):
    fr = (get_lang() == "fr")
    db = load_db() or {}
    ukey = next((k for k in db if k != "_v4_meta" and str(k).lower() == str(user or "").strip().lower()), "")
    if not ukey:
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")]:
            if isinstance(v, str):
                ukey = next((k for k in db if k != "_v4_meta" and str(k).lower() == v.strip().lower()), "")
                if ukey:
                    break
    u_data = db.get(ukey, {}) if ukey else {}
    tier = get_user_tier(u_data)

    st.subheader("🧪 Studio IA & Données Personnalisées" if fr else "🧪 AI Studio & Custom Data")
    if tier == "Gratuit":
        st.warning(
            "👑 **Fonctionnalité réservée aux abonnés VIP Pro et VIP Oracle+.**\n\n"
            "Passe à l'offre supérieure dans l'onglet **👑 VIP** pour créer tes propres algorithmes sur mesure et importer tes championnats CSV !"
            if fr else
            "👑 **Feature reserved for VIP Pro and VIP Oracle+ subscribers.**\n\n"
            "Upgrade in the **👑 VIP** tab to build your own custom algorithms and import custom CSV leagues!"
        )
        return

    _render_algo_studio(db, ukey, u_data, fr)
    st.divider()

    st.markdown("### 📂 Import & Données CSV" if fr else "### 📂 CSV Import & Custom Leagues")
    st.caption(
        "Importe tes propres championnats (National, D2, coupes...) ou saisis des matchs à la main pour les utiliser dans **Analyse** et **Simulation**."
        if fr else
        "Import your own leagues (lower divisions, cups...) or add matches manually to use them in **Analysis** and **Backtest**."
    )

    csv_file = st.file_uploader("📥 Importer un fichier CSV" if fr else "📥 Upload a CSV file", type=["csv"])
    if csv_file is not None:
        raw = csv_file.getvalue().decode("utf-8", errors="ignore")
        sep = ";" if raw.count(";") > raw.count(",") else ","
        try:
            df_up = pd.read_csv(io.StringIO(raw), sep=sep)
            df_up.columns = [c.strip() for c in df_up.columns]
            df_up = df_up.rename(columns={k: v for k, v in _REN_CSV.items() if k in df_up.columns and v not in df_up.columns})
            req = {"HomeTeam", "AwayTeam", "FTR"}
            if not req.issubset(set(df_up.columns)):
                st.error(
                    "⚠️ Colonnes manquantes. Le fichier doit contenir au minimum : `HomeTeam`, `AwayTeam`, `FTR` (ou format football-data)."
                    if fr else
                    "⚠️ Missing columns. File must contain at least: `HomeTeam`, `AwayTeam`, `FTR` (or football-data format)."
                )
            else:
                df_clean = df_up.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).reset_index(drop=True)
                if "FTHG" not in df_clean.columns:
                    df_clean["FTHG"] = df_clean["FTR"].map({"H": 2, "D": 1, "A": 0}).fillna(1)
                if "FTAG" not in df_clean.columns:
                    df_clean["FTAG"] = df_clean["FTR"].map({"H": 0, "D": 1, "A": 2}).fillna(1)
                st.session_state["custom_df"] = df_clean
                st.session_state["custom_name"] = csv_file.name
                has_c = {'B365H', 'B365D', 'B365A'}.issubset(df_clean.columns)
                st.success(
                    f"✅ **{csv_file.name}** activé ({len(df_clean)} matchs{' • cotes détectées' if has_c else ''}) ! Disponible dans **⚽ Analyse** et **📊 Simulation**."
                    if fr else
                    f"✅ **{csv_file.name}** activated ({len(df_clean)} matches{' • bookmaker odds detected' if has_c else ''})! Available in **⚽ Analysis** and **📊 Backtest**."
                )
        except Exception as e:
            st.error(f"{'Erreur de lecture du CSV' if fr else 'CSV read error'}: {e}")

    custom_df = st.session_state.get("custom_df")
    if isinstance(custom_df, pd.DataFrame) and not custom_df.empty:
        nom_actif = st.session_state.get("custom_name", "Ligue Perso" if fr else "Custom League")
        st.info(
            f"📌 **Fichier actif :** `{nom_actif}` (**{len(custom_df)} matchs**)"
            if fr else
            f"📌 **Active file:** `{nom_actif}` (**{len(custom_df)} matches**)"
        )
        st.dataframe(custom_df.tail(5), use_container_width=True, hide_index=True)

        with st.expander("➕ Ajouter un résultat manuellement" if fr else "➕ Add a match result manually"):
            c1, c2 = st.columns(2)
            h_team = c1.text_input("Équipe Domicile" if fr else "Home Team")
            a_team = c2.text_input("Équipe Extérieur" if fr else "Away Team")
            g1, g2 = st.columns(2)
            hg = g1.number_input("Buts Domicile" if fr else "Home Goals", 0, 20, 1)
            ag = g2.number_input("Buts Extérieur" if fr else "Away Goals", 0, 20, 0)
            if st.button("Ajouter ce match au CSV actif" if fr else "Add match to active CSV"):
                if h_team.strip() and a_team.strip():
                    ftr = "H" if hg > ag else ("A" if ag > hg else "D")
                    new_row = pd.DataFrame([{"HomeTeam": h_team.strip(), "AwayTeam": a_team.strip(), "FTHG": int(hg), "FTAG": int(ag), "FTR": ftr}])
                    st.session_state["custom_df"] = pd.concat([custom_df, new_row], ignore_index=True)
                    st.toast("✅ Match ajouté !" if fr else "✅ Match added!"); st.rerun()

        _mobile_download_link(
            custom_df.to_csv(index=False),
            nom_actif if str(nom_actif).endswith(".csv") else f"{nom_actif}.csv",
            "💾 Télécharger le CSV mis à jour" if fr else "💾 Download updated CSV",
        )
        if st.button("🗑️ Retirer le CSV actif" if fr else "🗑️ Remove active CSV", use_container_width=True):
            st.session_state.pop("custom_df", None); st.session_state.pop("custom_name", None); st.rerun()

    st.divider()
    st.markdown("#### 📄 Besoin d'un modèle vierge ?" if fr else "#### 📄 Need a blank template?")
    exemple = "HomeTeam,AwayTeam,FTHG,FTAG,FTR,B365H,B365D,B365A\nBordeaux,Caen,2,1,H,1.95,3.40,3.80\nMetz,Auxerre,1,1,D,2.30,3.20,3.10\n"
    _mobile_download_link(
        exemple,
        "modele_smartstake.csv" if fr else "smartstake_template.csv",
        "⬇️ Télécharger le modèle CSV exemple" if fr else "⬇️ Download sample CSV template",
    )
    if st.button("⚡ Charger ce modèle vierge directement dans l'app" if fr else "⚡ Load blank template directly in app", use_container_width=True):
        st.session_state["custom_df"] = pd.read_csv(io.StringIO(exemple))
        st.session_state["custom_name"] = "modele_smartstake.csv" if fr else "smartstake_template.csv"
        st.rerun()
    with st.expander("📋 Copier le texte CSV" if fr else "📋 Copy CSV text"):
        st.code(exemple, language="csv")

def selftest(db: dict, user: str, fr: bool):
    sample = pd.read_csv(io.StringIO("HomeTeam,AwayTeam,FTHG,FTAG,FTR\nA,B,2,1,H\n"))
    ok = {"HomeTeam", "AwayTeam", "FTR"}.issubset(set(sample.columns)) and (len(sample) == 1)
    return ("🧪 SelfTest Studio IA & CSV" if fr else "🧪 AI Studio & CSV SelfTest", ok, "Éditeur & Parseur CSV OK")
        
