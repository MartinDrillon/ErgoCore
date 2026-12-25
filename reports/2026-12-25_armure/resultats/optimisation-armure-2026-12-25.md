# Nouvelle disposition optimisée avec inversion à l'armure — 25 décembre 2026

- Date de la passe : 25 décembre 2026
- Disposition produite : [`reports/2026-12-25_armure/disposition/candidat_armure.json`](../disposition/candidat_armure.json)
- Page graphique : [`reports/2026-12-25_armure/disposition/candidat_armure.html`](../disposition/candidat_armure.html)
- Script : `src/optimiser_armure.py`
- Règle active : **inversion de la position de la naturelle et de l'altérée selon l'armure écrite**
- Géométrie : `config/geometry/_modele.yaml` (version révisée du 25 décembre 2026)
- Règles ergonomiques : `config/ergonomie.yaml`
- Dossier de génération : [`reports/2026-12-25_armure/`](../)

## 0. C'est quoi « Pareto λ=0,5 » ?

« Pareto » ne désigne pas une disposition précise ni une méthode de clavier : c'est le nom donné à une **courbe de compromis** entre deux objectifs :

- réduire les **conflits** et le **coût ergonomique** (effort, déplacement, enchaînements) ;
- garder une disposition **régulière**, c'est-à-dire où deux demi-tons voisins sont proches sur le clavier (facilité d'apprentissage).

`λ` est le **poids donné à la régularité** dans l'optimisation :

- `λ = 0` : aucune contrainte de régularité, on cherche seulement le moins de conflits et le moins de coût ;
- `λ` plus grand (0,25 ; 0,5 ; 1 ; 2) : on accepte un peu plus de conflits ou de coût pour rapprocher les demi-tons voisins.

`pareto_lam0.5` est donc **un point de cette courbe** (poids 0,5), pas un clavier « Pareto ». Les trois fichiers `pareto_lam0.25`, `pareto_lam0.5`, `pareto_lam2.0` sont trois essais de réglage du même compromis. Le λ de la nouvelle disposition ci-dessous est **0,65**, proche de celui utilisé pour `duo`.

## 1. Ce qui a été généré

Une nouvelle disposition, **`candidat_armure`**, a été optimisée spécialement avec la règle d'inversion à l'armure active. Les deux mains sont indépendantes, comme pour `duo`.

| Paramètre | Valeur |
|---|---|
| Règle d'inversion à l'armure | **active** |
| Priorité aux conflits (`priorite`) | **15** |
| Poids de régularité (`poids_regularite`) | **0,65** |
| Départs aléatoires par main | 12 |
| Échanges par départ | 30 000 |
| Graine d'optimisation | 20261229 (mains : 20261229 et 20261230) |
| Graine de partage entraînement / validation | 20261225 |
| Tempo de référence | 60 BPM |
| Pénalité de répétition (`null` dans `config/`) | 0, fournie explicitement |
| Colonnes accessibles | 2–7 (c1/c8 réservées, ADR 0002) |

### Partage et absence de fuite de validation

Le partage est déterministe et reconstruit par tirage des recueils (les pièces sont encore toutes `non_classe`) :

- **entraînement : 296 pièces, 251 846 notes** ;
- **validation : 84 pièces, 64 144 notes**.

La disposition a été optimisée **uniquement sur l'entraînement**. Sept réglages ont été comparés sur l'entraînement seul (voir `exploration_train.csv`) ; la validation n'a été évaluée **qu'une seule fois**, après que `candidat_armure` a été figé. Aucun réglage n'a été choisi sur la validation.

## 2. Vérification des armures et de l'orthographe

Avant l'optimisation, le script a contrôlé les armures, les orthographes et les positions déplacées. Détail complet dans `audit_armure.csv` et `audit_armure.json`.

### Ce qui a été vérifié

| Contrôle | Résultat |
|---|---:|
| Pièces analysées | **380** |
| Fichiers convertis écartés : rythme non mesuré | 1 (`gibbons_fantazia_of_foure_parts`) |
| Fichiers convertis écartés : statut `a_trancher` | 4 (`couperin_soeur_monique`, `rameau_l_egyptienne`, `rameau_minuetto`, `scarlatti_mutopia139_sonata_c`) |
| Fichiers convertis hors catalogue | 0 |
| Notes lues (hors grâce et temps invalide) | 320 013 |
| Erreurs d'orthographe ou d'incohérence orthographe/MIDI | **0** |
| Notes déplacées par l'inversion | **72 146** |
| Notes dont la position logique sort de 36–84 | 676 (écartées, jamais transposées) |
| Notes analysées après fusion des unissons | 315 990 |

Les armures observées couvrent −6 à +7 (les valeurs −7 et −5 ne sont pas présentes dans cet instantané). Quatre pièces contiennent un changement d'armure en cours de pièce, traité note par note grâce à la colonne `armure` :

| Pièce | Armures rencontrées |
|---|---|
| `couperin_les_tambourins` | −2 puis +1 |
| `handel_aylesford_02_entree` | −2 puis 0 |
| `royer_la_remouleuse` | −2 puis 0 |
| `royer_tambourin` | −1 puis 0 |

Répartition des notes par catégorie d'altération (sur les 320 013 notes lues) :

| Catégorie | Notes |
|---|---:|
| Note altérée par l'armure (ex. si♭ en ré mineur) | 59 695 |
| Naturelle sous une armure qui altère sa lettre (ex. si♮ en ré mineur) | 12 451 |
| Autre accident local (double altération, etc.), laissé à son emplacement chromatique | 1 209 |
| Lettre non concernée par l'armure | 246 658 |

Les 72 146 notes déplacées correspondent aux échanges entre notes altérées et naturelles de l'armure. Les doubles altérations et accidents locaux ne déclenchent pas la permutation.

### Instantané du corpus

La passe utilise un instantané figé de **385 fichiers convertis** (380 analysés après les 5 exclusions ci-dessus) et **520 lignes de catalogue** au moment de l'optimisation. Le corpus a continué d'évoluer en parallèle pendant la rédaction (4 nouveaux fichiers Rameau ajoutés vers 18 h 54, portant le dossier à 389 fichiers) : **ils ne sont pas inclus dans cette passe**. C'est volontaire pour garder un résultat unique et reproductible ; il faudra relancer la passe sur un corpus stabilisé avant de figer la disposition.

## 3. Résultats sur la validation (84 pièces, 64 144 notes)

Tri par conflits croissants. La validation n'a pas servi à l'optimisation. Plus bas est meilleur pour les conflits et le coût. La colonne « Voisins » est la part de demi-tons situés à ≤ 1,5 pas (propriété de la disposition, indépendante de la règle).

### Main fixe

| Rang | Disposition | Conflits /1 000 | Coût /note | Effort | Distance | Enchaînement | Paires doigts | Voisins | CV doigts |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **candidat_armure** | **21,60** | 10,08 | 4,22 | 1,23 | 4,10 | 0,53 | 58 % | 0,17 |
| 2 | duo | 21,97 | 9,31 | 4,18 | 1,30 | 3,38 | 0,45 | 40 % | 0,15 |
| 3 | pareto_lam2.0 | 30,53 | 10,20 | 4,46 | 1,49 | 3,81 | 0,44 | 68 % | 0,23 |
| 4 | pareto_lam0.25 | 30,61 | 9,34 | 4,09 | 1,40 | 3,48 | 0,38 | 32 % | 0,20 |
| 5 | poc_regulier | 35,29 | 9,81 | 4,25 | 1,44 | 3,79 | 0,34 | 72 % | 0,30 |
| 6 | poc_solidaire | 37,22 | 11,97 | 5,38 | 1,78 | 4,41 | 0,40 | 57 % | 0,30 |
| 7 | baseline_utilisateur | 37,95 | 11,58 | 5,17 | 1,92 | 3,72 | 0,77 | 48 % | 0,14 |
| 8 | poc_libre | 38,42 | 9,24 | 4,09 | 1,23 | 3,58 | 0,34 | 27 % | 0,26 |
| 9 | pareto_lam0.5 | 39,18 | 9,51 | 4,18 | 1,40 | 3,63 | 0,30 | 48 % | 0,32 |
| 10 | baseline_janko_adapte | 54,87 | 20,29 | 10,10 | 3,49 | 6,08 | 0,62 | 93 % | 0,36 |
| 11 | baseline_standard_lineaire | 66,99 | 14,65 | 6,69 | 2,36 | 5,09 | 0,51 | 87 % | 0,50 |
| 12 | baseline_wicki_hayden_adapte | 67,12 | 15,00 | 7,16 | 2,01 | 5,10 | 0,74 | 3 % | 0,29 |

### Après redistribution des notes communes

| Rang | Disposition | Conflits /1 000 | Coût /note | Effort | Distance | Enchaînement | Paires doigts | Voisins | CV doigts | Changements /1 000 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **candidat_armure** | **7,89** | 10,04 | 4,21 | 1,23 | 4,05 | 0,54 | 58 % | 0,16 | 13,0 |
| 2 | duo | 10,03 | 9,28 | 4,17 | 1,30 | 3,34 | 0,46 | 40 % | 0,14 | 11,1 |
| 3 | pareto_lam0.25 | 14,01 | 9,26 | 4,07 | 1,39 | 3,41 | 0,39 | 32 % | 0,19 | 15,1 |
| 4 | pareto_lam2.0 | 14,51 | 10,16 | 4,48 | 1,49 | 3,74 | 0,45 | 68 % | 0,23 | 15,1 |
| 5 | poc_regulier | 15,35 | 9,69 | 4,21 | 1,40 | 3,73 | 0,35 | 72 % | 0,30 | 19,2 |
| 6 | pareto_lam0.5 | 15,80 | 9,45 | 4,21 | 1,40 | 3,53 | 0,31 | 48 % | 0,31 | 21,2 |
| 7 | baseline_utilisateur | 16,27 | 11,33 | 5,10 | 1,85 | 3,61 | 0,77 | 48 % | 0,15 | 20,8 |
| 8 | poc_solidaire | 17,08 | 11,88 | 5,35 | 1,78 | 4,33 | 0,42 | 57 % | 0,28 | 18,3 |
| 9 | poc_libre | 18,82 | 9,10 | 4,07 | 1,21 | 3,47 | 0,34 | 27 % | 0,26 | 17,3 |
| 10 | baseline_janko_adapte | 28,17 | 19,92 | 9,92 | 3,39 | 5,98 | 0,64 | 93 % | 0,34 | 24,5 |
| 11 | baseline_wicki_hayden_adapte | 33,03 | 14,76 | 6,99 | 2,04 | 4,98 | 0,75 | 3 % | 0,27 | 27,0 |
| 12 | baseline_standard_lineaire | 35,61 | 14,45 | 6,61 | 2,35 | 4,97 | 0,53 | 87 % | 0,48 | 27,4 |

## 4. Résultats sur l'entraînement (296 pièces, 251 846 notes)

Extrait trié ; le fichier `resultats_train.csv` contient les 12 dispositions et les deux modes.

| Mode | Rang | Disposition | Conflits /1 000 | Coût /note | Voisins |
|---|---:|---:|---:|---:|---:|
| main fixe | 1 | **candidat_armure** | 14,38 | 9,65 | 58 % |
| main fixe | 2 | duo | 30,15 | 8,81 | 40 % |
| main fixe | 3 | pareto_lam0.25 | 39,80 | 8,78 | 32 % |
| main fixe | 5 | poc_regulier | 42,93 | 9,42 | 72 % |
| redistribution | 1 | **candidat_armure** | 5,07 | 9,62 | 58 % |
| redistribution | 2 | duo | 15,41 | 8,79 | 40 % |
| redistribution | 3 | pareto_lam0.25 | 21,94 | 8,71 | 32 % |
| redistribution | 7 | poc_regulier | 26,73 | 9,34 | 72 % |

## 5. Ce que la nouvelle disposition change

- **Conflits** : `candidat_armure` est première en conflits sur l'entraînement comme sur la validation, en main fixe comme après redistribution. Sur la validation après redistribution : **7,89 conflits /1 000** contre 10,03 pour l'ancien `duo` (−21 %) et 15,35 pour `POC régulier` (−49 %). Sur l'entraînement après redistribution : 5,07 contre 15,41 (−67 %).
- **Coût ergonomique** : il est plus élevé que `duo` d'environ 8 % sur la validation (10,04 contre 9,28 après redistribution ; 10,08 contre 9,31 en main fixe). L'écart vient surtout de l'enchaînement (+0,71) et de l'effort (+0,04), pas de la distance (1,23 contre 1,30 : légèrement plus basse).
- **Régularité** : `candidat_armure` rapproche davantage les demi-tons que `duo` (58 % de voisins contre 40 %), avec un meilleur équilibre des doigts sur la validation après redistribution (CV 0,16 contre 0,14 pour `duo`, très proche ; l'ancien `duo` reste légèrement plus équilibré). Elle reste moins régulière que `POC régulier` (72 %) et `Janko` (93 %), mais bien plus que `pareto_lam0.25` (32 %) ou `POC libre` (27 %).
- **Compromis** : la priorité aux conflits ×15 a été choisie pour réduire fortement les incompatibilités de doigts ; elle coûte environ 0,7 à 0,8 point de coût par note par rapport à `duo`. Aucun score unique n'est utilisé pour classer : conflits, coût détaillé et régularité restent séparés.

### Par école (validation)

| École | Cand. conflits (main fixe) | Duo conflits (main fixe) | Cand. coût (main fixe) | Duo coût (main fixe) | Cand. conflits (redist.) | Duo conflits (redist.) | Cand. coût (redist.) | Duo coût (redist.) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| allemand | 23,8 | 30,7 | 9,18 | 8,67 | 10,1 | 13,7 | 9,15 | 8,66 |
| anglais | 15,9 | 18,3 | 10,20 | 8,94 | 11,2 | 11,3 | 10,24 | 9,02 |
| empfindsam_galant | 28,4 | 20,8 | 10,71 | 11,08 | 3,8 | 3,8 | 10,62 | 10,92 |
| français | 20,3 | 20,9 | 10,03 | 8,79 | 8,2 | 10,7 | 9,92 | 8,74 |
| italien | 19,6 | 19,2 | 10,29 | 9,09 | 6,2 | 10,7 | 10,25 | 9,05 |

### Par compositeur (validation, après redistribution)

| Compositeur | Cand. conflits | Duo conflits | Cand. coût | Duo coût |
|---|---:|---:|---:|---:|
| Baldassare Galuppi | 8,4 | 4,6 | 9,88 | 8,07 |
| Carl Philipp Emanuel Bach | 3,8 | 3,8 | 10,62 | 10,92 |
| Domenico Scarlatti | 6,4 | 9,1 | 10,62 | 9,33 |
| François Couperin | 0,0 | 0,0 | 9,38 | 7,35 |
| Georg Friedrich Händel | 8,1 | 11,2 | 8,49 | 8,65 |
| Jean-Philippe Rameau | 9,4 | 13,3 | 8,75 | 8,09 |
| Johann Jakob Froberger | 3,7 | 18,4 | 10,24 | 9,76 |
| Johann Sebastian Bach | 12,1 | 16,1 | 9,81 | 8,67 |
| Orlando Gibbons | 17,8 | 13,4 | 11,45 | 10,21 |
| Pancrace Royer | 15,1 | 18,8 | 11,63 | 10,77 |
| William Byrd | 4,6 | 9,3 | 9,04 | 7,84 |

Les compositeurs absents de la validation ne figurent pas dans ce tableau ; les effectifs par compositeur restent faibles (souvent 1 à 5 pièces), donc les écarts individuels sont fragiles. La pondération reste : école → compositeur → recueil → notes.

## 6. Limites et hypothèses

1. **Instantané du corpus.** Passe figée sur 385 fichiers convertis / 380 pièces analysées (5 exclusions : 1 rythme non mesuré, 4 `a_trancher`). Quatre nouveaux fichiers Rameau sont apparus après la passe ; ils ne sont pas inclus. Les chiffres changeront légèrement sur le corpus stabilisé.
2. **Validation reconstruite.** Les pièces sont encore `non_classe` : le partage entraînement/validation est un tirage déterministe par recueil (graine 20261225), pas une séparation curatée par école ou compositeur. La validation est petite (84 pièces, 64 144 notes).
3. **Armure écrite seulement.** La tonalité réelle et les modulations non écrites ne sont pas analysées ; les accidents locaux ne déclenchent pas la permutation. Les 4 changements d'armure en cours de pièce sont bien pris note par note.
4. **Sélection sur l'entraînement.** Les 7 essais d'hyperparamètres ont été comparés sur l'entraînement seul ; la validation n'a servi qu'au contrôle final. Un seul jeu de paramètres (priorité 15, λ 0,65, graine 20261229) a été retenu.
5. **Géométrie et ergonomie non calibrées.** Les efforts, agilités et positions de `_modele.yaml` restent des hypothèses de travail.
6. **Répétition et tempo.** `meme_touche_repetee` vaut `null` dans `config/` ; 0 est une hypothèse de travail, à compléter par une sensibilité 5 et 10. Tempo de référence 60 BPM, faute de tempo dans le corpus.
7. **Baselines désavantagées.** La main fixe pénalise structurellement Janko et Wicki-Hayden ; leurs versions adaptées servent de repère, pas de verdict.
8. **Pas encore de test physique.** Aucune mesure de fatigue réelle ni d'apprentissage n'a été faite ; le candidat doit être essayé sur le prototype.

## 7. Fichiers et reproduire

Dans le dossier de génération [`reports/2026-12-25_armure/`](../) :

| Fichier | Contenu |
|---|---|
| `disposition/candidat_armure.json` | La nouvelle disposition (à charger dans le schéma ou le futur export keymap) |
| `disposition/candidat_armure.keymap.txt` | Bloc keymap firmware prêt à copier-coller |
| `disposition/candidat_armure.html` | Schéma graphique interactif |
| `optimisation_armure.json` | Paramètres, graines, audit, résultats d'entraînement complets |
| `audit_armure.csv`, `audit_armure.json` | Contrôle des armures, orthographes et positions |
| `exploration_train.csv` | Les 7 essais d'hyperparamètres sur l'entraînement (sans validation) |
| `resultats_train.csv`, `resultats_train.json` | Classement et détail sur l'entraînement |
| `resultats_validation.csv`, `resultats_validation.json` | Classement et détail sur la validation |
| `resultats_train_candidat.csv` | Résumé rapide du candidat sur l'entraînement |

Reproduire :

```bash
# 1. Optimisation sur l'entraînement (la validation reste réservée)
python3 src/optimiser_armure.py \
  --sortie-dir reports/2026-12-25_armure \
  --nom candidat_armure \
  --priorite 15 --poids-regularite 0.65 \
  --departs 12 --iterations 30000 \
  --graine 20261229 --graine-partage 20261225 \
  --repetition-penalite 0 --tempo-bpm 60 --date 2026-12-25

# 2. Évaluations (validation une seule fois après figement)
python3 src/optimiser_armure.py --evaluer train \
  --sortie-dir reports/2026-12-25_armure \
  --nom candidat_armure --repetition-penalite 0 --tempo-bpm 60 --date 2026-12-25
python3 src/optimiser_armure.py --evaluer validation \
  --sortie-dir reports/2026-12-25_armure \
  --nom candidat_armure --repetition-penalite 0 --tempo-bpm 60 --date 2026-12-25

# 3. Tests
python3 -m unittest discover -s tests
```

## 8. Suite

La disposition `candidat_armure` est prête à être examinée dans `reports/2026-12-25_armure/disposition/candidat_armure.html` et à être essayée sur le prototype. Avant de la considérer comme définitive, il faudra : la relancer sur un corpus stabilisé (les 4 nouveaux fichiers Rameau et les prochaines collectes), vérifier une sensibilité tempo/répétition et, si possible, comparer `candidat_armure` et `duo` sur des essais de jeu réels (conflits ressentis, fatigue, apprentissage).

## 9. Paramètre général « ton voisin »

Le nouveau paramètre d'évaluation `part_ton_voisin` (part des intervalles d'un ton entier dont les touches sont à ≤ 1,5 pas) a été ajouté au projet. Valeurs principales : `candidat_armure` 28 %, `duo` 17 %, `POC régulier` 34 %, `Janko adapté` 69 %, `Wicki-Hayden adapté` 76 %, clavier standard adapté 0 %. Détail et définition : [`reports/etudes/parametre-ton-voisin-2026-12-25.md`](../../etudes/parametre-ton-voisin-2026-12-25.md).
