import streamlit as st

def render_value_proposition(fr: bool):
    with st.container(border=True):
        st.markdown(
            "#### 🚀 Pourquoi SmartStake est un outil **3-en-1** unique"
            if fr else
            "#### 🚀 Why SmartStake is a Unique **3-in-1** Ecosystem"
        )
        st.caption(
            "Bien plus qu'un simple générateur de pronostics : une infrastructure complète qui sécurise chaque étape de votre prise de décision."
            if fr else
            "Far more than a basic tipster tool: a complete decision-making infrastructure securing every step of your analysis."
        )
        c1, c2, c3 = st.columns(3)
        if fr:
            c1.markdown("**1. Collecte & Audit Brut**\n\nRécupération multi-sources autonome et **garde-fou qualité (0–100)** qui bloque toute donnée périmée ou biaisée.")
            c2.markdown("**2. Modèles Évolutifs**\n\nMoteurs calibrés par ligue avec **protocole anti-surapprentissage** et backtest rigoureux hors échantillon.")
            c3.markdown("**3. Gestion de Capital**\n\nCalcul de mise mathématique (**Value Bet**), suivi de bankroll et **bouclier anti-série noire**.")
        else:
            c1.markdown("**1. Raw Data & Audit**\n\nAutonomous multi-source collector with a **Quality Guard (0–100)** that blocks stale or skewed datasets.")
            c2.markdown("**2. Adaptive AI Models**\n\nLeague-calibrated engines with an **anti-overfitting protocol** and strict out-of-sample backtesting.")
            c3.markdown("**3. Capital Management**\n\nMathematical **Value Bet** stake sizing, bankroll tracking, and **Anti-Drawdown Shield**.")
