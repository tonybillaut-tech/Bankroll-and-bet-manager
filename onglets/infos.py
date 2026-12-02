import streamlit as st

def render_infos():
    st.subheader("📘 Guide Débutant & Académie SmartStake")
    st.caption("Tout comprendre en 3 minutes pour analyser, gérer sa bankroll et maîtriser nos IA.")

    with st.expander("1️⃣ Démarrer en 4 étapes simples (Parcours Express)", expanded=True):
        st.markdown("""
        1. **Choisis ton championnat et ton match** dans **`⚽ Analyse`** parmi **19 compétitions** (*🇫🇷 Ligue 1 & 2*, *🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League*, *🇮🇹 Serie A & B*, *🇹🇷 Süper Lig*, *🇧🇪 Jupiler Pro League*, *🇪🇺 Ligue des Champions*...).
        2. **Saisis les 3 cotes (`1 / N / 2`)** affichées chez ton bookmaker agréé (Unibet, Betclic, Winamax...).
        3. **Laisse l'IA Leader agir :** SmartStake sélectionne **automatiquement** l'algorithme le plus performant sur cette ligue (`🦖 V5`, `⚛️ V6` ou `👑 V7`).
        4. **Agis selon ton plan :**
           * **`📥 Valider` :** enregistre immédiatement le pari en **`⏳ En cours`**.
           * **`📝 Brouillon` :** sauvegarde le pari sans toucher à ta bankroll pour surveiller l'évolution de la cote dans **`📜 Bankroll`**.
           * **`👤 Pari humain` :** permet de miser librement sur `1`, `N` ou `2` même sans Value Bet.
        """)

    with st.expander("2️⃣ Qu'est-ce qu'un Value Bet et la Juste Cote ?"):
        st.markdown("""
        * **La Juste Cote (Cote IA) :** c'est la cote minimale à partir de laquelle un pari devient mathématiquement rentable selon nos modèles (`1 / Probabilité estimée`).
        * **Le Value Bet (`💎`) :** il y a *Value* lorsque la **cote du bookmaker dépasse d'au moins +8 % la Juste Cote**.
        * **Exemple concret :** si SmartStake estime une victoire à `50 %` (Juste Cote = **`2.00`**) et que le bookmaker la propose à **`2.30`**, tu disposes d'un avantage mathématique positif sur le long terme — même si un pari isolé peut toujours perdre.
        * **Option `🔄 Remboursé si Nul (DNB)` :** sécurise ta mise en cas de match nul (gain si ton équipe gagne, remboursement si nul).
        """)

    with st.expander("3️⃣ La famille des 6 moteurs IA (de V2 à 👑 V7 Apex)"):
        st.markdown("""

        | Moteur | Approche mathématique | Spécialité |
        | :--- | :--- | :--- |
        | **⚡ V2 & 🧬 V3** | Poisson & Dixon-Coles | Modèles statistiques de référence (atténuation des faibles scores `0-0`, `1-1`). |
        | **🤖 V4 Méta** | Régression Logistique + Elo | Équilibre forme récente, force globale des clubs et probabilité de match nul. |
        | **🦖 V5 Darwin** | **IA Génétique Évolutive** | Fait évoluer des générations d'ADN par **sélection naturelle et hérédité** chaque nuit dans le cloud. |
        | **⚛️ V6 Quant** | **Quantitatif & Fatigue** | Intègre les **xG pondérés**, la **dominance corners**, les **jours de repos** et les cotes du marché. |
        | **👑 V7 Apex** | **Hybride Darwin × Quant** | Fusionne `🦖 V5` et `⚛️ V6` avec un **indice de consensus parental** (`> 65 %` = accord fort). |
        """)

    with st.expander("4️⃣ Spécialisation Chirurgicale (`🔬 Entraîner & Affiner le Top 3 IA`)"):
        st.markdown("""
        * Disponible juste sous le résultat d'analyse *(VIP Pro)* : ré-entraîne en quelques secondes les **3 meilleures IA de la ligue** uniquement sur les matchs des **deux équipes sélectionnées**.
        * **Verdict automatique de cohérence :**
          * **✅ Signal Confirmé (`3/3` ou `2/3`) :** convergence avec l'analyse classique (`100 %` ou `75 %` de la mise Kelly).
          * **⚠️ Signal Isolé (`1/3`) :** une seule IA confirme (`50 %` de la mise Kelly par prudence).
          * **🛑 Contradiction frontale :** l'analyse classique et la spécialisation votent en sens opposé → **abstention conseillée (`0 €`)**.
        """)

    with st.expander("5️⃣ Mode Coupe Nationale (`🏆 Multi-divisions`)"):
        st.markdown("""
        * Active l'interrupteur **`🏆 Mode Coupe`** en haut de **`⚽ Analyse`** pour étudier un match opposant deux équipes de championnats différents (*Coupe de France*, *FA Cup*, *DFB-Pokal*, *Copa del Rey*, *Coppa Italia*...).
        * **Correction hiérarchique automatique :** SmartStake détecte l'écart de division (`D1`, `D2`, `D3`) et ajuste la puissance offensive et défensive (`±20 %` par palier) pour éviter de surestimer un club de division inférieure.
        * **Réflexes Coupe :** saisis toujours les cotes sur les **90 minutes réglementaires** (hors prolongations).
        """)

    with st.expander("6️⃣ Tickets Combinés (`🤖 IA` vs `👤 Manuel`) & Suivi Séparé"):
        st.markdown("""
        * **`🤖 Combiné IA` :** assemble jusqu'à **5 sélections** validées par les algorithmes IA (depuis tes analyses ou via le créateur dédié).
        * **`👤 Combiné Manuel` :** compose librement un ticket de **2 à 6 matchs** avec l'estimation IA en direct sur chaque issue, l'option **`🔄 DNB`** à la carte et le bouton **`🤖 Comparer mon ticket avec l'IA Leader`**.
        * **Duel `🤖 IA vs 👤 Humain` :** dans **`📜 Bankroll`** (filtre `📋 Tout | 🤖 IA | 👤 Humain`) et dans **`📈 Stats`**, tes paris humains et tes paris IA ont **deux courbes et deux bilans indépendants**.
        """)

    with st.expander("7️⃣ Bankroll, Profils de Risque, Brouillons & Anti-Drawdown"):
        st.markdown("""
        * **Profils de risque Kelly (`📜 Bankroll`) :** choisis en un tap ton niveau d'exposition (**`🛡️ 2 %`** Prudent, **`⚖️ 5 %`** Équilibré ou **`🔥 8 %`** Offensif) sans risque de déréglage accidentel sur mobile.
        * **📝 Mode Brouillon (`Suivi des cotes`) :** disponible dans tous les modes de jeu. Permet de préparer un pari, de mettre à jour sa cote dans **`📜 Bankroll`** (`Δ` affiché) et de le valider en **`⏳ En cours`** au moment où tu places réellement ta mise.
        * **🛡️ Bouclier Anti-Drawdown (`📜 Bankroll`) :** lorsqu'il est armé et que tu subis **3 pertes consécutives**, il réduit automatiquement les mises conseillées de **50 %** jusqu'à ta prochaine victoire.
        * **Transparence & Discipline :** les simulations (*backtests*) ne garantissent jamais les gains futurs. Ne mise jamais d'argent que tu ne peux pas te permettre de perdre.
        """)
        
