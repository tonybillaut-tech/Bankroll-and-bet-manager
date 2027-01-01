import streamlit as st
from cron_panier_alert import run_auto_panier_alerts
from database import load_db, save_db
from i18n import get_lang
from moteur import get_cap
from onglets.panier.calculs import is_kickoff_expired, kickoff_sort_key, now_paris
from onglets.panier.combo import render_combo_section
from onglets.panier.composants import render_panier_best, render_panier_card
from onglets.panier_actions import clear_all_panier, dd_factor, get_uid, is_p


def _save_paris(db: dict, uid: str, u: dict, paris: list):
    u["paris"] = paris
    st.session_state.pop("_tg_auto_checked", None)
    if uid:
        db[uid] = u
        save_db(db)


def render_panier(*args):
    fr = get_lang() == "fr"
    st.subheader("🛒 Mon Panier & Créateur de Combinés" if fr else "🛒 My Bet Slip & Accumulator Builder")

    if not st.session_state.get("_tg_auto_checked"):
        st.session_state["_tg_auto_checked"] = True
        run_auto_panier_alerts(min_edge=5.0)

    db = load_db()
    uid = get_uid(db)
    u = db.get(uid, {}) if (uid and isinstance(db, dict)) else {}
    cap, r_cur, dd_m = get_cap(u), float(st.session_state.get("risque_max", u.get("risque_max") or 5.0)), dd_factor(u)
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []

    now = now_paris()
    kept, exp = [], []
    for p in paris:
        exp.append(str(p.get("Match", "Match"))) if (is_p(p) and is_kickoff_expired(p, now)) else kept.append(p)
    if exp:
        paris = kept
        _save_paris(db, uid, u, paris)
        st.info(f"🧹 **{len(exp)} match(s) expiré(s) retiré(s) :** {', '.join(exp)}" if fr else f"🧹 **{len(exp)} expired match(es) removed:** {', '.join(exp)}")

    items = sorted([(i, p) for i, p in enumerate(paris) if is_p(p)], key=lambda x: kickoff_sort_key(x[1], x[0], now))
    if not items:
        st.info("🛒 **Ton panier est vide.** Analyse un match dans **`⚽ Analyse`** puis clique sur **`🛒 Panier`**." if fr else "🛒 **Your bet slip is empty.** Analyze a match in **`⚽ Analysis`** then click **`🛒 Bet Slip`**.")
        return

    c1, c2 = st.columns((2.4, 1.1))
    c1.caption(f"💰 Capital : **{cap:.2f} €** • Risque max : **{r_cur:.1f} %** • **{len(items)}** sélection(s)" if fr else f"💰 Bankroll: **{cap:.2f} €** • Max risk: **{r_cur:.1f}%** • **{len(items)}** selection(s)")
    c2.button("🧹 Vider" if fr else "🧹 Clear", key="pn_clear_all", on_click=clear_all_panier, args=(uid, fr), use_container_width=True)
    render_panier_best(items, fr)

    sel_cb = []
    for idx_b, pb in items:
        pick_cb = render_panier_card(idx_b, pb, paris, db, uid, u, cap, r_cur, dd_m, len(items), fr, _save_paris)
        if pick_cb:
            sel_cb.append(pick_cb)

    if len(sel_cb) >= 2:
        render_combo_section(sel_cb, paris, db, uid, u, cap, r_cur, dd_m, fr)

