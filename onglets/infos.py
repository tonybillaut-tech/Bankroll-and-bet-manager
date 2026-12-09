import streamlit as st
from i18n import get_lang

def render_guide():
    fr = (get_lang() == "fr")
    st.subheader("📘 Mode d'emploi SmartStake" if fr else "📘 SmartStake User Guide")
    st.caption("Découvre comment utiliser les 8 moteurs IA de SmartStake, l'OCR, le suivi CLV et la gestion de bankroll." if fr else "Learn how to use SmartStake's 8 AI engines, OCR odds entry, CLV tracking, and bankroll protection.")

    with st.expander("🚀 1. Démarrer en 30 secondes" if fr else "🚀 1. Get Started in 30 Seconds", expanded=True):
        st.markdown(
            "1. **📸 Scan OCR bookmaker :** importe une capture d'écran et clique sur **⚡ Extraire Ligue, Équipes & Cotes** (récupère ligue, équipes, cotes, date et heure du coup d'envoi, et met à jour automatiquement la **CLV** de tes paris ouverts).\n"
            "2. **🏆 Moteur Leader (`ROI` vs `CLV`) :** SmartStake sélectionne automatiquement l'IA la plus performante sur la ligue choisie selon ton critère actif (**Meilleur ROI** ou **Meilleure CLV** dans **📊 Analyse**).\n"
            "3. **📐 Mise Kelly proportionnelle (`EV > 1.05`) :** ta mise s'ajuste selon l'**EV**, l'**Alignement Marché** et le consensus IA (bloquée à `0 €` en cas de contradiction)."
            if fr else
            "1. **📸 Bookmaker OCR Scan:** upload a screenshot and click **⚡ Extract League, Teams & Odds** (extracts league, teams, odds, kickoff date/time, and automatically updates **CLV** on your open bets).\n"
            "2. **🏆 Leader Engine (`ROI` vs `CLV`):** SmartStake automatically selects the top-performing AI for the chosen league based on your active metric (**Best ROI** or **Best CLV** in **📊 Analysis**).\n"
            "3. **📐 Proportional Kelly Stake (`EV > 1.05`):** your stake scales based on **EV**, **Market Alignment**, and AI consensus (blocked at `0 €` on contradictions)."
        )

    with st.expander("🧠 2. Les 8 moteurs d'IA (`V2` à `V9 Singularity`)" if fr else "🧠 2. The 8 AI Engines (`V2` to `V9 Singularity`)", expanded=False):
        st.markdown(
            "* **🌟 V9 Singularity (VIP) :** IA ultime fusionnant `V2` à `V8`, formules symboliques découvertes et *Meta-Stacking* adaptatif pondéré selon la ligue.\n"
            "* **🌌 V8 Oracle (VIP) :** méta-modèle combinant `V4 + V5 + V6 + V7`, consensus inter-IA et *Smart Money*.\n"
            "* **👑 V7 Apex (VIP) :** fusion hybride entre évolution génétique (`🦖 V5`) et modélisation quantitative (`⚛️ V6`).\n"
            "* **⚛️ V6 Quant (VIP) :** intègre les **Expected Goals (`xG`)**, corners, fatigue (jours de repos) et scores faibles.\n"
            "* **🦖 V5 Darwin :** algorithme génétique calibrant **8 gènes** optimisés chaque nuit.\n"
            "* **🤖 V4 Méta-IA, 🧬 V3 Dixon-Coles & ⚡ V2 :** modèles Poisson corrigés et forme récente."
            if fr else
            "* **🌟 V9 Singularity (VIP):** flagship AI fusing `V2` through `V8`, discovered symbolic formulas, and league-adaptive *Meta-Stacking*.\n"
            "* **🌌 V8 Oracle (VIP):** meta-model combining `V4 + V5 + V6 + V7`, inter-AI consensus, and *Smart Money*.\n"
            "* **👑 V7 Apex (VIP):** hybrid fusion of genetic evolution (`🦖 V5`) and quantitative modeling (`⚛️ V6`).\n"
            "* **⚛️ V6 Quant (VIP):** integrates **Expected Goals (`xG`)**, corners, fatigue (rest days), and low-score adjustments.\n"
            "* **🦖 V5 Darwin:** evolutionary genetic algorithm calibrating **8 genes** optimized nightly.\n"
            "* **🤖 V4 Meta-AI, 🧬 V3 Dixon-Coles & ⚡ V2:** adjusted Poisson models and recent form."
        )

    with st.expander("🛒 3. Panier Chrono, Suivi CLV & Bankroll" if fr else "🛒 3. Chrono Bet Slip, CLV Tracking & Bankroll", expanded=False):
        st.markdown(
            "* **🛒 Panier intelligent :** trie tes matchs par **ordre chronologique**, supprime ceux dont l'heure de coup d'envoi est dépassée et classe la **🏆 Meilleure Opportunité**.\n"
            "* **📉 Suivi CLV en direct :** chaque re-scan OCR d'un match avant le coup d'envoi actualise la cote de clôture et affiche ton gain/perte de **CLV** dans **📜 Bankroll**.\n"
            "* **🛡️ Kelly & Bouclier Anti-Drawdown :** règle ton risque (`1 %` à `10 %`) dans **📜 Bankroll** et divise les mises par 2 après 3 pertes d'affilée.\n"
            "* **🏆 Hall of Fame & Défi 10 Matchs :** compare ton ROI hebdomadaire et affronte l'IA dans **📈 Stats**."
            if fr else
            "* **🛒 Smart Bet Slip:** sorts matches in **chronological order**, removes expired kickoffs, and ranks the **🏆 Top Opportunity**.\n"
            "* **📉 Live CLV Tracking:** rescanning a match via OCR before kickoff automatically updates its closing odds and displays your **CLV** edge in **📜 Bankroll**.\n"
            "* **🛡️ Kelly & Anti-Drawdown Shield:** set your risk (`1%` to `10%`) in **📜 Bankroll** and halve stakes after 3 consecutive losses.\n"
            "* **🏆 Hall of Fame & Last 10 Challenge:** compare your weekly ROI and battle the AI in **📈 Stats**."
        )

    with st.expander("📖 4. Dictionnaire du Parieur & Jargon IA" if fr else "📖 4. Bettor's Dictionary & AI Glossary", expanded=True):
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
            if fr else
            "* **💰 Bankroll:** total capital dedicated exclusively to your betting simulations.\n"
            "* **💎 Value Bet (+EV):** bet whose bookmaker odds exceed the AI's fair odds (`EV > 1.00`).\n"
            "* **📈 EV (Expected Value):** gross return **`Odds × AI Probability`** (e.g., `50%` at `3.00` = `EV 1.50`, or `+50%`).\n"
            "* **🎯 Market Alignment (Confidence):** ratio **`(1 ÷ Bookmaker Odds) ÷ AI Probability`**. Closer to `100%` means the market aligns with the AI; if it drops, the Kelly stake scales down automatically.\n"
            "* **📊 Edge:** percentage advantage over fair odds (`(EV - 1) × 100`).\n"
            "* **🏅 Opportunity Score:** quality index in the **🛒 Bet Slip** (`(EV - 1) × AI Prob × Market Alignment × 100`).\n"
            "* **⚖️ Fair Odds:** theoretical odds with zero bookmaker margin (`100 ÷ Probability %`).\n"
            "* **📐 Kelly Criterion:** formula computing the **optimal bankroll fraction** to stake based on edge, odds, and confidence.\n"
            "* **📉 CLV (Closing Line Value):** percentage edge between your taken odds and closing odds at kickoff (`((Taken Odds ÷ Closing Odds) - 1) × 100`), automatically updated via OCR.\n"
            "* **🧩 Meta-Stacking:** ensemble method combining multiple AI predictions weighted by historical league accuracy.\n"
            "* **🏦 Overround / Vig:** bookmaker margin across match outcomes (`5%` to `12%`).\n"
            "* **🎫 Accumulator:** single slip multiplying multiple selections together (high variance).\n"
            "* **🚫 Martingale:** dangerous system doubling stake after every loss (discouraged).\n"
            "* **⏪ Backtest:** historical simulation testing AI profitability over thousands of past matches.\n"
            "* **📂 CSV File:** spreadsheet file letting you import custom leagues or divisions alongside SmartStake's built-in leagues.\n"
            
