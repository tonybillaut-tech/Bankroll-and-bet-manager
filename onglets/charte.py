import streamlit as st

def render_charte():
    st.subheader("🛡️ Charte de Bonne Pratique & Discipline")
    st.caption("Les 5 règles d'or pour transformer les probabilités mathématiques de SmartStake en performance durable.")

    st.info("💡 **Règle fondamentale :** SmartStake est un outil d'aide à la décision statistique. La qualité de tes résultats dépend à **50 % des algorithmes** et à **50 % de ta discipline de gestion**.")

    with st.expander("1️⃣ Ne jouer que la Valeur (Value Bet ≥ +8 %)", expanded=True):
        st.markdown("""
* **Élimine l'affectif :** Ne parie jamais par intuition, sur ton club de cœur ou simplement pour « vibrer » devant un match télévisé.
* **Laisse l'IA filtrer :** Si aucun **Value Bet** n'est détecté, abstiens-toi ou place simplement le match dans le **🛒 Panier** en attendant une éventuelle hausse de cote. Savoir passer son tour est déjà un gain.
        """)

    with st.expander("2️⃣ Respecter strictement le Critère de Kelly", expanded=True):
        st.markdown("""
* **Protège ton capital :** Ne dépasse jamais la mise calculée par l'application (généralement **1 % à 5 %** de ta bankroll).
* **Zéro « Martingale » :** Ne double jamais ta mise après une perte pour essayer de te refaire immédiatement. C'est la première cause de ruine chez les parieurs.
        """)

    with st.expander("3️⃣ Écouter les feux orange de SmartStake", expanded=True):
        st.markdown("""
* **⚡ Alerte Cote Fraîche :** Si les bookmakers baissent fortement la cote adverse par rapport à l'IA (blessure de dernière minute, composition remaniée), réduis impérativement ta mise de **50 %** ou abstiens-toi.
* **🛑 Contradiction entre moteurs :** Si l'analyse classique et la spécialisation Top 3 IA divergent, applique la consigne **0 €**.
* **🛡️ Bouclier Anti-Drawdown :** Garde-le activé dans **📜 Bankroll** pour diviser automatiquement tes mises par 2 après 3 pertes consécutives.
        """)

    with st.expander("4️⃣ Raisonner sur le long terme (minimum 100 paris)", expanded=True):
        st.markdown("""
* **Accepter la variance :** Même avec un avantage mathématique prouvé (`+15 %` à `+21 %` de ROI), une série de 4 ou 5 pertes d'affilée reste statistiquement normale.
* **Mesurer objectivement :** Utilise le **🥊 Défi 10 Matchs** dans **📈 Stats** pour comparer tes propres choix humains aux sélections pures de l'IA.
        """)

    with st.expander("5️⃣ Garder le contrôle et le plaisir (+18 ans)", expanded=True):
        st.markdown("""
* **Budget dédié :** Ne mise jamais d'argent nécessaire à ta vie quotidienne.
* **Maîtrise totale :** SmartStake ne prend aucun pari réel et ne garantit aucun gain ; tu restes seul décisionnaire de tes engagements chez ton opérateur agréé (ANJ).
* **Besoin d'aide ?** Si le jeu devient une source de stress, fais une pause ou appelle le **09 74 75 13 13** *(appel non surtaxé)* — [joueurs-info-service.fr](https://joueurs-info-service.fr).
        """)
      
