import streamlit as st

def render_guide():
    st.subheader("📘 Mode d'emploi & Guide SmartStake")
    st.caption("Tout comprendre en 2 minutes : IA, Value Bets, Panier, Arène & Bankroll.")

    with st.expander("🚀 1. Démarrer en 3 étapes simples", expanded=True):
        st.markdown("""
1. **Choisis ton match** dans **`⚽ Analyse`** parmi **37 compétitions mondiales** *(ou importe ton fichier dans **`📂 CSV`**)*.
2. **Saisis les 3 cotes réelles** (`1`, `N`, `2`) affichées chez ton bookmaker juste avant le coup d'envoi.
3. **Lance l'analyse** : SmartStake active automatiquement le **moteur Leader** de la ligue, détecte les **💎 Value Bets** et te permet de valider ou d'ajouter au **`🛒 Panier`**.
        """)

    with st.expander("🧠 2. Les 7 moteurs d'Intelligence Artificielle", expanded=False):
        st.markdown("""
* **🌌 V8 Oracle *(VIP Oracle)* :** méta-cerveau qui synthétise toutes les IA, mesure son erreur (*score de Brier*) et s'aligne sur le *Smart Money*.
* **👑 V7 Apex *(VIP Pro)* :** moteur hybride fusionnant génétique et signaux quantitatifs.
* **⚛️ V6 Quant *(VIP Pro)* :** analyse les Expected Goals (`xG`), la fatigue et l'efficacité.
* **🦖 V5 Darwin *(Gratuit)* :** algorithme génétique évolutif entraîné chaque nuit dans le cloud.
* **🤖 V4 Méta • 🧬 V3 Dixon-Coles • ⚡ V2 Poisson :** modèles statistiques de référence.
        """)

    with st.expander("🔬 3. Spécialisation Top 3 IA & Alerte Cote Fraîche", expanded=False):
        st.markdown("""
* Le bouton **`🔬 Entraîner & Affiner le Top 3 IA`** ré-entraîne les 3 meilleures IA de la ligue sur l'historique récent des **deux équipes du match**.
* **Confirmation (`2/3` ou `3/3`) :** valide le signal et la mise Kelly.
* **⚡ Alerte Cote Fraîche :** si la cote saisie chute fortement face à l'estimation IA (info blessé/compo probable), SmartStake conseille de **réduire la mise de 50 %**.
        """)

    with st.expander("🛒 4. Onglet Panier & Créateur de Combinés", expanded=False):
        st.markdown("""
* **Suivi des cotes en attente :** ajoute n'importe quel match analysé au **`🛒 Panier`** (même sans Value Bet immédiat) pour surveiller l'évolution des cotes avant le coup d'envoi.
* **✏️ Rouvrir l'analyse :** bascule en un clic vers **`⚽ Analyse`** avec les équipes et cotes pré-remplies pour recalculer après variation.
* **🎫 Combinés sécurisés :** active **`🎫 Inclure dans le ticket combiné`** sur **2 à 5 sélections** ; par discipline financière, un combiné IA n'est validable que si **toutes** ses sélections IA ont une **💎 Value Bet favorable**.
        """)

    with st.expander("🏟️ 5. Arène IA : Duel, Tournoi & Top 10 mondial", expanded=False):
        st.markdown("""
* **⚔️ Duel IA :** oppose deux moteurs de ton choix sur une ligue ou sur le **Portefeuille EU (Top 8 ligues)**.
* **🏟️ Tournoi :** championnat en 8 journées où les 4 champions s'affrontent aux points (`3 pts`, `2 pts`, `1 pt`).
* **🏆 Top 10 :** classement complet des **37 compétitions mondiales** et journal des entraînements nocturnes.
        """)

    with st.expander("💰 6. Bankroll & Bouclier Anti-Drawdown", expanded=False):
        st.markdown("""
* **Critère de Kelly :** calcule la mise optimale selon ton capital et ton profil de risque (`2 %`, `5 %`, `8 %`).
* **🛡️ Bouclier Anti-Drawdown :** divise automatiquement les mises par 2 après **3 pertes consécutives** pour protéger ton capital.
* **📊 Suivi séparé IA vs Humain :** compare tes performances personnelles à celles des algorithmes dans **`📈 Stats`**.
        """)
        
