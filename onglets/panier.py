import re
import streamlit as st
from datetime import datetime, timedelta
from database import load_db, save_db
from moteur import get_cap
from i18n import get_lang, t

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

def _is_kickoff_expired(pb: dict, now: datetime) -> bool:
    ko = str(pb.get("Kickoff") or "").strip()
    if not ko:
        m_par = re.search(r"\(([^)]*\d{1,2}[:h]\d{2}[^)]*)\)$", str(pb.get("Match", "")))
        if m_par:
            ko = m_par.group(1).strip()
    if not ko:
        return False

    ref_dt = now
    raw_added = str(pb.get("Date") or "").strip()
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            ref_dt = datetime.strptime(raw_added[:len(fmt) + 2].strip(), fmt)
            break
        except Exception:
            pass

    ko_clean = ko.lower().replace("h", ":")
    m_time = re.search(r"(\d{1,2}):(\d{2})", ko_clean)
    hh, mm = (int(m_time.group(1)), int(m_time.group(2))) if m_time else (23, 59)
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return False

    m_date = re.search(r"(\d{1,2})[/\-.](\d{1,2})(?:[/\-.](\d{2,4}))?", ko_clean)
    if m_date:
        day, month = int(m_date.group(1)), int(m_date.group(2))
        yr_raw = m_date.group(3)
        year = (2000 + int(yr_raw)) if (yr_raw and len(yr_raw) == 2) else (int(yr_raw) if yr_raw else ref_dt.year)
        try:
            ko_dt = datetime(year, month, day, hh, mm)
            if not yr_raw and (ko_dt - ref_dt).days < -180:
                ko_dt = datetime(year + 1, month, day, hh, mm)
            return now > ko_dt
        except Exception:
            return False

    if any(w in ko_clean for w in ("demain", "tomorrow", "manana")):
        base_d = (ref_dt + timedelta(days=1)).date()
        return now > datetime(base_d.year, base_d.month, base_d.day, hh, mm)

    if m_time:
        base_d = ref_dt.date()
        return now > datetime(base_d.year, base_d.month, base_d.day, hh, mm)

    return False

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

    now = datetime.now()
    kept_paris, expired_names = [], []
    for p in paris:
        if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier", "📝", "Brouillon")) and _is_kickoff_expired(p, now):
            expired_names.append(str(p.get("Match", "Match")))
        else:
            kept_paris.append(p)

    if expired_names:
        paris = kept_paris
        u["paris"] = paris
        if uid:
            db[uid] = u
            save_db(db)
        st.info(
            f"🧹 **{len(expired_names)} match(s) expiré(s) retiré(s) automatiquement du panier :** {', '.join(expired_names)}"
            if fr else
            f"🧹 **{len(expired_names)} expired match(es) automatically removed from slip:** {', '.join(expired_names)}"
        )

    items = [(i, p) for i, p in enumerate(paris) if any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier", "📝", "Brouillon"))]
    if not items:
        st.info(
            "🛒 **Ton panier est vide.**\n\nAnalyse un match dans **`⚽ Analyse`** puis clique sur **`🛒 Ajouter au panier`** pour le suivre ici ou le combiner avec d'autres sélections."
            if fr else
            "🛒 **Your bet slip is empty.**\n\nAnalyze a match in **`⚽ Analysis`** then click **`🛒 Add to slip`** to track it here or combine it into an accumulator."
        )
        return

    st.caption(
        f"💰 Capital disponible : **{cap:.2f} €** • Risque max : **{r_cur:.1f} %** • **{len(items)}** sélection(s) dans le panier"
        if fr else
        f"💰 Available bankroll: **{cap:.2f} €** • Max risk: **{r_cur:.1f}%** • **{len(items)}** selection(s) in slip"
    )
    sel_cb = []

    for idx_b, pb in items:
        m_b, pr_b = pb.get("Match", "Match"), pb.get("Pronostic") or ""
        c_init, ms_b = float(pb.get("Cote_init", pb.get("Cote", 1.0)) or 1.0), float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
        c_cur = float(pb.get("Cote", c_init) or c_init)
        is_h = "Humain" in str(pb.get("Moteur", ""))
        has_val = is_h or ms_b > 0.0

        with st.container(border=True):
            if fr:
                badge = "👤 Humain" if is_h else f"{pb.get('Moteur', '🤖 IA')} • {'💎 Value' if has_val else '⏳ En attente de Value'}"
                st.markdown(f"**{m_b}** `{badge}`\n\n👉 `{pr_b}` • Cote : {c_init:.2f} → **{c_cur:.2f}** (`{c_cur - c_init:+.2f}`) • Mise : **{ms_b:.2f} €**")
            else:
                badge = "👤 Manual" if is_h else f"{pb.get('Moteur', '🤖 AI')} • {'💎 Value' if has_val else '⏳ Waiting for Value'}"
                st.markdown(f"**{m_b}** `{badge}`\n\n👉 `{pr_b}` • Odds: {c_init:.2f} → **{c_cur:.2f}** (`{c_cur - c_init:+.2f}`) • Stake: **{ms_b:.2f} €**")

            if len(items) >= 2 and st.toggle("🎫 Inclure dans le ticket combiné" if fr else "🎫 Include in accumulator slip", key=f"pn_tgl_{idx_b}"):
                sel_cb.append((idx_b, pb, c_cur, has_val))
            bc1, bc2, bc3 = st.columns((1.6, 1.6, 0.8))
            if bc1.button("✏️ Rouvrir" if fr else "✏️ Reopen", key=f"pn_ed_{idx_b}", use_container_width=True):
                clean_m = re.sub(r"\s*\([^)]*\)\s*$", "", m_b).strip()
                pts = clean_m.split(" vs ", 1)
                st.session_state["edit_draft"] = {"code": pb.get("Code", ""), "eq1": pts[0] if pts else "", "eq2": pts[1] if len(pts) > 1 else "", "c3": pb.get("Cotes3")}
                st.session_state["active_tab"], st.query_params["tab"] = t("nav_analyse"), "analyse"; st.rerun()
            if has_val:
                if bc2.button(f"▶️ {ms_b:.2f} €", key=f"pn_go_{idx_b}", type="primary", use_container_width=True):
                    paris[idx_b]["Statut"], u["paris"] = "⏳ En cours", paris
                    if uid: db[uid] = u; save_db(db)
                    st.session_state["flash_msg"] = f"▶️ Pari validé : {m_b} @ {c_cur:.2f}" if fr else f"▶️ Bet placed: {m_b} @ {c_cur:.2f}"; st.rerun()
            else:
                bc2.button("🔒 Sans Value" if fr else "🔒 No Value", key=f"pn_lk_{idx_b}", disabled=True, use_container_width=True)
            if bc3.button("🗑️", key=f"pn_del_{idx_b}", use_container_width=True):
                paris.pop(idx_b); u["paris"] = paris
                if uid: db[uid] = u; save_db(db)
                st.session_state["flash_msg"] = f"🗑️ Retiré du panier : {m_b}" if fr else f"🗑️ Removed from slip: {m_b}"; st.rerun()

    if len(sel_cb) >= 2:
        st.divider()
        c_tot = round(eval("*".join(str(x[2]) for x in sel_cb)), 2)
        no_val = [x[1].get("Match", "Match") for x in sel_cb if not x[3]]
        st.markdown(
            f"### 🎫 Ticket Combiné ({len(sel_cb)} sélections) • Cote totale : **{c_tot:.2f}**"
            if fr else
            f"### 🎫 Accumulator Slip ({len(sel_cb)} selections) • Total odds: **{c_tot:.2f}**"
        )
        if no_val:
            st.warning(
                f"🛡️ **Validation combinée IA bloquée** : **{', '.join(no_val)}** n'a pas encore de **Value Bet favorable** (écart ≥ +5 % requis).\n\n👉 Clique sur **✏️ Rouvrir** pour actualiser les cotes si elles ont monté, ou saisis le pronostic en mode **👤 Humain**."
                if fr else
                f"🛡️ **AI combo placement locked**: **{', '.join(no_val)}** does not have a **positive Value Bet** yet (≥ +5% edge required).\n\n👉 Click **✏️ Reopen** to update odds if they moved up, or enter the selection in **👤 Manual** mode."
            )
        else:
            k_cb = min(max(0.50, round(cap * (r_cur / 350.0) * dd_m, 2)), max(0.50, float(cap)))
            m_cb = st.number_input("Mise Combiné (€)" if fr else "Accumulator Stake (€)", 0.50, max(1.0, float(cap)), k_cb, step=0.50, key="pn_cb_mise")
            btn_lbl = (
                f"📥 Valider ce Combiné ({m_cb:.2f} € → Gain {round(m_cb * c_tot, 2):.2f} €)"
                if fr else
                f"📥 Place Accumulator ({m_cb:.2f} € → Payout {round(m_cb * c_tot, 2):.2f} €)"
            )
            if st.button(btn_lbl, key="pn_cb_go", type="primary", use_container_width=True):
                is_h_all = all("Humain" in str(x[1].get("Moteur", "")) for x in sel_cb)
                paris.append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": sel_cb[0][1].get("Code", "CUP"), "Moteur": "👤 Humain" if is_h_all else "🎫 Combiné", "Match": " + ".join(x[1].get("Match", "") for x in sel_cb), "Pronostic": " | ".join(x[1].get("Pronostic", "") for x in sel_cb), "Cote": c_tot, "Mise (€)": round(float(m_cb), 2), "Statut": "⏳ En cours"})
                for idx_del in sorted([x[0] for x in sel_cb], reverse=True): paris.pop(idx_del)
                u["paris"] = paris
                if uid: db[uid] = u; save_db(db)
                st.session_state["flash_msg"] = (
                
