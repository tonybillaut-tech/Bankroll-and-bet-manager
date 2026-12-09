import streamlit as st

def show_fr():
    st.subheader("📘 Mode d'emploi SmartStake")
    st.caption("Découvre comment utiliser les 8 moteurs IA de SmartStake, l'OCR, le suivi CLV et la gestion de bankroll.")

    with st.expander("🚀 1. Démarrer en 30 secondes", expanded=True):
        st.markdown(
            "1. **📸 Scan OCR bookmaker :** importe une capture d'écran et clique sur **⚡ Extraire Ligue, Équipes & Cotes** (récupère ligue, équipes, cotes, date et heure du coup d'envoi, et met à jour automatiquement la **CLV** de tes paris ouverts).\n"
            "2. **🏆 Moteur Leader (`ROI` vs `CLV`) :** SmartStake sélectionne automatiquement l'IA la plus performante sur la ligue choisie selon ton critère actif (**Meilleur ROI** ou **Meilleure CLV** dans **📊 Analyse**).\n"
            "3. **📐 Mise Kelly proportionnelle (`EV > 1.05`) :** ta mise s'ajuste selon l'**EV**, l'**Alignement Marché** et le consensus IA (bloquée à `0 €` en cas de contradiction)."
        )

    with st.expander("🧠 2. Les 8 moteurs d'IA (`V2` à `V9 Singularity`)", expanded=False):
        st.markdown(
            "* **🌟 V9 Singularity (VIP) :** IA ultime fusionnant `V2` à `V8`, formules symboliques découvertes et *Meta-Stacking* adaptatif pondéré selon la ligue.\n"
            "* **🌌 V8 Oracle (VIP) :** méta-modèle combinant `V4 + V5 + V6 + V7`, consensus inter-IA et *Smart Money*.\n"
            "* **👑 V7 Apex (VIP) :** fusion hybride entre évolution génétique (`🦖 V5`) et modélisation quantitative (`⚛️ V6`).\n"
            "* **⚛️ V6 Quant (VIP) :** intègre les **Expected Goals (`xG`)**, corners, fatigue (jours de repos) et scores faibles.\n"
            "* **🦖 V5 Darwin :** algorithme génétique calibrant **8 gènes** optimisés chaque nuit.\n"
            "* **🤖 V4 Méta-IA, 🧬 V3 Dixon-Coles & ⚡ V2 :** modèles Poisson corrigés et forme récente."
        )

    with st.expander("🛒 3. Panier Chrono, Suivi CLV & Bankroll", expanded=False):
        st.markdown(
            "* **🛒 Panier intelligent :** trie tes matchs par **ordre chronologique**, supprime ceux dont l'heure de coup d'envoi est dépassée et classe la **🏆 Meilleure Opportunité**.\n"
            "* **📉 Suivi CLV en direct :** chaque re-scan OCR d'un match avant le coup d'envoi actualise la cote de clôture et affiche ton gain/perte de **CLV** dans **📜 Bankroll**.\n"
            "* **🛡️ Kelly & Bouclier Anti-Drawdown :** règle ton risque (`1 %` à `10 %`) dans **📜 Bankroll** et divise les mises par 2 après 3 pertes d'affilée.\n"
            "* **🏆 Hall of Fame & Défi 10 Matchs :** compare ton ROI hebdomadaire et affronte l'IA dans **📈 Stats**."
        )

    with st.expander("📖 4. Dictionnaire du Parieur & Jargon IA", expanded=True):
        st.markdown(
            "* **💰 Bankroll :** capital total dédié exclusivement à tes analyses et simulations de paris.\n"
            "* **💎 Value Bet (+EV) :** pari dont la cote bookmaker est **supérieure à la cote juste** de l'IA (`EV > 1.00`).\n"
            "* **📈 EV (Espérance de gain) :** rentabilité brute **`Cote × Probabilité IA`** (ex. `50 %` à `3.00` = `EV 1.50`, soit `+50 %`).\n"
            "* **🎯 Alignement Marché (Confiance) :** ratio **`(1 ÷ Cote bookmaker) ÷ Probabilité IA`**. Plus il approche de `100 %`, plus le marché confirme l'IA ; s'il chute (cote fraîche anormale), la mise Kelly baisse automatiquement.\n"
            "* **📊 Edge (Avantage) :** écart en pourcentage entre la cote bookmaker et la cote juste (`(EV - 1) × 100`).\n"
            "* **🏅 Indice d'Opportunité :** score qualité du **🛒 Panier** (`(EV - 1) × Proba IA × Alignement Marché × 100`).\n"
            "* **⚖️ Cote Juste (Fair Odds) :** cote théorique reflétant la probabilité réelle (`100 ÷ Probabilité %`), sans marge.\n"
            "* **📐 Critère de Kelly :** formule calculant la **fraction optimale de bankroll** à miser selon l'*edge*, la cote et la confiance.\n"
            "* **📉 CLV (Closing Line Value) :** écart en pourcentage entre ta cote prise et la cote finale au coup d'envoi (`((Cote prise ÷ Cote clôture) - 1) × 100`), mis à jour automatiquement via l'OCR.\n"
            "* **🧩 Meta-Stacking :** technique d'ensemble combinant les prédictions de plusieurs IA selon leurs performances historiques par championnat.\n"
            "* **🏦 Overround / TRJ :** marge prélevée par le bookmaker sur les cotes d'un match (`5 %` à `12 %`).\n"
            "* **🎫 Combiné :** ticket regroupant plusieurs sélections dont les cotes se multiplient (haut risque).\n"
            "* **🚫 Martingale :** stratégie dangereuse consistant à doubler sa mise après chaque perte (déconseillée).\n"
            "* **⏪ Backtest :** simulation historique testant la rentabilité d'une IA sur des milliers de matchs passés.\n"
            "* **📂 Fichier CSV :** tableau permettant d'importer tes propres championnats ou divisions dans SmartStake en complément des ligues natives.\n"
            "* **🧬 Modèle Dixon-Coles :** modèle Poisson corrigeant les probabilités des scores serrés (`0-0`, `1-0`, `0-1`, `1-1`).\n"
            "* **⚽ Expected Goals (`xG`) :** qualité réelle des occasions de but créées et concédées.\n"
            "* **💼 Smart Money :** mouvements de cotes provoqués par les parieurs professionnels.\n"
            "* **📈 ROI :** retour sur investissement (`Profit net ÷ Total misé × 100`).\n"
            "* **🔄 DNB (Draw No Bet) :** pari « Remboursé si Nul » (`1.00` en cas d'égalité).\n"
            "* **📸 OCR :** lecture automatique par IA des ligues, équipes, cotes et horaires depuis une capture."
        )
      
