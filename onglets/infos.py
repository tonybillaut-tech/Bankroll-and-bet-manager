import streamlit as st

def render_guide():
    st.subheader("📘 Mode d'emploi SmartStake")
    st.caption("Découvre comment utiliser la puissance des algorithmes de SmartStake pour analyser tes matchs, automatiser tes saisies par capture d'écran et sécuriser ta bankroll.")

    with st.expander("🚀 1. Démarrer en 30 secondes (Scan Capture ou Saisie)", expanded=True):
        st.markdown("""
1. **📸 Remplissage express par capture bookmaker :** importe une capture d'écran de ton match (Winamax, Betclic, Unibet, ParionsSport...) et appuie sur **⚡ Extraire Ligue, Équipes & Cotes** : SmartStake reconnaît automatiquement la compétition, les deux clubs et les 3 cotes (`1`, `N`, `2`).
2. **Sélection manuelle :** tu peux aussi choisir manuellement la compétition parmi **37 ligues mondiales** (ou ton fichier CSV) et ajuster les cotes.
3. **Moteur recommandé (`🏆 Leader`) :** SmartStake sélectionne automatiquement l'IA affichant le **meilleur ROI historique** sur le championnat choisi.
4. **Lancer l'analyse :** compare la **cote juste** de l'IA à celle du bookmaker. Dès qu'un **Value Bet** (`≥ +8 %`) est détecté, clique sur **📥 Valider** (ou ajoute le match au **🛒 Panier** pour surveiller l'évolution de la cote ou créer un combiné).
        """)

    with st.expander("🧠 2. Comprendre les 7 moteurs d'IA", expanded=False):
        st.markdown("""
* **🌌 V8 Oracle (VIP) :** méta-modèle d'ensemble combinant les 4 moteurs avancés (`V4 + V5 + V6 + V7`), le consensus inter-IA et la pondération *Smart Money* du marché.
* **👑 V7 Apex (VIP) :** fusion dynamique entre l'évolution génétique (`🦖 V5`) et la modélisation quantitative (`⚛️ V6`).
* **⚛️ V6 Quant (VIP) :** intègre les **Expected Goals (`xG`)**, la domination aux corners, la fatigue (jours de repos) et la correction de scores faibles.
* **🦖 V5 Darwin :** algorithme génétique évolutif calibrant **8 gènes** (Elo dynamique, forme récente, avantage terrain) optimisés chaque nuit.
* **🤖 V4 Méta-IA :** apprentissage automatique pondérant le modèle statistique `V3` et la forme récente `V2`.
* **🧬 V3 Dixon-Coles & ⚡ V2 Classique :** modèles probabilistes Poisson corrigés et analyse offensive/défensive de référence.
        """)

    with st.expander("🔬 3. Spécialisation Top 3 IA & 🏟️ Tournoi", expanded=False):
        st.markdown("""
* **🔬 Spécialisation Top 3 IA :** dans **⚽ Analyse**, affine les **3 meilleurs moteurs** de la ligue directement sur l'historique direct des deux équipes avant de valider.
* **🏟️ Tournoi (Arène) :** fais s'affronter `🦖 V5`, `⚛️ V6`, `👑 V7` et `🌌 V8` en direct sur une sélection **Europe**, **Monde** ou un **Tournoi Aléatoire de 5 ligues** avec podium, points et ROI cumulé.
        """)

    with st.expander("🛒 4. Panier, Combinés & Gestion de Bankroll", expanded=False):
        st.markdown("""
* **🛒 Panier & Combinés :** enregistre les matchs à surveiller (en attente d'une remontée de cote), rouvre une analyse en un clic (`✏️`) ou assemble un ticket combiné sécurisé (validé uniquement si la cote combinée bat la cote juste globale).
* **💰 Critère de Kelly & Bouclier Anti-Drawdown :** dans **📜 Bankroll**, règle ton risque maximal (`1 %` à `10 %`) et active le bouclier qui divise automatiquement les mises par 2 après 3 pertes consécutives.
* **🥊 Défi 10 Matchs (Homme vs Machine) :** dans **📈 Stats**, compare ton ROI réel à celui de l'IA sur tes 10 derniers paris validés.
        """)

    with st.expander("🤖 5. Entraînement Nocturne Automatique & Confort", expanded=False):
        st.markdown("""
* **Entraînement Cloud 24/7 :** chaque nuit à **04h30**, les moteurs évolutifs recalculent et sauvegardent leurs meilleurs génomes sur **37 compétitions mondiales** (consultables dans **📊 Backtest > 🏆 Top 10**).
* **🔊 Retours sonores :** un bouton en bas de l'écran permet d'activer ou couper à tout moment les retours audio discrets lors des analyses, validations et suppressions.
        """)
        
