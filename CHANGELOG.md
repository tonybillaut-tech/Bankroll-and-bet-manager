# Changelog

Toutes les modifications notables apportées au projet **SmartStake** sont documentées dans ce fichier.
Le format est basé sur [Keep a Changelog](https://keepachangelog.com).

---

## - 2026-12-24

### Ajouté
- **Protocole Nocturne A → B → A (`nightly_ab_sampler.py`)** :
  - Tirage dynamique quotidien via un seed UTC horodaté (`YYYYMMDDHH`) de 5 ligues étalons **A** (garanties différentes de la veille via `_last_sample_a`).
  - Mélange aléatoire des 32 ligues d'entraînement **B** (`rng.shuffle`) à chaque cycle.
- **Pondération & seuils multi-ligues (`auto_train_league.py`, `auto_train_aba.py`, `auto_train_helpers.py`)** :
  - Calcul du score final par mélange **55 % local (`df_oos`) / 45 % Échantillon A**.
  - Exigence d'activation sur au moins **2 ligues distinctes** de A et bornage des rendements par ligue sur `[-50 %, +60 %]`.
- **Traçabilité des entraînements (`auto_train_report.py`)** :
  - Journalisation systématique du Seed UTC, des 5 ligues étalons A et des deltas par moteur dans `_train_logs`.
- **Collecte Multi-Sources & Vision IA (`ocr_vision.py`, `csv_builder_bot.py`)** :
  - Détection automatique pays/drapeaux via Gemini Vision pour lever les ambiguïtés homonymes.
  - Agrégation de résultats réels via API-Football et TheSportsDB au format Football-Data.
- **Suivi Forward-Test & CLV (`forward_tracker.py`)** :
  - Horodatage pré-match strict en UTC (`logged_at_utc < kickoff_utc`) restreint aux 37 ligues officielles.

### Modifié
- **Purification du génome V9 Genesis (`genesis.py`, `genesis_core.py`, `auto_train_v9.py`)** :
  - Réduction du génome de 13 à **12 gènes** (suppression du 13e gène polyvalence, rendu redondant par la pondération fixe 55/45) avec compatibilité ascendante automatique (`_normalize_genes`) pour les anciens génomes à 11 ou 13 gènes.
  - Évaluation OOS déterministe (`is_eval_only`) : désactivation de l'exploration aléatoire lors des tests (`n_gen <= 1`) et abaissement du plancher de features OOS de 25 à 3.
  - Mise en veille propre à `0.0 %` (Génération 0) pour les candidats rejetés.
- **Étanchéité des échantillons (`train_cloud.py`)** :
  - Contournement systématique du verrou de cache (`is_locked = False`) pour les 5 ligues de l'échantillon A.
  - Alimentation en direct de `_v9_migrants` et `_v7_migrants` (`_push_live_migrant`) réservée exclusivement aux champions issus de B.
- **Diagnostic Auto-Réparateur (`ai_self_heal.py`)** :
  - Exclusion automatique des CSV appartenant à l'Échantillon A avant la recherche d'erreurs.
  - Validation double-aveugle (`gain` et `note_20`) et calcul du différentiel réel `roi_delta = roi_after - roi_before`.

### Corrigé
- **Comptabilité V9 Genesis (`genesis_core.py`)** : Déduction systématique de la mise (`-m`) en cas de match nul (`D`) lors d'un pari `H` ou `A`.
- **Biais petits échantillons OOS (`auto_train_v9.py`)** : Suppression de la pénalité artificielle de `-25.0 %` (`true_roi` désormais calculé dès `bets > 0`).
- **Intégrité des données (`csv_builder_bot.py`)** : Rejet strict des données synthétiques dérivées des cotes bookmakers.

### Sécurité & Infrastructure
- **Workflow GitHub Actions (`.github/workflows/nightly.yml`)** :
  - Planification cron quotidienne à `03:30 UTC` avec verrou de concurrence (`concurrency: smartstake-nightly-training`).
  - Nettoyage garanti de `.streamlit/secrets.toml` via `trap ... EXIT` et commits automatiques marqués `[skip ci]`.
- **Base de données Supabase** :
  - Activation de Row-Level Security (RLS) sur `smartstake_users` et `user_workspace` avec Event Trigger automatique et isolation des écritures serveur via `service_role`.
