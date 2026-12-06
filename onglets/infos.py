import streamlit as st
from i18n import get_lang

def render_guide():
    fr = (get_lang() == "fr")
    st.subheader("📘 Mode d'emploi SmartStake" if fr else "📘 SmartStake User Guide")
    st.caption("Découvre comment utiliser les algorithmes de SmartStake, automatiser tes saisies OCR et sécuriser ta bankroll." if fr else "Learn how to use SmartStake AI engines, automate OCR odds entry, and protect your bankroll.")

    with st.expander("🚀 1. Démarrer en 30 secondes" if fr else "🚀 1. Get Started in 30 Seconds", expanded=True):
        st.markdown("""
1. **📸 Scan OCR bookmaker :** importe une capture d'écran (Winamax, Betclic, Unibet...) et clique sur **⚡ Extraire Ligue, Équipes & Cotes** (récupère aussi la date et l'heure du coup d'envoi).
2. **🏆 Moteur Leader :** SmartStake sélectionne automatiquement l'IA ayant le **meilleur ROI historique** sur le championnat choisi.
3. **📐 Mise Kelly proportionnelle (`EV > 1.05`) :** ta mise s'ajuste automatiquement selon l'**EV**, l'**Alignement Marché** et le consensus IA (bloquée à `0 €` en cas de contradiction frontale).
        """ if fr else """
1. **📸 Bookmaker OCR Scan:** upload a screenshot (Bet365, Winamax, Unibet, DraftKings...) and click **⚡ Extract League, Teams & Odds** (also extracts kickoff date and time).
2. **🏆 Leader Engine:** SmartStake automatically selects the AI with the **highest historical ROI** for the chosen league.
3. **📐 Proportional Kelly Stake (`EV > 1.05`):** your stake scales smoothly based on **EV**, **Market Alignment**, and AI consensus (blocked at `0 €` on direct contradictions).
        """)

    with st.expander("🧠 2. Les 7 moteurs d'IA (`V2` à `V8 Oracle`)" if fr else "🧠 2. The 7 AI Engines (`V2` to `V8 Oracle`)", expanded=False):
        st.markdown("""
* **🌌 V8 Oracle (VIP) :** méta-modèle combinant `V4 + V5 + V6 + V7`, le consensus inter-IA et le *Smart Money*.
* **👑 V7 Apex (VIP) :** fusion dynamique entre évolution génétique (`🦖 V5`) et modélisation quantitative (`⚛️ V6`).
* **⚛️ V6 Quant (VIP) :** intègre les **Expected Goals (`xG`)**, corners, fatigue (jours de repos) et scores faibles.
* **🦖 V5 Darwin :** algorithme génétique calibrant **8 gènes** optimisés chaque nuit.
* **🤖 V4 Méta-IA, 🧬 V3 Dixon-Coles & ⚡ V2 :** modèles probabilistes Poisson corrigés et forme récente.
        """ if fr else """
* **🌌 V8 Oracle (VIP):** ensemble meta-model combining `V4 + V5 + V6 + V7`, inter-AI consensus, and *Smart Money*.
* **👑 V7 Apex (VIP):** dynamic fusion of genetic evolution (`🦖 V5`) and quantitative modeling (`⚛️ V6`).
* **⚛️ V6 Quant (VIP):** integrates **Expected Goals (`xG`)**, corner dominance, fatigue (rest days), and low-score adjustments.
* **🦖 V5 Darwin:** evolutionary genetic algorithm calibrating **8 genes** optimized nightly.
* **🤖 V4 Meta-AI, 🧬 V3 Dixon-Coles & ⚡ V2:** bivariate Poisson models with low-score correction and recent form.
        """)

    with st.expander("🛒 3. Panier Chrono, Top Opportunité & Bankroll" if fr else "🛒 3. Chrono Bet Slip, Top Opportunity & Bankroll", expanded=False):
        st.markdown("""
* **🛒 Panier intelligent :** classe automatiquement tes matchs par **ordre chronologique**, supprime ceux dont l'heure de coup d'envoi est dépassée et met en avant la **🏆 Meilleure Opportunité** (Indice EV / Proba / Alignement).
* **🛡️ Kelly & Bouclier Anti-Drawdown :** règle ton risque (`1 %` à `10 %`) dans **📜 Bankroll** et divise les mises par 2 après 3 pertes d'affilée.
* **🏆 Hall of Fame & Défi 10 Matchs :** compare ton ROI hebdomadaire aux autres joueurs et affronte l'IA dans **📈 Stats**.
        """ if fr else """
* **🛒 Smart Bet Slip:** automatically sorts matches in **chronological order**, removes expired kickoffs, and highlights the **🏆 Top Opportunity** (EV / Prob / Alignment Score).
* **🛡️ Kelly & Anti-Drawdown Shield:** set your risk (`1%` to `10%`) in **📜 Bankroll** and halve stakes after 3 consecutive losses.
* **🏆 Hall of Fame & Last 10 Challenge:** compare your weekly ROI against other players and battle the AI in **📈 Stats**.
        """)

    with st.expander("📖 4. Dictionnaire du Parieur & Jargon IA" if fr else "📖 4. Bettor's Dictionary & AI Glossary", expanded=True):
        st.markdown("""
* **💰 Bankroll :** capital total dédié exclusivement à tes analyses et simulations de paris, séparé de ton budget quotidien.
* **💎 Value Bet (+EV) :** pari dont la cote bookmaker est **supérieure à la cote juste** de l'IA (`EV > 1.00`, avantage mathématique positif).
* **📈 EV (Expected Value / Espérance de gain) :** rentabilité brute calculée par **`Cote × Probabilité IA`** (ex. une probabilité de `50 %` à une cote de `3.00` donne `EV = 1.50`, soit `+50 %` d'avantage).
* **🎯 Alignement Marché (Confiance) :** ratio **`(1 ÷ Cote bookmaker) ÷ Probabilité IA`**. Plus il approche de `100 %`, plus le marché confirme ton IA ; s'il chute (ex. cote fraîche anormale), ta mise Kelly baisse automatiquement pour absorber le risque.
* **📊 Edge (Avantage) :** écart en pourcentage entre la cote proposée par le bookmaker et la cote juste estimée par l'IA (`(EV - 1) × 100`).
* **🏅 Indice d'Opportunité :** score qualité affiché dans le **🛒 Panier** (`(EV - 1) × Probabilité IA × Alignement Marché × 100`). Il identifie le meilleur équilibre entre **rentabilité**, **probabilité de gain** et **crédibilité de la cote**.
* **⚖️ Cote Juste (Fair Odds) :** cote théorique reflétant la probabilité réelle (`100 ÷ Probabilité %`), sans marge bookmaker.
* **📐 Critère de Kelly :** formule calculant le **pourcentage optimal de ta bankroll** à miser selon ton *edge*, la cote et la confiance globale.
* **📉 CLV (Closing Line Value) :** comparaison entre la cote que tu as prise et la cote finale au coup d'envoi — l'indicateur n°1 des parieurs professionnels.
* **🏦 Overround / TRJ :** marge prélevée par le bookmaker sur l'ensemble des cotes d'un match (souvent `5 %` à `12 %`).
* **🎫 Combiné (Accumulateur) :** ticket regroupant plusieurs sélections dont les cotes se multiplient (haut risque, encadré par SmartStake).
* **🚫 Martingale :** stratégie dangereuse consistant à doubler sa mise après chaque perte pour tenter de se refaire (formellement déconseillée par SmartStake).
* **⏪ Backtest :** simulation historique permettant de tester la rentabilité d'un algorithme IA sur des milliers de matchs passés avant de l'utiliser.
* **📂 Fichier CSV :** tableau de données (type Excel) permettant d'importer tes propres championnats, divisions inférieures ou coupes dans SmartStake.
* **🧬 Modèle Dixon-Coles :** modèle Poisson amélioré corrigeant les probabilités des scores serrés (`0-0`, `1-0`, `0-1`, `1-1`).
* **⚽ Expected Goals (`xG`) :** mesure la qualité réelle des occasions de but créées et concédées.
* **💼 Smart Money :** mouvements de cotes provoqués par les mises des parieurs professionnels sur le marché mondial.
* **📈 ROI :** retour sur investissement (`Profit net ÷ Total misé × 100`).
* **📉 Variance & Drawdown :** baisse temporaire liée au hasard court terme (atténuée par le **Bouclier Anti-Drawdown**).
* **🔄 DNB (Draw No Bet) :** pari « Remboursé si Nul » (cote `1.00` en cas d'égalité).
* **📸 OCR :** lecture automatique par IA des ligues, équipes, cotes et horaires depuis une capture d'écran.
        """ if fr else """
* **💰 Bankroll:** total capital dedicated exclusively to your betting simulations, kept strictly separate from everyday living expenses.
* **💎 Value Bet (+EV):** a bet whose bookmaker odds are **higher than the AI's fair odds** (`EV > 1.00`, positive expected value).
* **📈 EV (Expected Value):** gross return calculated as **`Odds × AI Probability`** (e.g., `50%` probability at `3.00` odds gives `EV = 1.50`, or `+50%` edge).
* **🎯 Market Alignment (Confidence):** ratio **`(1 ÷ Bookmaker Odds) ÷ AI Probability`**. Closer to `100%` means the market aligns with the AI; if it drops (e.g., anomalous fresh odds), your Kelly stake scales down automatically.
* **📊 Edge:** percentage advantage between the bookmaker's odds and the AI's fair odds (`(EV - 1) × 100`).
* **🏅 Opportunity Score:** quality score shown in the **🛒 Bet Slip** (`(EV - 1) × AI Probability × Market Alignment × 100`). Identifies the best balance between **return**, **win probability**, and **odds credibility**.
* **⚖️ Fair Odds:** theoretical odds reflecting true probability (`100 ÷ Probability %`), with zero bookmaker margin.
* **📐 Kelly Criterion:** formula computing the **optimal bankroll fraction** to stake based on your edge, odds, and confidence.
* **📉 CLV (Closing Line Value):** comparison between the odds you took and the final closing odds at kickoff — the #1 benchmark used by sharp bettors.
* **🏦 Overround / Vig:** the bookmaker's built-in margin across all outcomes of a match (typically `5%` to `12%`).
* **🎫 Accumulator (Parlay / Acca):** single slip combining multiple selections where odds multiply together (high variance, safeguarded by SmartStake).
* **🚫 Martingale:** dangerous staking system that doubles the bet size after every loss to chase recovery (strictly discouraged by SmartStake).
* **⏪ Backtest:** historical simulation testing how profitable an AI engine would have been over thousands of past matches.
* **📂 CSV File:** spreadsheet data file (like Excel) letting you import your own leagues, lower divisions, or custom cups into SmartStake.
* **🧬 Dixon-Coles Model:** refined Poisson model adjusting probabilities for low-scoring outcomes (`0-0`, `1-0`, `0-1`, `1-1`).
* **⚽ Expected Goals (`xG`):** metric measuring the true quality of scoring chances created and conceded.
* **💼 Smart Money:** odds movements driven by high-volume wagers from sharp bettors on global markets.
* **📈 ROI:** Return on Investment (`Net Profit ÷ Total Staked × 100`).
* **📉 Variance & Drawdown:** temporary dip caused by short-term randomness (mitigated by the **Anti-Drawdown Shield**).
* **🔄 DNB (Draw No Bet):** your stake is refunded (odds `1.00`) if the match ends in a draw.
