import re
import pandas as pd
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, get_v4_params, fetch_matches
from bt_core import fetch_odds_df, simuler_duel_rapide

_CODE_TO_FD = {str(next(iter(v))): v for v in CHAMPIONNATS.values() if v}

def get_user_settled_bets(db: dict) -> list[dict]:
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

def build_bankroll_virtual_league(selected_bets: list[dict]) -> pd.DataFrame:
    rows, league_cache = [], {}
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
            "HomeTeam": eq1, "AwayTeam": eq2,
            "FTHG": 1 if actual == "H" else 0, "FTAG": 1 if actual == "A" else 0, "FTR": actual,
            "B365H": c1_o, "B365D": cn_o, "B365A": c2_o,
        })

    if not rows:
        return pd.DataFrame()
    first_code = str(selected_bets[0].get("Code", ""))
    base_hist = league_cache.get(first_code, pd.DataFrame()).head(60).copy()
    for col, def_v in (("B365H", 2.25), ("B365D", 3.30), ("B365A", 3.10)):
        if col not in base_hist.columns:
            base_hist[col] = def_v
    return pd.concat([base_hist, pd.DataFrame(rows)], ignore_index=True)

def show_tournoi_res(tr: dict):
    nb_j = len(tr.get("journees", [])) or 1
    en_cours = bool(tr.get("in_progress", False))
    with st.container(border=True):
        titre = f"**⏸️ Tournoi en pause ({nb_j} {'ligue' if nb_j == 1 else 'ligues'} jouées)**" if en_cours else f"**🏆 Classement Final ({nb_j} {'ligue' if nb_j == 1 else 'ligues'})**"
        st.markdown(titre)
        st.caption(f"💾 Sauvegarde auto : **{tr.get('zone', '🇪🇺 Europe')}** le **{tr.get('date', '—')}**")
        for rk, r in enumerate(tr.get("classement", []), 1):
            med = "🥇" if rk == 1 else ("🥈" if rk == 2 else ("🥉" if rk == 3 else f"{rk}️⃣"))
            st.markdown(f"{med} **{r['nom']}** — **{r['pts']} pts** *(Capital : **{r['cap']} €** • Rendement moy. : **{r['roi']:+.1f}%** • {r['paris']} paris)*")
        with st.expander(f"📋 Détail par championnat ({nb_j})", expanded=(nb_j == 1)):
            for j_txt in tr.get("journees", []):
                st.write(j_txt)

def _build_snapshot(zone_lbl: str, t_dnb: bool, ligues_jouees: list, pending_ligs: list, moteurs_actifs: list, scores: dict, journees_txt: list) -> dict:
    cl = sorted(
        [{"nom": d["nom"], "pts": d["pts"], "cap": round(d["cap"], 2), "roi": round(sum(d["rois"]) / max(1, len(d["rois"])), 1), "paris": d["paris"]} for d in scores.values()],
        key=lambda x: (x["pts"], x["cap"]), reverse=True,
    )
    return {
        "zone": zone_lbl,
        "date": datetime.now().strftime("%d/%m/%Y à %H:%M"),
        "dnb": t_dnb,
        "ligues": ligues_jouees,
        "pending_ligs": pending_ligs,
        "moteurs": moteurs_actifs,
        "scores": scores,
        "classement": cl,
        "journees": journees_txt,
        "in_progress": len(pending_ligs) > 0,
    }

def run_tournoi_worker(job: dict, db_snap: dict, moteurs_actifs: list, ligs: list, zone_lbl: str, t_dnb: bool, virt_df=None, resume_tr: dict = None):
    try:
        meta = db_snap.get("_v4_meta", {}) if isinstance(db_snap, dict) else {}
        codes_actifs = tuple(k for k, _, _ in moteurs_actifs)

        if isinstance(resume_tr, dict) and isinstance(resume_tr.get("scores"), dict):
            scores = resume_tr["scores"]
            journees_txt = list(resume_tr.get("journees") or [])
            ligues_jouees = list(resume_tr.get("ligues") or [])
        else:
            scores = {k: {"nom": n, "pts": 0, "cap": 0.0, "rois": [], "paris": 0} for k, n, _ in moteurs_actifs}
            journees_txt, ligues_jouees = [], []

        offset = len(ligues_jouees)
        tot_j = max(1, offset + len(ligs))
        nb_m = len(moteurs_actifs)
        pts_bar = [nb_m - 1 - i for i in range(nb_m)]

        for idx, lg in enumerate(ligs):
            if job.get("stop"):
                job["run"] = False
                return
            cur_num = offset + idx + 1
            job["pct"] = max(5, int(((cur_num - 0.8) / tot_j) * 100))
            job["msg"] = f"Ligue {cur_num}/{tot_j} : {lg}..."

            if lg.startswith("📋") and virt_df is not None and not virt_df.empty:
                dfw = virt_df
                v4c = {"_v9_migrants": meta.get("_v9_migrants", [])}
            else:
                fd = CHAMPIONNATS.get(lg)
                if not fd:
                    continue
                dfw = fetch_odds_df(fd)
                if len(dfw) < 65:
                    continue
                v4c = get_v4_params(db_snap, fd)
                v4c["_v9_migrants"] = meta.get("_v9_migrants", [])

            ligues_jouees.append(lg)
            def _on_step(frac):
                job["pct"] = min(98, max(5, int(((offset + idx + frac) / tot_j) * 100)))

            sim_out = simuler_duel_rapide(dfw, 100.0, 10.0, t_dnb, codes_actifs, v4c, on_step=_on_step)
            res_j = sorted([(sim_out[k][0], sim_out[k][1], sim_out[k][2], k, sh) for k, _, sh in moteurs_actifs], key=lambda x: (x[0], x[1]), reverse=True)
            ligne_j = []
            for pos, (c_f, roi_f, nb_p, k, sh) in enumerate(res_j):
                scores[k]["pts"] += pts_bar[pos]
                scores[k]["cap"] = round(scores[k]["cap"] + c_f, 2)
                scores[k]["rois"].append(roi_f)
                scores[k]["paris"] += nb_p
                ligne_j.append(f"{sh} **{c_f:.1f}€** (+{pts_bar[pos]}pt)")
            journees_txt.append(f"**{cur_num}. {lg}** : " + " | ".join(ligne_j))

            rem_ligs = ligs[idx + 1:]
            snap_step = _build_snapshot(zone_lbl, t_dnb, ligues_jouees, rem_ligs, moteurs_actifs, scores, journees_txt)
            job["res"] = snap_step
            fresh = load_db() or db_snap
            if isinstance(fresh, dict):
                fresh.setdefault("_v4_meta", {})["_last_tournoi"] = snap_step
                save_db(fresh)

        job["pct"], job["run"] = 100, False
    except Exception as e:
        job["err"], job["run"] = str(e), False
            
