from datetime import datetime, timezone
from typing import Any, Callable, Optional
import streamlit as st

ONBOARDING_VERSION = "v1_steam_sizing"

def should_show_onboarding(user_data: dict[str, Any], force: bool = False) -> bool:
    if not isinstance(user_data, dict):
        return False
    if force or st.session_state.get("_force_onboarding", False):
        return True
    if st.session_state.get("_onboarding_dismissed_session", False):
        return False
    return user_data.get("onboarding_version") != ONBOARDING_VERSION

def reset_onboarding_state() -> None:
    st.session_state["_onboarding_step"] = 1
    st.session_state["_onboarding_dismissed_session"] = False
    st.session_state["_force_onboarding"] = True

def _finish(username: str, save_cb: Callable[[str, dict[str, Any]], None], cap: Optional[float] = None) -> None:
    payload: dict[str, Any] = {
        "onboarding_version": ONBOARDING_VERSION,
        "onboarding_completed_at": datetime.now(timezone.utc).isoformat(),
    }
    if cap is not None:
        payload["capital_depart"] = float(cap)
    save_cb(username, payload)
    st.session_state["_onboarding_dismissed_session"] = True
    st.session_state["_force_onboarding"] = False
    st.session_state.pop("_onboarding_step", None)
    st.rerun()

def render_onboarding_modal(
    username: str,
    user_data: dict[str, Any],
    save_user_callback: Callable[[str, dict[str, Any]], None],
    lang: str = "fr",
    telegram_channel_url: Optional[str] = None,
) -> None:
    if not username or str(username).startswith("_") or not should_show_onboarding(user_data):
        return

    fr = (lang == "fr")
    st.session_state.setdefault("_onboarding_step", 1)
    is_android = bool(user_data.get("is_android", False))
    try:
        cur_cap = min(max(float(user_data.get("capital_depart") or 20.0), 5.0), 50000.0)
    except (TypeError, ValueError):
        cur_cap = 20.0

    group_url = str(st.secrets.get("GOOGLE_GROUP_URL", "")).strip()
    play_url = str(st.secrets.get("PLAY_STORE_TEST_URL", "")).strip()
    tg_url = str(telegram_channel_url or st.secrets.get("TELEGRAM_CHANNEL_URL", "")).strip()

    @st.dialog("🚀 Bienvenue sur SmartStake" if fr else "🚀 Welcome to SmartStake", width="large")
    def _dialog() -> None:
        step = st.session_state.get("_onboarding_step", 1)
        st.progress(step / 3, text=f"Étape {step}/3" if fr else f"Step {step}/3")

        if step == 1:
            badge = "🤖 Android (Google Play)" if is_android else "🌐 Web"
            st.subheader(f"Salut {username} 👋" if fr else f"Hey {username} 👋")
            st.caption(f"Plateforme : **{badge}**" if fr else f"Platform: **{badge}**")

            with st.expander("🧪 Devenir Testeur Officiel (Google Play)", expanded=True):
                if fr:
                    st.markdown(
                        "1. **Groupe Google :** Rejoins le groupe avec l'adresse **Gmail de ton Play Store**.\n"
                        "2. **Opt-in Play Store :** Clique sur *« Devenir testeur »* et installe l'app.\n"
                        "3. **Règle des 14 jours :** Garde l'app installée **14 jours consécutifs**.\n"
                        "4. **Accès VIP offert :** Active ton code dans l'onglet **👑 VIP** (ex: `SMARTSTAKE2026`)."
                    )
                else:
                    st.markdown(
                        "1. **Google Group:** Join the group using your **Play Store Gmail** address.\n"
                        "2. **Play Store Opt-in:** Tap *\"Become a tester\"* and install the app.\n"
                        "3. **14-Day Rule:** Keep the app installed for **14 consecutive days**.\n"
                        "4. **Free VIP Access:** Redeem your code in the **👑 VIP** tab (e.g. `SMARTSTAKE2026`)."
                    )
                if group_url:
                    st.link_button("1️⃣ Rejoindre le Groupe Google" if fr else "1️⃣ Join Google Group", group_url, use_container_width=True)
                if play_url:
                    st.link_button("2️⃣ Devenir Testeur (Google Play)" if fr else "2️⃣ Become a Tester (Google Play)", play_url, type="primary", use_container_width=True)
                if tg_url:
                    st.link_button("📲 Canal Telegram Testeurs" if fr else "📲 Testers Telegram Channel", tg_url, use_container_width=True)

            st.caption("Outil statistique d'aide à la décision : ne mise jamais plus que ce que tu es prêt à perdre." if fr else "Statistical decision-support tool: never stake more than you can afford to lose.")
            c1, c2 = st.columns(2)
            if c1.button("Passer" if fr else "Skip", use_container_width=True):
                _finish(username, save_user_callback)
            if c2.button("Suivant →" if fr else "Next →", type="primary", use_container_width=True):
                st.session_state["_onboarding_step"] = 2
                st.rerun()

        elif step == 2:
            st.subheader("📊 Signaux Panier & Capital" if fr else "📊 Bet Slip & Bankroll Signals")
            st.markdown(
                "• **PinFair** : cote juste Pinnacle sans marge (cote book > PinFair = **edge**).\n"
                "• **⚡ STEAM -X.X%** : chute brutale de cote sharp (argent intelligent).\n"
                "• **CLV Pin** : mesure ton avantage face à la cote de clôture Pinnacle."
                if fr else
                "• **PinFair**: Pinnacle no-vig fair odds (book odds > PinFair = **edge**).\n"
                "• **⚡ STEAM -X.X%**: sharp market odds drop driven by smart money.\n"
                "• **CLV Pin**: tracks your edge against Pinnacle's closing line."
            )
            c1, c2 = st.columns(2)
            if c1.button("← Retour" if fr else "← Back", use_container_width=True):
                st.session_state["_onboarding_step"] = 1
                st.rerun()
            if c2.button("Suivant →" if fr else "Next →", type="primary", use_container_width=True):
                st.session_state["_onboarding_step"] = 3
                st.rerun()

        elif step == 3:
            st.subheader("🛡️ Sizing & Capital" if fr else "🛡️ Sizing & Bankroll")
            st.latex(r"\text{Mise} = \frac{\text{Capital} / 20}{C_{\text{book}} - 1}")
            st.caption("Objectif de gain net constant (+5 % du capital), réduit de -50 % si le bouclier anti-série noire s'active." if fr else "Constant +5% net profit target, reduced by -50% when the losing-streak shield triggers.")
            new_cap = st.number_input("Capital de départ (€)" if fr else "Starting Bankroll (€)", 5.0, 50000.0, cur_cap, step=5.0)
            c1, c2 = st.columns(2)
            if c1.button("← Retour" if fr else "← Back", use_container_width=True):
                st.session_state["_onboarding_step"] = 2
                st.rerun()
            if c2.button("Démarrer 🚀" if fr else "Start 🚀", type="primary", use_container_width=True):
                _finish(username, save_user_callback, new_cap)

    _dialog()
