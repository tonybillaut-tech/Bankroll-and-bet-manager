import time
import traceback
from cloud_io import load_leagues_config, fetch_league_csv, load_meta, save_meta
import apex

def run_init_v7():
    print("🚀 Démarrage Initialisation Unique : V7 Symbolic Symétrique")
    leagues = load_leagues_config()
    meta = load_meta() or {}
    
    total = len(leagues)
    updated = 0
    errors = 0

    for idx, lg in enumerate(leagues, 1):
        code = lg.get("code") or lg.get("id")
        name = lg.get("name", code)
        print(f"[{idx}/{total}] Ligue : {name} ({code})...")

        try:
            df = fetch_league_csv(lg)
            if df is None or len(df) < 65:
                print(f"  ⚠️ Données insuffisantes ({0 if df is None else len(df)} lignes), ignorée.")
                continue

            # Entraînement ciblé de V7 Symbolic symétrique
            v7_params = apex.train_symbolic_sym(df)
            if not v7_params:
                print("  ⚠️ Aucune formule valide retenue pour V7.")
                continue

            # Mise à jour isolée de V7 dans la méta de la ligue
            lg_meta = meta.setdefault(code, {})
            lg_meta["v7"] = v7_params
            lg_meta["v7_mode"] = "symbolic_gp_sym"
            lg_meta["v7_init_ts"] = int(time.time())

            updated += 1
            roi = v7_params.get("oos_roi", 0.0)
            print(f"  ✅ V7 Symbolic initialisé (ROI OOS : {roi:+.2f} %)")

        except Exception as e:
            errors += 1
            print(f"  ❌ Erreur sur {code} : {e}")
            traceback.print_exc()

    if updated > 0:
        save_meta(meta)
        print(f"\n💾 Sauvegarde Supabase terminée : {updated}/{total} ligues mises à jour ({errors} erreurs).")
    else:
        print("\n⚠️ Aucune mise à jour sauvegardée.")

if __name__ == "__main__":
    run_init_v7()
  
