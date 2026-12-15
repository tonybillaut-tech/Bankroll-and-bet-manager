from database import load_db
from cloud_io import push_sb
from moteur import CHAMPIONNATS, get_v4_params
from bt_core import fetch_odds_df, simuler_duel_rapide
from bt_tournoi_bg import _build_snapshot, run_bankroll_tournoi

def main():
    db = load_db() or {}
    meta = db.get("_v4_meta") if isinstance(db.get("_v4_meta"), dict) else {}
    job = meta.get("_pending_tournoi")
    if not isinstance(job, dict):
        print("Aucun tournoi en attente.", flush=True)
        return

    moteurs = [tuple(m) for m in job.get("moteurs", [])]
    bk_bets = job.get("bankroll_bets")

    if isinstance(bk_bets, list) and bk_bets:
        print(f"⏳ Calcul Bankroll ({len(bk_bets)} matchs)...", flush=True)
        snap = run_bankroll_tournoi(db, moteurs, bk_bets)
        fresh = (load_db() or {}).get("_v4_meta", {})
        if isinstance(fresh, dict):
            if snap:
                fresh["_last_tournoi"] = snap
            fresh.pop("_pending_tournoi", None)
            push_sb(fresh)
        print("🏆 Tournoi Bankroll terminé !", flush=True)
        return

    ligs = list(job.get("ligs") or [])
    if not ligs:
        return

    zone = job.get("zone_lbl", "🏟️ Tournoi")
    dnb = bool(job.get("dnb", False))
    codes = tuple(k for k, _, _ in moteurs)
    scores = {k: {"nom": n, "pts": 0, "cap": 0.0, "rois": [], "paris": 0} for k, n, _ in moteurs}
    journees, jouees = [], []
    hist_caps = {n: [0.0] for _, n, _ in moteurs}
    tot_j, pts_bar = max(1, len(ligs)), [len(moteurs) - 1 - i for i in range(len(moteurs))]

    for idx, lg in enumerate(ligs):
        print(f"⏳ [{idx+1}/{tot_j}] {lg}...", flush=True)
        fd = CHAMPIONNATS.get(lg)
        dfw = fetch_odds_df(fd) if fd else None
        if dfw is None or len(dfw) < 65:
            continue

        v4c = {**get_v4_params(db, fd), "_v9_migrants": meta.get("_v9_migrants", [])}
        sim = simuler_duel_rapide(dfw, 100.0, 10.0, dnb, codes, v4c)
        jouees.append(lg)

        res_j = sorted([(sim[k][0], sim[k][1], sim[k][2], k, n, sh) for k, n, sh in moteurs if k in sim], key=lambda x: (x[0], x[1]), reverse=True)
        for pos, (cf, rf, np, k, n, _) in enumerate(res_j):
            scores[k]["pts"] += pts_bar[pos]
            scores[k]["cap"] = round(scores[k]["cap"] + float(cf), 2)
            scores[k]["rois"].append(float(rf))
            scores[k]["paris"] += int(np)
            hist_caps.setdefault(n, [0.0]).append(round(scores[k]["cap"] - (100.0 * len(jouees)), 2))
        journees.append(f"**{len(jouees)}. {lg}** : " + " | ".join(f"{sh} **{cf:.1f}€** (+{pts_bar[pos]}pt)" for pos, (cf, _, _, _, _, sh) in enumerate(res_j)))

        snap = _build_snapshot(zone, dnb, jouees, ligs[idx + 1:], moteurs, scores, journees, hist_caps)
        fresh = (load_db() or {}).get("_v4_meta", {})
        if isinstance(fresh, dict):
            fresh["_last_tournoi"] = snap
            push_sb(fresh)

    final_snap = _build_snapshot(zone, dnb, jouees, [], moteurs, scores, journees, hist_caps)
    fresh = (load_db() or {}).get("_v4_meta", {})
    if isinstance(fresh, dict):
        fresh["_last_tournoi"] = final_snap
        fresh.pop("_pending_tournoi", None)
        push_sb(fresh)

    print("🏆 Tournoi terminé sur GitHub Actions !", flush=True)

if __name__ == "__main__":
    main()
    
