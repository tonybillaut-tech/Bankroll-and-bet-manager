import re
import random
import threading
import pandas as pd
import streamlit as st
from moteur import CHAMPIONNATS, fetch_matches
from bt_tournoi_bg import run_tournoi_worker, show_tournoi_res

_CODE_TO_FD = {str(next(iter(v))): v for v in CHAMPIONNATS.values() if v}

@st.fragment(run_every=1.5)
def _poll_tournoi_progress(jobs: dict):
    cur_t = jobs.get("active_tournoi")
    if isinstance(cur_t, dict) and cur_t.get("run"):
        pct = max(5, int(cur_t.get("pct", 5)))
        st.progress(pct, text=f"⏳ {cur_t.get('msg', 'Calcul en cours...')} ({pct}%)")
        if isinstance(cur_t.get("res"), dict):
            show_tournoi_res(cur_t["res"])
    else:
        st.rerun()

def _get_user_settled_bets(db: dict) -> list[dict]:
    if not isinstance(db, dict):
        return []
    vu = {k.lower(): k for k in db if k != "_v4_meta"}
    ukey = None
    for k in ("user_id", "user", "username", "pseudo", "login"):
        val = st.session_state.get(k)
        if isinstance(val, str) and val.strip().lower() in vu:
            ukey = vu[val.strip().lower()]
            break
    if not ukey and len(vu) == 1:
        ukey = next(iter(vu.values()))
    u_data = db.get(ukey, {}) if ukey else {}
    return [
        p for p in (u_data.get("paris") or [])
        if isinstance(p, dict)
        and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))
        and str(p.get("Code", "")) not in ("CUP", "MIX", "")
        and isinstance(p.get("Cotes3"), (list, tuple))
        and len(p["Cotes3"]) >= 3
    ]

def _build_bankroll_virtual_league(selected_bets: list[dict]) -> pd.DataFrame:
    rows = []
    league_cache = {}
    for p in selected_bets:
        clean = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
        if " vs " not in clean:
            continue
        eq1, eq2 = [x.strip() for x in clean.split(" vs ", 1)]
        code = str(p.get("Code", ""))
        if code not in _CODE_TO_FD:
            continue
        if code not in league_cache:
            df_l, _ = fetch_matches(_CODE_TO_FD[code])
            league_cache[code] = df_l
        df_l = league_cache[code]
        if df_l is None or len(df_l) < 15:
            continue

        actual = ""
        sub = df_l[(df_l["HomeTeam"] == eq1) & (df_l["AwayTeam"] == eq2)]
        if not sub.empty:
            ftr = str(sub.iloc[-1].get("FTR", "")).strip()
            if ftr in ("H", "D", "A"):
                actual = ftr
        if not actual and ("✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", ""))):
            prono = str(p.get("Pronostic", ""))
            if "(1)" in prono or f"Victoire {eq1}" in prono:
                actual = "H"
            elif "(2)" in prono or f"Victoire {eq2}" in prono:
                actual = "A"
            elif "(N)" in prono or "Nul" in prono:
                actual = "D"
        if actual not in ("H", "D", "A"):
            continue

        c1_o, cn_o, c2_o = float(p["Cotes3"][0]), float(p["Cotes3"][1]), float(p["Cotes3"][2])
        rows.append({
            "HomeTeam": eq1,
            "AwayTeam": eq2,
            "FTHG": 1 if actual == "H" else 0,
            "FTAG": 1 if actual == "A" else 0,
            "FTR": actual,
            "B365H": c1_o,
            "B365D": cn_o,
            "B365A": c2_o,
        })

    if not rows:
        return pd.DataFrame()
    first_code = str(selected_bets[0].get("Code", ""))
    base_hist = league_cache.get(first_code, pd.DataFrame()).head(60).copy()
    for col, def_v in (("B365H", 2.25), ("B365D", 3.30), ("B365A", 3.10)):
        if col not in base_hist.columns:
            base_hist[col] = def_v
    return pd.concat([base_hist, pd.DataFrame(rows)], ignore_index=True)

def render_tournoi(db: dict, jobs: dict):
    all_moteurs = [
        ("V9", "🧬 V9", "🧬V9"),
        ("V8", "🌌 V8", "🌌V8"),
        ("V7", "👑 V7", "👑V7"),
        ("V6", "⚛️ V6", "⚛️V6"),
        ("V5", "🦖 V5", "🦖V5"),
        ("V4", "🤖 V4", "🤖V4"),
        ("V3", "🧬 V3", "🧬V3"),
        ("V2", "⚡ V2", "⚡V2"),
        ("TONY2", "🧬 Tv2", "🧬Tv2"),
        ("TONY", "📐 Tv1", "📐Tv1"),
    ]
    st.session_state.setdefault("t_sel_codes", {"V9", "V8", "V7", "V5", "TONY2"})
    sel_codes = st.session_state["t_sel_codes"]
    tot_ligues = len(CHAMPIONNATS)

    with st.container(border=True):
        st.markdown("**🏟️ Tournoi Multi-IA**")

        r1 = st.columns(5)
        for idx, (code, lbl, _) in enumerate(all_moteurs[:5]):
            active = code in sel_codes
            if r1[idx].button(lbl, type="primary" if active else "secondary", use_container_width=True, key=f"t_btn_{code}"):
                if active:
                    sel_codes.discard(code)
                else:
                    sel_codes.add(code)
                st.rerun()

        r2 = st.columns(5)
        for idx, (code, lbl, _) in enumerate(all_moteurs[5:]):
            active = code in sel_codes
            if r2[idx].button(lbl, type="primary" if active else "secondary", use_container_width=True, key=f"t_btn_{code}"):
                if active:
                    sel_codes.discard(code)
                else:
                    sel_codes.add(code)
                st.rerun()

        mode_lig = st.selectbox(
            "🏟️ Mode",
            ["🎯 Ligue simple", f"🎲 Aléatoire (2 à {tot_ligues} ligues)", "📋 Historique Bankroll"],
            label_visibility="collapsed",
            key="t_fmt_sel",
        )

        lig_cible = None
        nb_rand = 5
        sel_bk_bets = []

        if mode_lig.startswith("🎯"):
            lig_cible = st.selectbox("Championnat", list(CHAMPIONNATS.keys()), label_visibility="collapsed", key="t_single_lig")
        elif mode_lig.startswith("🎲"):
            nb_rand = st.slider("🏟️ Nombre de ligues aléatoires", 2, tot_ligues, min(5, tot_ligues), key="t_nb_rand")
        else:
            settled = _get_user_settled_bets(db)
            if not settled:
                st.info("Aucun pari terminé disponible dans ta bankroll.")
            else:
                labels = [f"{i+1}. {p.get('Match', 'Match')} ({p.get('Statut', '')})" for i, p in enumerate(settled)]
                chosen_lbls = st.multiselect("📋 Choisir les matchs", labels, default=labels, label_visibility="collapsed", key="t_bk_matches")
                chosen_idx = {int(x.split(".", 1)[0]) - 1 for x in chosen_lbls}
                sel_bk_bets = [settled[i] for i in sorted(chosen_idx) if 0 <= i < len(settled)]

        cur_t = jobs.get("active_tournoi")
        if isinstance(cur_t, dict) and cur_t.get("run"):
            _poll_tournoi_progress(jobs)
            if st.button("⏹️ Arrêter", use_container_width=True, key="stop_tournoi"):
                cur_t["stop"] = True
                cur_t["run"] = False
                st.rerun()
            return

        if st.button("🚀 Lancer le Tournoi", type="primary", use_container_width=True, key="btn_start_tournoi"):
            moteurs_actifs = [(c, l, sh) for c, l, sh in all_moteurs if c in sel_codes]
            if len(moteurs_actifs) < 2:
                st.warning("Sélectionne au moins 2 modèles.")
                return

            df_virt = None
            if mode_lig.startswith("📋"):
                if not sel_bk_bets:
                    st.warning("Sélectionne au moins un match de ta bankroll.")
                    return
                df_virt = _build_bankroll_virtual_league(sel_bk_bets)
                if df_virt.empty:
                    st.warning("Impossible de charger les scores finaux pour ces matchs.")
                    return
                ligs = [f"📋 Bankroll ({len(sel_bk_bets)} matchs)"]
                zone_lbl = ligs[0]
            elif mode_lig.startswith("🎯") and lig_cible:
                ligs = [lig_cible]
                zone_lbl = lig_cible
            else:
                pool = list(CHAMPIONNATS.keys())
                ligs = random.sample(pool, min(nb_rand, len(pool)))
                zone_lbl = f"🎲 Aléatoire ({len(ligs)})"

            job_obj = {"run": True, "stop": False, "pct": 5, "msg": "Initialisation...", "res": None, "err": ""}
            jobs["active_tournoi"] = job_obj
            th = threading.Thread(
                target=run_tournoi_worker,
                args=(job_obj, dict(db), moteurs_actifs, ligs, zone_lbl, False, df_virt),
                daemon=False,
            )
            th.start()
            st.rerun()

    if isinstance(cur_t, dict) and cur_t.get("err"):
        st.error(f"⚠️ Erreur Tournoi : {cur_t['err']}")
    if isinstance(cur_t, dict) and isinstance(cur_t.get("res"), dict):
        st.session_state["last_tournoi_res"] = cur_t["res"]

    last_tr = st.session_state.get("last_tournoi_res") or (db.get("_v4_meta", {}).get("_last_tournoi") if isinstance(db.get("_v4_meta"), dict) else None)
    if isinstance(last_tr, dict) and last_tr.get("classement"):
        show_tournoi_res(last_tr)
    
