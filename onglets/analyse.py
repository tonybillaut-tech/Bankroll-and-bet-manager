import streamlit as st
import pandas as pd
import math
from datetime import datetime, timedelta, timezone
from database import load_db, save_db
from moteur import CHAMPIONNATS, fetch_matches, get_cap, calc_v2, calc_v3_dixon_coles, calc_v4_meta, calc_v5_darwin, get_v4_params
from quant import predict_v6_quant
from apex import predict_v7_apex
from scanner import BOOKMAKERS, fetch_upcoming_odds, scan_europe

_JOURS_FR = ("Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim")

def _pick(titre, opts, key, idx=0):
    if key not in st.session_state or st.session_state[key] not in opts:
        st.session_state[key] = opts[min(idx, len(opts) - 1)]
    st.caption(titre)
    with st.popover(f"{st.session_state[key]} ▾", use_container_width=True):
        c = st.radio(titre, opts, index=opts.index(st.session_state[key]), key=f"r_{key}", label_visibility="collapsed")
        if c != st.session_state[key]:
            st.session_state[key] = c
            st.rerun()
    return st.session_state[key]

def _eval(algo, df, eq1, eq2, c1, cn, c2, dg, qc, ac, v4c):
    if "V7" in algo:
        ax = predict_v7_apex(df, eq1, eq2, darwin_genes=dg, quant_params=qc, apex_params=ac)
        if ax:
            wd, cs = int(round(ax["w_d"] * 100)), int(round(ax["consensus"] * 100))
            return ax["p1"]*100.0, ax["pn"]*100.0, ax["p2"]*100.0, ax["lam_h"], ax["lam_a"], f"👑 Apex • Fusion : {wd}% 🦖 / {100-wd}% ⚛️ • Consensus : {cs}%"
    elif "V6" in algo:
        qr = predict_v6_quant(df, eq1, eq2, c1=c1, cn=cn, c2=c2, cloud_params=qc)
        if qr:
            rd = qr.get("rest_days")
            inf = f"⚛️ Quant • Repos : {eq1} ({rd}j) vs {eq2} ({rd}j)" if rd and all(rd) else ""
            return qr["p1"]*100.0, qr["pn"]*100.0, qr["p2"]*100.0, qr["lam_h"], qr["lam_a"], inf
    if "V4" in algo:
        return (*calc_v4_meta(df, eq1, eq2, C_val=v4c.get("C", 0.5), alpha=v4c.get("alpha", 0.8)), "")
    if "V3" in algo:
        return (*calc_v3_dixon_coles(df, eq1, eq2), "")
    if "V2" in algo:
        return (*calc_v2(df, eq1, eq2), "")
    return (*calc_v5_darwin(df, eq1, eq2, cloud_genome=dg), "")

def _add_combo(match_s, lbl_s, cote_s, prob_s, code_s):
    legs = st.session_state.setdefault("combo_legs", [])
    legs[:] = [x for x in legs if x["match"] != match_s]
    if len(legs) < 4:
        legs.append({"match": match_s, "lbl": lbl_s, "cote": round(float(cote_s), 2), "prob": float(prob_s), "code": code_s})
        st.toast(f"🎫 Ajouté au Combiné ({len(legs)}/4)")

def render_analyse(*args):
    db = load_db()
    user, is_pro_f, cap_arg = "", False, None
    if isinstance(db, dict):
        vu = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in vu:
                user = vu[v.strip().lower()]
                break
    for a in args:
        if a is True or (isinstance(a, dict) and a.get("is_pro")):
            is_pro_f = True
        elif isinstance(a, (int, float)) and not isinstance(a, bool):
            cap_arg = float(a)
    u = db.get(user, {}) if user else {}
    cap = cap_arg if cap_arg is not None else get_cap(u)
    is_pro, essai = bool(is_pro_f or u.get("is_pro", False)), int(u.get("essai", 0))

    st.subheader("⚽ Analyse Prédictive & Value Bets")
    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 10
    ligue = _pick("🏟️ Compétition", (["📂 Ligue Perso (CSV)"] if has_c else []) + list(CHAMPIONNATS.keys()), "a_lig")
    if ligue.startswith("📂"):
        df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), ""
    else:
        fd = CHAMPIONNATS.get(ligue)
        code_fd = next(iter(fd)) if isinstance(fd, (tuple, list)) else str(fd)
        v4c = get_v4_params(db, fd)
        with st.spinner("Chargement des matchs..."):
            df, err = fetch_matches(fd)
        if df.empty:
            st.error(f"⚠️ Flux indisponible ({err}).")
            return
        st.caption(f"✅ **{len(df)} matchs**{' • 🦖 Darwin' if v4c.get('darwin_genes') else ''}{' • ⚛️ Quant' if v4c.get('quant_params') else ''}{' • 👑 Apex' if v4c.get('apex_params') else ''}")

    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))
    lv7 = "👑 V7 Apex" if is_pro else "🔒 👑 V7 Apex (VIP)"
    lv6 = "⚛️ V6 Quant" if is_pro else "🔒 ⚛️ V6 Quant (VIP)"
    moteurs = [lv7, lv6, "🦖 V5 Darwin", "🤖 V4 Méta-IA", "🧬 V3 Dixon-Coles", "⚡ V2 Classique"]
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"), (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4 Méta-IA")]
    if is_pro:
        cb.extend([(float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, lv6), (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, lv7)])
    _, best_m = max(cb)
    if st.session_state.get("_ana_last_lig") != ligue or st.session_state.get("ana_moteur") not in moteurs:
        st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = ligue, best_m
    algo = st.radio(f"Moteur (🏆 Leader sur cette ligue : {best_m})", moteurs, key="ana_moteur", horizontal=True)

    modes_a = ["📡 Mode Automatique", "✍️ Mode Manuel"] if code_fd else ["✍️ Mode Manuel"]
    if st.session_state.get("ana_mode") not in modes_a:
        st.session_state["ana_mode"] = next(iter(modes_a))
    mc1, mc2 = st.columns(len(modes_a))
    for mi, m_lbl in enumerate(modes_a):
        col_m = mc1 if mi == 0 else mc2
        if col_m.button(m_lbl, key=f"amode_{mi}", type="primary" if st.session_state["ana_mode"] == m_lbl else "secondary", use_container_width=True):
            st.session_state["ana_mode"] = m_lbl
            st.rerun()

    if st.session_state["ana_mode"] == "📡 Mode Automatique" and code_fd:
        bk_keys, day_opts = list(BOOKMAKERS.keys()), ["À venir", "Aujourd'hui", "Demain", "Date"]
        if st.session_state.get("a_bk") not in bk_keys: st.session_state["a_bk"] = next(iter(bk_keys))
        if st.session_state.get("a_day") not in day_opts: st.session_state["a_day"] = "À venir"
        bk_c, day_c = st.session_state["a_bk"], st.session_state["a_day"]
        bcols = st.columns(len(bk_keys))
        for bi, bname in enumerate(bk_keys):
            sh_b = "Tous" if bname.startswith("Tous") else ("Parions" if bname.startswith("Parions") else bname)
            if bcols[bi].button(sh_b, key=f"bk_btn_{bi}", type="primary" if bk_c == bname else "secondary", use_container_width=True):
                st.session_state["a_bk"] = bname; st.rerun()
        dcols = st.columns(len(day_opts))
        for di, dname in enumerate(day_opts):
            if dcols[di].button(dname, key=f"day_btn_{di}", type="primary" if day_c == dname else "secondary", use_container_width=True):
                st.session_state["a_day"] = dname; st.rerun()
        now_d = datetime.now(timezone.utc).date()
        target_day = str(now_d) if day_c == "Aujourd'hui" else (str(now_d + timedelta(days=1)) if day_c == "Demain" else "")
        if day_c == "Date":
            week_days = [now_d + timedelta(days=k) for k in range(2, 9)]
            if st.session_state.get("a_pick_d") not in [str(x) for x in week_days]:
                st.session_state["a_pick_d"] = str(next(iter(week_days)))
            target_day = st.session_state["a_pick_d"]
            for row_d in (week_days[:4], week_days[4:]):
                wcols = st.columns(4)
                for wi, wd_obj in enumerate(row_d):
                    wd_s = str(wd_obj)
                    if wcols[wi].button(f"{_JOURS_FR[wd_obj.weekday()]} {wd_obj.day:02d}", key=f"wk_{wd_s}", type="primary" if target_day == wd_s else "secondary", use_container_width=True):
                        st.session_state["a_pick_d"] = wd_s; st.rerun()
        sc1, sc2 = st.columns(2)
        if sc1.button("🔍 Cette ligue", key="btn_scan", use_container_width=True):
            if ("V6" in algo or "V7" in algo) and not is_pro: st.warning("🔒 Réservé aux abonnés **VIP Pro** !")
            else:
                evs, err_s = fetch_upcoming_odds(code_fd, tuple(eqs), bk_c)
                if err_s: st.warning(err_s)
                else:
                    hits, mot_s = [], " ".join(algo.split()[:2])
                    for ev in evs:
                        if target_day and not ev["date"].startswith(target_day): continue
                        t1s, tns, t2s, _, _, _ = _eval(algo, df, ev["eq1"], ev["eq2"], ev["c1"], ev["cn"], ev["c2"], dg, qc, ac, v4c)
                        ts = max(1.0, t1s + tns + t2s)
                        for ls, cts, crs, bkn in [(f"Victoire {ev['eq1']} (1)", ts/max(1.0, t1s), ev["c1"], ev.get("b1", "")), ("Match Nul (N)", ts/max(1.0, tns), ev["cn"], ev.get("bn", "")), (f"Victoire {ev['eq2']} (2)", ts/max(1.0, t2s), ev["c2"], ev.get("b2", ""))]:
                            eds = ((crs / cts) - 1.0) * 100.0
                            if eds >= 8.0 and crs >= 1.50:
                                hits.append({"lig": ligue, "flag": next(iter(ligue.split())), "code": code_fd, "mot": mot_s, "eq1": ev["eq1"], "eq2": ev["eq2"], "date": ev["date"], "lbl": ls, "cr": crs, "ct": round(cts, 2), "ed": round(eds, 1), "mise": round(min(cap, ((cap*0.05)*(crs/2.0))/max(0.1, crs-1.0)), 2), "bk": bkn, "c1": ev["c1"], "cn": ev["cn"], "c2": ev["c2"], "live": ev["live_odds"]})
                    st.session_state["scan_hits"] = {"scope": code_fd, "hits": hits}
        if sc2.button("🌍 Top 5 Europe", key="btn_scan_eu", type="primary", use_container_width=True):
            with st.spinner("Scan des 8 ligues EU..."):
                eu_h = scan_europe(db, cap, is_pro, bk_c)
    
