# Baseline du clavier utilisateur — 25 décembre 2026

- Date de la passe : 25 décembre 2026
- Script : `src/dispositions.py` (commande `baseline-utilisateur`)
- Keymap source archivé : [`reports/dispositions/keymap_utilisateur_source.txt`](dispositions/keymap_utilisateur_source.txt)
- Disposition produite : [`reports/dispositions/baseline_utilisateur.json`](dispositions/baseline_utilisateur.json)
- Évaluation détaillée : [`reports/dispositions/evaluation_baseline_utilisateur_2026-12-25.json`](dispositions/evaluation_baseline_utilisateur_2026-12-25.json)
- Page graphique : [`reports/schemas/baseline_utilisateur.html`](schemas/baseline_utilisateur.html)
- Géométrie : `config/geometry/_modele.yaml` (8 × 4 + 7 pouces, colonnes accessibles 2–7)
- Règles : `config/ergonomie.yaml`
- Paramètres : tempo 60 BPM, pénalité de répétition 0 (valeur `null` dans `config/`, donc fournie explicitement en sensibilité), aucune optimisation aléatoire (adaptation déterministe, sans graine)

## En bref

Le keymap a été converti, adapté à la géométrie évaluée, puis imposé comme **baseline de référence** dans `reports/dispositions/baseline_utilisateur.json`.

Résultats globaux pondérés (plus bas = meilleur pour les conflits et le coût) :

| Disposition | Conflits /1000 notes | Coût ergo /note | Régularité : demi-ton moyen | Demi-tons voisins | CV des doigts |
|---|---:|---:|---:|---:|---:|
| Clavier standard adapté | 67,8 | 13,31 | 1,52 pas | 87 % | 0,51 |
| Janko adapté | 53,6 | 18,45 | 1,52 pas | 93 % | 0,36 |
| Wicki-Hayden adapté | 76,4 | 13,84 | 3,32 pas | 3 % | 0,30 |
| **Keymap utilisateur adapté** | **46,7** | **11,72** | **2,04 pas** | **48 %** | **0,17** |
| POC libre | 39,1 | 9,08 | 3,05 pas | 23 % | 0,27 |
| POC régulier | 39,5 | 9,69 | 1,67 pas | 72 % | 0,23 |
| POC solidaire | 42,4 | 11,21 | 1,63 pas | 53 % | 0,32 |

Lecture simple :

- le keymap utilisateur adapté fait **mieux que le clavier standard adapté** sur les deux indicateurs principaux : 46,7 conflits pour 1 000 notes au lieu de 67,8, et 11,72 de coût ergonomique par note au lieu de 13,31 ;
- il est aussi **mieux que Janko et Wicki-Hayden adaptés** sur le coût ergonomique, et mieux que Wicki-Hayden sur les conflits ;
- le POC régulier reste devant sur les conflits (39,5) et le coût (9,69), mais le keymap utilisateur a le **meilleur équilibre d'utilisation des doigts** (CV 0,17 contre 0,23), et il est plus régulier localement que le POC libre (48 % de demi-tons voisins contre 23 %).

## Ce que dit le keymap fourni

Le keymap comprend 58 touches utiles : 6 colonnes × 4 lignes + 5 pouces par main. Pour le faire entrer dans nos outils actuels (31 touches accessibles par main, fenêtres de hauteur fixes), j'ai dû faire des choix explicites. Ils sont détaillés ci-dessous et réversibles.

### 1. Convention d'octave

Le keymap utilise la numérotation **scientifique** : `do4` = `C4` = MIDI 60. Le projet nomme cette note `do3`. J'ai donc converti en MIDI avec `do4 = 60`, ce qui place le clavier dans la bonne région 36–84 (le grave du keymap, `do2`, correspond au `do1` du projet, MIDI 36).

### 2. Position dans notre géométrie

- Les 6 colonnes du clavier réel sont associées aux 6 colonnes accessibles de notre modèle, de l'intérieur vers l'extérieur : colonnes 2 à 7. Les colonnes extrêmes c1 et c8 du modèle, absentes du clavier réel, restent réservées comme dans le POC (ADR 0002).
- Les 4 lignes `-1, 0, 1, 2` sont conservées.
- Les 5 touches de pouce réelles sont placées sur les 5 touches de pouce centrales du modèle (`p-2` à `p+2`), dans l'ordre intérieur/extérieur. Les deux touches extrêmes du modèle (`p-3`, `p+3`) n'existent pas dans le keymap ; elles ont été utilisées pour compléter les notes manquantes.

### 3. Anomalies du keymap brut (constatées, non corrigées à la main)

Le keymap brut ne couvre pas exactement les 49 notes de la plage 36–84 :

- **notes absentes** : `do♯1` (MIDI 37) et `fa♯1` (MIDI 42) n'apparaissent nulle part ;
- **note hors plage 4 octaves** : `ré♯5` (MIDI 87) dépasse la limite 84 ;
- **doublons** : plusieurs touches portent la même note dans une même main (par exemple `la♯2` deux fois à gauche, `la♯4` deux fois à droite, etc.) ;
- **ligne 2 très particulière** : elle contient des notes très éloignées du reste et des doublons, alors que les lignes `-1`, `0` et `1` sont cohérentes entre les deux mains (décalage de deux octaves, avec quelques écarts).

### 4. Règle d'adaptation déterministe

Pour produire une disposition complète et comparable aux autres baselines :

1. une note hors de la fenêtre de sa main est **repliée à l'octave la plus proche** (même classe de hauteur) ;
2. chaque note présente dans le keymap reste sur une de ses touches d'origine ;
3. les touches libres (doublons non retenus + touches absentes du clavier réel) reçoivent les notes manquantes en minimisant d'abord la **somme des efforts** des touches, puis la **distance moyenne entre demi-tons successifs**, avec départage déterministe. La recherche est exhaustive (petite taille), donc reproductible.

Détail des repliements d'octave nécessaires :

| Main | Touche | Note du keymap | Devenir dans la fenêtre |
|---|---|---|---|
| Gauche | c2_l2 | la♯3 (70) | la♯2 (58) |
| Gauche | c6_l2 | ré4 (74) | ré3 (62) |
| Gauche | c7_l2 | ré♯4 (75) | ré♯3 (63) |
| Droite | c7_l2 | ré♯5 (87) | ré♯4 (75) |

Notes manquantes complétées :

- main gauche : `do♯1`, `fa♯1`, `mi3`, `fa3`, `fa♯3` ;
- main droite : `fa♯2`, `sol2`, `sol♯2`, `la2`, `si2`, `do♯3`.

**Test de robustesse** : une variante sans repliement d'octave (les touches hors fenêtre sont simplement libérées) donne 46,4 conflits/1000 et 11,86 de coût/note, soit un écart d'environ 1 % sur le coût et 0,3 point de conflits. Le classement ne change pas : l'adaptation n'explique donc pas les conclusions principales.

## Résultats globaux pondérés détaillés

| Disposition | Conflits /1000 | Coût ergo | effort | distance | enchaîn. | paires doigts | Score combiné | Demi-ton moyen | Voisins | Vecteur dominant (demi-ton) | CV doigts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Standard adapté | 67,8 | 13,31 | 5,92 | 2,04 | 4,76 | 0,59 | 13,99 | 1,52 | 87 % | 70 % | 0,51 |
| Janko adapté | 53,6 | 18,45 | 8,52 | 3,22 | 6,13 | 0,58 | 18,98 | 1,52 | 93 % | 40 % | 0,36 |
| Wicki-Hayden adapté | 76,4 | 13,84 | 6,26 | 1,95 | 4,99 | 0,64 | 14,61 | 3,32 | 3 % | 30 % | 0,30 |
| **Keymap utilisateur** | **46,7** | **11,72** | 5,10 | 1,99 | 3,98 | 0,65 | **12,19** | 2,04 | 48 % | 18 % | **0,17** |
| POC libre | 39,1 | 9,08 | 3,96 | 1,27 | 3,60 | 0,25 | 9,47 | 3,05 | 23 % | 8 % | 0,27 |
| POC régulier | 39,5 | 9,69 | 4,16 | 1,34 | 3,81 | 0,38 | 10,09 | 1,67 | 72 % | 17 % | 0,23 |
| POC solidaire | 42,4 | 11,21 | 4,70 | 1,84 | 4,31 | 0,36 | 11,63 | 1,63 | 53 % | 13 % | 0,32 |

Dans l'ensemble brut, sans pondération (toutes notes confondues) : le keymap utilisateur donne 40,9 conflits/1000 et 11,95 de coût/note, contre 52,8 et 13,71 pour le clavier standard adapté.

## Résultats par école (pondérés par compositeur dans chaque école)

| École | Compositeurs | Pièces | Notes | Conflits/1000 utilisateur | Conflits/1000 standard | Coût utilisateur | Coût standard |
|---|---:|---:|---:|---:|---:|---:|---:|
| allemand | 3 | 258 | 211 953 | 40,7 | 45,0 | 11,55 | 13,74 |
| anglais | 3 | 7 | 3 646 | 46,6 | 88,4 | 10,69 | 13,96 |
| empfindsam_galant | 1 | 2 | 2 182 | 51,3 | 73,3 | 12,56 | 11,96 |
| français | 2 | 16 | 12 464 | 36,3 | 62,0 | 11,36 | 13,02 |
| italien | 4 | 12 | 12 646 | 58,7 | 70,5 | 12,46 | 13,87 |

Le keymap utilisateur fait mieux que le standard en conflits dans toutes les écoles. En coût ergonomique, il fait mieux partout sauf pour l'école `empfindsam_galant` (2 pièces seulement : indicateur peu stable).

## Résultats par compositeur

| Compositeur | École | Pièces | Notes | Conflits/1000 utilisateur | Coût utilisateur | Conflits/1000 standard | Coût standard |
|---|---|---:|---:|---:|---:|---:|---:|
| Johann Sebastian Bach | allemand | 231 | 200 066 | 41,6 | 12,11 | 51,1 | 13,71 |
| Georg Friedrich Händel | allemand | 26 | 11 046 | 29,5 | 10,93 | 37,7 | 13,31 |
| Dietrich Buxtehude | allemand | 1 | 841 | 51,1 | 11,61 | 46,4 | 14,19 |
| William Byrd | anglais | 4 | 1 778 | 65,8 | 11,20 | 133,3 | 14,23 |
| Orlando Gibbons | anglais | 2 | 1 525 | 42,0 | 8,98 | 53,1 | 13,50 |
| John Bull | anglais | 1 | 343 | 32,1 | 11,90 | 78,7 | 14,14 |
| Carl Philipp Emanuel Bach | empfindsam_galant | 2 | 2 182 | 51,3 | 12,56 | 73,3 | 11,96 |
| Pancrace Royer | français | 14 | 11 062 | 44,7 | 11,41 | 76,8 | 13,30 |
| Jean-Philippe Rameau | français | 2 | 1 402 | 27,8 | 11,30 | 47,1 | 12,74 |
| Baldassare Galuppi | italien | 6 | 9 892 | 22,9 | 10,62 | 50,0 | 15,14 |
| Johann Jakob Froberger | italien | 4 | 1 123 | 96,2 | 12,00 | 139,8 | 12,85 |
| Ascanio Mayone | italien | 1 | 702 | 104,0 | 13,06 | 68,4 | 13,76 |
| Pietro Domenico Paradisi | italien | 1 | 929 | 11,8 | 14,15 | 23,7 | 13,75 |

Comme dans le POC, les compositeurs à une seule pièce (Buxtehude, Bull, Mayone, Paradisi) sont très instables. Mayone est le seul cas où le keymap utilisateur fait moins bien que le standard en conflits (104,0 contre 68,4) ; Froberger reste très conflictuel (96,2). À revoir avec plus de pièces italiennes.

## Répartition des doigts (keymap utilisateur)

| Doigt | Part des notes |
|---|---:|
| Auriculaire | 24,1 % |
| Index | 22,7 % |
| Pouce | 20,9 % |
| Annulaire | 16,6 % |
| Majeur | 15,7 % |

L'équilibre est le meilleur de toutes les dispositions testées (CV 0,17). L'annulaire et le majeur, moins agiles dans le modèle, restent moins chargés.

## Sensibilité au tempo et à la pénalité de répétition inconnue

| Scénario | Utilisateur : conflits | Utilisateur : coût | Standard : conflits | Standard : coût | POC régulier : conflits | POC régulier : coût |
|---|---:|---:|---:|---:|---:|---:|
| Tempo 60, répétition 0 | 46,7 | 11,72 | 67,8 | 13,31 | 39,5 | 9,69 |
| Tempo 60, répétition 5 | 46,7 | 13,26 | 67,8 | 14,75 | 39,5 | 11,21 |
| Tempo 60, répétition 10 | 46,7 | 14,80 | 67,8 | 16,20 | 39,5 | 12,73 |
| Tempo 90, répétition 0 | 46,7 | 11,73 | 67,8 | 13,32 | 39,5 | 9,70 |
| Tempo 120, répétition 0 | 46,7 | 11,88 | 67,8 | 13,66 | 39,5 | 9,99 |

La pénalité de répétition coûte à peu près pareil à toutes les dispositions ; le classement reste identique. Le tempo change peu le coût (moins de 2 % entre 60 et 120 BPM). Détail dans `reports/dispositions/sensibilite_baseline_utilisateur_2026-12-25.json`.

## Limites et hypothèses

1. **Le keymap réel n'a pas la même structure que notre modèle courant.** Le clavier fourni a 29 touches par main (6 colonnes × 4 lignes + 5 pouces) et ses deux mains sont espacées d'environ deux octaves. Notre modèle actuel impose 31 touches accessibles par main et deux fenêtres qui se chevauchent sur 13 notes (gauche 36–66, droite 54–84), soit un écart de 18 demi-tons. L'adaptation (repliement d'octave, complétion) est donc une **déformation contrôlée** pour rendre la comparaison possible ; elle est documentée et testée en variante, mais elle n'est pas neutre.
2. **Touches de pouce.** Les 5 pouces réels ont été placés sur les 5 pouces centraux `p-2..p+2` ; le keymap ne dit pas où se situent exactement les deux pouces manquants du modèle. Un autre placement changerait légèrement le coût.
3. **Fenêtres de mains et doublons.** Les 13 notes communes aux deux mains sont une hypothèse du POC (fenêtres contiguës), pas une décision validée. Le keymap réel suggère plutôt un partage en deux octaves par main avec peu de chevauchement : il faudra trancher ce point avant de figer la baseline.
4. **Géométrie non validée.** Les efforts, agilités et positions de `_modele.yaml` restent des hypothèses. Les colonnes c1/c8 sont réservées par convention (ADR 0002).
5. **Pas de groupe de validation.** Toutes les pièces sont `non_classe` ; les chiffres sont dans l'échantillon et optimistes.
6. **Corpus déséquilibré.** 231 pièces de Bach sur 295 ; les résultats par compositeur à faible effectif sont fragiles. Les ornements ne sont pas développés et la permutation à l'armure n'est pas appliquée.
7. **Répétition inconnue.** `enchainements.meme_touche_repetee` vaut `null` dans `config/ergonomie.yaml` ; la valeur 0 utilisée ici est une hypothèse de travail, complétée par la sensibilité 5 et 10.

## Ce que je recommande ensuite

- **Valider le partage des mains** : le keymap utilisateur plaide pour deux mains à deux octaves d'écart avec peu de doublons, plutôt que pour les 13 doublons du POC. C'est la question la plus importante avant de régler d'autres paramètres.
- **Créer une géométrie nommée du clavier réel** (6 colonnes × 4 lignes + 5 pouces, 29 touches par main) dans `config/geometry/` via `harness_master`, pour évaluer le keymap **sans repliement ni complétion**. Je n'ai pas modifié `config/` ni `docs/`.
- **Choisir la pénalité de répétition** après quelques essais sur le prototype et remplir `meme_touche_repetee` dans `config/ergonomie.yaml`.
- **Isoler un groupe `validation`** avant de régler λ ou d'autres paramètres sur les résultats.

## Reproduire

```bash
python3 src/dispositions.py baseline-utilisateur \
  --keymap reports/dispositions/keymap_utilisateur_source.txt \
  --nom utilisateur \
  --sortie reports/dispositions/baseline_utilisateur.json \
  --sortie-evaluation reports/dispositions/evaluation_baseline_utilisateur_2026-12-25.json \
  --sortie-schema reports/schemas/baseline_utilisateur.html \
  --geometry config/geometry/_modele.yaml \
  --ergonomie config/ergonomie.yaml \
  --colonnes-accessibles 2-7 \
  --repetition-penalite 0 --tempo-bpm 60 --date 2026-12-25

# Tests
python3 -m unittest discover -s tests
```
