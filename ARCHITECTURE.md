# 🏗️ Architecture Technique — SmartStake

Ce document présente l'architecture technique consolidée de **SmartStake** : le pipeline d'apprentissage nocturne anti-surapprentissage (`A → B → A`), la collecte multi-sources avec Vision IA, le banc d'essai Streamlit et l'infrastructure cloud sécurisée.

---

## 🔄 Vue d'ensemble des flux de données

```text
[ API-Football / TheSportsDB / OpenFootball ]
                    │ (Résultats réels uniquement — zéro cote implicite)
                    ▼
        [ Collecteurs & Normalisation ] ◄─── (Gemini Vision : OCR Pays/Drapeaux)
                    │ (Format Football-Data CSV)
                    ▼
    [ GitHub Actions (Cron 03:30 UTC) ]
       ├── 1. Tirage Nocturne A (5 étalons) & B (32 ligues mélangées) [nightly_ab_sampler.py]
       ├── 2. Entraînement B → Validation OOS → Verdict Étanchéité A [train_cloud.py]
       ├── 3. Auto-réparation génétique double-aveugle (hors A) [ai_self_heal.py]
       └── 4. Résolution Forward-Test & CLV pré-match [forward_tracker.py]
                    │ (Écriture serveur isolée via service_role)
                    ▼
          [ Supabase (RLS Actif) ]
                    │ (Lecture authentifiée par workspace)
                    ▼
        [ Application Streamlit ]
       ├── Labo IA & Banc d'Essai (10 Moteurs calibrés vs Amy)
       └── Générateur CSV à la demande (@st.cache_data)
```

---

## 1. Pipeline d'Apprentissage & Validation Hors-Échantillon (`A → B → A`)

L'architecture repose sur une séparation dynamique et hermétique des jeux de données afin d'éliminer tout biais de sélection ou de mémorisation :

* **Tirage nocturne dynamique & reproductible** (`nightly_ab_sampler.py`) :
  * **Renouvellement intégral chaque nuit** : Sélection aléatoire de **5 ligues étalons (A)** strictement disjointes de la nuit précédente (`_last_sample_a`) et mélange aléatoire de l'ordre d'entraînement des **32 ligues restantes (B)** via un `seed` UTC horodaté (`YYYYMMDDHH`).
  * **Contournement du cache sur A** : Les 5 ligues étalons de la nuit ne sont jamais verrouillées (`is_locked = False`), garantissant une réévaluation systématique des candidats sur un jeu de test frais.
* **Orchestration & étanchéité des migrants** (`train_cloud.py`, `auto_train_league.py`) :
  * **Isolation des migrants** : Seuls les champions issus de `B-train` alimentent en direct les pools `_v9_migrants` et `_v7_migrants` (`_push_live_migrant`). L'échantillon **A** agit uniquement comme juge impartial et ne contamine jamais le pool génétique.
  * **Pondération hybride** : Calcul du score final par mélange `55 % local (df_oos) / 45 % Échantillon A` (`_blend_local_and_a`) et mise en veille propre à `0.0 %` (Génération 0) pour tout candidat non validé.
* **Garde-fous statistiques harmonisés** (`auto_train_aba.py`, `auto_train_helpers.py`) :
  * **Validation multi-ligues** : Exigence d'activation sur **au moins 2 ligues distinctes** de l'échantillon A et d'un volume minimal de paris (`10` à `12` paris OOS cumulés).
  * **Neutralisation des outliers** : Bornage des rendements par ligue sur `[-50 %, +60 %]`, plafond global `_clamp_roi` et seuil de survie fixé à `-3.0 %` sur A.
* **Évaluation OOS stricte** (`apex.py`) :
  * Désactivation de l'exploration aléatoire lors de la phase de vérification (`is_eval_only = int(n_iter) <= 2`), garantissant que seul le candidat `seed_apex` calibré sur B est évalué sur `df_oos`.
* **Diagnostic nocturne auto-réparateur** (`ai_self_heal.py`) :
  * Analyse des erreurs sur les fichiers CSV d'entraînement en excluant strictement les ligues présentes dans l'Échantillon A de contrôle.
  * Proposition de mutations génétiques (`propose_candidate_genes`) et filtrage double-aveugle (`gain_after > gain_before` et `note_20` maintenue ou améliorée) avant notification utilisateur (`_ai_candidate_update`).
* **Journalisation & transparence** (`auto_train_report.py`, `ana_fwd.py`, `forward_tracker.py`) :
  * Traçabilité complète des runs nocturnes (`Seed`, ligues étalons **A**, variations par moteur) dans `_train_logs`.
  * Suivi Forward-Test & CLV pré-match horodaté en UTC (`logged_at_utc < kickoff_utc`) restreint aux 37 ligues officielles résolues chaque nuit (`CUSTOM`, `CUP` et `MIX` exclus).

---

## 2. Vision IA & Collecte Multi-Sources (1 100+ Compétitions)

* **Détection OCR par drapeaux & pays** (`ocr_vision.py`, `ocr_leagues.py`, `ocr_cotes.py`) :
  * Extraction du code et du nom de pays par **Gemini Vision** afin d'exclure les collisions homonymes (ex. *EAU Premier League* vs *Premier League* anglaise) et de déclencher le repli externe (`use_sportsdb`).
* **Générateur CSV sans cotes implicites** (`csv_builder_bot.py`, `sportsdb_bot.py`, `openfootball_bot.py`, `ana_sdb.py`) :
  * **Agrégation multi-sources** des résultats réels via **API-Football** (`x-apisports-key`, avec repli automatique sur les saisons disponibles au plan gratuit) et **TheSportsDB**.
  * **Normalisation** au format standard *Football-Data* (`Date`, `HomeTeam`, `AwayTeam`, `FTHG`, `FTAG`, `FTR`), alignement flou des noms de clubs (`difflib`), mise en cache `@st.cache_data` et export `.csv` direct.
  * **Intégrité des données** : Rejet strict de toute génération synthétique basée sur les cotes du bookmaker.

---

## 3. Labo IA & Banc d'Essai (Streamlit)

* **Évaluation unitaire sur Échantillon A** (`algo_studio_engines.py`, `algo_studio_bench_ui.py`) :
  * Comparaison à la carte des 10 moteurs calibrés (`V9 Genesis`, `V8 Oracle`, `V7 Apex`, `V6 Quant`, `V5 Darwin`, `V4`, `V3 Dixon-Coles`, `V2`, `Tony v2`, `Tony v1`) face aux modèles personnalisés (`Amy`).
  * Suivi temps réel par barre de progression (`st.progress`) et rendu tableau CSS adaptatif mobile.
* **Interface & Terminologie** (`algo_studio_steps.py`, `algo_studio_res.py`) :
  * Harmonisation terminologique française (*Anti-Surapprentissage*) et intégration directe du générateur CSV dans l'étape d'entraînement personnalisé.

---

## 4. Sécurité & Infrastructure Cloud

* **Base de données & Contrôle d'accès** (`database.py`, `cloud_io.py`) :
  * Activation du **Row-Level Security (RLS)** sur `public.smartstake_users` et `public.user_workspace`.
  * Déclencheur automatique (*Event Trigger*) appliquant le RLS sur toutes les futures tables créées.
  * Isolation complète des écritures serveur via la clé secrète `service_role`.
* **Automatisation CI/CD** (`.github/workflows/nightly.yml`) :
  * Exécution nocturne planifiée à `03:30 UTC` avec verrou de concurrence (`concurrency: smartstake-nightly-training`) empêchant toute collision d'écriture.
  * Injection éphémère des secrets (`trap 'rm -rf .streamlit/secrets.toml' EXIT`) et commit automatisé `[skip ci]` des poids validés.
