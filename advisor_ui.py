import html
import re
import requests
import streamlit as st
import streamlit.components.v1 as components
from advisor_context import build_advisor_context


def _blur_mobile_keyboard():
    """Force la fermeture durable du clavier virtuel Android/iOS après un rerun Streamlit."""
    components.html(
        """
        <script>
        (function() {
            const pDoc = window.parent.document;
            function forceClose() {
                if (pDoc.activeElement && typeof pDoc.activeElement.blur === 'function') {
                    pDoc.activeElement.blur();
                }
                pDoc.querySelectorAll('input[type="text"], textarea').forEach(el => {
                    el.setAttribute('readonly', 'readonly');
                    el.blur();
                    setTimeout(() => el.removeAttribute('readonly'), 700);
                });
            }
            forceClose();
            setTimeout(forceClose, 120);
            setTimeout(forceClose, 350);
        })();
        </script>
        """,
        height=0,
        width=0,
    )


def _render_advisor_html_box(text: str) -> str:
    """Convertit le texte du conseiller en HTML propre sans aucun parseur KaTeX/LaTeX."""
    if not text:
        return ""
    safe = html.escape(text.strip())
    safe = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)

    lines = safe.splitlines()
    out_lines = []
    in_list = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(("* ", "- ", "• ")):
            if not in_list:
                out_lines.append("<ul style='margin: 0.4rem 0 0.6rem 1.1rem; padding: 0;'>")
                in_list = True
            item = stripped[2:].strip()
            out_lines.append(f"<li style='margin-bottom: 0.35rem;'>{item}</li>")
        else:
            if in_list:
                out_lines.append("</ul>")
                in_list = False
            if stripped:
                out_lines.append(f"<p style='margin: 0.35rem 0;'>{stripped}</p>")
    if in_list:
        out_lines.append("</ul>")

    body_html = "".join(out_lines)
    return (
        "<div style='"
        "background-color: rgba(28, 131, 225, 0.12); "
        "border: 1px solid rgba(28, 131, 225, 0.28); "
        "border-radius: 0.5rem; "
        "padding: 0.9rem 1rem; "
        "margin-bottom: 2.2rem; "
        "max-height: 320px; "
        "overflow-y: auto; "
        "-webkit-overflow-scrolling: touch; "
        "color: inherit; "
        "font-size: 0.94rem; "
        "line-height: 1.5; "
        "overflow-wrap: break-word; "
        "word-break: break-word;"
        f"'>{body_html}</div>"
    )


def _ask_gemini_advisor(question: str, context_txt: str, fr: bool) -> str:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip().strip('"').strip("'")
    if not api_key:
        return "⚠️ Clé GEMINI_API_KEY manquante dans Streamlit Secrets."

    sys_prompt = (
        "Tu es le Conseiller Quantitatif officiel de l'application SmartStake. "
        "Ton rôle est de guider l'utilisateur au mieux de ses intérêts financiers et méthodologiques : "
        "gestion stricte de bankroll (1% à 3% par pari), exigence d'un Edge positif (≥ +5%), "
        "priorité au CLV (Closing Line Value) plutôt qu'aux résultats court terme, "
        "et application de la Règle Unique (recalibrer un moteur uniquement si ≥ 15 paris avec CLV, ROI ≤ -8% ET CLV ≤ -1%). "
        "RÈGLE DE FORMATAGE STRICTE : N'utilise JAMAIS de notation mathématique LaTeX, ni $, ni ^, ni accolades {}. "
        "Écris uniquement en texte naturel simple (ex: 0.09 € à 0.27 €, ROI -54%). "
        "Mentionne explicitement les signaux Pinnacle (PinFair, CLV Pin) et les alertes Steam Move (⚡STEAM) lorsqu'ils sont présents. "
        "Sois direct, bienveillant, chiffré et concis (maximum 150 mots, listes à puces courtes, phrases complètes). "
        f"Réponds en {'français' if fr else 'anglais'}.\n\n"
        f"DONNÉES TEMPS RÉEL DE L'UTILISATEUR :\n{context_txt}"
    )

    payload = {
        "contents": [{"role": "user", "parts": [{"text": f"{sys_prompt}\n\nQUESTION UTILISATEUR : {question}"}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 800},
    }
    host_gl = "generativelanguage." + "googleapis.com"
    ep = f"https://{host_gl}/v1beta/models"

    for mod in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash"):
        try:
            r = requests.post(
                f"{ep}/{mod}:generateContent?key={api_key}",
                headers={"Content-Type": "application/json"},
                json=payload,
                timeout=(6, 20),
            )
            if r.status_code == 200:
                parts = r.json()["candidates"][0]["content"]["parts"]
                txt = (
                    "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
                    or "".join(p.get("text", "") for p in parts).strip()
                )
                if txt:
                    return txt
        except Exception:
            continue
    return "⚠️ Le conseiller est temporairement indisponible. Réessaie dans quelques secondes."


def _submit_advisor_text():
    q = str(st.session_state.get("_adv_input_txt") or "").strip()
    if q:
        st.session_state["_adv_pending_q"] = q
        st.session_state["_adv_input_txt"] = ""


def render_advisor_banner(ud: dict, cap_actuel: float, active_tab: str, fr: bool):
    if not isinstance(ud, dict):
        return

    st.markdown(
        "<style>[data-testid='InputInstructions'] { display: none !important; }</style>",
        unsafe_allow_html=True,
    )

    lbl_exp = "🤖 Conseiller IA SmartStake • Aide & Audit" if fr else "🤖 SmartStake AI Advisor • Live Audit"
    with st.expander(lbl_exp, expanded=False):
        c1, c2, c3 = st.columns(3)
        q_panier = "Audite mon panier actuel : les paris sont-ils rentables (Edge ≥ 5%) et cohérents avec ma bankroll ?"
        q_moteurs = "Analyse mes moteurs IA et mon CLV : quel moteur privilégier et faut-il recalibrer un modèle ?"
        q_capital = "Quelle mise maximale me conseilles-tu pour mon prochain pari selon mon capital actuel et mon risque ?"

        clicked_q = ""
        if c1.button("🔍 Panier" if fr else "🔍 Slip", key="adv_btn_panier", use_container_width=True):
            clicked_q = q_panier
        if c2.button("📊 Moteurs" if fr else "📊 Engines", key="adv_btn_mot", use_container_width=True):
            clicked_q = q_moteurs
        if c3.button("🛡️ Mises" if fr else "🛡️ Stakes", key="adv_btn_cap", use_container_width=True):
            clicked_q = q_capital

        st.text_input(
            "Question" if fr else "Question",
            key="_adv_input_txt",
            placeholder="Pose ta question ici..." if fr else "Ask your question here...",
            label_visibility="collapsed",
            on_change=_submit_advisor_text,
        )
        st.button(
            "💬 Demander au Conseiller" if fr else "💬 Ask Advisor",
            key="adv_btn_send",
            type="primary",
            use_container_width=True,
            on_click=_submit_advisor_text,
        )

        pending_q = st.session_state.pop("_adv_pending_q", "")
        final_q = clicked_q or pending_q
        if final_q:
            with st.spinner("🧠 Analyse de tes données..." if fr else "🧠 Analyzing your data..."):
                ctx_txt = build_advisor_context(ud, cap_actuel, active_tab, fr)
                ans = _ask_gemini_advisor(final_q, ctx_txt, fr)
                st.session_state["_advisor_last_q"] = final_q
                st.session_state["_advisor_last_a"] = ans
                st.session_state["_adv_just_answered"] = True

        if st.session_state.get("_advisor_last_a"):
            if st.session_state.pop("_adv_just_answered", False):
                _blur_mobile_keyboard()
            st.caption(f"**Q :** {st.session_state.get('_advisor_last_q', '')}")
            st.markdown(_render_advisor_html_box(st.session_state["_advisor_last_a"]), unsafe_allow_html=True)
