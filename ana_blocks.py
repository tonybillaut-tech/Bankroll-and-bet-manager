import math, re
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from i18n import get_lang
from onglets.panier_actions import dd_factor
from sizing import calc_weighted_kelly

def _resolve_uid(fresh: dict, fallback: str = "") -> str:
    if fallback and fallback in fresh and fallback != "_v4_meta":
        return fallback
    vu = {k.lower(): k for k in fresh if k != "_v4_meta"}
    for val in st.session_state.values():
        if isinstance(val, str):
            s = val.strip().lower()
            if s in vu:
                return vu[s]
            if f"user_{s}" in vu:
                return vu[f"user_{s}"]
    if len(vu) == 1:
        return next(iter(vu.values()))
    return fallback

def _norm_match(m: str) -> str:
    return re.sub(r"\s*\([^)]*\)\s*$", "", str(m or "")).strip().lower()

def _sync_clv_on_plist(plist: list, entry: dict) -> bool:
    m_new = _norm_match(entry.get("Match", ""))
    pr_new = str(entry.get("Pronostic", "")).strip().lower()
    c_new = float(entry.get("Cote") or 0.0)
    if not m_new or not pr_new or c_new <= 1.0:
        return False

    updated = False
    for p in plist:
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        if any(k in st_p for k in ("✅", "❌", "Gagné", "Perdu", "Remboursé", "Annulé")):
            continue
        if _norm_match(p.get("Match", "")) == m_new and str(p.get("Pronostic", "")).strip().lower() == pr_new:
            c_taken = float(p.get("Cote_init") or p.get("Cote") or c_new)
            p["Cote_init"] = round(c_taken, 2)
            p["Cote_close"] = round(c_new, 2)
            p["clv_percent"] = round(((c_taken / c_new) - 1.0) * 100.0, 2)
            if "Panier" in st_p or "🛒" in st_p:
                p["Cote"] = round(c_new, 2)
                for k in ("Cotes3", "Proba", "Edge", "HorsCadre", "CupCfg"):
                    if k in entry:
                        p[k] = entry[k]
                if float(entry.get("Mise (€)") or 0) > 0:
                    p["Mise (€)"] = entry["Mise (€)"]
                if entry.get("Statut") == "⏳ En cours":
                    p["Statut"] = "⏳ En cours"
            updated = True
    return updated

def _do_add_bet(db, user, u, entry, msg, stake_key: str = ""):
    fr = (get_lang() == "fr")
    entry = dict(entry)
    if stake_key and stake_key in st.session_state:
        try:
            live_m = round(float(st.session_state[stake_key]), 2)
            if live_m > 0:
                entry["Mise (€)"] = live_m
        except Exception:
            pass
    c_val = round(float(entry.get("Cote") or 0.0), 2)
    if c_val > 1.0:
        entry.setdefault("Cote_init", c_val)
        entry["Cote_close"] = c_val
        entry["clv_percent"] = round(((float(entry["Cote_init"]) / c_val) - 1.0) * 100.0, 2)

    fresh = load_db()
    if not isinstance(fresh, dict) or not fresh:
        fresh = db if isinstance(db, dict) else {}

    uid = _resolve_uid(fresh, user)
    if not uid:
        for k in ("user_id", "user", "username", "pseudo", "login", "current_user"):
            val = st.session_state.get(k)
            if isinstance(val, str) and val.strip():
                uid = val.strip()
                break

    if not uid:
        st.session_state["flash_msg"] = "⚠️ Utilisateur non identifié : impossible d'enregistrer le pari."
        return

    target = fresh[uid] if (uid and isinstance(fresh.get(uid), dict)) else (u if isinstance(u, dict) else {})
    plist = target.setdefault("paris", [])

    if _sync_clv_on_plist(plist, entry):
        c_init_ref = next((p["Cote_init"] for p in plist if _norm_match(p.get("Match", "")) == _norm_match(entry.get("Match", "")) and str(p.get("Pronostic", "")).strip().lower() == str(entry.get("Pronostic", "")).strip().lower()), c_val)
        clv_val = round(((float(c_init_ref) / max(1.01, c_val)) - 1.0) * 100.0, 1)
        msg = (
            f"📈 Évolution de cote mise à jour : {c_init_ref:.2f} → {c_val:.2f} ({clv_val:+.1f}%)"
            if fr else
            f"📈 CLV updated: {c_init_ref:.2f} → {c_val:.2f} ({clv_val:+.1f}%)"
        )
    else:
        plist.append(entry)

    if save_db({uid: target}):
        st.session_state["flash_msg"] = msg
    else:
        db_err = st.session_state.pop("last_db_err", "") or "erreur inconnue"
        st.session_state["flash_msg"] = f"⚠️ Échec sauvegarde ({db_err})"

def _calc_manual_rec(cap: float, cote_m: float, u: dict, fr: bool, pr_m: float = 0.0):
    r_pct = float(st.session_state.get("risque_max", (u or {}).get("risque_max") or 5.0))
    dd_m = dd_factor(u or {})
    if float(pr_m) <= 0.0:
        return 0.0, 0.0, ("⚠️ **Probabilité absente — pari humain hors cadre**" if fr else "⚠️ **Missing proba — out-of-framework bet**")

    c_th = 100.0 / float(pr_m)
    edge = ((float(cote_m) / c_th) - 1.0) * 100.0
    rec, mkt_ratio, eff = calc_weighted_kelly(cap, r_pct, dd_m, pr_m, c_th, cote_m, edge, False)
    dd_txt = " • 🛡️ -50%" if dd_m < 1.0 else ""
    al_txt = f" • Align. {mkt_ratio*100:.0f}%" if mkt_ratio < 0.995 else ""
    if rec <= 0.0:
        tag = (
            f"🟡 **Mise conseillée : 0.00 €** (avantage **{edge:+.1f}%**{dd_txt}) — toute mise passe en **Hors cadre**"
            if fr
            else f"🟡 **Weighted Kelly: €0.00** (edge **{edge:+.1f}%**{dd_txt}) — any stake is tagged **Out-of-framework**"
        )
    else:
        half_txt = (" • ½ mise" if fr else " • ½ Kelly") if eff < 1.0 else ""
        tag = (
            f"💡 **Mise conseillée ({r_pct:.1f}%{dd_txt}{al_txt}{half_txt}) : {rec:.2f} €**"
            if fr
            else f"💡 **Weighted Kelly ({r_pct:.1f}%{dd_txt}{al_txt}{half_txt}): €{rec:.2f}**"
        )
    return rec, edge, tag

def manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, code_fd, kickoff="", probs=(0.0, 0.0, 0.0), cup_cfg=None):
    fr = (get_lang() == "fr")
    match_lbl = f"{eq1} vs {eq2} ({kickoff})" if kickoff else f"{eq1} vs {eq2}"
    max_cap = max(1.0, float(cap or 20.0))
    with st.expander("👤 Pari humain simple (panier ou validation)" if fr else "👤 Manual single bet (slip or confirm)", expanded=False):
        opts = {
            f"1 • {eq1} @{float(c1_b):.2f}": (f"Victoire {eq1} (1)", f"{eq1} Win (1)", float(c1_b), float(probs[0])),
            f"N • {'Nul' if fr else 'Draw'} @{float(cn_b):.2f}": ("Match Nul (N)", "Draw (X)", float(cn_b), float(probs[1])),
            f"2 • {eq2} @{float(c2_b):.2f}": (f"Victoire {eq2} (2)", f"{eq2} Win (2)", float(c2_b), float(probs[2])),
        }
        ch = st.selectbox("Choix" if fr else "Selection", list(opts.keys()), key=f"m_ch_{code_fd}_{eq1}_{eq2}")
        lbl_db, lbl_ui, cote_m, pr_m = opts[ch]
        rec_mise, edge_m, rec_tag = _calc_manual_rec(max_cap, cote_m, u, fr, pr_m)
        st.caption(rec_tag)

        safe_rec = round(max(0.0, min(max_cap, float(rec_mise))), 2)
        sk_key = f"m_v_{code_fd}_{eq1}_{eq2}"
        last_ch_key = f"_m_last_ch_{code_fd}_{eq1}_{eq2}"
        if st.session_state.get(last_ch_key) != ch or sk_key not in st.session_state:
            st.session_state[last_ch_key] = ch
            st.session_state[sk_key] = safe_rec
        else:
            st.session_state[sk_key] = round(max(0.0, min(max_cap, float(st.session_state[sk_key]))), 2)

        m_val = st.number_input("Mise (€)" if fr else "Stake (€)", min_value=0.0, max_value=max_cap, step=0.05, key=sk_key)
        disp = lbl_db if fr else lbl_ui
        b1, b2 = st.columns(2)
        extra = {"CupCfg": cup_cfg} if isinstance(cup_cfg, dict) else {}
        base = {
            "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "Kickoff": kickoff,
            "Code": code_fd,
            "Moteur": "👤 Humain",
            "Sources": ["humain"],
            "HorsCadre": rec_mise <= 0.0,
            "Match": match_lbl,
            "Pronostic": lbl_db,
            "Cote": round(cote_m, 2),
            "Cote_init": round(cote_m, 2),
            "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)],
            "Proba": round(pr_m, 1),
            "Edge": round(edge_m, 1),
            "Mise (€)": round(float(m_val), 2),
            **extra,
        }
        e_pan = {**base, "Statut": "🛒 Panier"}
        e_val = {**base, "Statut": "⏳ En cours"}
        b1.button("🛒 Panier" if fr else "🛒 Bet Slip", key=f"m_br_{code_fd}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_pan, f"🛒 Ajouté au panier : {disp} @ {cote_m:.2f}" if fr else f"🛒 Added to slip: {disp} @ {cote_m:.2f}", sk_key))
        b2.button(f"📥 {'Valider' if fr else 'Bet'} ({m_val:.2f} €)", key=f"m_ok_{code_fd}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_val, f"✅ Pari humain validé : {disp} @ {cote_m:.2f}" if fr else f"✅ Manual bet placed: {disp} @ {cote_m:.2f}", sk_key))

def score_exact_box(l1: float, l2: float, cap: float, r_pct: float, dd_m: float, fr: bool):
    gs = sorted([((math.exp(-l1)*(l1**g1)/math.factorial(g1))*(math.exp(-l2)*(l2**g2)/math.factorial(g2))*100.0, f"{g1}-{g2}") for g1 in range(5) for g2 in range(5)], reverse=True)
    top_p, top_s = next(iter(gs))
    with st.expander(f"🎯 Score Exact : {top_s} ({top_p:.1f}%) • Buts : {l1:.2f} - {l2:.2f}" if fr else f"🎯 Correct Score: {top_s} ({top_p:.1f}%) • Exp. Goals: {l1:.2f} - {l2:.2f}", expanded=True):
        for prob, sc in gs[:3]: st.write(f"• **{sc}** : **{prob:.1f}%** *({'Mise' if fr else 'Stake'} : {round(min(cap*0.025, cap*r_pct/250.0)*dd_m, 2):.2f} €)*")
        st.caption(f"🛡️ Risque max : **{r_pct:.1f} %**" if fr else f"🛡️ Max risk: **{r_pct:.1f}%**")

