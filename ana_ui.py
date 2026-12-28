import streamlit as st

def inject_analyse_css():
    st.markdown("""
    <style>
    div[data-testid="stHorizontalBlock"] div[data-testid="stExpander"] details summary {
        height: 46px !important;
        min-height: 46px !important;
        max-height: 46px !important;
        display: flex !important;
        align-items: center !important;
        white-space: nowrap !important;
        overflow: hidden !important;
    }
    div[data-testid="stHorizontalBlock"] div[data-testid="stExpander"] details summary p {
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        margin: 0 !important;
        font-size: 0.92rem !important;
    }
    /* Centrage du bouton "Choisir une image" dans l'encart */
    [data-testid="stFileUploaderDropzone"] {
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        text-align: center !important;
        padding: 1.25rem 1rem !important;
    }
    [data-testid="stFileUploaderDropzone"] > div,
    [data-testid="stFileUploaderDropzone"] section {
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        width: 100% !important;
    }
    [data-testid="stFileUploaderDropzone"] button {
        margin: 0 auto !important;
    }
    </style>
    """, unsafe_allow_html=True)

def format_match_summary(ligue: str, eq1: str, eq2: str, cotes=None, kickoff: str = "", moteur: str = "") -> str:
    lg = str(ligue or "").strip()
    ko = f" • 🕒 `{kickoff}`" if str(kickoff or "").strip() else ""
    mot = f" • 🧠 **{str(moteur).strip()}**" if str(moteur or "").strip() else ""
    c_str = ""
    if isinstance(cotes, (list, tuple)) and len(cotes) == 3 and all(x is not None and float(x) > 0 for x in cotes):
        c_str = f" • **1:** `{float(cotes[0]):.2f}` | **N:** `{float(cotes[1]):.2f}` | **2:** `{float(cotes[2]):.2f}`"
    lg_part = f"🏟️ **{lg}** • " if lg else ""
    return f"{lg_part}⚽ **{eq1}** vs **{eq2}**{c_str}{ko}{mot}"

def render_match_banner(ligue: str, eq1: str, eq2: str, cotes=None, kickoff: str = "", moteur: str = ""):
    st.info(format_match_summary(ligue, eq1, eq2, cotes=cotes, kickoff=kickoff, moteur=moteur))
