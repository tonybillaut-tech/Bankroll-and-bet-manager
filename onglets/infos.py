import streamlit as st

def render_infos():
    st.subheader("📘 Guide Débutant & Académie SmartStake")
    st.caption("Tout comprendre en 3 minutes pour analyser, gérer sa bankroll et maîtriser nos IA.")

    with st.expander("1️⃣ Démarrer en 4 étapes simples (Parcours Express)", expanded=True):
        st.markdown("""
        1. **Choisis ton championnat et ton match** dans **`⚽ Analyse`** (ex. *🇫🇷 Ligue 1* → *PSG* vs *OM*).
        2. **Saisis les 3 cotes (`1 / N / 2`)** affichées chez ton bookmaker agréé (Unibet, Betclic, Winamax...).
        3. **Laisse l'IA Leader agir :** SmartStake sélectionne **automatiquement** l'algorithme le plus performant sur cette ligue (`🦖 V5`, `⚛️ V6` ou `👑 V7`).
        4. **Suis le verdict :** si un **`💎 VALUE BET`** vert apparaît, tu peux l'enregistrer en un tap avec la mise conseillée. Si aucun avantage n'est détecté, **ne parie pas**.
        """)

    with st.expander("2️⃣ Qu'est-ce qu'un Value Bet et la Juste Cote ?"):
        st.markdown("""
        * **La Juste Cote (Cote IA) :** c'est la cote minimale à partir de laquelle un pari devient mathématiquement rentable selon nos modèles (`1 / Probabilité estimée`).
        * **Le Value Bet (`💎`) :** il y a *Value* lorsque la **cote du bookmaker est supérieure à la Juste Cote** (avec une marge de sécurité de `5 %` à `10 %`).
        * **Exemple concret :** si SmartStake estime une victoire à `50 %` (Juste Cote = **`2.00`**) et que le bookmaker la propose à **`2.30`**, tu disposes d'un avantage mathématique positif sur le long terme — même si un pari isolé peut toujours perdre.
        * **Option `🔄 Remboursé si Nul (DNB)` :** sécurise ta mise en cas de match nul (gain si ton équipe gagne, remboursement si nul).
        """)

    with st.expander("3️⃣ La famille des 6 moteurs IA (de V2 à 👑 V7 Apex)"):
        st.markdown("""

        | Moteur | Approche mathématique | Spécialité |
        | :--- | :--- | :--- |
        | **⚡ V2 & 🧬 V3** | Poisson & Dixon-Coles | Modèles statistiques de référence (atténuation des faibles scores `0-0`, `1-1`). |
        | **🤖 V4 Méta** | Régression Logistique + Elo | Équilibre forme récente, force globale des clubs et probabilité de match nul. |
        | **🦖 V5 Darwin** | **IA Génétique Évolutive** | Fait évoluer des générations d'ADN par championnat chaque lundi matin dans le cloud. |
        | **⚛️ V6 Quant** | **Quantitatif & Fatigue** | Intègre les **xG pondérés**, la **dominance corners**, les **jours de repos** et la matrice des **64 scores**. |
        | **👑 V7 Apex** | **Hybride Darwin × Quant** | Fusionne `🦖 V5` et `⚛️ V6` avec un **indice de consensus parental** (`> 65 %` = accord fort). |
        """)

    with st.expander("4️⃣ Lire l'Arène IA (`📊 Backtest` & `🏆 Top 10`)"):
        st.markdown("""
        * **Le ROI (%) :** un ROI de **`+15 %`** signifie que pour `100 €` misés au total sur la saison simulée, l'IA a généré **`+15 €` de bénéfice net**.
        * **Règle d'or :** évite toujours un moteur dans le rouge (`-`) sur une ligue donnée — privilégie le **Leader** de la ligne.
        * **Modes disponibles :**
          * **`⚔️ Duel IA` :** compare les 6 courbes de bankroll sur l'historique de la saison (en tâche de fond).
          * **`🧠 Entraîner` :** calibre les gènes des IA sur une ligue personnalisée (`📂 CSV`).
          * **`🏆 Top 10` :** classement officiel mis à jour chaque lundi matin.
        """)

    with st.expander("5️⃣ Gestion de Bankroll & Règles d'Or (Critère de Kelly)"):
        st.markdown("""
        * **Critère de Kelly fractionné :** SmartStake calcule automatiquement une micro-mise proportionnelle à ton capital et à ton avantage (`0,5 %` à `3 %` de la bankroll) pour résister aux séries perdantes normales.
        * **Transparence :** les performances affichées dans l'Arène IA proviennent de simulations historiques (*backtests*) et ne garantissent jamais les gains futurs.
        * **Discipline :** ne cherche jamais à te refaire après une perte, et ne mise que de l'argent que tu peux te permettre de perdre.
        """)
        
