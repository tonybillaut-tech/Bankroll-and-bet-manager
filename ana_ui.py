import streamlit as st

def inject_analyse_css():
    st.markdown(
        """
        <style>
        div[data-testid="stMetric"] {
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 10px;
            padding: 8px 10px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

def format_match_summary(ligue: str, eq1: str, eq2: str, cotes=None, kickoff: str = "") -> str:
    lg = str(ligue or "").strip()
    ko = f" • 🕒 `{kickoff}`" if str(kickoff or "").strip() else ""
    c_str = ""
    if isinstance(cotes, (list, tuple)) and len(cotes) == 3 and all(x is not None and float(x) > 0 for x in cotes):
        c_str = f" • **1:** `{float(cotes[0]):.2f}` | **N:** `{float(cotes[1]):.2f}` | **2:** `{float(cotes[2]):.2f}`"
    lg_part = f"🏟️ **{lg}** • " if lg else ""
    return f"{lg_part}⚽ **{eq1}** vs **{eq2}**{c_str}{ko}"

def render_match_banner(ligue: str, eq1: str, eq2: str, cotes=None, kickoff: str = ""):
    st.info(format_match_summary(ligue, eq1, eq2, cotes=cotes, kickoff=kickoff))

