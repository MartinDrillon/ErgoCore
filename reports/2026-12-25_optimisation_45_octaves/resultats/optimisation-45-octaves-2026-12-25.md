# Optimisation de dispositions sur 4,5 octaves — 25 décembre 2026

- Date de la passe : 25 décembre 2026
- Script : `src/optimiser_45_octaves.py`
- Géométrie : `config/geometry/_modele.yaml` (8 × 4 + 7 pouces, 78 touches brutes)
- Règles : `config/ergonomie.yaml`
- Étendue demandée : **sol0 à do5** (MIDI 31 à 84), 54 notes chromatiques ; toutes présentes dans le corpus
- Clavier retenu : **74 touches utiles**, 37 par main ; les 4 touches de commande sont `c8_l2` et `c8_l-1` sur chaque main (les deux efforts 10 par main)
- Graine de partage train/validation : `20261225` (identique aux passes précédentes)
- Graine d'optimisation : `20261226`
- Tempo : 60.0 BPM — pénalité de répétition : `0.0` (valeur explicite ; `null` dans la config)
- Optimisation : uniquement sur le groupe `train` (pièces `edition_type = pianistique` exclues) ; le groupe `validation` n'a servi qu'à l'évaluation finale.

## Quatre scénarios

| Fichier | Inversion armure | Doublons | Notes communes |
|---|---|---|---|
| `intermediaires_sans_armure` | non | intermédiaires | 48..67 (20 notes) |
| `pertinents_sans_armure` | non | pertinents | 20 notes choisies sur train |
| `intermediaires_avec_armure` | oui | intermédiaires | 48..67 (20 notes) |
| `pertinents_avec_armure` | oui | pertinents | 20 notes choisies sur train |

Doublons retenus pour les scénarios « pertinents » :
- `45_pertinents_sans_armure` (variante `mixte`) : sol1, la1, si1, do2, ré2, mi2, fa2, fa♯2, sol2, la2, la♯2, si2, do3, do♯3, ré3, mi3, fa3, sol3, la3, ré4
- `45_pertinents_avec_armure` (variante `somme`) : sol1, la1, si1, do2, ré2, mi2, fa2, fa♯2, sol2, la2, la♯2, si2, do3, do♯3, ré3, mi3, sol3, la3, si3, do4

Chaque scénario dispose de son JSON, de son schéma HTML et de sa liste de touches `.keymap.txt` dans `disposition/`.

## Ce qui a été décidé et pourquoi

1. **74 touches, 37 par main.** Pour couvrir 54 notes de sol0 à do5 tout en gardant les notes majoritairement en clef de fa (sol0..do♯3) à gauche et celles en clef de sol (ré3..do5) à droite, 31 touches par main ne suffisent pas : les 31 notes de sol0 à do♯3 saturent déjà toute la main gauche, sans place pour les touches communes. L'ouverture de `c1` et `c8` (hors deux pires touches de chaque main, laissées en commande) donne 37 touches par main et 20 notes communes.
2. **Régularité.** Poids de régularité fixé à 0 : l'objectif minimise uniquement les conflits (priorité 20.0) et le coût ergonomique. La régularité est mesurée et affichée mais n'a pas contraint l'optimisation.
3. **Doublons intermédiaires** : fenêtres contiguës 31..67 à gauche et 48..84 à droite, soit 20 notes communes 48..67 au centre de l'étendue.
4. **Doublons pertinents** : 14 notes de 31..61 ajoutées à droite et 6 notes de 62..84 ajoutées à gauche, choisies parmi plusieurs sélections par optimisation sur l'entraînement.
5. **Moteur** : modèle quadratique approché (paires simultanées, tenues, enchaînements, paires de doigts, coût depuis le repos et gestes de transition) + recuits simulés multi-départs + 2-opt, puis co-optimisation des deux mains avec redistribution, puis descente exacte sur les meilleurs échanges via le simulateur officiel `dispositions._evaluer_groupes`. Plusieurs redémarrages complets sont comparés sur l'entraînement.
6. **Aucune note transposée.** Les notes dont la position logique sort de 31..84 sont comptées et écartées.
7. **Poids des notes** : chaque pièce est pondérée école → compositeur → recueil, avec le nombre de notes fusionnées sous le routage du scénario, comme dans le harnais officiel.

## Résultats sur l'entraînement (après redistribution)

| Disposition | Conflits /1000 | Coût ergo /note | Effort | Distance | Enchaîn. | Paires doigts | Changements main /1000 | Demi-tons voisins |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 45_intermediaires_sans_armure | 9.96 | 10.86 | 4.10 | 1.39 | 4.84 | 0.53 | 12.27 | 25% |
| reference_lineaire_intermediaires_sans_armure | 73.54 | 19.64 | 8.98 | 3.21 | 6.91 | 0.53 | 42.59 | 0% |
| 45_pertinents_sans_armure | 8.97 | 11.00 | 4.15 | 1.33 | 5.06 | 0.46 | 14.58 | 21% |
| reference_lineaire_pertinents_sans_armure | 65.34 | 19.35 | 8.78 | 3.13 | 6.91 | 0.54 | 45.60 | 0% |
| 45_intermediaires_avec_armure | 10.34 | 9.85 | 3.93 | 1.23 | 4.16 | 0.53 | 19.53 | 14% |
| reference_lineaire_intermediaires_avec_armure | 72.80 | 19.77 | 9.17 | 3.20 | 6.87 | 0.53 | 40.29 | 0% |
| 45_pertinents_avec_armure | 10.66 | 10.12 | 3.91 | 1.24 | 4.42 | 0.55 | 17.91 | 22% |
| reference_lineaire_pertinents_avec_armure | 59.21 | 19.29 | 8.90 | 3.10 | 6.78 | 0.52 | 49.47 | 0% |

## Résultats sur la validation (jamais utilisée pour régler)

| Disposition | Conflits /1000 | Coût ergo /note | Effort | Distance | Enchaîn. | Paires doigts | Changements main /1000 | Demi-tons voisins |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 45_intermediaires_sans_armure | 11.58 | 11.18 | 4.40 | 1.56 | 4.75 | 0.47 | 19.16 | 25% |
| reference_lineaire_intermediaires_sans_armure | 48.59 | 19.04 | 8.84 | 3.04 | 6.63 | 0.53 | 36.64 | 0% |
| 45_pertinents_sans_armure | 7.48 | 11.68 | 4.54 | 1.56 | 5.15 | 0.42 | 18.39 | 21% |
| reference_lineaire_pertinents_sans_armure | 46.77 | 18.74 | 8.67 | 2.92 | 6.65 | 0.51 | 39.41 | 0% |
| 45_intermediaires_avec_armure | 10.25 | 10.15 | 4.13 | 1.28 | 4.26 | 0.48 | 22.01 | 14% |
| reference_lineaire_intermediaires_avec_armure | 48.60 | 19.19 | 8.96 | 3.10 | 6.62 | 0.50 | 36.95 | 0% |
| 45_pertinents_avec_armure | 11.88 | 10.38 | 4.12 | 1.33 | 4.47 | 0.46 | 22.50 | 22% |
| reference_lineaire_pertinents_avec_armure | 43.72 | 18.70 | 8.68 | 2.95 | 6.59 | 0.48 | 40.25 | 0% |

## Effet de la redistribution et de l'inversion

- Avec redistribution, les conflits de validation vont de **7.48 à 11.88 / 1 000** ; sans redistribution, ils seraient de 29.91 à 36.58 / 1 000 : les 20 touches doublées servent surtout d'échappatoire pour les notes communes.
- Les quatre dispositions battent la référence linéaire adaptée sur la même géométrie et la même étendue (43–49 conflits / 1 000, coût 18,7–19,2 / note), avec environ **−75 à −85 % de conflits** et **−40 % de coût**.
- L'inversion d'armure abaisse le coût en validation (10.15 à 10.38 contre 11.18 à 11.68) ; pour les conflits, l'effet dépend du jeu de doublons (10.25 à 11.88 avec inversion contre 7.48 à 11.58 sans) : conformément à l'ADR 0001, elle change les positions logiques et la fréquence des touches naturelles, pas le nombre de notes.

### Sensibilité (validation, après redistribution)

Les conflits ne dépendent ni du tempo ni de la pénalité de répétition ; seul le coût ergonomique varie :

| Disposition | Défaut (60 BPM, rép. 0) | 120 BPM, rép. 0 | 60 BPM, rép. 5 | 60 BPM, rép. 10 |
|---|---:|---:|---:|---:|
| 45_intermediaires_sans_armure | 11.18 | 11.36 | 12.41 | 13.64 |
| 45_pertinents_sans_armure | 11.68 | 11.83 | 12.88 | 14.09 |
| 45_intermediaires_avec_armure | 10.15 | 10.31 | 11.41 | 12.68 |
| 45_pertinents_avec_armure | 10.38 | 10.66 | 11.63 | 12.88 |

### Comparaison indicative avec les dispositions 4 octaves déjà générées

Attention : les lignes 4 octaves (36..84, 31 touches/main, corpus/pondération de leur passe) ne sont pas strictement comparables à cette étendue 4,5 octaves (31..84, 37 touches/main) ; elles donnent seulement un ordre de grandeur. Les chiffres 4 octaves viennent de `reports/etudes/inversion-armure-2026-12-25.md` (validation, après redistribution).

| Disposition | Conflits /1000 sans inversion | Conflits /1000 avec inversion | Coût /note sans | Coût /note avec |
|---|---:|---:|---:|---:|
| duo (4 octaves, 31/main) | 12.18 | 12.56 | 9.75 | 8.96 |
| Pareto λ=0,25 (4 octaves) | 17.90 | 18.23 | 9.70 | 8.86 |
| Keymap utilisateur adapté (4 octaves) | 26.26 | 23.80 | 12.52 | 11.05 |
| 45_intermediaires_sans_armure (4,5 octaves, 37/main) | 11.58 | — | 11.18 | — |
| 45_pertinents_sans_armure (4,5 octaves, 37/main) | 7.48 | — | 11.68 | — |
| 45_intermediaires_avec_armure (4,5 octaves, 37/main) | — | 10.25 | — | 10.15 |
| 45_pertinents_avec_armure (4,5 octaves, 37/main) | — | 11.88 | — | 10.38 |

## Lecture simple

- Les quatre scénarios respectent la règle clef de fa → main gauche / clef de sol → main droite : les 31 notes de 31..61 sont toujours accessibles à gauche et les 23 notes de 62..84 toujours à droite.
- `avec armure` signifie que la permutation à l'armure écrite est appliquée avant optimisation (comme dans ADR 0001) ; `sans armure` utilise la hauteur MIDI brute.
- Les comparaisons entre les quatre scénarios se font à géométrie, corpus et poids identiques.
- Le coût de régularité (demi-tons voisins) reste affiché : l'optimisation purement ergonomique peut éloigner les notes voisines, ce qui est le prix assumé de « l'ergonomie maximale ». En validation, les doublons intermédiaires donnent 13.89 à 25.00 % de demi-tons voisins et les doublons pertinents 20.77 à 22.18 %.
- Une minorité de notes écrites en clef de fa existe au-dessus de do♯3 (surtout ré3..sol3) et symétriquement en clef de sol sous ré3 : elles sont prises en compte par les doublons et par la redistribution, sans jamais transposer.

## Limites

1. La géométrie (efforts, agilités, distances) reste une hypothèse à calibrer sur le clavier réel.
2. Le clavier de 74 touches dépasse le prototype firmware 58 touches actuel (6 colonnes × 4 lignes + 5 pouces) ; les fichiers `.keymap.txt` listent les notes par touche physique du modèle 8×4 + 7 pouces et signalent les touches hors prototype.
3. L'évaluation des conflits compte des paires incompatibles, pas des notes perdues ; les conflits et le coût restent deux indicateurs séparés.
4. Le corpus est fortement déséquilibré (beaucoup de Bach, Scarlatti en validation) ; la pondération école → compositeur → recueil atténue mais ne supprime pas cette limite.
5. Le choix « pertinents » est optimisé sur l'entraînement ; il n'est pas garanti transposable à un répertoire très différent.
