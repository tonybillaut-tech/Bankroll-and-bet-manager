## [2026-12-29] — Élagage des Moteurs IA, Panier à Issue Ouverte & Persistance Mobile

### 1. Élagage & Refactorisation Modulaire des Moteurs IA
* **Concentration sur le noyau rentable (`algo_studio_engines.py`, `bt_top10.py`)** : Restriction de l'affichage actif, des podiums et des sélecteurs aux 4 moteurs rentables et généralistes (**`V7 Apex`**, **`V5 Darwin`**, **`V4 Méta`**, **`Tony v2`**).
* **Isolation des moteurs archivés (`auto_train_archived.py`, `auto_train_league.py`)** : Extraction de **`V6 Quant`**, **`V8 Oracle`** et **`V9 Genesis`** dans un module dédié en lecture seule (`TRAIN_ARCHIVED_ENGINES = False`), réduisant de ~60 % le temps d'exécution GitHub Actions tout en préservant l'intégralité des clés historiques Supabase, `_forward_ledger` et `_custom_algos_*`.

### 2. Panier à Issue Ouverte & Création de Combinés
* **Ajout au panier sans issue forcée (`ana_view.py`, `panier.py`, `panier_combo.py`)** : Enregistrement des matchs avec `"Pronostic": ""` (⚪ Issue ouverte) tout en conservant `Cotes3` et `Probs3`.
* **Sélecteur rapide 1 / N / 2 & modularisation** : Découpage de `panier.py` en `panier.py` et `panier_combo.py` ; sélection d'issue en un clic dans le panier avec recalcul automatique de l'Edge et de la mise Kelly pondérée.

### 3. Encart Unifié & Persistance Mobile de l'Analyse
* **Encart récapitulatif multi-étapes (`ana_ui.py`, `analyse.py`, `ana_wizard.py`, `ana_view.py`)** : Affichage centralisé (`format_match_summary` / `render_match_banner`) réunissant ligue, équipes, cotes 1 / N / 2, coup d'envoi et modèle IA employé (`• 🧠 {moteur}`) après OCR, à l'Étape 2/3, à l'Étape 3/3 Verdict et dans le Panier, avec restauration du CSS mobile d'origine.
* **Persistance Supabase de l'espace Analyse (`database.py`, `ana_draft.py`)** : Tunnel isolé `__ana_draft__` dans `_v4_meta` sauvegardant l'étape active (`ana_step`), la ligue, les équipes, les cotes, le coup d'envoi, `last_ana` et les DataFrames CSV externes (`custom_df`) contre les F5 et mises en veille mobiles.

### 4. Collecteur Multi-Sources Autonome & Audit Qualité
* **Suppression de SofaScore et Wikipédia (`csv_builder_bot.py`)** : Retrait définitif des connecteurs bloqués/bruités au profit de la fusion datée (Sites Clubs, Fédération, OpenFootball/SDB, Presse RSS).
* **Parseur RSS universel (`news_results_parser.py`, `news_results_bot.py`, `sportsdb_bot.py`)** : Découpage modulaire avec détection automatique des locales régionales (`pt-PT`, `fr-MA`, etc.), extraction des tokens distinctifs et acronymes de clubs sans maintenance manuelle, et équilibrage automatique des échantillons.
* **Garde-fou Qualité (`data_quality_guard.py`)** : Correction du bug pandas `dayfirst=True` sur les dates ISO `YYYY-MM-DD` (`_parse_dates_flexible`) et élargissement de la tolérance domicile/extérieur (`max_delta_allowed = 12`) pour les collectes ciblées par club.

### 5. OCR Mobile, Diagnostic & Protocole Auto-Train Labo (`A → B → A v4`)
* **Réinitialisation OCR mobile sans F5 (`ocr_mobile_pad.py`, `ocr_cotes.py`)** : Ajout d'un nonce dynamique sur l'iframe `components.html` et le pont `OCR_B64_BRIDGE_{nonce}`, avec remise à zéro de `fin.value` en JavaScript.
* **Correctifs NaN & Diagnostics (`algo_studio_engines.py`, `ana_bet_io.py`, `ana_blocks.py`, `check_tests.py`, `bt_top10.py`)** : Filtrage des cotes `NaN` et garde-fou `math.isfinite` dans le comparateur du Labo IA ; découpage d'`ana_blocks.py` avec callback `on_change` pour corriger `StreamlitWidgetAlreadyInstantiatedError` ; protection `if not rows:` dans `bt_top10.py` et validation complète des diagnostics (**8/8 OK**).
* **Alignement de l'Auto-Train nocturne sur le Labo IA (`auto_train_aba.py`, `auto_train_league.py`, `train_v4.py`)** : Pondération à 25 % local + 75 % Sample A, seuil minimum de 12 paris sur au moins 2 ligues hors-échantillon (`MIN_A_ROI = -2.0 %`), protection `np.isfinite` et réinitialisation propre `_strict_lab_aba_reset_v4`.

