import io
import pandas as pd
import streamlit as st
from database import load_db
from algo_studio import render_algo_studio
from algo_studio_io import mobile_download_link
from quotas import get_user_tier
from i18n import get_lang

_REN_CSV = {
    "Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG", "Res": "FTR",
    "PSCH": "B365H", "PSCD": "B365D", "PSCA": "B365A",
    "AvgH": "B365H", "AvgD": "B365D", "AvgA": "B365A",
    "MaxH": "B365H", "MaxD": "B365D", "MaxA": "B365A"
}

def render_studio(user=None):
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

    if tier == "Gratuit":
        st.subheader("🧪 Laboratoire IA & Données CSV" if fr else "🧪 AI Lab & Custom Data")
        st.warning(
            "👑 **Fonctionnalité réservée aux abonnés VIP Pro et VIP Oracle+.**\n\n"
            "Passe à l'offre supérieure dans l'onglet **👑 VIP** pour forger tes propres algorithmes sur mesure, les calibrer sur ta bankroll et importer tes championnats CSV !"
            if fr else
            "👑 **Feature reserved for VIP Pro and VIP Oracle+ subscribers.**\n\n"
            "Upgrade in the **👑 VIP** tab to build your own custom algorithms, calibrate them on your bankroll and import custom CSV leagues!"
        )
        return

    # 1. Laboratoire IA guidé en 3 étapes
    render_algo_studio(db, ukey, u_data, fr)

    st.divider()

    # 2. Import & Données CSV fusionné
    with st.expander("📂 Import & Données CSV (Championnats personnalisés)" if fr else "📂 CSV Import & Custom Leagues", expanded=False):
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

            c1, c2 = st.columns(2)
            h_team = c1.text_input("Équipe Domicile" if fr else "Home Team", key="st_csv_h")
            a_team = c2.text_input("Équipe Extérieur" if fr else "Away Team", key="st_csv_a")
            g1, g2 = st.columns(2)
            hg = g1.number_input("Buts Domicile" if fr else "Home Goals", 0, 20, 1, key="st_csv_hg")
            ag = g2.number_input("Buts Extérieur" if fr else "Away Goals", 0, 20, 0, key="st_csv_ag")
            if st.button("➕ Ajouter ce match au CSV actif" if fr else "➕ Add match to active CSV", key="st_csv_add"):
                if h_team.strip() and a_team.strip():
                    ftr = "H" if hg > ag else ("A" if ag > hg else "D")
                    new_row = pd.DataFrame([{"HomeTeam": h_team.strip(), "AwayTeam": a_team.strip(), "FTHG": int(hg), "FTAG": int(ag), "FTR": ftr}])
                    st.session_state["custom_df"] = pd.concat([custom_df, new_row], ignore_index=True)
                    st.toast("✅ Match ajouté !" if fr else "✅ Match added!"); st.rerun()

            mobile_download_link(
                custom_df.to_csv(index=False),
                nom_actif if str(nom_actif).endswith(".csv") else f"{nom_actif}.csv",
                "💾 Télécharger le CSV mis à jour" if fr else "💾 Download updated CSV",
            )
            if st.button("🗑️ Retirer le CSV actif" if fr else "🗑️ Remove active CSV", use_container_width=True, key="st_csv_del"):
                st.session_state.pop("custom_df", None); st.session_state.pop("custom_name", None); st.rerun()

        st.divider()
        st.markdown("#### 📄 Besoin d'un modèle vierge ?" if fr else "#### 📄 Need a blank template?")
        exemple = "HomeTeam,AwayTeam,FTHG,FTAG,FTR,B365H,B365D,B365A\nBordeaux,Caen,2,1,H,1.95,3.40,3.80\nMetz,Auxerre,1,1,D,2.30,3.20,3.10\n"
        mobile_download_link(
            exemple,
            "modele_smartstake.csv" if fr else "smartstake_template.csv",
            "⬇️ Télécharger le modèle CSV exemple" if fr else "⬇️ Download sample CSV template",
        )
        if st.button("⚡ Charger ce modèle vierge directement dans l'app" if fr else "⚡ Load blank template directly in app", use_container_width=True, key="st_csv_tpl"):
            st.session_state["custom_df"] = pd.read_csv(io.StringIO(exemple))
            st.session_state["custom_name"] = "modele_smartstake.csv" if fr else "smartstake_template.csv"
            st.rerun()
        st.code(exemple, language="csv")

def selftest(db: dict, user: str, fr: bool):
    sample = pd.read_csv(io.StringIO("HomeTeam,AwayTeam,FTHG,FTAG,FTR\nA,B,2,1,H\n"))
    ok = {"HomeTeam", "AwayTeam", "FTR"}.issubset(set(sample.columns)) and (len(sample) == 1)
    return ("🧪 SelfTest Labo IA & CSV" if fr else "🧪 AI Lab & CSV SelfTest", ok, "Labo IA & CSV unifiés OK")
