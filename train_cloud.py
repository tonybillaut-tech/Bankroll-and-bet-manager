import random
import time
from database import load_db
from cloud_io import LIGUES, fetch_data, push_sb
from auto_train_league import MIN_NEW_MATCHES, get_unseen_split, process_league
from auto_train_report import KEYS_10, LABELS_10, build_report_and_logs
from forward_tracker import settle_forward_ledger
from genesis_core import _build_eval_dataset
from sim_utils import reliable_score

def _pick_sample_a_codes(all_codes: list, n_sample: int = 5) -> set:
    cup_tags = ("CUP", "CL", "EL", "ECL", "CHAMPIONS", "EUROPA")
    pool = [c for c in all_codes if not any(t in str(c).upper() for t in cup_tags)]
    if len(pool) < n_sample:
        pool = list(all_codes)
    return set(random.sample(pool, k=min(n_sample, len(pool))))

def main():
    t0, db = time.time(), load_db()
    if "_v4_meta" not in db or not isinstance(db["_v4_meta"], dict):
        db["_v4_meta"] = {}

    # Remise à zéro complète depuis la Génération 0 pour le protocole A -> B -> A harmonisé v3 (bornage ROI + veille G0)
    if not db["_v4_meta"].get("_strict_aba_reset_v3"):
        prev_ledger = db["_v4_meta"].get("_forward_ledger") if isinstance(db["_v4_meta"].get("_forward_ledger"), list) else []
        db["_v4_meta"] = {
            "_v9_clean_init_v2": True,
            "_strict_walkforward_init_v1": True,
            "_strict_walkforward_10m_v1": True,
            "_v9_poly_13g_reset_v1": True,
            "_strict_aba_reset_v3": True,
            "_v9_migrants": [],
            "_v7_migrants": [],
            "_forward_ledger": prev_ledger,
        }
        push_sb(db["_v4_meta"])
        print("🔄 Remise à zéro complète effectuée : reprise depuis la Génération 0 (Protocole A -> B -> A harmonisé v3).", flush=True)

    raw_mig = db["_v4_meta"].get("_v9_migrants")
    migrant_pool = [m for m in raw_mig if isinstance(m, (list, tuple)) and len(m) == 13] if isinstance(raw_mig, list) else []
    raw_v7_mig = db["_v4_meta"].get("_v7_migrants")
    v7_migrants = [m for m in raw_v7_mig if isinstance(m, dict) and m.get("mode") == "symbolic_gp_sym"] if isinstance(raw_v7_mig, list) else []

    # 1. Pré-chargement aléatoire de l'Échantillon A (5 ligues étalons disjointes de B)
    all_codes = list(LIGUES.keys())
    sample_a_codes = _pick_sample_a_codes(all_codes, n_sample=5)
    prefetched, fetched_dfs = {}, {}
    ref_datasets, ref_dfs = {}, {}

    print(f"🎲 Tirage Échantillon A (référence & verdict) : {', '.join(sorted(sample_a_codes))}", flush=True)
    for fd_a in sorted(sample_a_codes):
        df_a, real_a = fetch_data(fd_a, LIGUES[fd_a])
        prefetched[fd_a] = (df_a, real_a)
        if len(df_a) >= 65:
            fetched_dfs[fd_a] = df_a
            sub_ref = df_a.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(180).reset_index(drop=True)
            ref_datasets[fd_a] = _build_eval_dataset(sub_ref)
            ref_dfs[fd_a] = sub_ref
        if not real_a:
            time.sleep(6.1)

    # 2. Ordre de traitement : d'abord les ligues B (strictement disjointes de A), puis les ligues A
    ordered_codes = [c for c in all_codes if c not in sample_a_codes] + [c for c in all_codes if c in sample_a_codes]

    records = ligues_ok = ligues_skipped = total_paris = v9_blocked = 0
    rec_m = {k: 0 for k in KEYS_10}
    rois_all = {k: [] for k in KEYS_10}
    deltas_ligues = {k: [] for k in KEYS_10}
    v9_champs, v7_champs, top_ligues = [], [], []
    top_txt, top_roi = "—", -999.0

    for idx_l, fd in enumerate(ordered_codes, 1):
        tag_ab = "A-ref" if fd in sample_a_codes else "B-train"
        print(f"⏳ [{idx_l}/{len(ordered_codes)}] {fd} ({tag_ab})...", flush=True)
        if fd in prefetched:
            df, real = prefetched[fd]
        else:
            df, real = fetch_data(fd, LIGUES[fd])

        if len(df) >= 65:
            fetched_dfs[fd] = df
            ligues_ok += 1
            old = db["_v4_meta"].get(fd, {})
            split_idx, n_new, latest_sig = get_unseen_split(df, old)

            # Garantit que lors de l'entraînement sur une ligue B, A ne contient jamais B
            cur_ref_ds = {k: v for k, v in ref_datasets.items() if k != fd}
            cur_ref_dfs = {k: v for k, v in ref_dfs.items() if k != fd}

            if old.get("trained") and old.get("genesis_genes") and n_new < MIN_NEW_MATCHES:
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
                if isinstance(old.get("apex_params"), dict) and int(old.get("apex_paris", 0)) >= 4:
                    v7_champs.append((reliable_score(rois["v7"], int(old.get("apex_paris", 0))), old["apex_params"]))
                ts, tn = max([(rois[k], lbl) for lbl, k in LABELS_10])
                top_ligues.append((ts, f"{fd} ({tn} {ts:+.1f}%)"))
                if ts > top_roi:
                    top_roi, top_txt = ts, f"{fd} ({tn} {ts:+.1f}%)"
                print(f"🔒 [{idx_l}/{len(ordered_codes)}] {fd}: verrouillé ({n_new}/{MIN_NEW_MATCHES} nouveaux matchs)", flush=True)
            else:
                meta_entry, rois, paris, rec_inc, deltas, champ, blocked, v7_c = process_league(
                    fd, df, old, migrant_pool, split_idx, latest_sig, db=db, ref_datasets=cur_ref_ds, v7_migrants=v7_migrants, ref_dfs=cur_ref_dfs
                )
                v9_blocked += blocked
                for k in KEYS_10:
                    rec_m[k] += rec_inc[k]
                    records += rec_inc[k]
                    rois_all[k].append(rois[k])
                    if k in deltas:
                        deltas_ligues[k].append(deltas[k])
                if champ is not None:
                    v9_champs.append(champ)
                if v7_c is not None:
                    v7_champs.append(v7_c)
                total_paris += paris
                ts, tn = max([(rois[k], lbl) for lbl, k in LABELS_10])
                top_ligues.append((ts, f"{fd} ({tn} {ts:+.1f}%)"))
                if ts > top_roi:
                    top_roi, top_txt = ts, f"{fd} ({tn} {ts:+.1f}%)"
                db["_v4_meta"][fd] = meta_entry
                print(f"✅ [{idx_l}/{len(ordered_codes)}] {fd} ({tag_ab}, +{n_new} vierges): V3={rois['v3']}% | V4={rois['v4']}% | V7={rois['v7']}% | V9={rois['v9']}% | Tv2={rois['tv2']}%", flush=True)
                if idx_l % 4 == 0:
                    push_sb(db["_v4_meta"])
        if fd not in prefetched and not real:
            time.sleep(6.1)

    v9_champs.sort(key=lambda x: x[0], reverse=True)
    if v9_champs:
        new_mig = [g for _, g in v9_champs[:6] if len(g) == 13]
        merged_mig = new_mig + [m for m in migrant_pool if m not in new_mig]
        db["_v4_meta"]["_v9_migrants"] = merged_mig[:8]

    v7_champs.sort(key=lambda x: x[0], reverse=True)
    if v7_champs:
        new_v7 = [cfg for _, cfg in v7_champs[:5]]
        merged_v7 = new_v7 + [m for m in v7_migrants if m not in new_v7]
        db["_v4_meta"]["_v7_migrants"] = merged_v7[:6]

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
        print(f"⏱️ Forward-Test : {n_settled} pronostic(s) pré-match résolu(s) automatiquement.", flush=True)

    dur_min, rapport = build_report_and_logs(db, fm, t0, ligues_ok, ligues_skipped, records, total_paris, n_migrants, rec_m, rois_all, deltas_ligues, top_ligues, top_txt, v9_blocked=v9_blocked)
    push_sb(db["_v4_meta"])
    print(f"🏁 Terminé en {dur_min} min | {records} nouveaux records | 🛡️ {v9_blocked} V9 bloqués\n{rapport}", flush=True)

if __name__ == "__main__":
    main()
