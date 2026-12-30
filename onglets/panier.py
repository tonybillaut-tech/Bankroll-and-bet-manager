import re
import streamlit as st
from database import load_db, save_db
from moteur import get_cap
from i18n import get_lang, t
from onglets.panier_actions import is_p, get_uid, dd_factor, clear_all_panier

try:
    from onglets.panier_clean import is_kickoff_expired, now_paris, kickoff_sort_key, render_panier_best
    from onglets.panier_combo import apply_panier_pick, render_combo_section
except ImportError:
    from panier_clean import is_kickoff_expired, now_paris, kickoff_sort_key, render_panier_best
    from panier_combo import apply_panier_pick, render_combo_section

def _save_paris(db: dict, uid: str, u: dict, paris: list):
    u["paris"] = paris
    if uid:
        db[uid] = u
        save_db(db)

def render_panier(*args):
    fr = get_lang() == "fr"
    st.subheader("🛒 Mon Panier & Créateur de Combinés" if fr else "🛒 My Bet Slip & Accumulator Builder")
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
        m_b, pr_b = pb.get("Match", "Match"), str(pb.get("Pronostic") or "").strip()
        has_pick = bool(pr_b)
        ko_b, dt_b = str(pb.get("Kickoff") or "").strip(), str(pb.get("Date") or "").strip()
        c_init = float(pb.get("Cote_init", pb.get("Cote", 0.0)) or 0.0)
        ms_b = float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
        c_cur = float(pb.get("Cote", c_init) or c_init)
        mot_raw = str(pb.get("Moteur") or ("🤖 IA" if fr else "🤖 AI")).strip()
        is_h, has_val = ("Humain" in mot_raw), (has_pick and ms_b > 0.0)
        mot_disp = "👤 Humain" if (fr and is_h) else ("👤 Manual" if is_h else mot_raw)
        skey = re.sub(r"\W+", "_", f"{m_b}_{pr_b or 'open'}_{ko_b}_{idx_b}")
        t_line = f"🕒 **{'Coup d\'envoi' if fr else 'Kickoff'} :** `{ko_b}`" if ko_b else (f"📅 **{'Ajouté le' if fr else 'Added on'} :** `{dt_b}`" if dt_b else "")

        with st.container(border=True):
            status_lbl = ("⚪ Issue ouverte" if fr else "⚪ Open outcome") if not has_pick else (("💎 Avantage" if fr else "💎 Value") if has_val else ("⏳ Attente" if fr else "⏳ Waiting"))
            badge = f"{mot_disp} • {status_lbl}"
            c3_arr = pb.get("Cotes3")
            p3_arr = pb.get("Probs3")
            has_p3 = isinstance(p3_arr, list) and len(p3_arr) == 3 and any(float(x or 0) > 0 for x in p3_arr)

            if has_pick:
                pr_val = float(pb.get("Proba", 0.0) or 0.0)
                pr_tag = f" • IA **{pr_val:.1f}%**" if pr_val > 0 else ""
                pick_line = f"👉 `{pr_b}` • {c_init:.2f} → **{c_cur:.2f}** (`{c_cur - c_init:+.2f}`){pr_tag} • **{ms_b:.2f} €**"
            else:
                if isinstance(c3_arr, list) and len(c3_arr) == 3 and all(c3_arr):
                    if has_p3:
                        c_hint = f" (1: `{c3_arr[0]:.2f}` [{float(p3_arr[0]):.0f}%] • N: `{c3_arr[1]:.2f}` [{float(p3_arr[1]):.0f}%] • 2: `{c3_arr[2]:.2f}` [{float(p3_arr[2]):.0f}%])"
                    else:
                        c_hint = f" (1: `{c3_arr[0]:.2f}` • N: `{c3_arr[1]:.2f}` • 2: `{c3_arr[2]:.2f}`)"
                else:
                    c_hint = ""
                pick_line = f"⚪ *{'Aucune issue validée' if fr else 'No outcome selected'}*{c_hint}"
            st.markdown(f"**{m_b}** `{badge}`\n\n{t_line}\n\n{pick_line}")

            if not has_pick and isinstance(c3_arr, list) and len(c3_arr) == 3 and all(c3_arr):
                st.caption(f"🧠 {'Probabilités' if fr else 'Probabilities'} • **{mot_disp}**")
                q1, qn, q2 = st.columns(3)
                for ci, (qcol, tag_o) in enumerate(zip((q1, qn, q2), ("1", "N", "2"))):
                    p_sub = f"\n{float(p3_arr[ci]):.1f}%" if has_p3 else ""
                    qlbl = f"{tag_o} ({c3_arr[ci]:.2f}){p_sub}"
                    if qcol.button(qlbl, key=f"pn_pick_{ci}_{skey}", use_container_width=True):
                        apply_panier_pick(paris[idx_b], ci, cap, r_cur, dd_m)
                        _save_paris(db, uid, u, paris)
                        st.rerun()

            if has_pick and len(items) >= 2 and st.toggle("🎫 Combiné" if fr else "🎫 Accumulator", key=f"pn_tgl_{skey}"):
                sel_cb.append((idx_b, pb, c_cur, has_val))

            bc1, bc2, bc3 = st.columns((1.6, 1.6, 0.8))
            if bc1.button("✏️ Rouvrir" if fr else "✏️ Reopen", key=f"pn_ed_{skey}", use_container_width=True):
                pts = re.sub(r"\s*\([^)]*\)\s*$", "", m_b).strip().split(" vs ", 1)
                c3_saved = c3_arr or [c_cur if "(1)" in pr_b else None, c_cur if "(N)" in pr_b else None, c_cur if "(2)" in pr_b else None]
                st.session_state["edit_draft"] = {"code": pb.get("Code", ""), "eq1": pts[0] if pts else "", "eq2": pts[1] if len(pts) > 1 else "", "c3": c3_saved, "kickoff": ko_b, "cup_cfg": pb.get("CupCfg") or ({"dnb": True} if "DNB" in pr_b else None)}
                st.session_state["active_tab"], st.query_params["tab"] = t("nav_analyse"), "analyse"
                st.rerun()
            if not has_pick:
                bc2.button("🔒 Issue ouverte" if fr else "🔒 Open pick", key=f"pn_open_{skey}", disabled=True, use_container_width=True)
            elif has_val and bc2.button(f"▶️ {ms_b:.2f} €", key=f"pn_go_{skey}", type="primary", use_container_width=True):
                paris[idx_b]["Statut"] = "⏳ En cours"
                _save_paris(db, uid, u, paris)
                st.session_state["flash_msg"] = f"▶️ Pari validé : {m_b} @ {c_cur:.2f}" if fr else f"▶️ Bet placed: {m_b} @ {c_cur:.2f}"
                st.rerun()
            elif not has_val:
                bc2.button("🔒 Sans avantage" if fr else "🔒 No Value", key=f"pn_lk_{skey}", disabled=True, use_container_width=True)
            if bc3.button("🗑️", key=f"pn_del_{skey}", use_container_width=True) and 0 <= idx_b < len(paris):
                paris.pop(idx_b)
                _save_paris(db, uid, u, paris)
                st.session_state["flash_msg"] = f"🗑️ Retiré : {m_b}" if fr else f"🗑️ Removed: {m_b}"
                st.rerun()

    if len(sel_cb) >= 2:
        render_combo_section(sel_cb, paris, db, uid, u, cap, r_cur, dd_m, fr)
