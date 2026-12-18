import time
from database import load_db
from cloud_io import LIGUES, fetch_data, push_sb
from auto_train_league import MIN_NEW_MATCHES, get_unseen_split, process_league
from auto_train_report import KEYS_10, LABELS_10, build_report_and_logs
from genesis_core import _build_eval_dataset

def main():
    t0, db = time.time(), load_db()
    if "_v4_meta" not in db or not isinstance(db["_v4_meta"], dict):
        db["_v4_meta"] = {}

    if not db["_v4_meta"].get("_strict_walkforward_10m_v1"):
        db["_v4_meta"] = {"_v9_clean_init_v2": True, "_strict_walkforward_init_v1": True, "_strict_walkforward_10m_v1": True}
        push_sb(db["_v4_meta"])
        print("🧹 Remise à zéro unique : les 10 modèles réinitialisés (verrou anti-recyclage actif) !", flush=True)

    if not db["_v4_meta"].get("_v9_poly_13g_reset_v1"):
        for k, val in db["_v4_meta"].items():
            if isinstance(val, dict) and not k.startswith("_"):
                for vk in ("genesis_genes", "genesis_roi", "genesis_paris", "last_trained_sig"):
                    val.pop(vk, None)
        db["_v4_meta"]["_v9_migrants"] = []
        db["_v4_meta"]["_v9_poly_13g_reset_v1"] = True
        push_sb(db["_v4_meta"])
        print("🧬 Reset ciblé V9 Genesis (13 gènes natifs + polyvalence) effectué !", flush=True)

    raw_mig = db["_v4_meta"].get("_v9_migrants")
    migrant_pool = [m for m in raw_mig if isinstance(m, (list, tuple)) and len(m) == 13] if isinstance(raw_mig, list) else []
    records = ligues_ok = ligues_skipped = total_paris = v9_blocked = 0
    rec_m = {k: 0 for k in KEYS_10}
    rois_all = {k: [] for k in KEYS_10}
    deltas_ligues = {k: [] for k in KEYS_10}
    v9_champs, top_ligues, ref_datasets = [], [], {}
    top_txt, top_roi = "—", -999.0
    ref_step = max(1, len(LIGUES) // 5)

    for idx_l, (fd, csv) in enumerate(LIGUES.items(), 1):
        print(f"⏳ [{idx_l}/{len(LIGUES)}] {fd}...", flush=True)
        df, real = fetch_data(fd, csv)
        if len(df) >= 65:
            ligues_ok += 1
            if len(ref_datasets) < 5 and (idx_l - 1) % ref_step == 0:
                sub_ref = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(180).reset_index(drop=True)
                ref_datasets[fd] = _build_eval_dataset(sub_ref)

            old = db["_v4_meta"].get(fd, {})
            split_idx, n_new, latest_sig = get_unseen_split(df, old)

            if old.get("trained") and n_new < MIN_NEW_MATCHES:
                ligues_skipped += 1
                rois = {
                    "v2": round(float(old.get("v2_roi", 0.0)), 1), "v3": round(float(old.get("v3_roi", 0.0)), 1),
                    "v4": round(float(old.get("roi_bt", 0.0)), 1), "v5": round(float(old.get("darwin_roi", 0.0)), 1),
                    "v6": round(float(old.get("quant_roi", 0.0)), 1), "v7": round(float(old.get("apex_roi", 0.0)), 1),
                    "v8": round(float(old.get("oracle_roi", 0.0)), 1), "v9": round(float(old.get("genesis_roi", 0.0)), 1),
                    "tv1": round(float(old.get("tony_v1_roi", 0.0)), 1), "tv2": round(float(old.get("tony_v2_roi", 0.0)), 1),
                }
                for k in KEYS_10:
                    rois_all[k].append(rois[k])
                total_paris += sum(int(old.get(pk, 0)) for pk in ("v2_paris", "v3_paris", "paris_bt", "darwin_paris", "quant_paris", "apex_paris", "oracle_paris", "genesis_paris", "tony_v1_paris", "tony_v2_paris"))
                ts, tn = max([(rois[k], lbl) for lbl, k in LABELS_10])
                top_ligues.append((ts, f"{fd} ({tn} {ts:+.1f}%)"))
                if ts > top_roi:
                    top_roi, top_txt = ts, f"{fd} ({tn} {ts:+.1f}%)"
                print(f"🔒 [{idx_l}/{len(LIGUES)}] {fd}: verrouillé ({n_new}/{MIN_NEW_MATCHES} nouveaux matchs)", flush=True)
            else:
                meta_entry, rois, paris, rec_inc, deltas, champ, blocked = process_league(fd, df, old, migrant_pool, split_idx, latest_sig, db=db, ref_datasets=ref_datasets)
                v9_blocked += blocked
                for k in KEYS_10:
                    rec_m[k] += rec_inc[k]
                    records += rec_inc[k]
                    rois_all[k].append(rois[k])
                    if k in deltas:
                        deltas_ligues[k].append(deltas[k])
                if champ is not None:
                    v9_champs.append(champ)
                total_paris += paris
                ts, tn = max([(rois[k], lbl) for lbl, k in LABELS_10])
                top_ligues.append((ts, f"{fd} ({tn} {ts:+.1f}%)"))
                if ts > top_roi:
                    top_roi, top_txt = ts, f"{fd} ({tn} {ts:+.1f}%)"
                db["_v4_meta"][fd] = meta_entry
                print(f"✅ [{idx_l}/{len(LIGUES)}] {fd} (+{n_new} vierges): V3={rois['v3']}% | V4={rois['v4']}% | V9={rois['v9']}% | Tv2={rois['tv2']}% | Tv1={rois['tv1']}%", flush=True)
                if idx_l % 4 == 0:
                    push_sb(db["_v4_meta"])
        if not real:
            time.sleep(6.1)

    v9_champs.sort(key=lambda x: x[0], reverse=True)
    if v9_champs:
        new_mig = [g for _, g in v9_champs[:6] if len(g) == 13]
        merged_mig = new_mig + [m for m in migrant_pool if m not in new_mig]
        db["_v4_meta"]["_v9_migrants"] = merged_mig[:8]

    n_migrants = len(db["_v4_meta"].get("_v9_migrants", []))
    fm = (load_db() or {}).get("_v4_meta", {})
    if isinstance(fm, dict) and "_last_tournoi" in fm:
        db["_v4_meta"]["_last_tournoi"] = fm["_last_tournoi"]

    dur_min, rapport = build_report_and_logs(db, fm, t0, ligues_ok, ligues_skipped, records, total_paris, n_migrants, rec_m, rois_all, deltas_ligues, top_ligues, top_txt, v9_blocked=v9_blocked)
    push_sb(db["_v4_meta"])
    print(f"🏁 Terminé en {dur_min} min | {records} nouveaux records | 🛡️ {v9_blocked} V9 bloqués\n{rapport}", flush=True)

if __name__ == "__main__":
    main()

