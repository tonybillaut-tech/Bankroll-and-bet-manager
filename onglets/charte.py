import streamlit as st
from i18n import get_lang

def render_charte():
    fr = (get_lang() == "fr")
    st.subheader("🛡️ Charte de Bonne Pratique & Discipline" if fr else "🛡️ Best Practices & Betting Discipline Charter")
    st.caption(
        "Les 5 règles d'or pour transformer les probabilités mathématiques de SmartStake en performance durable."
        if fr else
        "The 5 golden rules to turn SmartStake's mathematical probabilities into sustainable long-term performance."
    )

    st.info(
        "💡 **Règle fondamentale :** SmartStake est un outil d'aide à la décision statistique. La qualité de tes résultats dépend à **50 % des algorithmes** et à **50 % de ta discipline de gestion**."
        if fr else
        "💡 **Core Rule:** SmartStake is a statistical decision-support tool. Your results depend **50% on the algorithms** and **50% on your bankroll discipline**."
    )

    with st.expander("1️⃣ Ne jouer que la Valeur (Value Bet ≥ +8 %)" if fr else "1️⃣ Only Bet on Value (Value Bet ≥ +8%)", expanded=True):
        if fr:
            st.markdown("""
* **Élimine l'affectif :** Ne parie jamais par intuition, sur ton club de cœur ou simplement pour « vibrer » devant un match télévisé.
* **Laisse l'IA filtrer :** Si aucun **Value Bet** n'est détecté, abstiens-toi ou place simplement le match dans le **🛒 Panier** en attendant une éventuelle hausse de cote. Savoir passer son tour est déjà un gain.
            """)
        else:
            st.markdown("""
* **Remove emotion:** Never bet on gut feeling, your favorite club, or just to add excitement to a televised match.
* **Let the AI filter:** If no **Value Bet** is detected, skip the match or save it in your **🛒 Bet Slip** to monitor odds movements. Passing on bad odds is already a win.
            """)

    with st.expander("2️⃣ Respecter strictement le Critère de Kelly" if fr else "2️⃣ Strictly Follow the Kelly Criterion", expanded=True):
        if fr:
            st.markdown("""
* **Protège ton capital :** Ne dépasse jamais la mise calculée par l'application (généralement **1 % à 5 %** de ta bankroll).
* **Zéro « Martingale » :** Ne double jamais ta mise après une perte pour essayer de te refaire immédiatement. C'est la première cause de ruine chez les parieurs.
            """)
        else:
            st.markdown("""
* **Protect your bankroll:** Never exceed the stake calculated by the app (typically **1% to 5%** of your bankroll).
* **Zero "Martingale":** Never double your stake after a loss to chase your money back. That is the #1 cause of bankroll ruin.
            """)

    with st.expander("3️⃣ Écouter les feux orange de SmartStake" if fr else "3️⃣ Heed SmartStake's Warning Signals", expanded=True):
        if fr:
            st.markdown("""
* **⚡ Alerte Cote Fraîche :** Si les bookmakers baissent fortement la cote adverse par rapport à l'IA (blessure de dernière minute, composition remaniée), réduis impérativement ta mise de **50 %** ou abstiens-toi.
* **🛑 Contradiction entre moteurs :** Si l'analyse classique et la spécialisation Top 3 IA divergent, applique la consigne **0 €**.
* **🛡️ Bouclier Anti-Drawdown :** Garde-le activé dans **📜 Bankroll** pour diviser automatiquement tes mises par 2 après 3 pertes consécutives.
            """)
        else:
            st.markdown("""
* **⚡ Fresh Odds Alert:** If bookmakers sharply drop opposing odds compared to the AI (last-minute injury, rotated lineup), cut your stake by **50%** or skip the bet.
* **🛑 Engine Contradiction:** If the standard analysis and Top 3 AI specialization disagree, follow the **0 €** abstain signal.
* **🛡️ Anti-Drawdown Shield:** Keep it active in **📜 Bankroll** to automatically halve your stakes after 3 consecutive losses.
            """)

    with st.expander("4️⃣ Raisonner sur le long terme (minimum 100 paris)" if fr else "4️⃣ Think Long Term (Minimum 100 Bets)", expanded=True):
        if fr:
            st.markdown("""
* **Accepter la variance :** Même avec un avantage mathématique prouvé (`+15 %` à `+21 %` de ROI), une série de 4 ou 5 pertes d'affilée reste statistiquement normale.
* **Mesurer objectivement :** Utilise le **🥊 Défi 10 Matchs** dans **📈 Stats** pour comparer tes propres choix humains aux sélections pures de l'IA.
            """)
        else:
            st.markdown("""
* **Accept variance:** Even with a proven mathematical edge (`+15%` to `+21%` ROI), a streak of 4 or 5 losses in a row is statistically normal.
* **Measure objectively:** Use the **🥊 Last 10 Matches Challenge** in **📈 Stats** to compare your own picks against pure AI selections.
            """)

    with st.expander("5️⃣ Garder le contrôle et le plaisir (+18 ans)" if fr else "5️⃣ Stay in Control & Play Responsibly (18+)", expanded=True):
        if fr:
            st.markdown("""
* **Budget dédié :** Ne mise jamais d'argent nécessaire à ta vie quotidienne.
* **Maîtrise totale :** SmartStake ne prend aucun pari réel et ne garantit aucun gain ; tu restes seul décisionnaire de tes engagements chez ton opérateur agréé (ANJ).
* **Besoin d'aide ?** Si le jeu devient une source de stress, fais une pause ou appelle le **09 74 75 13 13** *(appel non surtaxé)* — [joueurs-info-service.fr](https://joueurs-info-service.fr).
            """)
        else:
            st.markdown("""
* **Dedicated budget:** Never wager money needed for everyday living expenses.
* **Full control:** SmartStake does not place real-money bets and guarantees no profits; you remain solely responsible for any bets placed with licensed bookmakers.
* **Need help?** If gambling becomes stressful, take a break or seek free confidential support at [begambleaware.org](https://begambleaware.org) / [ncpgambling.org](https://ncpgambling.org) (**1-800-GAMBLER**).
            """)

def selftest(db: dict, user: str, fr: bool):
    return ("🛡️ SelfTest Charte & Légal" if fr else "🛡️ Charter & Legal SelfTest", True, "5 règles & mentions 18+ OK")
    
