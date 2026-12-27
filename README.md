# SmartStake — Architecture Technique & Pipeline Prédictif

**SmartStake** est une plateforme d'analyse quantitative et de modélisation prédictive dédiée aux paris sportifs. Elle combine un pipeline d'ingestion multi-sources résilient, un contrôle d'intégrité statistique strict, un laboratoire d'entraînement génétique hors-échantillon et un module de diagnostic avancé (ROI, CLV, analyse Contrarian).

---

## Architecture Globale

Le flux de données suit une architecture séquentielle en 4 étapes, garantissant qu'aucune donnée corrompue n'alimente les moteurs de prédiction :

```text
[Collecte Multi-Tiers] ──▶ [Garde-Fou Qualité (≥ 65/100)] ──▶ [Labo IA (A → B → A)] ──▶ [Analytics & Diagnostic]
  (csv_builder_bot.py)        (data_quality_guard.py)         (algo_studio_*.py)        (stats_*.py / check_tests.py)
```

---

## 1. Pipeline de Collecte Multi-Sources (`csv_builder_bot.py`)

Le collecteur interroge **6 sources organisées en 4 niveaux (Tiers)** en cascade. Les sources datées partielles sont fusionnées avant d'envisager un repli vers le niveau inférieur.

| Niveau | Modules | Sources & Mécanismes |
| :--- | :--- | :--- |
| **Tier 1** — APIs & Portails directs | `sofascore_bot.py`<br>`club_site_bot.py` | • Endpoints JSON directs (tournois et équipes).<br>• Résolution dynamique via **Wikidata (`P856`)** $\rightarrow$ extraction `JSON-LD SportsEvent` et flux calendaires `.ics`. |
| **Tier 2** — Fédérations & Bases ouvertes | `federation_bot.py`<br>`federation_parse.py`<br>`sportsdb_bot.py`<br>`sportsdb_lookup.py` | • Parseur **RFC 5545 (`.ics`)** et scraping HTML daté des fédérations.<br>• Intégration **OpenFootball** et résolution par identifiants officiels **TheSportsDB**. |
| **Tier 3** — Presse sportive RSS universelle | `news_results_bot.py` | • Détection régionale automatique (`en-AU`, `fr-MA`, `en-AE`, `es-419`, `pt-BR`, `en-SG`, `en-GB`, `fr`).<br>• Nettoyage lexical anti-médias et normalisation des variantes de noms de clubs.<br>• Filtrage des matchs isolés (`counts >= 2`) pour exclure coupes nationales et matchs amicaux. |
| **Tier 4** — Repli ultime | `wiki_league_bot.py` | • Extraction des tableaux de ligues Wikipédia (activé uniquement en dernier recours et soumis à validation stricte). |

---

## 2. Garde-Fou d'Intégrité Statistique (`data_quality_guard.py`)

Avant toute injection dans les modèles, la fonction `audit_match_df` évalue le jeu de données sur **100 points** selon 5 critères bloquants. **Seuil minimum de validation : `>= 65 / 100`.**

1. **Cohérence chronologique** : Rejet immédiat des dates synthétiques concentrées sur une fenêtre trop courte, des dates futures ou des saisons périmées (`> 150 jours`).
2. **Absence d'anomalies structurelles** : Détection et rejet des matchs miroirs (*Équipe A vs Équipe A*) et des scores aberrants.
3. **Réalisme statistique** : Vérification de la moyenne de buts par rencontre, contrainte dans l'intervalle plausible **`1.2 <= avg_goals <= 5.2`**.
4. **Symétrie Domicile / Extérieur** : Contrôle de l'équilibre de répartition des matchs joués à domicile et à l'extérieur par club.
5. **Couverture des cibles** : Vérification d'un historique minimum valide pour les deux équipes impliquées dans la prédiction.

---

## 3. Labo IA & Comparateur Hors-Échantillon

*Modules : `algo_studio_bench_ui.py`, `algo_studio_res.py`*

### Protocole Anti-Surapprentissage (`A → B → A`)
Pour éviter le surajustement (*overfitting*) sur les données historiques, l'entraînement génétique suit une validation croisée stricte :
1. **Évaluation initiale (Échantillon A)** : Mesure de la performance de base (*baseline*) avant optimisation.
2. **Entraînement génétique (Échantillon B)** : Évolution des poids et hyperparamètres sur un jeu de données distinct.
3. **Validation finale (Échantillon A)** : Test hors-échantillon pur pour confirmer le gain réel de généralisation.

### Comparateur Universel (Étape 3)
Benchmarking direct côte à côte entre le modèle généré en laboratoire et les **10 moteurs de référence** de SmartStake (`V2` à `V9`, `Tony v1`, `Tony v2`) évalués sur le même **Échantillon A** selon 5 indicateurs clés :
* **Note globale (`/20`)**
* **Volume de paris détectés**
* **Taux de réussite (`%`)**
* **ROI (`%`)**
* **Gain net (`€`)**

---

## 4. Statistiques, Analyse Contrarian & Auto-Diagnostic

* **Analyse Contrarian vs Consensus (`stats_contrarian.py`)** : Quantifie la surperformance réelle des modèles lorsqu'ils prennent position contre le favori des bookmakers ou lorsque la probabilité estimée dépasse la probabilité implicite juste d'au moins **`+8 %`** (*Value Bet* strict).
* **Synthèse Dynamique (`stats_tables.py`, `stats_perso.py`)** : Génération automatique de commentaires analytiques sous les tableaux de résultats, mettant en évidence les ligues et moteurs les plus performants ainsi que les points faibles (suivi **ROI** et **Closing Line Value — CLV**).
* **Surveillance & Intégrité du Code (`check_tests.py`)** : Suite de tests automatisés vérifiant la présence, la syntaxe et la cohérence fonctionnelle des **31 fichiers critiques** et **28 modules** de l'application.

---

## Vérification & Maintenance

Pour lancer un diagnostic complet de l'architecture avant déploiement ou après modification d'un module :

```bash
python check_tests.py
```
