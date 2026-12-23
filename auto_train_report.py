from datetime import datetime, timezone
import time
from cloud_io import LIGUES

KEYS_10 = ("v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "tv1", "tv2")
LABELS_10 = (
    ("🧬 V9", "v9"),
    ("🌌 V8", "v8"),
    ("🧪 V7", "v7"),
    ("⚛️ V6", "v6"),
    ("🦖 V5", "v5"),
    ("🤖 V4", "v4"),
    ("📈 V3", "v3"),
    ("⚡ V2", "v2"),
    ("🎯 Tony v2", "tv2"),
    ("📐 Tony v1", "tv1"),
)


def build_report_and_logs(
    db,
    fm,
    t0,
    ligues_ok,
    ligues_skipped,
    records,
    total_paris,
    n_migrants,
    rec_m,
    rois_all,
    deltas_ligues,
    top_ligues,
    top_txt,
    v9_blocked=0,
):
    dur_min = round((time.time() - t0) / 60.0, 1)
    now_utc = datetime.now(timezone.utc)
    means = {
        k: round(sum(rois_all[k]) / max(1, len(rois_all[k])), 1) for k in KEYS_10
    }
    top_ligues.sort(key=lambda x: x[0], reverse=True)
    top3_str = (
        " • ".join(lbl for _, lbl in top_ligues[:3]) if top_ligues else top_txt
    )

    # Récupération du tirage aléatoire A / B de la nuit depuis _v4_meta
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    sample_a = meta.get("_last_sample_a", [])
    nightly_seed = meta.get("_last_nightly_seed", "—")
    sample_a_str = ", ".join(sample_a) if sample_a else "—"

    t_logs = (
        fm.get("_train_logs", [])
        if isinstance(fm, dict) and isinstance(fm.get("_train_logs"), list)
        else []
    )
    prev_log = t_logs[0] if t_logs else {}

    top_deltas = {}
    for k_m, mv_list in deltas_ligues.items():
        if mv_list:
            mv_list.sort(key=lambda x: abs(x[0]), reverse=True)
            top_d, top_fd, d_p = mv_list[0]
            top_deltas[k_m] = {"fd": top_fd, "d": top_d, "dp": d_p}

    moteurs_all = sorted(
        [(lbl, means[k], rec_m[k], k) for lbl, k in LABELS_10],
        key=lambda x: x[1],
        reverse=True,
    )

    lignes_transp = []
    if prev_log and prev_log.get("v2") is not None:
        for nom, roi_cur, nb_rec, k in moteurs_all:
            roi_prev = float(prev_log.get(k, roi_cur))
            d_roi = round(roi_cur - roi_prev, 1)
            td = top_deltas.get(k)
            detail_ligue = (
                f" — {td['fd']} {td['d']:+.1f} pt ({td['dp']:+d} paris)"
                if td
                else ""
            )
            if d_roi == 0 and not td:
                diag = "stable"
            elif d_roi == 0 and nb_rec > 0:
                diag = f"génome renforcé ({nb_rec} rec){detail_ligue}"
            elif d_roi < 0 and nb_rec > 0:
                diag = f"ajusté au volume ({nb_rec} rec){detail_ligue}"
            elif d_roi < 0:
                diag = f"variance court terme{detail_ligue}"
            else:
                diag = f"+{nb_rec} record(s){detail_ligue}"
            lignes_transp.append(
                f"{nom}: {roi_prev:+.1f}% → {roi_cur:+.1f}% ({d_roi:+.1f} pt, {diag})"
            )
        bloc_transp = "\n🔍 Transparence (vs dernier run) :\n" + "\n".join(
            f"• {l}" for l in lignes_transp
        )
    else:
        bloc_transp = "\n🔍 Transparence : premier relevé complet des 10 modèles enregistré."

    skip_tag = f" ({ligues_skipped} verrouillées)" if ligues_skipped > 0 else ""
    blk_tag = f", 🛡️ {v9_blocked} bloqués" if v9_blocked > 0 else ""
    rapport = (
        f"📋 {now_utc.strftime('%d/%m/%Y • %H:%M UTC')} — {ligues_ok}/{len(LIGUES)} ligues{skip_tag} • {records} records • {total_paris} paris OOS\n"
        f"🎲 Protocole A→B→A [Seed {nightly_seed}] • Étalons A ({len(sample_a)}) : {sample_a_str}\n"
        f"⚡ V2: {means['v2']:+.1f}% | 📈 V3: {means['v3']:+.1f}% | 🤖 V4: {means['v4']:+.1f}% ({rec_m['v4']} rec) | 🦖 V5: {means['v5']:+.1f}% ({rec_m['v5']} rec)\n"
        f"⚛️ V6: {means['v6']:+.1f}% ({rec_m['v6']} rec) | 🧪 V7: {means['v7']:+.1f}% ({rec_m['v7']} rec) | 🌌 V8: {means['v8']:+.1f}% ({rec_m['v8']} rec)\n"
        f"🧬 V9: {means['v9']:+.1f}% ({rec_m['v9']} rec, {n_migrants} mig{blk_tag}) | 🎯 Tony v2: {means['tv2']:+.1f}% ({rec_m['tv2']} rec) | 📐 Tony v1: {means['tv1']:+.1f}%\n"
        f"🏆 Podium : {top3_str}"
        f"{bloc_transp}"
    )
    db["_v4_meta"]["_last_report"] = rapport

    log_entry = {
        "date": now_utc.strftime("%d/%m/%Y"),
        "heure": now_utc.strftime("%H:%M UTC"),
        "duree": f"{dur_min} min",
        "seed": nightly_seed,
        "sample_a": sample_a,
        "ligues": f"{ligues_ok}/{len(LIGUES)}",
        "records": records,
        "paris_oos": total_paris,
        "migrants": n_migrants,
        "v9_blocked": v9_blocked,
        "rec_m": rec_m,
        "deltas": top_deltas,
        **means,
        "top": top_txt,
        "top3": top3_str,
    }
    t_logs.insert(0, log_entry)
    db["_v4_meta"]["_train_logs"] = t_logs[:30]

    hist = (
        fm.get("_train_history", [])
        if isinstance(fm, dict) and isinstance(fm.get("_train_history"), list)
        else []
    )
    hist.insert(
        0,
        {
            "date": now_utc.strftime("%d/%m/%Y"),
            "duree": f"{dur_min} min",
            "heure": now_utc.strftime("%H:%M UTC"),
            "seed": nightly_seed,
        },
    )
    db["_v4_meta"]["_train_history"] = hist[:30]
    return dur_min, rapport

