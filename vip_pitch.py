import streamlit as st

def render_value_proposition(fr: bool):
    with st.container(border=True):
        st.markdown(
            "#### 🚀 Pourquoi SmartStake est un outil **3-en-1** unique"
            if fr else
            "#### 🚀 Why SmartStake is a Unique **3-in-1** Ecosystem"
        )
        st.caption(
            "Bien plus qu'un simple générateur de pronostics : une infrastructure complète qui sécurise chaque étape de votre décision."
            if fr else
            "Far more than a basic tipster tool: a complete infrastructure securing every step of your decision-making."
        )
        if fr:
            st.markdown(
                "🔍 **1. Collecte & Audit Critique des Données Brutes**\n"
                "Récupération multi-sources autonome et **garde-fou qualité (0–100)** qui bloque toute donnée périmée ou biaisée.\n\n"
                "🧠 **2. Modèles Évolutifs & Protocole Anti-Surapprentissage**\n"
                "Moteurs calibrés par ligue avec validation rigoureuse hors échantillon pour des probabilités fiables sur les matchs à venir.\n\n"
                "🛡️ **3. Gestion de Capital & Protection du Risque**\n"
                "Calcul de mise mathématique (**Value Bet**), suivi de bankroll et **bouclier anti-série noire**."
            )
        else:
            st.markdown(
                "🔍 **1. Autonomous Raw Data Collection & Quality Audit**\n"
                "Multi-source collector with a **Quality Guard (0–100)** that automatically blocks stale or skewed datasets.\n\n"
                "🧠 **2. Adaptive Models & Anti-Overfitting Protocol**\n"
                "League-calibrated engines with strict out-of-sample validation for reliable probabilities on upcoming fixtures.\n\n"
                "🛡️ **3. Capital Management & Risk Protection**\n"
                "Mathematical **Value Bet** stake sizing, bankroll tracking, and **Anti-Drawdown Shield**."
            )
