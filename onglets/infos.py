import streamlit as st
from i18n import get_lang

def render_guide():
    fr = (get_lang() == "fr")
    st.subheader("📘 Mode d'emploi SmartStake" if fr else "📘 SmartStake User Guide")
    st.caption(
        "Découvre comment utiliser la puissance des algorithmes de SmartStake pour analyser tes matchs, automatiser tes saisies par capture d'écran et sécuriser ta bankroll."
        if fr else
        "Learn how to leverage SmartStake's AI engines to analyze matches, automate odds entry via screenshots, and protect your bankroll."
    )

    with st.expander("🚀 1. Démarrer en 30 secondes (Scan Capture ou Saisie)" if fr else "🚀 1. Get Started in 30 Seconds (Screenshot Scan or Manual)", expanded=True):
        if fr:
            st.markdown("""
1. **📸 Remplissage express par capture bookmaker :** importe une capture d'écran de ton match (Winamax, Betclic, Unibet, ParionsSport...) et appuie sur **⚡ Extraire Ligue, Équipes & Cotes** : SmartStake reconnaît automatiquement la compétition, les deux clubs et les 3 cotes (`1`, `N`, `2`).
2. **Sélection manuelle :** tu peux aussi choisir manuellement la compétition parmi **37 ligues mondiales** (ou ton fichier CSV) et ajuster les cotes.
3. **Moteur recommandé (`🏆 Leader`) :** SmartStake sélectionne automatiquement l'IA affichant le **meilleur ROI historique** sur le championnat choisi.
4. **Lancer l'analyse :** compare la **cote juste** de l'IA à celle du bookmaker. Dès qu'un **Value Bet** (`≥ +8 %`) est détecté, clique sur **📥 Valider** (ou ajoute le match au **🛒 Panier** pour surveiller l'évolution de la cote ou créer un combiné).
            """)
        else:
            st.markdown("""
1. **📸 Express fill via bookmaker screenshot:** upload a match screenshot (Bet365, Winamax, Unibet, DraftKings...) and click **⚡ Extract League, Teams & Odds**: SmartStake automatically detects the league, both clubs, and all 3 odds (`1`, `X`, `2`).
2. **Manual selection:** you can also pick any competition from **37 global leagues** (or your custom CSV file) and adjust odds manually.
3. **Recommended engine (`🏆 Leader`):** SmartStake automatically selects the AI model with the **highest historical ROI** on the chosen league.
4. **Run analysis:** compare the AI's **fair odds** against bookmaker odds. Whenever a **Value Bet** (`≥ +8%`) is detected, click **📥 Place Bet** (or add the match to your **🛒 Bet Slip** to monitor odds movements or build an accumulator).
            """)

    with st.expander("🧠 2. Comprendre les 7 moteurs d'IA" if fr else "🧠 2. Understanding the 7 AI Engines", expanded=False):
        if fr:
            st.markdown("""
* **🌌 V8 Oracle (VIP) :** méta-modèle d'ensemble combinant les 4 moteurs avancés (`V4 + V5 + V6 + V7`), le consensus inter-IA et la pondération *Smart Money* du marché.
* **👑 V7 Apex (VIP) :** fusion dynamique entre l'évolution génétique (`🦖 V5`) et la modélisation quantitative (`⚛️ V6`).
* **⚛️ V6 Quant (VIP) :** intègre les **Expected Goals (`xG`)**, la domination aux corners, la fatigue (jours de repos) et la correction de scores faibles.
* **🦖 V5 Darwin :** algorithme génétique évolutif calibrant **8 gènes** (Elo dynamique, forme récente, avantage terrain) optimisés chaque nuit.
* **🤖 V4 Méta-IA :** apprentissage automatique pondérant le modèle statistique `V3` et la forme récente `V2`.
* **🧬 V3 Dixon-Coles & ⚡ V2 Classique :** modèles probabilistes Poisson corrigés et analyse offensive/défensive de référence.
            """)
        else:
            st.markdown("""
* **🌌 V8 Oracle (VIP):** ensemble meta-model combining all 4 advanced engines (`V4 + V5 + V6 + V7`), inter-AI consensus, and market *Smart Money* weighting.
* **👑 V7 Apex (VIP):** dynamic fusion of genetic evolution (`🦖 V5`) and quantitative modeling (`⚛️ V6`).
* **⚛️ V6 Quant (VIP):** integrates **Expected Goals (`xG`)**, corner dominance, team fatigue (rest days), and low-score adjustments.
* **🦖 V5 Darwin:** evolutionary genetic algorithm calibrating **8 genes** (dynamic Elo, recent form, home advantage) optimized nightly.
* **🤖 V4 Meta-AI:** machine-learning meta-model weighting the `V3` statistical model and `V2` recent form.
* **🧬 V3 Dixon-Coles & ⚡ V2 Classic:** bivariate Poisson models with low-score correction and baseline attack/defense ratings.
            """)

    with st.expander("🔬 3. Spécialisation Top 3 IA & 🏟️ Tournoi" if fr else "🔬 3. Top 3 AI Specialization & 🏟️ Tournament", expanded=False):
        if fr:
            st.markdown("""
* **🔬 Spécialisation Top 3 IA :** dans **⚽ Analyse**, affine les **3 meilleurs moteurs** de la ligue directement sur l'historique direct des deux équipes avant de valider.
* **🏟️ Tournoi (Arène) :** fais s'affronter `🦖 V5`, `⚛️ V6`, `👑 V7` et `🌌 V8` en direct sur une sélection **Europe**, **Monde** ou un **Tournoi Aléatoire de 5 ligues** avec podium, points et ROI cumulé.
            """)
        else:
            st.markdown("""
* **🔬 Top 3 AI Specialization:** in **⚽ Analysis**, fine-tune the league's **top 3 engines** directly on head-to-head and recent team histories before placing a bet.
* **🏟️ Tournament (Arena):** pit `🦖 V5`, `⚛️ V6`, `👑 V7`, and `🌌 V8` against each other live across **Europe**, **World**, or a **Random 5-League Tournament** with podium, points, and cumulative ROI.
            """)

    with st.expander("🛒 4. Panier, Combinés & Gestion de Bankroll" if fr else "🛒 4. Bet Slip, Accumulators & Bankroll Management", expanded=False):
        if fr:
            st.markdown("""
* **🛒 Panier & Combinés :** enregistre les matchs à surveiller (en attente d'une remontée de cote), rouvre une analyse en un clic (`✏️`) ou assemble un ticket combiné sécurisé (validé uniquement si la cote combinée bat la cote juste globale).
* **💰 Critère de Kelly & Bouclier Anti-Drawdown :** dans **📜 Bankroll**, règle ton risque maximal (`1 %` à `10 %`) et active le bouclier qui divise automatiquement les mises par 2 après 3 pertes consécutives.
* **🥊 Défi 10 Matchs (Homme vs Machine) :** dans **📈 Stats**, compare ton ROI réel à celui de l'IA sur tes 10 derniers paris validés.
            """)
        else:
            st.markdown("""
* **🛒 Bet Slip & Accumulators:** save matches to monitor (waiting for odds to drift up), reopen any analysis in one click (`✏️`), or build a protected accumulator slip (unlocked only when combined odds beat fair combined odds).
* **💰 Kelly Criterion & Anti-Drawdown Shield:** in **📜 Bankroll**, set your max risk (`1%` to `10%`) and enable the shield that automatically halves stakes after 3 consecutive losses.
* **🥊 Last 10 Matches Challenge (Human vs Machine):** in **📈 Stats**, compare your real ROI against the AI over your last 10 settled bets.
            """)

    with st.expander("🤖 5. Entraînement Nocturne Automatique & Confort" if fr else "🤖 5. Nightly Cloud Training & Audio Feedback", expanded=False):
        if fr:
            st.markdown("""
* **Entraînement Cloud 24/7 :** chaque nuit à **04h30**, les moteurs évolutifs recalculent et sauvegardent leurs meilleurs génomes sur **37 compétitions mondiales** (consultables dans **📊 Backtest > 🏆 Top 10**).
* **🔊 Retours sonores :** un bouton en bas de l'écran permet d'activer ou couper à tout moment les retours audio discrets lors des analyses, validations et suppressions.
            """)
        else:
            st.markdown("""
* **24/7 Cloud Training:** every night at **04:30 UTC**, evolutionary engines recalculate and save their top genomes across **37 global leagues** (viewable in **📊 Backtest > 🏆 Top 10**).
* **🔊 Sound Feedback:** a toggle at the bottom of the screen lets you enable or mute subtle audio cues during analyses, confirmations, and deletions.
            """)

    with st.expander("📖 6. Lexique & Jargon expliqué" if fr else "📖 6. Betting & AI Glossary", expanded=True):
        if fr:
            st.markdown("""
* **💎 Value Bet (+EV) :** pari dont la cote proposée par le bookmaker est **supérieure à la cote juste** calculée par l'IA (ex. cote bookmaker `2.40` alors que l'IA estime la vraie cote à `2.05`, soit `+17 %` d'avantage mathématique).
* **⚖️ Cote Juste (Fair Odds) :** cote théorique reflétant exactement la probabilité estimée par l'algorithme (`100 ÷ Probabilité %`), sans marge de bookmaker.
* **📐 Critère de Kelly :** formule mathématique qui calcule le **pourcentage optimal de ta bankroll** à miser en fonction de ton avantage (*edge*) et de la cote, afin de maximiser la croissance du capital tout en limitant le risque de ruine.
* **🧬 Modèle Dixon-Coles :** modèle statistique de référence dans le football qui améliore la loi de Poisson classique en corrigeant la probabilité des scores faibles et serrés (`0-0`, `1-0`, `0-1`, `1-1`).
* **⚽ Expected Goals (`xG`) :** indicateur mesurant la qualité réelle des occasions de but créées et concédées par chaque équipe plutôt que le simple score final.
* **💼 Smart Money :** mouvements de cotes provoqués par les mises importantes des parieurs professionnels et syndicats sur le marché international.
* **📈 ROI (Retour sur Investissement) :** pourcentage de bénéfice net par rapport au total des sommes misées (`Profit net ÷ Total misé × 100`).
* **📉 Variance & Drawdown :** baisse temporaire du capital due au hasard statistique à court terme. Le **Bouclier Anti-Drawdown** réduit automatiquement les mises de 50 % après 3 pertes d'affilée.
* **🔄 DNB (Draw No Bet) :** pari « Remboursé si Nul » — si le match se termine sur un score de parité, la mise est intégralement remboursée (cote 1.00).
* **📸 OCR (Reconnaissance Optique) :** technologie d'IA qui lit automatiquement le texte et les cotes sur une capture d'écran de bookmaker.
            """)
        else:
            st.markdown("""
* **💎 Value Bet (+EV):** a bet where the bookmaker's odds are **higher than the fair odds** calculated by the AI (e.g., bookmaker offers `2.40` while the AI estimates fair odds at `2.05`, giving a `+17%` mathematical edge).
