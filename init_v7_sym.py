import traceback
from cloud_io import LIGUES, fetch_data, push_sb
from database import load_db
from apex import evolve_apex

def run_init_v7():
    print("🚀 Démarrage Initialisation Unique : V7 Symbolic Symétrique", flush=True)
    db = load_db() or {}
    raw = db.get("_v4_meta") or {}
    meta = raw.get("v4_meta") if isinstance(raw.get("v4_meta"), dict) else raw
    if not isinstance(meta, dict):
        meta = {}

    total = len(LIGUES)
    updated = 0
    errors = 0

    for idx, (fd, csv_code) in enumerate(LIGUES.items(), 1):
        print(f"[{idx}/{total}] Ligue {fd} ({csv_code})...", flush=True)
        try:
            df, _ = fetch_data(fd, csv_code)
            if df is None or len(df) < 65:
                print(f"  ⚠️ Données insuffisantes ({0 if df is None else len(df)} lignes), ignorée.", flush=True)
                continue

            split_idx = max(65, int(len(df) * 0.70))
            df_train = df.iloc[:split_idx].reset_index(drop=True)
            df_oos = df.iloc[max(0, split_idx - 60):].reset_index(drop=True)

            old = meta.get(fd) if isinstance(meta.get(fd), dict) else {}
            fg = old.get("darwin_genes")
            fq = old.get("quant_params")

            bax, _, _ = evolve_apex(df_train, darwin_genes=fg, quant_params=fq, seed_apex=None, n_iter=60)
            _, rax, pax = evolve_apex(df_oos, darwin_genes=fg, quant_params=fq, seed_apex=bax, n_iter=1)

            if not bax:
                print("  ⚠️ Aucune formule valide générée.", flush=True)
                continue

            lg_meta = meta.setdefault(fd, {})
            lg_meta["apex_params"] = bax
            lg_meta["apex_roi"] = round(float(rax), 1)
            lg_meta["apex_paris"] = int(pax)

            updated += 1
            print(f"  ✅ V7 Symbolic initialisé (ROI OOS : {rax:+.1f} % | {pax} paris)", flush=True)

        except Exception as e:
            errors += 1
            print(f"  ❌ Erreur sur {fd} : {e}", flush=True)
            traceback.print_exc()

    if updated > 0:
        push_sb(meta)
        print(f"\n💾 Sauvegarde Supabase terminée : {updated}/{total} ligues mises à jour ({errors} erreurs).", flush=True)
    else:
        print("\n⚠️ Aucune mise à jour sauvegardée.", flush=True)

if __name__ == "__main__":
    run_init_v7()
    
