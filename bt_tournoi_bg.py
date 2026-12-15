import streamlit as st
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, get_v4_params
from bt_core import fetch_odds_df, simuler_duel_rapide

def show_tournoi_res(tr: dict):
    nb_j = len(tr.get("journees", [])) or 1
    en_cours = bool(tr.get("in_progress", False))
    with st.container(border=True):
        titre = f"**⏳ Simulation en cours ({nb_j} {'ligue' if nb_j == 1 else 'ligues'} traitées)**" if en_cours else f"**🏆 Classement Final ({nb_j} {'ligue' if nb_j == 1 else 'ligues'})**"
        st.markdown(titre)
        st.caption(f"💾 Sauvegarde auto : **{tr.get('zone', '🇪🇺 Europe')}** le **{tr.get('date', '—')}** *(Remboursé si nul : {'Oui' if tr.get('dnb') else 'Non'})*")
        for rk, r in enumerate(tr.get("classement", []), 1):
            med = "🥇" if rk == 1 else ("🥈" if rk == 2 else ("🥉" if rk == 3 else f"{rk}️⃣"))
            st.markdown(f"{med} **{r['nom']}** — **{r['pts']} pts** *(Capital : **{r['cap']} €** • Rendement moy. : **{r['roi']:+.1f}%** • {r['paris']} paris)*")
        with st.expander(f"📋 Détail par championnat ({nb_j})", expanded=(nb_j == 1)):
            for j_txt in tr.get("journees", []):
                st.write(j_txt)

def _build_snapshot(zone_lbl: str, t_dnb: bool, ligues_jouees: list, scores: dict, journees_txt: list, in_progress: bool) -> dict:
    cl = sorted(
        [
            {
                "nom": d["nom"],
                "pts": d["pts"],
                "cap": round(d["cap"], 2),
                "roi": round(sum(d["rois"]) / max(1, len(d["rois"])), 1),
                "paris": d["paris"],
            }
            for d in scores.values()
        ],
        key=lambda x: (x["pts"], x["cap"]),
        reverse=True,
    )
    return {
        "zone": zone_lbl,
        "date": datetime.now().strftime("%d/%m/%Y à %H:%M"),
        "dnb": t_dnb,
        "ligues": ligues_jouees,
        "classement": cl,
        "journees": journees_txt,
        "in_progress": in_progress,
    }

def run_tournoi_worker(job: dict, db_snap: dict, moteurs_actifs: list, ligs: list, zone_lbl: str, t_dnb: bool):
    try:
        meta = db_snap.get("_v4_meta", {}) if isinstance(db_snap, dict) else {}
        codes_actifs = tuple(k for k, _, _ in moteurs_actifs)
        scores = {k: {"nom": n, "pts": 0, "cap": 0.0, "rois": [], "paris": 0} for k, n, _ in moteurs_actifs}
        journees_txt, ligues_jouees = [], []
        tot_j, nb_m = max(1, len(ligs)), len(moteurs_actifs)
        pts_bar = [nb_m - 1 - i for i in range(nb_m)]

        for idx, lg in enumerate(ligs):
            if job.get("stop"):
                job["run"] = False
                return
            job["pct"] = max(5, int(((idx + 0.2) / tot_j) * 100))
            job["msg"] = f"Ligue {idx+1}/{tot_j} : {lg}..."
            fd = CHAMPIONNATS.get(lg)
            if not fd:
                continue
            dfw = fetch_odds_df(fd)
            if len(dfw) < 65:
                continue
            ligues_jouees.append(lg)
            v4c = get_v4_params(db_snap, fd)
            v4c["_v9_migrants"] = meta.get("_v9_migrants", [])

            def _on_step(frac):
                job["pct"] = min(98, max(5, int(((idx + frac) / tot_j) * 100)))

            sim_out = simuler_duel_rapide(dfw, 100.0, 10.0, t_dnb, codes_actifs, v4c, on_step=_on_step)
            res_j = sorted([(sim_out[k][0], sim_out[k][1], sim_out[k][2], k, sh) for k, _, sh in moteurs_actifs], key=lambda x: (x[0], x[1]), reverse=True)
            ligne_j = []
            for pos, (c_f, roi_f, nb_p, k, sh) in enumerate(res_j):
                scores[k]["pts"] += pts_bar[pos]
                scores[k]["cap"] = round(scores[k]["cap"] + c_f, 2)
                scores[k]["rois"].append(roi_f)
                scores[k]["paris"] += nb_p
                ligne_j.append(f"{sh} **{c_f:.1f}€** (+{pts_bar[pos]}pt)")
            journees_txt.append(f"**{idx+1}. {lg}** : " + " | ".join(ligne_j))

            # Sauvegarde intermédiaire dans Supabase après chaque ligue
            is_last = (idx == tot_j - 1)
            snap_step = _build_snapshot(zone_lbl, t_dnb, ligues_jouees, scores, journees_txt, in_progress=not is_last)
            job["res"] = snap_step
            fresh = load_db() or db_snap
            if isinstance(fresh, dict):
                fresh.setdefault("_v4_meta", {})["_last_tournoi"] = snap_step
                save_db(fresh)

        if job.get("stop"):
            job["run"] = False
            return

        job["pct"] = 100
        job["run"] = False
    except Exception as e:
        job["err"] = str(e)
        job["run"] = False
                
