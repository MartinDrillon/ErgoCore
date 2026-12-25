# Recalcul des dispositions avec inversion naturelle / altérée à l'armure — 25 décembre 2026

- Date de la passe : 25 décembre 2026
- Script : `src/evaluer_inversion_armure.py` (règle implémentée dans `src/dispositions.py`)
- Règle évaluée : **inversion de la position de la naturelle et de l'altérée selon l'armure écrite**
- Corpus : tout le corpus converti disponible dans `corpus/processed/` à cette date
- Géométrie : `config/geometry/_modele.yaml` (version révisée du 25 décembre 2026)
- Règles ergonomiques : `config/ergonomie.yaml`
- Résultats complets et triés : [`reports/etudes/inversion_armure_2026-12-25/`](inversion_armure_2026-12-25/)
- Rapport de synthèse : ce fichier

## 1. La règle comprise et implémentée

J'ai retrouvé ta définition exacte dans l'échange de cadrage du projet. Elle est appliquée ainsi :

> Lorsque l'armure écrite contient une altération pour une lettre (par exemple si♭ en ré mineur), la note altérée prend **la position de sa naturelle** et la naturelle prend **l'emplacement de l'altérée**.

Exemples :

- **Ré mineur (armure −1, si♭)** : `si♭` est joué sur la touche prévue pour `si♮`, et `si♮` est joué sur la touche prévue pour `si♭`.
- **Sol majeur (armure +1, fa♯)** : `fa♯` est joué sur la touche prévue pour `fa♮`, et `fa♮` sur la touche prévue pour `fa♯`.
- **Armure à plusieurs altérations** : chaque lettre altérée par l'armure subit le même échange, octave par octave (par exemple si♭ et mi♭ en armure −2).
- **Orthographe conservée** : `la♯` et `si♭` restent deux écritures distinctes. Seules les notes dont l'orthographe correspond exactement à l'altération de l'armure (ou à la naturelle de cette lettre) sont permutées. Les accidents locaux et les doubles altérations gardent leur emplacement chromatique.
- **Armure écrite uniquement** : le changement est appliqué note par note avec la colonne `armure` des fichiers convertis. Je n'ai pas calculé la « tonalité réelle » (cela demanderait une analyse harmonique absente des CSV).
- **Aucune fusion des deux hauteurs** : `si♭` et `si♮` restent deux positions distinctes. Deux écritures enharmoniques qui tombent sur la même position logique sont traitées comme la même touche physique ; cela ne concerne que 33 fusions supplémentaires sur tout le corpus.

L'option `--inversion-armure` est disponible dans `src/dispositions.py` et `src/optimiser_conflits.py`. Par défaut, les anciens résultats restent reproductibles sans l'option ; le présent rapport compare explicitement **sans inversion** et **avec inversion**.

## 2. Ce qui a été recalculé

### Corpus et paramètres

| Élément | Valeur |
|---|---:|
| Pièces analysées | **372** |
| Lignes brutes lues | 318 393 |
| Notes de grâce écartées | 1 426 |
| Lignes à temps invalide écartées | 576 |
| Pièce écartée (rythme non mesuré) | 1 (`gibbons_fantazia_of_foure_parts`) |
| Pièces du catalogue non encore converties | 135 sur 508 (non incluses) |
| Notes analysées **sans inversion** | 312 494 |
| Notes analysées **avec inversion** | 312 433 |
| Notes déplacées par l'inversion | 71 638 |
| Notes hors étendue 36–84 (position logique) | 634 sans inversion ; 662 avec |
| Tempo de référence | 60 BPM |
| Pénalité de répétition (`null` dans `config/`) | 0, fournie explicitement en sensibilité |
| Colonnes accessibles | 2–7 (c1/c8 réservées, ADR 0002) |
| Groupe des pièces | toutes `non_classe` : **aucun découpage entraînement / validation dans cette passe** |

La règle change aussi deux effets de bord aux extrémités de l'étendue : 43 notes `do5` naturelles écrites sous une armure contenant do♯ basculent sur une position hors étendue et sont écartées ; 15 notes `do♯5` écrites sous une armure contenant do♯ deviennent jouables sur la touche extrême. D'où le léger écart de 61 notes entre les deux totaux. Aucune note n'est transposée.

### Pondération

Chaque **école** pèse pareil, chaque **compositeur** pareil dans son école, chaque **recueil** pareil chez ce compositeur, puis les notes d'un même recueil sont proportionnelles à leur nombre. C'est la pondération la plus protectrice contre l'effet d'un gros recueil ; elle diffère de la pondération « école → compositeur → notes » des anciens rapports, ce qui interdit de comparer directement les chiffres ci-dessous aux anciens chiffres sur 295 pièces.

### Dispositions comparées

Les 11 dispositions déjà présentes dans les dossiers de génération de `reports/` : les 4 baselines (clavier standard, Janko, Wicki-Hayden, keymap utilisateur adapté), les 3 POC (libre, régulier, solidaire), `duo`, et les 3 variantes Pareto λ = 0,25 ; 0,5 ; 2,0. Les baselines restent désavantagées par la règle « main fixe » : Janko et Wicki-Hayden sont pensées pour une main mobile, et leurs versions adaptées ne sont pas les dispositions commerciales exactes.

## 3. Résultats globaux, main fixe

Tri par nombre de conflits croissants (avec inversion). Plus bas est meilleur pour les conflits et le coût. « Voisins » = part des demi-tons situés à ≤ 1,5 pas (propriété de la disposition, indépendante de la règle).

| Rang | Disposition | Rôle | Conflits /1 000 sans | Conflits /1 000 avec | Δ conflits | Coût /note sans | Coût /note avec | Δ coût | Voisins |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | duo | candidat | 24,48 | 25,82 | +1,34 | 9,79 | 9,00 | −0,79 | 40 % |
| 2 | Pareto λ=0,25 | exploration | 36,55 | 34,85 | −1,70 | 9,73 | 8,95 | −0,79 | 32 % |
| 3 | Pareto λ=2,0 | exploration | 36,53 | 37,95 | +1,42 | 10,69 | 9,88 | −0,81 | 68 % |
| 4 | POC régulier | candidat | 37,94 | 39,98 | +2,03 | 10,55 | 9,57 | −0,99 | 72 % |
| 5 | POC libre | exploration | 41,65 | 43,57 | +1,92 | 9,66 | 8,91 | −0,75 | 27 % |
| 6 | Pareto λ=0,5 | exploration | 43,75 | 43,69 | −0,06 | 10,01 | 9,08 | −0,94 | 48 % |
| 7 | POC solidaire | exploration | 44,80 | 44,10 | −0,69 | 11,41 | 11,30 | −0,10 | 57 % |
| 8 | Keymap utilisateur adapté | baseline | 46,57 | 44,42 | −2,16 | 12,66 | 11,13 | −1,53 | 48 % |
| 9 | Janko adapté | baseline | 54,15 | 53,36 | −0,79 | 19,97 | 20,37 | +0,40 | 93 % |
| 10 | Clavier standard adapté | baseline | 69,00 | 69,70 | +0,70 | 14,32 | 14,41 | +0,09 | 87 % |
| 11 | Wicki-Hayden adapté | baseline | 74,94 | 76,69 | +1,74 | 14,88 | 15,12 | +0,24 | 3 % |

En main fixe, **`duo` reste premier** aux deux règles ; le classement ne change qu'entre Pareto λ=0,25 et Pareto λ=2,0 (2e et 3e). L'inversion baisse le coût de 8 dispositions sur 11, mais augmente les conflits de `duo` (+5,5 %) et de `POC régulier` (+5,3 %) ; le keymap utilisateur et Pareto λ=0,25 en profitent tous les deux (conflits et coût en baisse).

## 4. Résultats globaux, après redistribution des notes communes

Même tri, après la règle de redistribution : une note commune aux deux mains peut changer de main si cela réduit les conflits sur toute sa durée. Même règle pour toutes les dispositions, aucun maintien électronique.

| Rang | Disposition | Rôle | Conflits /1 000 sans | Conflits /1 000 avec | Δ conflits | Coût /note sans | Coût /note avec | Δ coût | Changements /1 000 (avec) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | duo | candidat | 12,18 | 12,56 | +0,38 | 9,75 | 8,96 | −0,79 | 12,4 |
| 2 | Pareto λ=0,25 | exploration | 17,90 | 18,23 | +0,33 | 9,70 | 8,86 | −0,84 | 15,3 |
| 3 | Pareto λ=0,5 | exploration | 21,97 | 22,07 | +0,10 | 9,94 | 9,02 | −0,92 | 20,1 |
| 4 | Pareto λ=2,0 | exploration | 21,03 | 22,25 | +1,22 | 10,67 | 9,86 | −0,81 | 14,6 |
| 5 | POC régulier | candidat | 20,57 | 22,88 | +2,32 | 10,46 | 9,45 | −1,01 | 16,1 |
| 6 | POC solidaire | exploration | 24,29 | 23,06 | −1,23 | 11,31 | 11,22 | −0,10 | 19,3 |
| 7 | Keymap utilisateur adapté | baseline | 26,26 | 23,80 | −2,45 | 12,52 | 11,05 | −1,47 | 19,7 |
| 8 | POC libre | exploration | 22,20 | 24,46 | +2,26 | 9,62 | 8,86 | −0,76 | 17,6 |
| 9 | Janko adapté | baseline | 27,56 | 26,36 | −1,20 | 19,55 | 19,91 | +0,36 | 24,4 |
| 10 | Clavier standard adapté | baseline | 36,65 | 37,59 | +0,94 | 14,10 | 14,16 | +0,06 | 29,4 |
| 11 | Wicki-Hayden adapté | baseline | 38,76 | 38,20 | −0,56 | 14,65 | 14,80 | +0,16 | 32,7 |

Après redistribution, **`duo` reste premier** (12,56 conflits /1 000 avec inversion, contre 18,23 pour le deuxième). L'inversion modifie davantage le classement : Pareto λ=0,5 passe de la 5e à la 3e place, `POC régulier` de la 3e à la 5e, `POC libre` de la 6e à la 8e, le keymap utilisateur de la 8e à la 7e. Les conflits de `duo` n'augmentent que de 3,1 % et son coût baisse de 8,1 %.

## 5. Détail du coût ergonomique et régularité

### Coût détaillé avec inversion (main fixe)

| Disposition | Effort | Distance | Enchaînement | Paires de doigts | Coût total /note |
|---|---:|---:|---:|---:|---:|
| duo | 4,01 | 1,22 | 3,36 | 0,42 | 9,00 |
| Pareto λ=0,25 | 3,94 | 1,30 | 3,35 | 0,36 | 8,95 |
| Pareto λ=2,0 | 4,33 | 1,43 | 3,69 | 0,43 | 9,88 |
| POC régulier | 4,13 | 1,33 | 3,73 | 0,38 | 9,57 |
| POC libre | 3,91 | 1,18 | 3,48 | 0,34 | 8,91 |
| Pareto λ=0,5 | 4,02 | 1,27 | 3,50 | 0,29 | 9,08 |
| POC solidaire | 5,03 | 1,69 | 4,20 | 0,38 | 11,30 |
| Keymap utilisateur adapté | 5,00 | 1,84 | 3,57 | 0,71 | 11,13 |
| Janko adapté | 10,12 | 3,61 | 6,04 | 0,60 | 20,37 |
| Clavier standard adapté | 6,73 | 2,26 | 4,85 | 0,56 | 14,41 |
| Wicki-Hayden adapté | 7,26 | 2,09 | 5,07 | 0,70 | 15,12 |

La baisse du coût avec l'inversion vient surtout de l'effort et de la distance : les positions « naturelles » sont souvent plus accessibles que les emplacements d'altération dans la géométrie actuelle.

### Régularité (propriété de la disposition, inchangée par la règle)

| Disposition | Demi-ton moyen (pas) | Demi-tons voisins | Vecteur dominant | CV des doigts (main fixe, avec inversion) |
|---|---:|---:|---:|---:|
| duo | 2,18 | 40 % | 10 % | 0,21 |
| Pareto λ=0,25 | 2,36 | 32 % | 10 % | 0,23 |
| Pareto λ=2,0 | 1,58 | 68 % | 13 % | 0,26 |
| POC régulier | 1,55 | 72 % | 12 % | 0,29 |
| POC libre | 2,78 | 27 % | 7 % | 0,27 |
| Pareto λ=0,5 | 1,97 | 48 % | 10 % | 0,35 |
| POC solidaire | 1,84 | 57 % | 17 % | 0,31 |
| Keymap utilisateur adapté | 2,04 | 48 % | 18 % | 0,12 |
| Janko adapté | 1,52 | 93 % | 40 % | 0,36 |
| Clavier standard adapté | 1,52 | 87 % | 70 % | 0,50 |
| Wicki-Hayden adapté | 3,32 | 3 % | 30 % | 0,34 |

`duo` reste le meilleur sur les conflits mais n'est pas le plus régulier localement (40 % de demi-tons voisins) ; `POC régulier` reste le plus lisible (72 %). L'inversion ne change pas la régularité de la disposition : elle change seulement la fréquence d'utilisation des positions et donc légèrement l'équilibre des doigts.

## 6. Par école et par compositeur

Pondération : école → compositeur → recueil → notes. Les effectifs sont très inégaux (238 pièces de Bach, 70 de Scarlatti, 14 de Royer, plusieurs compositeurs à 1 pièce) : les résultats par compositeur à faible effectif sont fragiles.

### Par école, disposition `duo`, main fixe

| École | Pièces | Notes | Conflits sans | Conflits avec | Coût sans | Coût avec |
|---|---:|---:|---:|---:|---:|---:|
| allemand | 265 | 217 538 | 28,0 | 28,0 | 9,90 | 8,90 |
| anglais | 7 | 3 646 | 21,4 | 21,4 | 8,18 | 8,17 |
| empfindsam_galant | 2 | 2 182 | 22,5 | 25,2 | 11,01 | 9,36 |
| français | 16 | 12 464 | 20,7 | 23,4 | 9,54 | 9,23 |
| italien | 82 | 76 664 | 29,8 | 31,1 | 10,31 | 9,35 |

### Par compositeur, disposition `duo`, après redistribution

| Compositeur | Pièces | Notes | Conflits sans | Conflits avec | Coût sans | Coût avec |
|---|---:|---:|---:|---:|---:|---:|
| Ascanio Mayone | 1 | 702 | 15,7 | 14,2 | 10,41 | 9,78 |
| Baldassare Galuppi | 6 | 9 892 | 5,3 | 6,4 | 8,67 | 8,65 |
| Carl Philipp Emanuel Bach | 2 | 2 182 | 6,4 | 7,3 | 10,90 | 9,30 |
| Dietrich Buxtehude | 1 | 841 | 26,2 | 26,2 | 8,76 | 8,76 |
| Domenico Scarlatti | 70 | 64 018 | 9,2 | 8,4 | 9,67 | 9,25 |
| Georg Friedrich Händel | 26 | 11 046 | 11,8 | 11,6 | 10,45 | 8,51 |
| Jean-Philippe Rameau | 2 | 1 402 | 10,1 | 10,1 | 9,02 | 8,21 |
| Johann Jakob Froberger | 4 | 1 123 | 28,5 | 28,5 | 9,69 | 9,36 |
| Johann Sebastian Bach | 238 | 205 651 | 11,6 | 12,9 | 10,39 | 9,17 |
| John Bull | 1 | 343 | 8,7 | 8,7 | 7,49 | 7,49 |
| Orlando Gibbons | 2 | 1 525 | 16,1 | 16,1 | 9,62 | 9,62 |
| Pancrace Royer | 14 | 11 062 | 17,4 | 19,0 | 9,94 | 10,08 |
| Pietro Domenico Paradisi | 1 | 929 | 4,3 | 4,3 | 12,92 | 9,39 |
| William Byrd | 4 | 1 778 | 10,1 | 10,1 | 7,63 | 7,60 |

Les tableaux complets pour **toutes** les dispositions, les deux règles et les deux modes sont dans `par_ecole.csv` et `par_compositeur.csv`.

## 7. Lecture simple et classement

- **La règle est maintenant prise en compte** et les résultats sont triés par conflits croissants, puis par coût croissant, dans les CSV.
- **Sans inversion comme avec inversion, `duo` reste la disposition la moins conflictuelle** : 25,82 conflits /1 000 en main fixe et 12,56 après redistribution avec inversion.
- **L'inversion n'est pas gratuite en conflits** pour les meilleures dispositions : `duo` +5,5 % en main fixe et +3,1 % après redistribution ; `POC régulier` +5,3 % et +11,3 %. En revanche elle baisse le coût ergonomique de presque toutes les dispositions (environ −8 % pour `duo`), car les positions naturelles sont plus accessibles dans la géométrie actuelle.
- **Le classement après redistribution bouge** : Pareto λ=0,5 monte (5e → 3e), `POC régulier` descend (3e → 5e), `POC libre` descend (6e → 8e), le keymap utilisateur monte d'une place (8e → 7e).
- **Compromis à rappeler** : `duo` est le moins conflictuel mais moins régulier localement (40 % de demi-tons voisins) que `POC régulier` (72 %). Aucun score unique n'est imposé ici : le score combiné n'est fourni dans les CSV qu'avec le détail conflits/effort/distance/enchaînement/paires de doigts.
- **Les baselines restent désavantagées** par la main fixe ; leurs chiffres servent de repère, pas de verdict.

## 8. Limites et hypothèses

1. **Tout le corpus, sans groupe de validation.** Les 372 pièces sont évaluées ensemble et toutes sont `non_classe` : les chiffres ne prouvent pas la généralisation. Les dispositions optimisées n'ont pas été réentraînées avec la règle ; elles ont été optimisées sans elle, puis évaluées avec.
2. **Armure écrite seulement.** La tonalité réelle et les modulations non écrites ne sont pas analysées ; les accidents locaux ne déclenchent pas la permutation.
3. **Corpus en mouvement.** 135 entrées du catalogue ne sont pas encore converties ; ce rapport porte sur l'instantané présent dans `corpus/processed/` au 25 décembre 2026. Il ne faut pas mélanger ces chiffres avec les passes sur 295 pièces.
4. **Pondération différente des anciens rapports.** Ici : école → compositeur → recueil → notes, pour éviter qu'un gros recueil domine. Les anciens `resultats_poc_*.json` utilisaient école → compositeur → notes.
5. **Géométrie et ergonomie encore hypothétiques.** Les efforts, agilités et positions de `_modele.yaml` n'ont pas été calibrés sur des mesures de jeu réelles.
6. **Répétition et tempo.** `meme_touche_repetee` est `null` dans `config/` ; la valeur 0 est une hypothèse de travail, avec sensibilité 5 et 10 dans les rapports précédents. Le tempo de référence est 60 BPM, faute de tempo dans le corpus.
7. **Bord d'étendue et enharmonies.** Les 43 `do5` naturelles devenues hors étendue sous une armure à do♯ sont écartées, et les 15 `do♯5` devenues jouables sur la touche extrême sont incluses ; deux écritures enharmoniques peuvent partager une position logique (33 fusions supplémentaires). Détail dans `stats["notes_hors_4_octaves"]` et `stats["notes_deplacees_par_inversion"]`.

## 9. Fichiers et reproduire

Tout est dans [`reports/etudes/inversion_armure_2026-12-25/`](inversion_armure_2026-12-25/) :

| Fichier | Contenu |
|---|---|
| `resultats_globaux.csv` | Une ligne par disposition × règle × mode, **triée par conflits puis coût**, avec détail du coût et régularité |
| `comparaison_inversion.csv` | Comparaison directe sans/avec inversion (écarts, pourcentages, rangs) |
| `par_ecole.csv` | Résultats par école pour toutes les dispositions, deux règles, deux modes |
| `par_compositeur.csv` | Résultats par compositeur pour toutes les dispositions, deux règles, deux modes |
| `resultats_inversion_armure.json` | Données complètes (métadonnées, statistiques de corpus, tous les bilans) |
| [`../README.md`](../README.md) | Index de tous les rapports, générations, études et archives |

Reproduire :

```bash
python3 src/evaluer_inversion_armure.py \
  --geometry config/geometry/_modele.yaml \
  --ergonomie config/ergonomie.yaml \
  --corpus corpus/processed --catalogue corpus/catalogue.csv \
  --colonnes-accessibles 2-7 \
  --tempo-bpm 60 --repetition-penalite 0 \
  --date 2026-12-25

python3 -m unittest discover -s tests
```

Pour utiliser la règle dans les autres commandes d'évaluation ou d'optimisation, ajouter `--inversion-armure` à `src/dispositions.py` ou `src/optimiser_conflits.py`.

## 10. Suite proposée

Les dispositions actuelles n'ont pas été réoptimisées avec la règle : la présente passe mesure leur performance réelle une fois la permutation active. Si cette règle est conservée, la prochaine étape logique serait de réoptimiser les candidates avec `--inversion-armure`, uniquement sur un groupe d'entraînement, puis de contrôler sur un groupe de validation séparé. Je n'ai pas touché à `config/`, `docs/` ni `corpus/`.
