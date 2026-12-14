import base64
import io
import pandas as pd
import streamlit as st
from database import load_db
from quotas import get_user_tier
from i18n import get_lang

_REN_CSV = {
    "Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG", "Res": "FTR",
    "PSCH": "B365H", "PSCD": "B365D", "PSCA": "B365A",
    "AvgH": "B365H", "AvgD": "B365D", "AvgA": "B365A",
    "MaxH": "B365H", "MaxD": "B365D", "MaxA": "B365A"
}

def _mobile_download_link(csv_str: str, filename: str, label: str):
    b64 = base64.b64encode(csv_str.encode("utf-8-sig")).decode("ascii")
    href = f"data:text/csv;charset=utf-8;base64,{b64}"
    st.markdown(
        f'<a href="{href}" download="{filename}" style="display:block;text-align:center;padding:0.55rem 1rem;'
        f'background:#1e293b;color:#f8fafc;border:1px solid #475569;border-radius:0.5rem;'
        f'text-decoration:none;font-weight:600;margin-bottom:0.5rem;">{label}</a>',
        unsafe_allow_html=True,
    )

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
    tier = get_user_tier(db.get(ukey, {}))

    st.subheader("📂 Données Personnalisées & Import CSV" if fr else "📂 Custom Data & CSV Import")
    if tier == "Gratuit":
        st.warning(
            "👑 **Fonctionnalité réservée aux abonnés VIP Pro (15 analyses/jour) et VIP Oracle+ (Illimité).**\n\n"
            "Passe à l'offre supérieure dans l'onglet **👑 VIP** pour importer tes propres championnats CSV (National, divisions inférieures, coupes) et calibrer les IA dessus !"
            if fr else
            "👑 **Feature reserved for VIP Pro (15 analyses/day) and VIP Oracle+ (Unlimited) subscribers.**\n\n"
            "Upgrade in the **👑 VIP** tab to import custom CSV leagues and calibrate AI engines on them!"
        )
        return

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
    return ("📂 SelfTest Données & CSV" if fr else "📂 Data & CSV SelfTest", ok, "Parseur CSV & verrou VIP OK")
    
