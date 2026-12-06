import re
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from moteur import get_cap
from i18n import get_lang, t
from panier_clean import is_kickoff_expired, now_paris, kickoff_sort_key, render_panier_best

def _get_uid(db):
    if isinstance(db, dict):
        vu = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in vu: return vu[v.strip().lower()]
    return st.session_state.get("user_id", "")

def _dd_factor(u):
    dd_on = bool(st.session_state.get("anti_drawdown", u.get("anti_drawdown", False)))
    st_k = 0
    for p in reversed(u.get("paris") or []):
        if not isinstance(p, dict): continue
        s = str(p.get("Statut", ""))
        if "❌" in s or "Perdu" in s: st_k += 1
        elif "✅" in s or "Gagné" in s: break
    return 0.5 if (dd_on and st_k >= 3) else 1.0

def _pn_confirm(db, uid, u, paris, idx_b, msg):
    if 0 <= idx_b < len(paris):
        paris[idx_b]["Statut"] = "⏳ En cours"
        u["paris"] = paris
        if uid: db[uid] = u; save_db(db)
        st.session_state["flash_msg"] = msg

def _pn_delete(db, uid, u, paris, idx_b, msg):
    if 0 <= idx_b < len(paris):
        paris.pop(idx_b)
        u["paris"] = paris
        if uid: db[uid] = u; save_db(db)
        st.session_state["flash_msg"] = msg

def render_panier(*args):
    fr = (get_lang() == "fr")
    st.subheader("🛒 Mon Panier & Créateur de Combinés" if fr else "🛒 My Bet Slip & Accumulator Builder")
    db = load_db()
    uid = _get_uid(db)
    u = db.get(uid, {}) if uid else {}
    cap = get_cap(u)
    r_cur = float(st.session_state.get("risque_max", u.get("risque_max") or 5.0))
    dd_m = _dd_factor(u)
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []

    now = now_paris()
    kept_paris, expired_names = [], []
    for p in paris:
        if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier", "📝", "Brouillon")) and is_kickoff_expired(p, now):
            expired_names.append(str(p.get("Match", "Match")))
        else:
            kept_paris.append(p)

    if expired_names:
        paris = kept_paris
        u["paris"] = paris
        if uid:
            db[uid] = u
            save_db(db)
        st.info(f"🧹 **{len(expired_names)} match(s) expiré(s) retiré(s) :** {', '.join(expired_names)}" if fr else f"🧹 **{len(expired_names)} expired match(es) removed:** {', '.join(expired_names)}")

    items = [(i, p) for i, p in enumerate(paris) if any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier", "📝", "Brouillon"))]
    items.sort(key=lambda pair: kickoff_sort_key(pair[1], pair[0], now))
    if not items:
        st.info("🛒 **Ton panier est vide.** Analyse un match dans **`⚽ Analyse`** puis clique sur **`🛒 Panier`**." if fr else "🛒 **Your bet slip is empty.** Analyze a match in **`⚽ Analysis`** then click **`🛒 Bet Slip`**.")
        return

    st.caption(f"💰 Capital : **{cap:.2f} €** • Risque max : **{r_cur:.1f} %** • **{len(items)}** sélection(s) *(tri chrono)*" if fr else f"💰 Bankroll: **{cap:.2f} €** • Max risk: **{r_cur:.1f}%** • **{len(items)}** selection(s) *(chrono order)*")
    render_panier_best(items, fr)
    sel_cb = []

    for idx_b, pb in items:
        m_b, pr_b = pb.get("Match", "Match"), pb.get("Pronostic") or ""
        ko_b = str(pb.get("Kickoff") or "").strip()
        dt_b = str(pb.get("Date") or "").strip()
        c_init, ms_b = float(pb.get("Cote_init", pb.get("Cote", 1.0)) or 1.0), float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
        c_cur = float(pb.get("Cote", c_init) or c_init)
        is_h = "Humain" in str(pb.get("Moteur", ""))
        has_val = is_h or ms_b > 0.0
        time_line = (
            f"🕒 **{'Coup d\'envoi' if fr else 'Kickoff'} :** `{ko_b}`"
            if ko_b else
            (f"📅 **{'Ajouté le' if fr else 'Added on'} :** `{dt_b}`" if dt_b else "")
        )

        with st.container(border=True):
            badge = ("👤 Humain" if is_h else f"{pb.get('Moteur', '🤖 IA')} • {'💎 Value' if has_val else '⏳ Attente'}") if fr else ("👤 Manual" if is_h else f"{pb.get('Moteur', '🤖 AI')} • {'💎 Value' if has_val else '⏳ Waiting'}")
            st.markdown(f"**{m_b}** `{badge}`\n\n{time_line}\n\n👉 `{pr_b}` • {c_init:.2f} → **{c_cur:.2f}** (`{c_cur - c_init:+.2f}`) • **{ms_b:.2f} €**")
            if len(items) >= 2 and st.toggle("🎫 Combiné" if fr else "🎫 Accumulator", key=f"pn_tgl_{idx_b}"):
                sel_cb.append((idx_b, pb, c_cur, has_val))
            bc1, bc2, bc3 = st.columns((1.6, 1.6, 0.8))
            if bc1.button("✏️ Rouvrir" if fr else "✏️ Reopen", key=f"pn_ed_{idx_b}", use_container_width=True):
                clean_m = re.sub(r"\s*\([^)]*\)\s*$", "", m_b).strip()
                pts = clean_m.split(" vs ", 1)
                st.session_state["edit_draft"] = {"code": pb.get("Code", ""), "eq1": pts[0] if pts else "", "eq2": pts[1] if len(pts) > 1 else "", "c3": pb.get("Cotes3")}
                st.session_state["active_tab"], st.query_params["tab"] = t("nav_analyse"), "analyse"
                st.rerun()
            if has_val:
                bc2.button(f"▶️ {ms_b:.2f} €", key=f"pn_go_{idx_b}", type="primary", use_container_width=True, on_click=_pn_confirm, args=(db, uid, u, paris, idx_b, f"▶️ Pari validé : {m_b} @ {c_cur:.2f}" if fr else f"▶️ Bet placed: {m_b} @ {c_cur:.2f}"))
            else:
                bc2.button("🔒 Sans Value" if fr else "🔒 No Value", key=f"pn_lk_{idx_b}", disabled=True, use_container_width=True)
            bc3.button("🗑️", key=f"pn_del_{idx_b}", use_container_width=True, on_click=_pn_delete, args=(db, uid, u, paris, idx_b, f"🗑️ Retiré : {m_b}" if fr else f"🗑️ Removed: {m_b}"))

    if len(sel_cb) >= 2:
        st.divider()
        c_tot = round(eval("*".join(str(x[2]) for x in sel_cb)), 2)
        no_val = [x[1].get("Match", "Match") for x in sel_cb if not x[3]]
        st.markdown(f"### 🎫 Combiné ({len(sel_cb)}) • Cote : **{c_tot:.2f}**" if fr else f"### 🎫 Accumulator ({len(sel_cb)}) • Odds: **{c_tot:.2f}**")
        if no_val:
            st.warning(f"🛡️ **Bloqué** : **{', '.join(no_val)}** sans Value Bet." if fr else f"🛡️ **Locked**: **{', '.join(no_val)}** has no Value Bet.")
        else:
            k_cb = min(max(0.50, round(cap * (r_cur / 350.0) * dd_m, 2)), max(0.50, float(cap)))
            m_cb = st.number_input("Mise (€)" if fr else "Stake (€)", 0.50, max(1.0, float(cap)), k_cb, step=0.50, key="pn_cb_mise")
            if st.button(f"📥 {'Valider' if fr else 'Place'} ({m_cb:.2f} € → {round(m_cb * c_tot, 2):.2f} €)", key="pn_cb_go", type="primary", use_container_width=True):
                is_h_all = all("Humain" in str(x[1].get("Moteur", "")) for x in sel_cb)
                paris.append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": sel_cb[0][1].get("Code", "CUP"), "Moteur": "👤 Humain" if is_h_all else "🎫 Combiné", "Match": " + ".join(x[1].get("Match", "") for x in sel_cb), "Pronostic": " | ".join(x[1].get("Pronostic", "") for x in sel_cb), "Cote": c_tot, "Mise (€)": round(float(m_cb), 2), "Statut": "⏳ En cours"})
                for idx_del in sorted([x[0] for x in sel_cb], reverse=True): paris.pop(idx_del)
                u["paris"] = paris
                if uid: db[uid] = u; save_db(db)
                st.session_state["flash_msg"] = f"✅ Combiné validé ({c_tot:.2f}) !" if fr else f"✅ Accumulator placed ({c_tot:.2f})!"
                st.rerun()
            
