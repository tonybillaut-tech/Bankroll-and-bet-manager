import re, copy
import pandas as pd
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, get_v4_params, fetch_matches
from bt_core import fetch_odds_df, simuler_duel_rapide

_CODE_TO_FD = {str(next(iter(v))): v for v in CHAMPIONNATS.values() if v}

def get_user_settled_bets(db: dict) -> list[dict]:
    if not isinstance(db, dict): return []
    vu = {k.lower(): k for k in db if k != "_v4_meta"}
    ukey = next((vu[str(st.session_state.get(k)).strip().lower()] for k in ("user_id", "user", "username", "pseudo", "login") if isinstance(st.session_state.get(k), str) and str(st.session_state.get(k)).strip().lower() in vu), next(iter(vu.values())) if len(vu) == 1 else None)
    paris = (db.get(ukey, {}) if ukey else {}).get("paris") or []
    return [p for p in paris if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu")) and str(p.get("Code", "")) not in ("CUP", "MIX", "") and isinstance(p.get("Cotes3"), (list, tuple)) and len(p["Cotes3"]) >= 3]

@st.cache_data(ttl=900, show_spinner=False)
def _cached_virtual_df(sig: tuple) -> pd.DataFrame:
    rows, cache = [], {}
    for eq1, eq2, code, st_p, prono, c1, cn, c2 in sig:
        if code not in _CODE_TO_FD: continue
        if code not in cache:
            try: cache[code] = fetch_matches(_CODE_TO_FD[code])[0]
            except Exception: cache[code] = pd.DataFrame()
        df_l = cache[code]
        if df_l is None or len(df_l) < 15: continue

        sub = df_l[(df_l["HomeTeam"] == eq1) & (df_l["AwayTeam"] == eq2)]
        actual = str(sub.iloc[-1].get("FTR", "")).strip() if not sub.empty else ""
        if actual not in ("H", "D", "A") and ("✅" in st_p or "Gagné" in st_p):
            actual = "H" if ("(1)" in prono or f"Victoire {eq1}" in prono) else ("A" if ("(2)" in prono or f"Victoire {eq2}" in prono) else ("D" if ("(N)" in prono or "Nul" in prono) else ""))
        if actual in ("H", "D", "A"):
            rows.append({"HomeTeam": eq1, "AwayTeam": eq2, "FTHG": int(actual == "H"), "FTAG": int(actual == "A"), "FTR": actual, "B365H": c1, "B365D": cn, "B365A": c2})

    if not rows: return pd.DataFrame()
    base = cache.get(sig[0][2], pd.DataFrame()).head(60).copy()
    for col, v in (("B365H", 2.25), ("B365D", 3.30), ("B365A", 3.10)):
        if col not in base.columns: base[col] = v
    return pd.concat([base, pd.DataFrame(rows)], ignore_index=True)

def build_bankroll_virtual_league(bets: list[dict]) -> pd.DataFrame:
    items = [
        (re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).split(" vs ", 1)[0].strip(),
         re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).split(" vs ", 1)[1].strip(),
         str(p.get("Code", "")), str(p.get("Statut", "")), str(p.get("Pronostic", "")),
         float(p["Cotes3"][0]), float(p["Cotes3"][1]), float(p["Cotes3"][2]))
        for p in bets if " vs " in re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", "")))
    ]
    return _cached_virtual_df(tuple(items)) if items else pd.DataFrame()

def show_tournoi_res(tr: dict):
    if not isinstance(tr, dict) or not tr.get("classement"): return
    nb_j = len(tr.get("journees") or []) or 1
    with st.container(border=True):
        st.markdown(f"**{'⏸️ Tournoi en pause' if tr.get('in_progress') else '🏆 Classement Final'} ({nb_j} {'ligue' if nb_j == 1 else 'ligues'})**")
        st.caption(f"💾 {tr.get('zone', 'Tournoi')} • {tr.get('date', '—')}")
        meds = {1: "🥇", 2: "🥈", 3: "🥉"}
        rows = [{"#": meds.get(i, str(i)), "Modèle": str(r.get("nom", "")), "Pts": int(r.get("pts", 0)), "Cap. (€)": round(float(r.get("cap", 0.0)), 1), "ROI": f"{float(r.get('roi', 0.0)):+.1f}%", "Paris": int(r.get("paris", 0))} for i, r in enumerate(tr["classement"], 1)]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        hist_caps = tr.get("hist_caps")
        if isinstance(hist_caps, dict) and any(len(v) > 1 for v in hist_caps.values()):
            st.line_chart(pd.DataFrame(hist_caps), use_container_width=True)

        if tr.get("journees"):
            with st.expander(f"📋 Détail ({len(tr['journees'])})", expanded=False):
                for j in tr["journees"]: st.markdown(j)

def _build_snapshot(zone: str, dnb: bool, jouees: list, pending: list, moteurs: list, scores: dict, journees: list, hist_caps: dict) -> dict:
    sc_clean = {str(k): {"nom": str(d["nom"]), "pts": int(d["pts"]), "cap": round(float(d["cap"]), 2), "rois": [round(float(x), 1) for x in d["rois"]], "paris": int(d["paris"])} for k, d in scores.items()}
    cl = sorted([{"nom": d["nom"], "pts": d["pts"], "cap": d["cap"], "roi": round(sum(d["rois"]) / max(1, len(d["rois"])), 1), "paris": d["paris"]} for d in sc_clean.values()], key=lambda x: (x["pts"], x["cap"]), reverse=True)
    return {"zone": str(zone), "date": datetime.now().strftime("%d/%m/%Y à %H:%M"), "dnb": bool(dnb), "ligues": list(jouees), "pending_ligs": list(pending), "moteurs": [list(m) for m in moteurs], "scores": sc_clean, "classement": cl, "journees": list(journees), "hist_caps": copy.deepcopy(hist_caps), "in_progress": bool(pending)}

def run_tournoi_worker(job: dict, db_snap: dict, moteurs: list, ligs: list, zone: str, dnb: bool, virt_df=None, resume_tr: dict = None):
    try:
        meta = db_snap.get("_v4_meta", {}) if isinstance(db_snap, dict) else {}
        codes = tuple(k for k, _, _ in moteurs)
        res_ok = isinstance(resume_tr, dict) and isinstance(resume_tr.get("scores"), dict)
        scores = copy.deepcopy(resume_tr["scores"]) if res_ok else {k: {"nom": n, "pts": 0, "cap": 0.0, "rois": [], "paris": 0} for k, n, _ in moteurs}
        journees, jouees = (list(resume_tr.get("journees") or []), list(resume_tr.get("ligues") or [])) if res_ok else ([], [])
        hist_caps = copy.deepcopy(resume_tr["hist_caps"]) if (res_ok and isinstance(resume_tr.get("hist_caps"), dict)) else {n: [0.0] for _, n, _ in moteurs}
        offset, tot_j, pts_bar = len(jouees), max(1, len(jouees) + len(ligs)), [len(moteurs) - 1 - i for i in range(len(moteurs))]

        for idx, lg in enumerate(ligs):
            if job.get("stop"): job["run"] = False; return
            cur = offset + idx + 1
            job["pct"], job["msg"] = max(5, int(((cur - 0.8) / tot_j) * 100)), f"Ligue {cur}/{tot_j}"
            try:
                if str(lg).startswith("📋") and virt_df is not None and not virt_df.empty:
                    dfw, v4c = virt_df, {"_v9_migrants": meta.get("_v9_migrants", [])}
                else:
                    fd = CHAMPIONNATS.get(lg)
                    dfw = fetch_odds_df(fd) if fd else None
                    if dfw is None or len(dfw) < 65: continue
                    v4c = {**get_v4_params(db_snap, fd), "_v9_migrants": meta.get("_v9_migrants", [])}
                sim = simuler_duel_rapide(dfw, 100.0, 10.0, dnb, codes, v4c, on_step=lambda f: job.update(pct=min(98, max(5, int(((offset + idx + f) / tot_j) * 100)))))
            except Exception:
                continue

            jouees.append(lg)
            res_j = sorted([(sim[k][0], sim[k][1], sim[k][2], k, n, sh) for k, n, sh in moteurs if k in sim], key=lambda x: (x[0], x[1]), reverse=True)
            for pos, (cf, rf, np, k, n, _) in enumerate(res_j):
                scores[k]["pts"] += pts_bar[pos]; scores[k]["cap"] = round(scores[k]["cap"] + float(cf), 2); scores[k]["rois"].append(float(rf)); scores[k]["paris"] += int(np)
                hist_caps.setdefault(n, [0.0]).append(round(scores[k]["cap"] - (100.0 * len(jouees)), 2))
            journees.append(f"**{cur}. {lg}** : " + " | ".join(f"{sh} **{cf:.1f}€** (+{pts_bar[pos]}pt)" for pos, (cf, _, _, _, _, sh) in enumerate(res_j)))

            snap = _build_snapshot(zone, dnb, jouees, ligs[idx + 1:], moteurs, scores, journees, hist_caps)
            job["res"] = snap
            try:
                fresh = load_db() or db_snap
                if isinstance(fresh, dict): fresh.setdefault("_v4_meta", {})["_last_tournoi"] = snap; save_db(fresh)
            except Exception: pass

        if len(jouees) == offset and ligs: job["res"] = _build_snapshot(zone, dnb, jouees, [], moteurs, scores, journees, hist_caps)
        job["pct"], job["run"] = 100, False
    except Exception as e:
        job["err"], job["run"] = str(e), False
    
