# Architecture Technique — SmartStake

**SmartStake** est une plateforme d'aide à la décision et de gestion de bankroll dédiée aux paris sportifs (`1N2`, `DNB`, Doubles Chances). Son architecture repose sur trois piliers : **l'autonomie totale des données** (sans API commerciale à quotas), **la rigueur scientifique anti-overfitting**, et **une ergonomie mobile résiliente**.

---

## 1. Vue d'ensemble des modules

```text
SmartStake/
├── onglets/                  # Vues principales de l'application (9 onglets)
│   ├── analyse.py            # Parcours d'analyse de match + OCR
│   ├── simulation.py         # Routeur Top 10 IA & Tournoi Multi-IA
│   └── ...                   # Panier, Capital, Stats, Labo IA, Guide, Charte, VIP
├── ocr_vision.py             # Compression mobile, formatage horaire & appel Gemini Vision
├── ocr_leagues.py            # Filtrage géographique, divisions & matching d'équipes
├── ocr_cotes.py              # Orchestration OCR, contrôle TRJ/overround & pont UI
├── clv_bookmaker.py          # Mise à jour automatique de la Closing Line Value (CLV)
├── csv_builder_bot.py        # Orchestrateur de collecte & fusion multi-sources
├── sportsdb_bot.py           # Connecteur OpenFootball + TheSportsDB API
├── wiki_league_bot.py        # Connecteur Wikipédia (MediaWiki API + parseur HTML pur Python)
├── custom_algo.py            # Moteur prédictif à 7 gènes (4 formules + cartons rouges)
├── custom_algo_bt.py         # Moteur de backtest historique & calcul drawdown/mise
├── algo_studio_lab.py        # Optimisation génétique & validation out-of-sample
├── algo_studio_bg.py         # Gestionnaire de threads serveur verrouillés par utilisateur
├── algo_studio_worker.py     # Exécution asynchrone & persistance progressive
├── algo_studio_io.py         # Synchronisation Supabase (user_workspace) & import/export JSON
├── bt_tournoi.py             # Suivi temps réel GitHub Actions (tournoi.yml)
└── bt_tournoi_wizard.py      # Parcours séquentiel (Wizard 3 étapes) du Tournoi Multi-IA
```

---

## 2. Pipeline Data, Vision IA & Suivi CLV

### 2.1 Lecture visuelle des captures bookmaker (`ocr_vision.py`, `ocr_leagues.py`, `ocr_cotes.py`)
* **Pré-traitement mobile (`shrink_image`)** : Redimensionnement haute qualité (`960px` LANCZOS, JPEG qualité `75`) préservant la lisibilité des drapeaux et des décimales tout en maintenant une latence réseau minimale.
* **Extraction structurée (`call_gemini_ocr`)** : Appel en cascade sur `gemini-3.5-flash-lite` → `gemini-3.5-flash` → `gemini-3-flash` avec sortie JSON stricte (`temperature=0.0`), forcing IPv4 (`socket.AF_INET`) et normalisation robuste des décimales.
* **Filtrage & résolution de compétitions (`ocr_leagues.py`)** :
  * Normalisation Unicode/ASCII et détection par frontières de mots (`_has_token`) pour éliminer les faux positifs de sous-chaînes.
  * Identification des championnats domestiques, coupes (`is_cup` avec résolution séparée `home_ligue` / `away_ligue`), divisions 2 et exclusion stricte des ligues hors-liste (Pays de Galles, Australie, Émirats, Maroc, etc.).
  * Déduplication automatique des équipes en cas de derby (`match_teams_in_league`).
* **Contrôle d'intégrité (`ocr_cotes.py`)** : Vérification mathématique de la somme des probabilités implicites (`0.98 ≤ 1/c1 + 1/cn + 1/c2 ≤ 1.25`) pour rejeter toute inversion de colonnes ou lecture aberrante, avec cache `@st.cache_data` isolé par utilisateur.

### 2.2 Suivi CLV automatisé (`clv_bookmaker.py`)
* À chaque capture bookmaker validée, recherche sécurisée dans les paris en cours ou le panier de l'utilisateur authentifié (`_resolve_uid`).
* Calcul synthétique de la cote de clôture sur `1N2`, `DNB` et Doubles Chances (`1X`, `X2`, `12`), puis mise à jour simultanée de la **CLV brute** (`clv_percent`) et de la **CLV dé-marginée** (`clv_fair_percent`).

### 2.3 Collecteur multi-sources souverain (`csv_builder_bot.py`, `sportsdb_bot.py`, `wiki_league_bot.py`)
* **Cascade automatique sans clé API payante** :
  1. **Football-Data** (35 ligues européennes et mondiales principales).
  2. **OpenFootball** (`fetch_openfootball_df`).
  3. **TheSportsDB** (`auto_fetch_sportsdb_df` : recherche par ligue, saison et historique d'équipe avec filtrage des homonymes et équipes féminines).
  4. **Wikipédia** (`fetch_wiki_league_df` : interrogation de l'API officielle MediaWiki et extraction des grilles de résultats symétriques en Python pur sans dépendance HTML externe).
* **Fusion & alignement** : Validation de la présence effective des deux équipes dans le jeu de données (`_has_both_teams`), fusion et déduplication automatique lorsque la première source est partielle (`< 40` matchs), et alignement flou calibré (`seuil ≥ 0.58–0.62`).

---

## 3. Moteur Prédictif, Backtest & Validation Scientifique

### 3.1 Génome prédictif à 7 gènes (`custom_algo.py`, `custom_algo_bt.py`)
Chaque modèle personnalisé est défini par un génome compact :
* `formula` : `hybrid` (linéaire V/N/D + Poisson), `poisson_rel` (forces attaque/défense relatives + correction Dixon-Coles), `momentum_gd` (dynamique pondérée + différence de buts) ou `consensus_geo` (moyenne géométrique).
* `window` (5 à 16 matchs), `vnd_weight` (0.0 à 1.0), `home_boost` (0.80 à 1.50), `draw_sens` (0.70 à 1.35), `decay` (0.85 à 1.00) et `min_prob` (45 à 58 %).
* Intégration des pénalités de cartons rouges/suspensions (`custom_algo_red.py`) et dimensionnement des mises via critère de Kelly pondéré (`sizing.py`).
* **Backtest résilient (`run_custom_backtest`)** : Fallback en cascade sur les colonnes de cotes (`B365` → `Avg` → `PS` → `Max` → `BW` → cotes neutres) pour éviter les rejets silencieux liés aux valeurs `NaN`, avec suivi de l'exposition (`mise`) et du drawdown maximal (`max_dd`).

### 3.2 Protocole expérimental A → B → A en double-aveugle (`algo_studio_lab.py`)
1. **Référence sur A** : Évaluation initiale du modèle sur un échantillon **A** (4 ligues étalons tirées au sort ou bankroll réelle).
2. **Optimisation & validation sur B (`B ≠ A`)** : Exploration aléatoire dédupliquée + affinage local autour du top 3 sur un échantillon **B** strictement disjoint, avec score composite pénalisant le drawdown et la variance inter-ligues (`mean_sc - 0.35 * std_sc`), suivi d'une validation out-of-sample.
3. **Validation finale sur A & Forward-Test** : Contrôle à l'aveugle sur **A** avant activation en production, complété par une journalisation horodatée avant coup d'envoi (`logged_at_utc < kickoff_utc`).

---

## 4. Ergonomie Séquentielle (Wizard) & Résilience Mobile

### 4.1 Parcours séquentiels épurés (`ana_wizard.py`, `algo_studio.py`, `bt_tournoi_wizard.py`)
* Remplacement des formulaires longs par des parcours en **3 étapes verrouillables** (`1 écran = 1 étape`) sur **Analyse**, **Labo IA** et **Simulation / Tournoi Multi-IA**.
* Navigation fluide adaptée aux écrans mobiles (`← Retour`, `🔄 Nouvelle analyse`, `🔄 Nouveau tournoi`, `🔄 Nouveau cycle`).

### 4.2 Exécution asynchrone & persistance Supabase (`algo_studio_bg.py`, `algo_studio_worker.py`, `algo_studio_io.py`)
* **Threads serveur isolés** : Les entraînements lourds s'exécutent dans des threads Python protégés par verrou (`threading.Lock`), indexés par identifiant utilisateur (`user:<ukey>`) avec timeout de sécurité (`420s`) contre tout blocage.
* **Reprise sans perte** : Sérialisation JSON sécurisée (`_to_json_safe`, `_sanitize_genes`) et sauvegarde atomique dans la table `user_workspace` (Supabase), garantissant la continuité complète après un verrouillage d'écran, un changement d'application mobile ou un rafraîchissement de page.
