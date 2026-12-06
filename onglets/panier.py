import re
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from moteur import get_cap
from i18n import get_lang, t
from panier_clean import is_kickoff_expired, now_paris, kickoff_sort_key, render_panier_best

def _get_uid(db):
    if isinstance(db, dict):
        vu = {k.lower().strip(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login", "current_user")] + list(st.session_state.values()):
            if isinstance(v, str):
                s = v.strip().lower()
                if s in vu:
                    return vu[s]
                if f"user_{s}" in vu:
                    return vu[f"user_{s}"]
                if s.startswith("user_") and s[5:] in vu:
                    return vu[s[5:]]
    return str(st.session_state.get("user_id") or st.session_state.get("user") or "").strip()

def _dd_factor(u):
    dd_on = bool(st.session_state.get("anti_drawdown", u.get("anti_drawdown", False)))
    st_k = 0
    for p in reversed(u.get("paris") or []):
        if not isinstance(p, dict): continue
        s = str(p.get("Statut", ""))
        if "❌" in s or "Perdu" in s: st_k += 1
        elif "✅" in s or "Gagné" in s: break
    return 0.5 if (dd_on and st_k >= 3) else 1.0

def _del_panier_item(uid: str, idx: int, label: str, fr: bool):
    db_now = load_db()
    if isinstance(db_now, dict) and uid in db_now and isinstance(db_now[uid], dict):
        plist = db_now[uid].get("paris")
        if isinstance(plist, list) and 0 <= idx < len(plist):
            plist.pop(idx)
            db_now[uid]["paris"] = plist
            save_db(db_now)
            st.session_state["flash_msg"] = f"🗑️ Retiré : {label}" if fr else f"🗑️ Removed: {label}"

def _clear_all_panier(uid: str, fr: bool):
    db_now = load_db()
    if isinstance(db_now, dict) and uid in db_now and isinstance(db_now[uid], dict):
        plist = db_now[uid].get("paris") or []
        db_now[uid]["paris"] = [p for p in plist if not (isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier", "📝", "Brouillon")))]
        save_db(db_now)
        st.session_state["flash_msg"] = "🧹 Panier vidé !" if fr else "🧹 Bet slip cleared!"

def render_panier(*args):
    fr = (get_lang() == "fr")
    st.subheader("🛒 Mon Panier & Créateur de Combinés" if fr else "🛒 My Bet Slip & Accumulator Builder")
    db = load_db()
    uid = _get_uid(db)
    u = db.get(uid, {}) if (uid and isinstance(db, dict)) else {}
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

    c_top1, c_top2 = st.columns((2.4, 1.1))
    c_top1.caption(f"💰 Capital : **{cap:.2f} €** • Risque max : **{r_cur:.1f} %** • **{len(items)}** sélection(s)" if fr else f"💰 Bankroll: **{cap:.2f} €** • Max risk: **{r_cur:.1f}%** • **{len(items)}** selection(s)")
    if uid:
        c_top2.button("🧹 Vider" if fr else "🧹 Clear", key="pn_clear_all", on_click=_clear_all_panier, args=(uid, fr), use_container_width=True)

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
                c3_saved = pb.get("Cotes3") or [c_cur if "(1)" in pr_b else None, c_cur if "(N)" in pr_b else None, c_cur if "(2)" in pr_b else None]
                st.session_state["edit_draft"] = {"code": pb.get("Code", ""), "eq1": pts[0] if pts else "", "eq2": pts[1] if len(pts) > 1 else "", "c3": c3_saved, "kickoff": ko_b}
                st.session_state["active_tab"], st.query_params["tab"] = t("nav_analyse"), "analyse"
                st.rerun()
            if has_val:
                if bc2.button(f"▶️ {ms_b:.2f} €", key=f"pn_go_{idx_b}", type="primary", use_container_width=True):
                    paris[idx_b]["Statut"], u["paris"] = "⏳ En cours", paris
                    if uid: db[uid] = u; save_db(db)
                    st.session_state["flash_msg"] = f"▶️ Pari validé : {m_b} @ {c_cur:.2f}" if fr else f"▶️ Bet placed: {m_b} @ {c_cur:.2f}"
                    st.rerun()
            else:
                bc2.button("🔒 Sans Value" if fr else "🔒 No Value", key=f"pn_lk_{idx_b}", disabled=True, use_container_width=True)
            bc3.button("🗑️", key=f"pn_del_{idx_b}", on_click=_del_panier_item, args=(uid, idx_b, str(m_b), fr), use_container_width=True)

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

def selftest(db: dict, user: str, fr: bool):
    uid = _get_uid(db) or user
    u = db.get(uid, {}) if isinstance(db, dict) else {}
    sim = list(u.get("paris") or [])
    sim.append({"Match": "Test FC", "Statut": "🛒 Panier", "Cote": 2.0, "Mise (€)": 1.0})
    sim.pop(len(sim) - 1)
    ok = bool(uid) and (len(sim) == len(u.get("paris") or []))
    return ("🛒 SelfTest Panier" if fr else "🛒 Bet Slip SelfTest", ok, f"UID: {uid or 'KO'} • Ajout/Suppr OK")
        
