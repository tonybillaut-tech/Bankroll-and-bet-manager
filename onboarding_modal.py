from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Optional
import streamlit as st

ONBOARDING_VERSION = "v1_steam_sizing"


def should_show_onboarding(user_data: dict[str, Any], force: bool = False) -> bool:
    """
    Détermine si la modale d'accueil doit être affichée pour l'utilisateur courant.
    Ignore les clés système préfixées par '_'.
    """
    if force or st.session_state.get("_force_onboarding", False):
        return True

    if st.session_state.get("_onboarding_dismissed_session", False):
        return False

    completed_version = user_data.get("onboarding_version")
    return completed_version != ONBOARDING_VERSION


def reset_onboarding_state() -> None:
    """Réinitialise l'état local (utile depuis vip_admin.py ou onglets/vip.py)."""
    st.session_state["_onboarding_step"] = 1
    st.session_state["_onboarding_dismissed_session"] = False
    st.session_state["_force_onboarding"] = True


def render_onboarding_modal(
    username: str,
    user_data: dict[str, Any],
    save_user_callback: Callable[[str, dict[str, Any]], None],
    telegram_channel_url: Optional[str] = None,
) -> None:
    """
    Affiche la modale d'accueil en 3 étapes lors du premier login.
    - save_user_callback(username, updated_fields) doit persister le dictionnaire dans Supabase.
    """
    if username.startswith("_"):
        return

    if not should_show_onboarding(user_data):
        return

    if "_onboarding_step" not in st.session_state:
        st.session_state["_onboarding_step"] = 1

    is_android = bool(user_data.get("is_android", False))
    current_bankroll = float(user_data.get("bankroll", 1000.0) or 1000.0)

    @st.dialog("🚀 Bienvenue sur SmartStake", width="large")
    def _dialog() -> None:
        step = st.session_state.get("_onboarding_step", 1)

        # Barre de progression visuelle
        st.progress(step / 3, text=f"Étape {step} sur 3")

        # ------------------------------------------------------------------
        # ÉTAPE 1 : IDENTITÉ, STATUT APP & TELEGRAM
        # ------------------------------------------------------------------
        if step == 1:
            st.subheader(f"Salut {username} 👋")
            app_badge = "🤖 Android (Google Play)" if is_android else "🌐 Version Web"
            st.caption(f"Environnement détecté : **{app_badge}**")

            st.markdown(
                """
                SmartStake t'aide à identifier les opportunités à valeur positive (EV+) 
                en comparant les cotes des bookmakers au marché de référence **Pinnacle**.
                """
            )

            st.info(
                "**Rappel important :** SmartStake est un outil d'aide à la décision statistique. "
                "Ne mise jamais plus que ce que tu es prêt à perdre."
            )

            if telegram_channel_url:
                st.markdown(
                    f"📲 **Alertes en temps réel :** Rejoins le [canal Telegram SmartStake]({telegram_channel_url}) "
                    "pour recevoir les signaux dès leur détection."
                )

            col_skip, col_next = st.columns([1, 1])
            with col_skip:
                if st.button("Passer le guide", use_container_width=True):
                    _complete_onboarding(
                        username=username,
                        save_user_callback=save_user_callback,
                        bankroll=None,
                    )
            with col_next:
                if st.button("Suivant →", type="primary", use_container_width=True):
                    st.session_state["_onboarding_step"] = 2
                    st.rerun()

        # ------------------------------------------------------------------
        # ÉTAPE 2 : LECTURE DES SIGNAUX (⚡ STEAM & PINFAIR)
        # ------------------------------------------------------------------
        elif step == 2:
            st.subheader("📊 Lire les signaux du Panier")

            st.markdown(
                """
                Chaque carte du **Panier** et chaque branche de **Combiné** affiche deux repères clés :

                * **PinFair (Cote juste sans marge) :** La vraie probabilité estimée par Pinnacle, nettoyée de la marge du bookmaker. Si la cote proposée est supérieure au *PinFair*, tu as un **edge**.
                * **Badge `⚡ STEAM -X.X%` :** Indique une chute brutale de cote sur le marché sharp (argent intelligent). C'est un signal fort de validation.
                * **CLV Pin (Onglet Capital) :** Mesure si tu as pris une meilleure cote que la cote de clôture Pinnacle.
                """
            )

            col_prev, col_next = st.columns([1, 1])
            with col_prev:
                if st.button("← Précédent", use_container_width=True):
                    st.session_state["_onboarding_step"] = 1
                    st.rerun()
            with col_next:
                if st.button("Suivant →", type="primary", use_container_width=True):
                    st.session_state["_onboarding_step"] = 3
                    st.rerun()

        # ------------------------------------------------------------------
        # ÉTAPE 3 : SIZING UNIFIÉ & BANKROLL INITIALE
        # ------------------------------------------------------------------
        elif step == 3:
            st.subheader("🛡️ Gestion de Capital & Sizing")

            st.markdown(
                """
                Toutes les mises sont calculées automatiquement selon un **objectif de gain net constant (+5 % du capital)** :
                """
            )
            st.latex(r"\text{Mise} = \frac{\text{Capital} / 20}{C_{\text{book}} - 1}")
            st.caption(
                "Ce calcul évite la surexposition sur les petits favoris et protège ton capital "
                "(avec réduction automatique de -50 % si le bouclier anti-série noire s'active)."
            )

            new_bankroll = st.number_input(
                "Confirme ton capital de départ (€) :",
                min_value=10.0,
                max_value=1_000_000.0,
                value=current_bankroll,
                step=50.0,
                help="Ce montant sert de base au calcul automatique des mises dans le Panier.",
            )

            col_prev, col_finish = st.columns([1, 1])
            with col_prev:
                if st.button("← Précédent", use_container_width=True):
                    st.session_state["_onboarding_step"] = 2
                    st.rerun()
            with col_finish:
                if st.button("Terminer et démarrer 🚀", type="primary", use_container_width=True):
                    _complete_onboarding(
                        username=username,
                        save_user_callback=save_user_callback,
                        bankroll=float(new_bankroll),
                    )

    _dialog()


def _complete_onboarding(
    username: str,
    save_user_callback: Callable[[str, dict[str, Any]], None],
    bankroll: Optional[float] = None,
) -> None:
    """Enregistre la validation en base et ferme proprement la modale."""
    payload: dict[str, Any] = {
        "onboarding_version": ONBOARDING_VERSION,
        "onboarding_completed_at": datetime.now(timezone.utc).isoformat(),
    }
    if bankroll is not None:
        payload["bankroll"] = bankroll

    save_user_callback(username, payload)

    st.session_state["_onboarding_dismissed_session"] = True
    st.session_state["_force_onboarding"] = False
    st.session_state.pop("_onboarding_step", None)
    st.rerun()
