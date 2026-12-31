import time
from auto_retrain_guard import detect_engines_to_retrain
from auto_train_league import MIN_NEW_MATCHES, get_unseen_split, process_league
from auto_train_report import KEYS_10, LABELS_10, build_report_and_logs
from cloud_io import LIGUES, fetch_data, push_sb
from clv_tracker import enrich_ledger_with_clv, format_clv_badge, summarize_engine_clv
from database import load_db
from forward_tracker import settle_forward_ledger
from nightly_ab_sampler import (
    extract_locked_league_metrics,
    pick_nightly_ab_samples,
    prefetch_sample_a,
)
from notifier import notify_nightly_report


def _push_live_migrant(pool: list, item, max_size: int, validator) -> list:
    if not validator(item):
        return pool
    if item in pool:
        return [item] + [x for x in pool if x != item]
    return ([item] + pool)[:max_size]


def main():
    t0, db = time.time(), load_db()
    if "_v4_meta" not in db or not isinstance(db["_v4_meta"], dict):
        db["_v4_meta"] = {}

    if not db["_v4_meta"].get("_strict_lab_aba_reset_v4"):
        prev_ledger = (
            db["_v4_meta"].get("_forward_ledger")
            if isinstance(db["_v4_meta"].get("_forward_ledger"), list)
            else []
        )
        custom_algos_backup = {
            k: v for k, v in db["_v4_meta"].items()
            if str(k).startswith("_custom_algos_")
        }
        db["_v4_meta"] = {
            "_v9_clean_init_v2": True,
            "_strict_walkforward_init_v1": True,
            "_strict_walkforward_10m_v1": True,
            "_v9_poly_13g_reset_v1": True,
            "_strict_aba_reset_v3": True,
            "_strict_lab_aba_reset_v4": True,
            "_v9_migrants": [],
            "_v7_migrants": [],
            "_forward_ledger": prev_ledger,
            **custom_algos_backup,
        }
        push_sb(db["_v4_meta"])
        print("🔄 Remise à zéro complète effectuée (Protocole Labo A -> B -> A v4).", flush=True)

    raw_mig = db["_v4_meta"].get("_v9_migrants")
    migrant_pool = (
        [m for m in raw_mig if isinstance(m, (list, tuple)) and len(m) in (12, 13)]
        if isinstance(raw_mig, list)
        else []
    )
    raw_v7_mig = db["_v4_meta"].get("_v7_migrants")
    v7_migrants = (
        [m for m in raw_v7_mig if isinstance(m, dict) and m.get("mode") == "symbolic_gp_sym"]
        if isinstance(raw_v7_mig, list)
        else []
    )

    engines_to_retrain = detect_engines_to_retrain(db, db["_v4_meta"], notify=True)
    if engines_to_retrain:
        print(f"🚨 Règle Unique → Recalibrage forcé : {', '.join(sorted(engines_to_retrain))}", flush=True)

    # 1. Tirage nocturne aléatoire A (5 étalons) & B (entraînement mélangé)
    sample_a_codes, sample_b_codes, nightly_seed = pick_nightly_ab_samples(
        list(LIGUES.keys()), db["_v4_meta"].get("_last_sample_a", []), n_sample=5
    )
    db["_v4_meta"]["_last_sample_a"] = sorted(sample_a_codes)
    db["_v4_meta"]["_last_nightly_seed"] = nightly_seed

    print(f"🎲 Tirage Nocturne [Seed {nightly_seed}] | A : {', '.join(sorted(sample_a_codes))}", flush=True)
    prefetched, fetched_dfs, ref_datasets, ref_dfs = prefetch_sample_a(sample_a_codes)

    # 2. Ordre de traitement : B-train puis A-ref (toujours réévalué)
    ordered_codes = sample_b_codes + sorted(sample_a_codes)
    records = ligues_ok = ligues_skipped = total_paris = v9_blocked = 0
    rec_m = {k: 0 for k in KEYS_10}
    rois_all = {k: [] for k in KEYS_10}
    deltas_ligues = {k: [] for k in KEYS_10}
    v9_champs, v7_champs, top_ligues = [], [], []
    top_txt, top_roi = "—", -999.0

    for idx_l, fd in enumerate(ordered_codes, 1):
        is_sample_a = fd in sample_a_codes
        tag_ab = "A-ref" if is_sample_a else "B-train"
        print(f"⏳ [{idx_l}/{len(ordered_codes)}] {fd} ({tag_ab})...", flush=True)

        df, real = prefetched[fd] if fd in prefetched else fetch_data(fd, LIGUES[fd])

        if len(df) >= 65:
            fetched_dfs[fd] = df
            ligues_ok += 1
            old = db["_v4_meta"].get(fd, {})
            split_idx, n_new, latest_sig = get_unseen_split(df, old)

            cur_ref_ds = {k: v for k, v in ref_datasets.items() if k != fd}
            cur_ref_dfs = {k: v for k, v in ref_dfs.items() if k != fd}
            is_locked = (
                not is_sample_a
                and not engines_to_retrain
                and old.get("trained")
                and old.get("genesis_genes")
                and n_new < MIN_NEW_MATCHES
            )

            if is_locked:
                ligues_skipped += 1
                rois, paris, v7_c, top_info = extract_locked_league_metrics(fd, old)
                for k in KEYS_10:
                    rois_all[k].append(rois[k])
                total_paris += paris
                if v7_c:
                    v7_champs.append(v7_c)
                top_ligues.append(top_info)
                if top_info[0] > top_roi:
                    top_roi, top_txt = top_info
                print(f"🔒 [{idx_l}/{len(ordered_codes)}] {fd}: verrouillé ({n_new}/{MIN_NEW_MATCHES})", flush=True)
            else:
                meta_entry, rois, paris, rec_inc, deltas, champ, blocked, v7_c = process_league(
                    fd, df, old, migrant_pool, split_idx, latest_sig,
                    db=db, ref_datasets=cur_ref_ds, v7_migrants=v7_migrants, ref_dfs=cur_ref_dfs,
                )
                v9_blocked += blocked
                for k in KEYS_10:
                    rec_m[k] += rec_inc[k]
                    records += rec_inc[k]
                    rois_all[k].append(rois[k])
                    if k in deltas:
                        deltas_ligues[k].append(deltas[k])

                if not is_sample_a:
                    if champ is not None:
                        v9_champs.append(champ)
                        migrant_pool = _push_live_migrant(
                            migrant_pool,
                            champ[1],
                            max_size=8,
                            validator=lambda g: isinstance(g, (list, tuple)) and len(g) in (12, 13),
                        )
                    if v7_c is not None:
                        v7_champs.append(v7_c)
                        v7_migrants = _push_live_migrant(
                            v7_migrants,
                            v7_c[1],
                            max_size=6,
                            validator=lambda cfg: isinstance(cfg, dict) and cfg.get("mode") == "symbolic_gp_sym",
                        )

                total_paris += paris
                ts, tn = max([(rois[k], lbl) for lbl, k in LABELS_10])
                top_ligues.append((ts, f"{fd} ({tn} {ts:+.1f}%)"))
                if ts > top_roi:
                    top_roi, top_txt = ts, f"{fd} ({tn} {ts:+.1f}%)"
                db["_v4_meta"][fd] = meta_entry
                print(f"✅ [{idx_l}/{len(ordered_codes)}] {fd} ({tag_ab}, +{n_new}): V4={rois['v4']}% | V7={rois['v7']}% | V9={rois['v9']}%", flush=True)
                if idx_l % 4 == 0:
                    push_sb(db["_v4_meta"])

        if fd not in prefetched and not real:
            time.sleep(6.1)

    v9_champs.sort(key=lambda x: x[0], reverse=True)
    if v9_champs:
        new_mig = [g for _, g in v9_champs[:6] if len(g) in (12, 13)]
        db["_v4_meta"]["_v9_migrants"] = (new_mig + [m for m in migrant_pool if m not in new_mig])[:8]

    v7_champs.sort(key=lambda x: x[0], reverse=True)
    if v7_champs:
        new_v7 = [cfg for _, cfg in v7_champs[:5]]
        db["_v4_meta"]["_v7_migrants"] = (new_v7 + [m for m in v7_migrants if m not in new_v7])[:6]

    n_migrants = len(db["_v4_meta"].get("_v9_migrants", []))
    fm = (load_db() or {}).get("_v4_meta", {})
    if isinstance(fm, dict) and "_last_tournoi" in fm:
        db["_v4_meta"]["_last_tournoi"] = fm["_last_tournoi"]
    if isinstance(fm, dict) and isinstance(fm.get("_forward_ledger"), list):
        cur_ids = {x.get("id") for x in (db["_v4_meta"].get("_forward_ledger") or []) if isinstance(x, dict)}
        extra_picks = [x for x in fm["_forward_ledger"] if isinstance(x, dict) and x.get("id") not in cur_ids]
        db["_v4_meta"]["_forward_ledger"] = (extra_picks + (db["_v4_meta"].get("_forward_ledger") or []))[:600]

    n_settled = settle_forward_ledger(db, fetched_dfs)
    if n_settled > 0:
        print(f"⏱️ Forward-Test : {n_settled} pronostic(s) résolu(s).", flush=True)

    # 3. Calcul & consolidation de la Closing Line Value (CLV) dans le ledger
    clv_line = ""
    ledger_list = db["_v4_meta"].get("_forward_ledger")
    if isinstance(ledger_list, list) and ledger_list:
        for df_l in fetched_dfs.values():
            ledger_list = enrich_ledger_with_clv(ledger_list, df_l)
        db["_v4_meta"]["_forward_ledger"] = ledger_list
        clv_summary = summarize_engine_clv(ledger_list)
        db["_v4_meta"]["_clv_summary"] = clv_summary
        if clv_summary:
            clv_line = " | ".join(
                f"{eng}: {format_clv_badge(eng, clv_summary)}"
                for eng in sorted(clv_summary.keys())
            )
            print(f"📊 CLV Forward-Test : {clv_line}", flush=True)

    dur_min, rapport = build_report_and_logs(
        db, fm, t0, ligues_ok, ligues_skipped, records, total_paris,
        n_migrants, rec_m, rois_all, deltas_ligues, top_ligues, top_txt, v9_blocked=v9_blocked
    )
    push_sb(db["_v4_meta"])
    notify_nightly_report(dur_min, ligues_ok, records, top_txt, clv_line=clv_line)
    print(f"🏁 Terminé en {dur_min} min | {records} records | 🛡️ {v9_blocked} V9 bloqués\n{rapport}", flush=True)


if __name__ == "__main__":
    main()
