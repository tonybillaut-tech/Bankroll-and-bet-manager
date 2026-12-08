import re, math
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from moteur import get_cap
from i18n import get_lang, t
from onglets.panier_actions import is_p, get_uid, dd_factor, clear_all_panier

try:
    from onglets.panier_clean import is_kickoff_expired, now_paris, kickoff_sort_key, render_panier_best
except ImportError:
    from panier_clean import is_kickoff_expired, now_paris, kickoff_sort_key, render_panier_best


def _calc_combo_kelly(sel_cb, c_tot, cap, r_cur, dd_m):
    if cap <= 0 or c_tot <= 1.01:
        return 0.0, 0.0, 0.0
    p_prod = 1.0
    for _, pb, c_cur, _ in sel_cb:
        pr = float(pb.get("Proba") or 0.0)
        if pr <= 0.0:
            ed = float(pb.get("Edge") or 0.0)
            c_fair = c_cur / max(0.5, 1.0 + ed / 100.0) if ed > 0 else c_cur
            pr = 100.0 / max(1.01, c_fair)
        p_prod *= max(0.01, min(0.99, pr / 100.0))
    c_th = 1.0 / max(0.0001, p_prod)
    edge = ((c_tot / c_th) - 1.0) * 100.0
    kelly_base = min(cap, ((cap * r_cur / 100.0) * (c_tot / 2.0)) / max(0.1, c_tot - 1.0)) * dd_m
    mkt_ratio = min(1.0, float(c_th) / max(1.01, float(c_tot)))
    eff = 0.0 if edge < 5.0 else (0.5 if edge < 8.0 else 1.0)
    mise = round(kelly_base * mkt_ratio * eff, 2)
    return min(float(cap), mise), round(edge, 1), round(mkt_ratio * 100.0, 0)


def render_panier(*args):
    fr = get_lang() == "fr"
    st.subheader("🛒 Mon Panier & Créateur de Combinés" if fr else "🛒 My Bet Slip & Accumulator Builder")
    db = load_db()
    uid = get_uid(db)
    u = db.get(uid, {}) if (uid and isinstance(db, dict)) else {}
    cap = get_cap(u)
    r_cur = float(st.session_state.get("risque_max", u.get("risque_max") or 5.0))
    dd_m = dd_factor(u)
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []

    now = now_paris()
    kept, exp = [], []
    for p in paris:
        exp.append(str(p.get("Match", "Match"))) if (is_p(p) and is_kickoff_expired(p, now)) else kept.append(p)
    if exp:
        paris = kept
        u["paris"] = paris
        if uid:
            db[uid] = u
            save_db(db)
        st.info(
            f"🧹 **{len(exp)} match(s) expiré(s) retiré(s) :** {', '.join(exp)}"
            if fr
            else f"🧹 **{len(exp)} expired match(es) removed:** {', '.join(exp)}"
        )

    items = sorted([(i, p) for i, p in enumerate(paris) if is_p(p)], key=lambda x: kickoff_sort_key(x[1], x[0], now))
    if not items:
        st.info(
            "🛒 **Ton panier est vide.** Analyse un match dans **`⚽ Analyse`** puis clique sur **`🛒 Panier`**."
            if fr
            else "🛒 **Your bet slip is empty.** Analyze a match in **`⚽ Analysis`** then click **`🛒 Bet Slip`**."
        )
        return

    c1, c2 = st.columns((2.4, 1.1))
    c1.caption(
        f"💰 Capital : **{cap:.2f} €** • Risque max : **{r_cur:.1f} %** • **{len(items)}** sélection(s)"
        if fr
        else f"💰 Bankroll: **{cap:.2f} €** • Max risk: **{r_cur:.1f}%** • **{len(items)}** selection(s)"
    )
    c2.button(
        "🧹 Vider" if fr else "🧹 Clear",
        key="pn_clear_all",
        on_click=clear_all_panier,
        args=(uid, fr),
        use_container_width=True,
    )
    render_panier_best(items, fr)
    sel_cb = []

    for idx_b, pb in items:
        m_b, pr_b = pb.get("Match", "Match"), pb.get("Pronostic") or ""
        ko_b, dt_b = str(pb.get("Kickoff") or "").strip(), str(pb.get("Date") or "").strip()
        c_init = float(pb.get("Cote_init", pb.get("Cote", 1.0)) or 1.0)
        ms_b = float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
        c_cur = float(pb.get("Cote", c_init) or c_init)
        is_h = "Humain" in str(pb.get("Moteur", ""))
        has_val = is_h or ms_b > 0.0
        skey = re.sub(r"\W+", "_", f"{m_b}_{pr_b}_{ko_b}_{idx_b}")
        t_line = (
            f"🕒 **{'Coup d\'envoi' if fr else 'Kickoff'} :** `{ko_b}`"
            if ko_b
            else (f"📅 **{'Ajouté le' if fr else 'Added on'} :** `{dt_b}`" if dt_b else "")
        )

        with st.container(border=True):
            badge = (
                ("👤 Humain" if is_h else f"{pb.get('Moteur', '🤖 IA')} • {'💎 Value' if has_val else '⏳ Attente'}")
                if fr
                else ("👤 Manual" if is_h else f"{pb.get('Moteur', '🤖 AI')} • {'💎 Value' if has_val else '⏳ Waiting'}")
            )
            st.markdown(
                f"**{m_b}** `{badge}`\n\n{t_line}\n\n👉 `{pr_b}` • {c_init:.2f} → **{c_cur:.2f}** (`{c_cur - c_init:+.2f}`) • **{ms_b:.2f} €**"
            )
            if len(items) >= 2 and st.toggle("🎫 Combiné" if fr else "🎫 Accumulator", key=f"pn_tgl_{skey}"):
                sel_cb.append((idx_b, pb, c_cur, has_val))

            bc1, bc2, bc3 = st.columns((1.6, 1.6, 0.8))
            if bc1.button("✏️ Rouvrir" if fr else "✏️ Reopen", key=f"pn_ed_{skey}", use_container_width=True):
                pts = re.sub(r"\s*\([^)]*\)\s*$", "", m_b).strip().split(" vs ", 1)
                c3_saved = pb.get("Cotes3") or [
                    c_cur if "(1)" in pr_b else None,
                    c_cur if "(N)" in pr_b else None,
                    c_cur if "(2)" in pr_b else None,
                ]
                st.session_state["edit_draft"] = {
                    "code": pb.get("Code", ""),
                    "eq1": pts[0] if pts else "",
                    "eq2": pts[1] if len(pts) > 1 else "",
                    "c3": c3_saved,
                    "kickoff": ko_b,
                }
                st.session_state["active_tab"], st.query_params["tab"] = t("nav_analyse"), "analyse"
                st.rerun()

            if has_val and bc2.button(
                f"▶️ {ms_b:.2f} €", key=f"pn_go_{skey}", type="primary", use_container_width=True
            ):
                paris[idx_b]["Statut"], u["paris"] = "⏳ En cours", paris
                if uid:
                    db[uid] = u
                    save_db(db)
                st.session_state["flash_msg"] = (
                    f"▶️ Pari validé : {m_b} @ {c_cur:.2f}" if fr else f"▶️ Bet placed: {m_b} @ {c_cur:.2f}"
                )
                st.rerun()
            elif not has_val:
                bc2.button("🔒 Sans Value" if fr else "🔒 No Value", key=f"pn_lk_{skey}", disabled=True, use_container_width=True)

            if bc3.button("🗑️", key=f"pn_del_{skey}", use_container_width=True):
                if 0 <= idx_b < len(paris):
                    paris.pop(idx_b)
                    u["paris"] = paris
                    if uid:
                        db[uid] = u
                        save_db(db)
                    st.session_state["flash_msg"] = f"🗑️ Supprimé : {m_b}" if fr else f"🗑️ Removed: {m_b}"
                    st.rerun()

    if len(sel_cb) >= 2:
        st.divider()
        c_calc = round(math.prod(x[2] for x in sel_cb), 2)
        no_val = [x[1].get("Match", "Match") for x in sel_cb if not x[3]]
        st.markdown(
            f"### 🎫 Combiné ({len(sel_cb)}) • Cote théorique : **{c_calc:.2f}**"
            if fr
            else f"### 🎫 Accumulator ({len(sel_cb)}) • Theoretical odds: **{c_calc:.2f}**"
        )
        if no_val:
            st.warning(
                f"🛡️ **Bloqué** : **{', '.join(no_val)}** sans Value Bet."
                if fr
                else f"🛡️ **Locked**: **{', '.join(no_val)}** has no Value Bet."
            )
        else:
            sel_sig = "_".join(str(x[0]) for x in sel_cb) + f"_{c_calc:.2f}"
            col_c, col_m = st.columns(2)
            c_tot = col_c.number_input(
                "Cote bookmaker" if fr else "Bookmaker odds",
                min_value=1.01,
                max_value=10000.0,
                value=float(c_calc),
                step=0.01,
                key=f"pn_cb_cote_{sel_sig}",
            )
            c_tot = round(float(c_tot), 2)

            k_cb, edge_cb, align_cb = _calc_combo_kelly(sel_cb, c_tot, cap, r_cur, dd_m)
            diff_str = f" (`{c_tot - c_calc:+.2f}`)" if abs(c_tot - c_calc) >= 0.01 else ""
            st.caption(
                f"💎 Kelly pondéré : **{k_cb:.2f} €** (Edge **{edge_cb:+.1f}%** • Align. **{align_cb:.0f}%**){diff_str}"
                if fr
                else f"💎 Weighted Kelly: **{k_cb:.2f} €** (Edge **{edge_cb:+.1f}%** • Align. **{align_cb:.0f}%**){diff_str}"
            )

            cb_sig = f"{sel_sig}_{c_tot:.2f}"
            m_cb = col_m.number_input(
                "Mise conseillée (€)" if fr else "Suggested stake (€)",
                0.0,
                max(1.0, float(cap)),
                float(k_cb),
                step=0.10,
                key=f"pn_cb_mise_{cb_sig}",
            )
            if m_cb <= 0.0:
                st.button(
                    "🛑 Mise nulle (0.00 €)" if fr else "🛑 Zero stake (0.00 €)",
                    key="pn_cb_blk",
                    disabled=True,
                    use_container_width=True,
                )
            elif st.button(
                f"📥 {'Valider' if fr else 'Place'} ({m_cb:.2f} € → {round(m_cb * c_tot, 2):.2f} €)",
                key="pn_cb_go",
                type="primary",
                use_container_width=True,
            ):
                mot = "👤 Humain" if all("Humain" in str(x[1].get("Moteur", "")) for x in sel_cb) else "🎫 Combiné"
                paris.append(
                    {
                        "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
                        "Code": sel_cb[0][1].get("Code", "CUP"),
                        "Moteur": mot,
                        "Match": " + ".join(x[1].get("Match", "") for x in sel_cb),
                        "Pronostic": " | ".join(x[1].get("Pronostic", "") for x in sel_cb),
                        "Cote_init": c_calc,
                        "Cote": c_tot,
                        "Mise (€)": round(float(m_cb), 2),
                        "Statut": "⏳ En cours",
                    }
                                                    )
                    
