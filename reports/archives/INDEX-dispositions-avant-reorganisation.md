# Index des résultats de dispositions (archive)

> **Archive :** ce fichier conserve l'index tel qu'il existait avant la réorganisation des rapports du 25 décembre 2026. Les chemins cités ci-dessous sont historiques ; l'index à jour est [`reports/README.md`](../README.md).

Dernière mise à jour : 25 décembre 2026.

Ce dossier contient plusieurs générations de résultats, avec des corpus, des géométries et des règles différents. Pour éviter de mélanger les chiffres, ce fichier dit ce que contient chaque famille de fichiers.

## Paramètre d'évaluation ajouté : « ton voisin »

- **Rapport :** [`../parametre-ton-voisin-2026-12-25.md`](../parametre-ton-voisin-2026-12-25.md)
- **Tableau :** [`ton_voisin_2026-12-25.csv`](ton_voisin_2026-12-25.csv)
- **Définition :** `part_ton_voisin` = part des intervalles d'un ton entier (`p → p+2`) dont les touches sont voisines (≤ 1,5 pas), pendant de `part_demi_ton_voisin`.
- **Portée :** calculé dans `metriques_regularite` (`src/dispositions.py`), donc présent dans toutes les évaluations et optimisations ; sorties CSV mises à jour.

## Dernière optimisation : disposition taillée pour la règle d'inversion

- **Rapport de synthèse :** [`../optimisation-armure-2026-12-25.md`](../optimisation-armure-2026-12-25.md)
- **Dossier :** [`armure_2026-12-25/`](armure_2026-12-25/)
- **Disposition :** `candidat_armure.json` (page graphique : `reports/schemas/candidat_armure.html`)
- **Corpus de la passe :** instantané figé de 385 fichiers convertis / 380 pièces analysées (5 exclusions : 1 rythme non mesuré, 4 `a_trancher`), 315 990 notes analysées, 72 146 notes déplacées par l'inversion
- **Partage :** 296 pièces d'entraînement (251 846 notes) / 84 pièces de validation (64 144 notes), graine de partage 20261225 ; optimisation sur l'entraînement seul, validation évaluée une fois après figement
- **Règle :** inversion à l'armure écrite active ; priorité conflits ×15, régularité 0,65, 12 départs × 30 000 échanges, graine 20261229
- **Géométrie / ergonomie :** `config/geometry/_modele.yaml` révisée + `config/ergonomie.yaml` ; tempo 60 BPM, répétition 0
- **Fichiers :** `candidat_armure.json`, `optimisation_armure.json`, `audit_armure.csv/.json`, `exploration_train.csv`, `resultats_train.csv/.json`, `resultats_validation.csv/.json`, `resultats_train_candidat.csv`

## Recalcul comparatif (sans nouvelle optimisation) : avec inversion à l'armure écrite

- **Rapport de synthèse :** [`../inversion-armure-2026-12-25.md`](../inversion-armure-2026-12-25.md)
- **Dossier :** [`inversion_armure_2026-12-25/`](inversion_armure_2026-12-25/)
- **Corpus :** 372 pièces analysées, 312 494 notes sans inversion / 312 433 avec inversion (instantané du 25 décembre 2026 ; 135 entrées de catalogue pas encore converties)
- **Géométrie :** `config/geometry/_modele.yaml` révisée le 25 décembre 2026
- **Règles :** `config/ergonomie.yaml` ; tempo 60 BPM ; pénalité de répétition 0 (fournie car `null` dans `config/`) ; colonnes 2–7
- **Pondération :** école → compositeur → recueil → notes
- **Règle :** évaluation de **toutes** les dispositions existantes, **sans inversion** puis **avec inversion** de la naturelle et de l'altérée selon l'armure écrite ; deux modes : main fixe et après redistribution
- **Fichiers :**
  - `resultats_globaux.csv` : tableau plat, trié par conflits croissants puis coût croissant
  - `comparaison_inversion.csv` : écarts sans/avec inversion et changements de rang
  - `par_ecole.csv`, `par_compositeur.csv` : détails par école et par compositeur
  - `resultats_inversion_armure.json` : résultats complets

## Dispositions (fichiers de layout, pas des résultats)

Ces JSON décrivent une disposition ; ils ne dépendent pas du corpus ni de la règle d'évaluation :

| Fichier | Rôle | Origine |
|---|---|---|
| `baseline_standard_lineaire.json` | baseline | ordre chromatique adapté à la grille |
| `baseline_janko_adapte.json` | baseline | Janko adapté |
| `baseline_wicki_hayden_adapte.json` | baseline | Wicki-Hayden adapté |
| `baseline_utilisateur.json` | baseline | keymap du clavier de l'utilisateur adapté à `_modele.yaml` |
| `poc_libre.json` | exploration | premier POC sans régularité |
| `poc_regulier.json` | candidat | POC avec régularité λ = 1 |
| `poc_solidaire.json` | exploration | POC avec même doigté relatif aux deux mains |
| `duo.json` | candidat | optimisation conflits ×9, régularité 0,65 |
| `pareto_lam0.25.json`, `pareto_lam0.5.json`, `pareto_lam2.0.json` | exploration | courbe de compromis λ |
| `_modele.json` | modèle | exemple de disposition plate |

Les pages HTML de `reports/schemas/` montrent ces dispositions (touches, doigts, efforts) ; elles ne montrent pas les résultats des évaluations.

## Résultats historiques (à ne pas comparer directement au résultat courant)

| Fichier / famille | Date | Corpus | Géométrie | Règle armure | Usage |
|---|---|---|---|---|---|
| `resultats_poc_2026-12-24.json` | 24 déc. | 295 pièces / 242 891 notes | ancienne `_modele.yaml` | sans inversion | première passe POC |
| `resultats_poc_2026-12-25.json` | 25 déc. | 295 pièces / 242 891 notes | `_modele.yaml` révisée | sans inversion | recalcul après révision des agilités/efforts |
| `resultats_pareto_lam0.25.json`, `resultats_pareto_lam0.5.json`, `resultats_pareto_lam2.0.json` | 25 déc. | 295 pièces | `_modele.yaml` révisée | sans inversion | courbe de régularité |
| `duo_train_60_0.json`, `duo_validation_60_0.json`, `duo_validation_60_2.json`, `duo_validation_100_0.json` | 25 déc. | 184 entraînement / 111 validation (instantané 295) | `_modele.yaml` révisée | sans inversion | `duo` et comparateurs ; pondération par recueil |
| `evaluation_baseline_utilisateur_2026-12-25.json` | 25 déc. | 295 pièces | `_modele.yaml` révisée | sans inversion | évaluation du keymap utilisateur |
| `sensibilite_2026-12-24.json`, `sensibilite_2026-12-25.json`, `sensibilite_baseline_utilisateur_2026-12-25.json` | 24–25 déc. | 295 pièces | selon passe | sans inversion | sensibilité tempo 60/90/120 et répétition 0/5/10 |

Rapports historiques associés : `../poc-disposition-2026-12-24.md`, `../recalcul-geometrie-2026-12-25.md`, `../baseline-utilisateur-2026-12-25.md`. La page `../schemas/duo_bilan.html` est issue de `duo_validation_60_0.json` (sans inversion, instantané 295 pièces).

## Règle de construction

La présente passe a été produite par :

```bash
python3 src/evaluer_inversion_armure.py --repetition-penalite 0 --tempo-bpm 60 --date 2026-12-25
```

Les tests sont dans `tests/test_dispositions.py` (dont les cas de permutation à l'armure).
