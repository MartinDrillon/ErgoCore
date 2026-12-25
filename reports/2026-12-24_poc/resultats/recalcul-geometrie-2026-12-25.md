# Recalcul après révision de la géométrie — 25 décembre 2026

- Date de la passe : 25 décembre 2026
- Scripts : `src/dispositions.py` et `src/optimiser_conflits.py`
- Géométrie : `config/geometry/_modele.yaml` (modifiée le 25 décembre 2026)
- Règles : `config/ergonomie.yaml`
- Corpus utilisé : instantané des **295 pièces / 242 891 notes** des passes précédentes, pour comparer à géométrie et corpus identiques. Le catalogue s'enrichit en parallèle : ces chiffres ne portent pas encore sur les nouvelles pièces.
- Paramètres : tempo 60 BPM, pénalité de répétition 0 (valeur `null` dans `config/`, donc fournie explicitement en sensibilité), aucune permutation à l'armure, notes hors étendue écartées et jamais transposées.

## Ce qui a changé dans la géométrie

| Paramètre | Avant | Après |
|---|---:|---:|
| Agilité du pouce | 1,0 | **0,9** |
| Agilité de l'auriculaire | 0,6 | **0,5** |
| Effort `c7_l2` | 8 | **9** |
| Effort `c8_l2` | 9 | **10** |
| Effort `c7_l-1` | 5 | **8** |
| Effort `c8_l-1` | 6 | **10** |

Effet attendu : le pouce et l'auriculaire coûtent plus cher à chaque geste, et la colonne intérieure c7 est moins accessible. Les colonnes c1 et c8 restent réservées aux commandes (ADR 0002) ; leurs efforts n'interviennent donc pas dans les dispositions évaluées sur les colonnes 2–7.

Conséquence immédiate : à disposition identique, les conflits ne changent pas (ils ne dépendent ni de l'agilité ni des efforts), mais le coût ergonomique augmente pour toutes les dispositions. Les baselines et le keymap utilisateur gardent la même disposition ; les dispositions optimisées ont été réoptimisées.

## Dispositions recalculées

| Disposition | Disposition (mapping) | Fichiers mis à jour |
|---|---|---|
| Baselines standard, Janko, Wicki-Hayden | inchangée | JSON + évaluations + pages HTML |
| Keymap utilisateur adapté | inchangée | JSON + évaluation + page HTML + sensibilité |
| POC libre, POC régulier, POC solidaire | réoptimisée sur un sous-échantillon de 40 pièces d'exemple pris dans les 295 (graine 20261224, 2 000 itérations) | `poc_*.json`, `resultats_poc_2026-12-25.json`, pages HTML |
| `duo` | réoptimisée uniquement sur le groupe d'entraînement de 184 pièces (graine 20261225/20261226, priorité conflits ×9, régularité 0,65, 12 départs × 30 000 échanges) | `duo.json`, `duo_train_60_0.json`, `duo_validation_60_0.json`, `duo_validation_60_2.json`, `duo_validation_100_0.json`, pages HTML |
| Courbe Pareto λ = 0,25 ; 0,5 ; 2 | réoptimisée sur le même instantané de 295 pièces | `pareto_lam*.json`, `resultats_pareto_lam*.json` |

Nombre de hauteurs dont la touche change par rapport à la passe précédente (31 hauteurs par main) : POC libre 26 à gauche / 23 à droite, POC régulier 28 / 28, POC solidaire 28 / 28, `duo` 30 / 27. Les baselines et le keymap utilisateur sont inchangés.

## Résultats globaux pondérés (295 pièces, 242 891 notes)

Plus bas = meilleur pour les conflits et le coût. La pondération donne le même poids à chaque école, puis à chaque compositeur dans son école, puis répartit selon les notes du recueil.

| Disposition | Conflits /1000 | Coût ergo /note | Coût passe précédente | Demi-ton moyen | Voisins | CV doigts |
|---|---:|---:|---:|---:|---:|---:|
| Clavier standard adapté | 67,8 | 14,27 | 13,31 | 1,52 pas | 87 % | 0,51 |
| Janko adapté | 53,6 | 19,97 | 18,45 | 1,52 pas | 93 % | 0,36 |
| Wicki-Hayden adapté | 76,4 | 14,90 | 13,84 | 3,32 pas | 3 % | 0,30 |
| **Keymap utilisateur adapté** | **46,7** | **12,54** | 11,72 | 2,04 pas | 48 % | **0,17** |
| POC libre | 40,8 | **9,60** | 9,08 | 2,78 pas | 27 % | 0,29 |
| **POC régulier** | **38,1** | **10,52** | 9,69 | 1,55 pas | **72 %** | 0,19 |
| POC solidaire | 45,8 | 11,40 | 11,21 | 1,84 pas | 57 % | 0,34 |

Lecture simple :

- le **POC régulier** reste la meilleure disposition globale sur les conflits (38,1 pour 1 000 notes) avec un coût de 10,52 par note et la meilleure régularité locale (72 % de demi-tons voisins) ;
- le **POC libre** garde le coût le plus bas (9,60) mais reste peu lisible (27 % de demi-tons voisins) ;
- le **keymap utilisateur adapté** fait mieux que les trois baselines en conflits et en coût, avec le meilleur équilibre des doigts (CV 0,17) ; il reste devant en régularité locale le POC libre (48 % contre 27 %), mais derrière le POC régulier ;
- la hausse du coût par rapport à la passe précédente vient de la baisse d'agilité du pouce et de l'auriculaire et des efforts c7 renforcés. Les dispositions optimisées ont réagi en changeant fortement de placement, sans retrouver exactement l'ancien coût : la nouvelle géométrie rend ces doigts et la colonne c7 plus chers par construction.

## Validation : `duo` et comparateurs (111 pièces, 68 951 notes)

`duo` a été optimisé uniquement sur les 184 pièces d'entraînement ; les 111 pièces de validation n'ont servi qu'à l'évaluation. Avant = main écrite quand la note existe de son côté ; après = une note commune peut changer de main si cela réduit les conflits sur toute sa durée. Même règle pour toutes les dispositions, aucun maintien électronique.

| Disposition | Conflits /1000 avant | Conflits /1000 après | Coût /note après | Demi-tons voisins |
|---|---:|---:|---:|---:|
| **`duo`** | 29,1 | **14,5** | **9,82** | 40 % |
| POC régulier | 29,2 | 14,8 | 10,31 | 72 % |
| Keymap utilisateur adapté | 41,4 | 21,9 | 12,35 | 48 % |
| POC libre | 41,4 | 24,0 | 9,73 | 27 % |
| Clavier standard adapté | 70,5 | 30,8 | 14,03 | 87 % |
| Janko adapté | 51,5 | 25,7 | 19,26 | 93 % |
| Wicki-Hayden adapté | 65,3 | 32,5 | 13,63 | 3 % |

- Sur la validation, `duo` devance de peu le POC régulier en conflits après redistribution (14,5 contre 14,8) et en coût (9,82 contre 10,31), mais il est **moins régulier localement** (40 % de demi-tons voisins contre 72 %). Le compromis entre conflits et lisibilité reste donc explicite.
- Sur l'entraînement, `duo` passe de 22,1 à 11,4 conflits/1000 après redistribution, pour 9,83 de coût par note.
- Environ 1,2 % des notes changent de main avec la règle de redistribution (`duo` : 12,3 changements pour 1 000 notes).
- Les baselines restent désavantagées par la règle « main fixe » : Janko et Wicki-Hayden sont conçues pour une main mobile et leur version adaptée n'est pas la disposition commerciale exacte. La comparaison est un repère, pas un verdict sur ces claviers.

### Par école (validation, après redistribution ; conflits /1000 et coût /note)

Chaque école pèse autant dans le résultat global. Certaines écoles n'ont que 2 à 16 pièces : les écarts sont fragiles.

| École | `duo` | POC régulier | Keymap utilisateur |
|---|---:|---:|---:|
| allemand | 15,8 / 10,23 | 16,7 / 11,07 | 24,3 / 12,43 |
| anglais | 9,4 / 8,17 | 26,0 / 9,19 | 25,6 / 10,94 |
| empfindsam_galant | 5,7 / 11,35 | 5,7 / 10,99 | 11,4 / 14,18 |
| français | 14,8 / 10,11 | 17,6 / 10,26 | 29,4 / 12,59 |
| italien | 26,7 / 9,26 | 8,1 / 10,04 | 18,8 / 11,62 |

### Par compositeur (validation, après redistribution ; conflits /1000 et coût /note)

| Compositeur | `duo` | POC régulier | Keymap utilisateur |
|---|---:|---:|---:|
| Johann Sebastian Bach | 17,4 / 11,41 | 20,0 / 12,10 | 30,8 / 13,98 |
| Georg Friedrich Händel | 14,2 / 9,05 | 13,3 / 10,04 | 17,9 / 10,88 |
| Orlando Gibbons | 18,8 / 9,03 | 29,4 / 10,05 | 40,0 / 10,48 |
| William Byrd | 0,0 / 7,31 | 22,6 / 8,32 | 11,3 / 11,40 |
| Jean-Philippe Rameau | 20,2 / 8,81 | 20,2 / 9,11 | 40,5 / 11,28 |
| Pancrace Royer | 9,4 / 11,41 | 14,9 / 11,40 | 18,4 / 13,89 |
| Baldassare Galuppi | 6,0 / 9,26 | 10,3 / 9,85 | 13,9 / 11,47 |
| Johann Jakob Froberger | 47,3 / 9,26 | 5,9 / 10,23 | 23,7 / 11,77 |
| Carl Philipp Emanuel Bach | 5,7 / 11,35 | 5,7 / 10,99 | 11,4 / 14,18 |

Les compositeurs à une seule pièce ou presque (Galuppi, Froberger, Gibbons, Händel, Rameau, Royer, C. P. E. Bach, Byrd) produisent des points très instables ; les résultats par école et par compositeur sont à lire avec prudence. Le détail complet est aussi dans `reports/2026-12-25_duo/resultats/duo_bilan.html`.

## Courbe de régularité (295 pièces)

Même graine, même sous-échantillon de 40 pièces d'exemple pris dans les 295, 2 000 itérations ; λ est le poids explicite de la distance moyenne entre demi-tons successifs (paramètre d'analyse, pas dans `config/`).

| λ | Conflits /1000 | Coût /note | Score combiné | Demi-ton moyen | Voisins | Vecteur dominant | CV doigts |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 (POC libre) | 40,8 | 9,60 | 10,00 | 2,78 pas | 27 % | 7 % | 0,29 |
| 0,25 | 36,7 | 9,69 | 10,05 | 2,36 pas | 32 % | 10 % | 0,22 |
| 0,5 | 44,3 | 9,97 | 10,41 | 1,97 pas | 48 % | 10 % | 0,33 |
| 1 (POC régulier) | 38,1 | 10,52 | 10,90 | 1,55 pas | 72 % | 12 % | 0,19 |
| 2 | 37,0 | 10,68 | 11,05 | 1,58 pas | 68 % | 13 % | 0,28 |

La courbe n'est pas strictement monotone : l'optimisation est stochastique et le paysage des placements change avec λ. Dans cette passe, λ = 0,25 obtient les meilleurs conflits et un coût proche du POC libre, mais reste peu régulier (32 % de voisins) ; λ = 1 reste le compromis exploratoire retenu pour `poc_regulier`. Aucun réglage n'a été choisi sur la validation.

## Sensibilité au tempo et à la répétition

Les évaluations complètes sont dans `reports/2026-12-24_poc/resultats/sensibilite_2026-12-25.json` et `reports/2026-12-25_baseline_utilisateur/resultats/sensibilite_baseline_utilisateur_2026-12-25.json` (même instantané de 295 pièces). En résumé :

- la pénalité de répétition inconnue (`null` dans `config/`) ajoute environ 1,5 de coût par note tous les 5 points, à conflits constants ;
- passer de 60 à 120 BPM augmente le coût de moins de 3 % et ne change pas les conflits ;
- le classement des dispositions ne change dans aucun scénario testé.

## Limites et hypothèses

1. **Géométrie encore hypothétique.** Les agilités et efforts révisés restent des hypothèses de travail ; ils n'ont pas été calibrés sur des mesures de jeu réelles.
2. **Instantané du corpus.** Le recalcul porte sur les 295 pièces des passes précédentes. Le catalogue et `corpus/processed/` s'enrichissent en parallèle ; il faudra rafraîchir ces chiffres sur le corpus élargi, sans comparer deux corpus différents.
3. **Validation déterministe mais non curatée.** Le partage entraînement/validation est reconstruit par tirage des recueils (184 pièces d'entraînement, 111 de validation), car les pièces sont encore `non_classe` ; ce n'est pas une séparation par compositeur ou par école.
4. **POC évalués sur tout le corpus.** Les POC libre, régulier et solidaire (et la courbe Pareto) ont été optimisés sur un sous-échantillon de 40 pièces d'exemple pris dans les 295, puis évalués sur les 295 pièces. Ce sous-échantillon contient 14 pièces qui appartiennent aussi aux 111 pièces de validation de `duo` : leurs chiffres « validation » ne sont donc pas indépendants et servent de repère, pas de preuve de généralisation. Parmi les dispositions optimisées, `duo` est la seule dont l'optimisation n'utilise que les 184 pièces d'entraînement, les 111 pièces de validation n'étant vues qu'à l'évaluation. Les baselines standard, Janko, Wicki-Hayden et le keymap utilisateur ne sont pas optimisées sur le corpus : leurs dispositions viennent de règles fixes ou du keymap fourni.
5. **Baselines désavantagées.** La main fixe pénalise structurellement Janko et Wicki-Hayden ; leurs versions adaptées à la grille rectangulaire ne sont pas les dispositions d'origine.
6. **Régularité partielle.** La part de demi-tons voisins mesure une proximité locale, pas directement la facilité d'apprentissage ; aucun test d'apprentissage réel n'a été mené.
7. **Répétition et tempo.** La pénalité de répétition est inconnue (`null`) et neutralisée à 0, avec sensibilité à 5 et 10 ; le tempo de référence est 60 BPM faute de tempo dans le corpus.
8. **Conflits et coût séparés.** Un conflit compte une paire incompatible, pas nécessairement une note perdue. Les résultats ne mesurent pas la fatigue réelle et ne constituent pas un score unique.

## Reproduire

```bash
# Baselines + POC libre, régulier, solidaire + évaluations + pages HTML
python3 src/dispositions.py poc \
  --iterations 2000 --max-pieces 40 --graine 20261224 \
  --tempo-bpm 60 --repetition-penalite 0 --poids-regularite 1.0 \
  --sortie-dir reports/2026-12-24_poc \
  --date 2026-12-25 --silencieux

# Baseline du clavier utilisateur et son évaluation
python3 src/dispositions.py baseline-utilisateur \
  --keymap reports/archives/keymap_utilisateur_source.txt --nom utilisateur \
  --sortie-dir reports/2026-12-25_baseline_utilisateur \
  --sortie-evaluation reports/2026-12-25_baseline_utilisateur/resultats/evaluation_baseline_utilisateur_2026-12-25.json \
  --repetition-penalite 0 --tempo-bpm 60 --date 2026-12-25

# Sensibilité tempo / répétition
python3 src/dispositions.py sensibilite \
  --repetition-penalite 0 --tempo-bpm 60 \
  --tempos 60,90,120 --repetitions 0,5,10 \
  --sortie-dir reports/2026-12-24_poc --date 2026-12-25

# Disposition duo : optimisation sur l'entraînement puis évaluations
python3 src/optimiser_conflits.py --repetition-penalite 0 --priorite 9 --poids-regularite 0.65
python3 src/optimiser_conflits.py --evaluer train --repetition-penalite 0
python3 src/optimiser_conflits.py --evaluer validation --repetition-penalite 0
python3 src/optimiser_conflits.py --evaluer validation --repetition-penalite 2
python3 src/optimiser_conflits.py --evaluer validation --repetition-penalite 0 --tempo-bpm 100
python3 src/optimiser_conflits.py --page-duo

# Tests
python3 -m unittest discover -s tests
```
