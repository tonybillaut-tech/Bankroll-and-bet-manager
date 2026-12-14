import streamlit as st
import pandas as pd
from database import load_db, save_db
from moteur import CHAMPIONNATS
from i18n import get_lang
from stats_perso import _source_kind

_CODE_TO_FLAG = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}
_TECH_COLS = ("Cote_init", "Cote_close", "clv_percent", "Cotes3", "Legs", "Codes", "Sources", "CupCfg", "HorsCadre")

def _resolve_uid_bk(fresh: dict, fallback: str = "") -> str:
    vu = {k.lower(): k for k in fresh if k != "_v4_meta"} if isinstance(fresh, dict) else {}
    if fallback and fallback.strip().lower() in vu:
        return vu[fallback.strip().lower()]
    for k in ("user_id", "user", "username", "pseudo", "login"):
        val = st.session_state.get(k)
        if isinstance(val, str) and val.strip().lower() in vu:
            return vu[val.strip().lower()]
    for val in st.session_state.values():
        if isinstance(val, str):
            s = val.strip().lower()
            if s in vu:
                return vu[s]
            if f"user_{s}" in vu:
                return vu[f"user_{s}"]
    if len(vu) == 1:
        return next(iter(vu.values()))
    if fallback and fallback.strip():
        return fallback.strip()
    for k in ("user_id", "user", "username", "pseudo", "login"):
        val = st.session_state.get(k)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""

def fmt_source(val, fr: bool = True) -> str:
    s = str(val or "").strip()
    if "Manuel" in s or "Humain" in s:
        return "👤 Humain" if fr else "👤 Manual"
    if not s or s in ("—", "-", "None", "nan"):
        return "🤖 IA" if fr else "🤖 AI"
    return s

def _fmt_code(val, fr: bool = True) -> str:
    s = str(val or "").strip()
    if s == "CUP":
        return "🏆 Coupe" if fr else "🏆 Cup"
    if s == "MIX":
        return "🎫 Mixte" if fr else "🎫 Mix"
    return _CODE_TO_FLAG.get(s, s)

def net_gain(row) -> float:
    st_p = str(row.get("Statut", ""))
    m = float(row.get("Mise (€)", row.get("Mise", 0.0)) or 0.0)
    c = float(row.get("Cote", 1.0) or 1.0)
    if "✅" in st_p or "Gagné" in st_p:
        return round(m * (c - 1.0), 2)
    if "❌" in st_p or "Perdu" in st_p:
        return round(-m, 2)
    return 0.0

def _find_bet_index(p_list: list, idx_hint: int, bet_obj: dict) -> int:
    if 0 <= idx_hint < len(p_list):
        cand = p_list[idx_hint]
        if isinstance(cand, dict) and cand.get("Match") == bet_obj.get("Match") and ("⏳" in str(cand.get("Statut", "")) or "cours" in str(cand.get("Statut", ""))):
            return idx_hint
    for i, cand in enumerate(p_list):
        if isinstance(cand, dict) and cand.get("Match") == bet_obj.get("Match") and str(cand.get("Kickoff", "")) == str(bet_obj.get("Kickoff", "")) and ("⏳" in str(cand.get("Statut", "")) or "cours" in str(cand.get("Statut", ""))):
            return i
    for i, cand in enumerate(p_list):
        if isinstance(cand, dict) and cand.get("Match") == bet_obj.get("Match") and ("⏳" in str(cand.get("Statut", "")) or "cours" in str(cand.get("Statut", ""))):
            return i
    return idx_hint if 0 <= idx_hint < len(p_list) else -1

def _apply_bet_action(fresh_db, uid, u_fresh, paris, idx_p, bet_obj, new_status, is_delete, msg_ok, fr):
    net_db = load_db()
    base_db = net_db if (isinstance(net_db, dict) and len(net_db) > 0) else (dict(fresh_db) if isinstance(fresh_db, dict) else {})
    real_uid = _resolve_uid_bk(base_db, uid)

    if not real_uid:
        st.session_state["flash_msg"] = "⚠️ Identifiant utilisateur introuvable pour la sauvegarde." if fr else "⚠️ User ID not found for saving."
        return

    target_u = dict(base_db.get(real_uid)) if isinstance(base_db.get(real_uid), dict) else dict(u_fresh or {})
    p_list = list(target_u.get("paris")) if isinstance(target_u.get("paris"), list) else list(paris)
    real_idx = _find_bet_index(p_list, idx_p, bet_obj)

    if real_idx != -1:
        if is_delete:
            p_list.pop(real_idx)
        else:
            updated_bet = dict(p_list[real_idx])
            updated_bet["Statut"] = new_status
            p_list[real_idx] = updated_bet

    target_u["paris"] = p_list
    base_db[real_uid] = target_u
    ok = save_db({real_uid: target_u})

    if isinstance(st.session_state.get("db"), dict):
        st.session_state["db"][real_uid] = target_u

    if not ok:
        err_d = str(st.session_state.get("last_db_err") or "Réponse Supabase invalide")
        st.session_state["flash_msg"] = f"⚠️ {'Échec sauvegarde' if fr else 'Save failed'} ({real_uid}) : {err_d}"
        return

    try:
        st.cache_data.clear()
    except Exception:
        pass
    st.session_state["flash_msg"] = msg_ok

def render_bk_table(fresh_db, uid, u_fresh, paris):
    fr = (get_lang() == "fr")
    df_p = pd.DataFrame(paris)
    df_p["_ord"] = range(len(df_p))
    df_p["_src"] = [_source_kind(p) if isinstance(p, dict) else "ia" for p in paris]
    df_p["Gain (€)"] = df_p.apply(net_gain, axis=1)
    if "Code" in df_p.columns:
        df_p["Ligue"] = df_p["Code"].map(lambda x: _fmt_code(x, fr))
        df_p = df_p.drop(columns=["Code"])
    for drop_col in _TECH_COLS:
        if drop_col in df_p.columns:
            df_p = df_p.drop(columns=[drop_col])
    if "Kickoff" in df_p.columns:
        df_p["Coup d'envoi"] = df_p["Kickoff"].fillna("").astype(str)
        df_p = df_p.drop(columns=["Kickoff"])
    if "Edge" in df_p.columns:
        df_p["Avantage (%)"] = df_p["Edge"]
        df_p = df_p.drop(columns=["Edge"])
    raw_m = df_p["Moteur"] if "Moteur" in df_p.columns else (df_p["Algo"] if "Algo" in df_p.columns else pd.Series(["—"] * len(df_p)))
    df_p["Moteur"] = raw_m.map(lambda x: fmt_source(x, fr))

    f_opts = ["📋 Tout", "🤖 IA", "👤 Humain"] if fr else ["📋 All", "🤖 AI", "👤 Manual"]
    if st.session_state.get("bk_src_flt") not in f_opts:
        st.session_state["bk_src_flt"] = f_opts[0]
    fcols = st.columns(3)
    for fi, fl in enumerate(f_opts):
        if fcols[fi].button(fl, key=f"bkf_{fi}", type="primary" if st.session_state["bk_src_flt"] == fl else "secondary", use_container_width=True):
            st.session_state["bk_src_flt"] = fl
            st.rerun()

    flt = st.session_state["bk_src_flt"]
    if flt in ("🤖 IA", "🤖 AI"):
        df_p = df_p[df_p["_src"] == "ia"]
    elif flt in ("👤 Humain", "👤 Manual"):
        df_p = df_p[df_p["_src"] == "humain"]

    sc1, sc2 = st.columns(2)
    sort_opts = (
        ["🕒 Récents", "🕰️ Anciens", "💰 Gains +", "📈 Cotes +", "📉 Cotes -", "💵 Mises +"]
        if fr else
        ["🕒 Recent", "🕰️ Oldest", "💰 Profit +", "📈 Odds +", "📉 Odds -", "💵 Stake +"]
    )
    st_opts = (
        ["Tous", "⏳ En cours", "✅ Gagnés", "❌ Perdus", "📝 Brouillons"]
        if fr else
        ["All", "⏳ Pending", "✅ Won", "❌ Lost", "📝 Drafts"]
    )
    tri = sc1.selectbox("🔽 Trier par" if fr else "🔽 Sort by", sort_opts, key="bk_sort")
    st_flt = sc2.selectbox("🎯 Statut" if fr else "🎯 Status", st_opts, key="bk_st_flt")

    if st_flt in ("⏳ En cours", "⏳ Pending"):
        df_p = df_p[df_p["Statut"].astype(str).str.contains("⏳|cours")]
    elif st_flt in ("✅ Gagnés", "✅ Won"):
        df_p = df_p[df_p["Statut"].astype(str).str.contains("✅|Gagné")]
    elif st_flt in ("❌ Perdus", "❌ Lost"):
        df_p = df_p[df_p["Statut"].astype(str).str.contains("❌|Perdu")]
    elif st_flt in ("📝 Brouillons", "📝 Drafts"):
        df_p = df_p[df_p["Statut"].astype(str).str.contains("📝|Brouillon")]

    df_p["_c_num"] = pd.to_numeric(df_p.get("Cote", 1.0), errors="coerce").fillna(1.0)
    df_p["_m_num"] = pd.to_numeric(df_p.get("Mise (€)", df_p.get("Mise", 0.0)), errors="coerce").fillna(0.0)
    sort_map = {
        sort_opts[0]: ("_ord", False),
        sort_opts[1]: ("_ord", True),
        sort_opts[2]: ("Gain (€)", False),
        sort_opts[3]: ("_c_num", False),
        sort_opts[4]: ("_c_num", True),
        sort_opts[5]: ("_m_num", False),
    }
    col_s, asc_s = sort_map.get(tri, ("_ord", False))
    df_p = df_p.sort_values(col_s, ascending=asc_s).drop(columns=["_ord", "_src", "_c_num", "_m_num"], errors="ignore")

    ordre = [c for c in ("Statut", "Ligue", "Match", "Coup d'envoi", "Pronostic", "Cote", "Avantage (%)", "Mise (€)", "Gain (€)", "Moteur", "Date") if c in df_p.columns]
    autres = [c for c in df_p.columns if c not in ordre and c != "Algo"]
    df_disp = df_p[ordre + autres].reset_index(drop=True)
    if not fr:
        df_disp = df_disp.rename(columns={
            "Statut": "Status", "Ligue": "League", "Coup d'envoi": "Kickoff", "Pronostic": "Selection",
            "Cote": "Odds", "Avantage (%)": "Edge (%)", "Mise (€)": "Stake (€)", "Gain (€)": "Profit (€)", "Moteur": "Engine",
        })
    st.dataframe(df_disp, key=f"df_bk_{flt}_{tri}_{st_flt}_{fr}", use_container_width=True, hide_index=True)

    en_cours = [(i, p) for i, p in enumerate(paris) if "⏳" in str(p.get("Statut", "")) or "cours" in str(p.get("Statut", ""))]
    if en_cours:
        exp_lbl = (
            f"✍️ Valider un pari manuellement ({len(en_cours)} en cours)"
            if fr else
            f"✍️ Settle a bet manually ({len(en_cours)} pending)"
        )
        with st.expander(exp_lbl, expanded=True):
            for idx_p, p in en_cours:
                m_lbl, pr_lbl = p.get("Match", "Match"), p.get("Pronostic") or p.get("Choix") or ""
                ko_p = str(p.get("Kickoff") or "").strip()
                ko_badge = f" • 🕒 `{ko_p}`" if (ko_p and ko_p not in m_lbl) else ""
                ct_val, ms_val = float(p.get("Cote", 1.0) or 1.0), float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
                st.markdown(f"**{m_lbl}**{ko_badge} • `{pr_lbl}` *({'Cote' if fr else 'Odds'} {ct_val:.2f} • {ms_val:.2f} €)*")
                b1, b2, b3, b4 = st.columns(4)
                btns = (
                        ((b1, "✅ Gagné", "✅ Gagné"), (b2, "❌ Perdu", "❌ Perdu"), (b3, "🔄 Remb.", "🔄 Remboursé"))
                    if fr else
                    ((b1, "✅ Won", "✅ Gagné"), (b2, "❌ Lost", "❌ Perdu"), (b3, "🔄 Void", "🔄 Remboursé"))
                )
                for btn, lbl, st_val in btns:
                    btn.button(
                        lbl,
                        key=f"st_{st_val}_{idx_p}_{m_lbl}",
                        use_container_width=True,
                        on_click=_apply_bet_action,
                        args=(fresh_db, uid, u_fresh, paris, idx_p, p, st_val, False, f"📌 {'Pari validé' if fr else 'Bet settled'}: {m_lbl} → {lbl}", fr),
                    )
                b4.button(
                    "🗑️ Suppr." if fr else "🗑️ Del.",
                    key=f"del_{idx_p}_{m_lbl}",
                    use_container_width=True,
                    on_click=_apply_bet_action,
                    args=(fresh_db, uid, u_fresh, paris, idx_p, p, "", True, f"🗑️ {'Pari supprimé' if fr else 'Bet deleted'}: {m_lbl}", fr),
                 )
    
