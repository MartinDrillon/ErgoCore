# Paramètre d'évaluation « ton voisin » — ajout général

- Date : 25 décembre 2026
- Code : `src/dispositions.py` (fonction `metriques_regularite`)
- Tableau des valeurs : [`reports/etudes/ton_voisin_2026-12-25.csv`](ton_voisin_2026-12-25.csv)
- Tests : `tests/test_dispositions.py`

## Définition

Deux touches sont dites **voisines** si leur distance physique est au plus **1,5 pas** (constante `SEUIL_VOISIN_PAS = 1.50`, identique à celle du « demi-ton voisin »).

Le nouveau paramètre **`part_ton_voisin`** mesure la part des intervalles d'un **ton entier** (deux demi-tons, `p → p+2`) dont les deux notes sont placées sur des touches voisines :

```
part_ton_voisin = nombre de (p, p+2) à distance ≤ 1,5 pas / nombre total de (p, p+2)
```

Il complète `part_demi_ton_voisin`, qui fait le même calcul pour les demi-tons (`p → p+1`). Sont également ajoutés `distance_moyenne_ton_pas` (distance physique moyenne d'un ton entier) et le pendant CSV `part_tons_voisins`/`ton_moyen_pas` dans les scripts d'évaluation. Plus haut est meilleur pour `part_ton_voisin` (0 = aucun ton voisin, 1 = tous les tons sont voisins).

## Ce que mesure ce paramètre

- **Clavier standard adapté** : 0 % de tons voisins — sur un clavier linéaire, un ton sépare deux touches (2 pas), au-delà de 1,5 pas.
- **Janko adapté** : 69 % de tons voisins — ses rangées de tons entiers rapprochent fortement les tons.
- **Wicki-Hayden adapté** : 76 % de tons voisins — ses quintes/quintes et tons voisins sont proches horizontalement, alors que ses demi-tons sont très éloignés (3 % de demi-tons voisins).
- **`candidat_armure`** : 28 % de tons voisins et 58 % de demi-tons voisins.

Le paramètre est donc **indépendant de la règle d'inversion à l'armure** et du corpus : il décrit uniquement la géométrie de la disposition. Il est calculé automatiquement par `metriques_regularite`, donc présent dans les sorties JSON des commandes `evaluer`, `sensibilite`, `optimiser_conflits`, `evaluer_inversion_armure` et `optimiser_armure`.

## Valeurs pour les dispositions existantes

Tri par `part_ton_voisin` décroissant (les colonnes complètes, dont les distances moyennes, sont dans le CSV).

| Disposition | Demi-tons voisins | Tons voisins |
|---|---:|---:|
| baseline_wicki_hayden_adapte | 3 % | 76 % |
| baseline_janko_adapte | 93 % | 69 % |
| baseline_utilisateur | 48 % | 36 % |
| poc_regulier | 72 % | 34 % |
| candidat_armure | 58 % | 28 % |
| pareto_lam2.0 | 68 % | 26 % |
| poc_libre | 27 % | 26 % |
| pareto_lam0.5 | 48 % | 17 % |
| duo | 40 % | 17 % |
| poc_solidaire | 57 % | 14 % |
| pareto_lam0.25 | 32 % | 12 % |
| baseline_standard_lineaire | 87 % | 0 % |

## Notes

- Les fichiers de résultats générés **avant** cet ajout (par exemple `reports/etudes/inversion_armure_2026-12-25/resultats_globaux.csv` et les anciens `reports/2026-12-25_duo/resultats/duo_validation_*.json`) ne contiennent pas encore la colonne `part_tons_voisins` ; leurs valeurs JSON de régularité, elles, sont recalculables avec `metriques_regularite`. Les prochaines exécutions des scripts l'incluront automatiquement.
- Le seuil de 1,5 pas est mutualisé avec le demi-ton voisin ; il n'est pas encore dans `config/` (comme l'ancien seuil du demi-ton voisin).
