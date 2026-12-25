# Baseline du clavier utilisateur — 25 décembre 2026

- Date de la passe : 25 décembre 2026
- Script : `src/dispositions.py` (commande `baseline-utilisateur`)
- Keymap source archivé : [`reports/archives/keymap_utilisateur_source.txt`](../../archives/keymap_utilisateur_source.txt)
- Disposition produite : [`reports/2026-12-25_baseline_utilisateur/disposition/baseline_utilisateur.json`](../disposition/baseline_utilisateur.json)
- Évaluation détaillée : [`reports/2026-12-25_baseline_utilisateur/resultats/evaluation_baseline_utilisateur_2026-12-25.json`](evaluation_baseline_utilisateur_2026-12-25.json)
- Page graphique : [`reports/2026-12-25_baseline_utilisateur/disposition/baseline_utilisateur.html`](../disposition/baseline_utilisateur.html)
- Géométrie : `config/geometry/_modele.yaml` (8 × 4 + 7 pouces, colonnes accessibles 2–7)
- Règles : `config/ergonomie.yaml`
- Paramètres : tempo 60 BPM, pénalité de répétition 0 (valeur `null` dans `config/`, donc fournie explicitement en sensibilité), aucune optimisation aléatoire (adaptation déterministe, sans graine)
- Révision du 25 décembre 2026 : paramètres de `config/geometry/_modele.yaml` mis à jour (agilité du pouce 0,9, de l'auriculaire 0,5 ; efforts des colonnes extérieures c7/c8 renforcés). La disposition adaptée est inchangée ; l'évaluation et les coûts sont recalculés.

## En bref

Le keymap a été converti, adapté à la géométrie évaluée, puis imposé comme **baseline de référence** dans `reports/2026-12-25_baseline_utilisateur/disposition/baseline_utilisateur.json`.

Résultats globaux pondérés (plus bas = meilleur pour les conflits et le coût) :

| Disposition | Conflits /1000 notes | Coût ergo /note | Régularité : demi-ton moyen | Demi-tons voisins | CV des doigts |
|---|---:|---:|---:|---:|---:|
| Clavier standard adapté | 67,8 | 14,27 | 1,52 pas | 87 % | 0,51 |
| Janko adapté | 53,6 | 19,97 | 1,52 pas | 93 % | 0,36 |
| Wicki-Hayden adapté | 76,4 | 14,90 | 3,32 pas | 3 % | 0,30 |
| **Keymap utilisateur adapté** | **46,7** | **12,54** | **2,04 pas** | **48 %** | **0,17** |
| POC libre | 40,8 | 9,60 | 2,78 pas | 27 % | 0,29 |
| POC régulier | 38,1 | 10,52 | 1,55 pas | 72 % | 0,19 |
| POC solidaire | 45,8 | 11,40 | 1,84 pas | 57 % | 0,34 |

Lecture simple :

- le keymap utilisateur adapté fait **mieux que le clavier standard adapté** sur les deux indicateurs principaux : 46,7 conflits pour 1 000 notes au lieu de 67,8, et 12,54 de coût ergonomique par note au lieu de 14,27 ;
- il est aussi **mieux que les trois baselines adaptées** sur les conflits et sur le coût ergonomique ;
- le keymap utilisateur a le **meilleur équilibre d'utilisation des doigts** (CV 0,17 contre 0,19 pour le POC régulier), et il est plus régulier localement que le POC libre (48 % de demi-tons voisins contre 27 %), mais moins que le POC régulier (72 %) ;
- le POC régulier reste légèrement devant sur les conflits (38,1 contre 46,7) et sur le coût (10,52 contre 12,54).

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

**Test de robustesse** : une variante sans repliement d'octave (les touches hors fenêtre sont simplement libérées) donne 46,4 conflits/1000 et 12,75 de coût/note, soit un écart d'environ 2 % sur le coût et 0,3 point de conflits. Le classement ne change pas : l'adaptation n'explique donc pas les conclusions principales.

## Résultats globaux pondérés détaillés

| Disposition | Conflits /1000 | Coût ergo | effort | distance | enchaîn. | paires doigts | Score combiné | Demi-ton moyen | Voisins | Vecteur dominant (demi-ton) | CV doigts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Standard adapté | 67,8 | 14,27 | 6,72 | 2,20 | 4,76 | 0,59 | 14,95 | 1,52 | 87 % | 70 % | 0,51 |
| Janko adapté | 53,6 | 19,97 | 9,77 | 3,49 | 6,13 | 0,58 | 20,51 | 1,52 | 93 % | 40 % | 0,36 |
| Wicki-Hayden adapté | 76,4 | 14,90 | 7,15 | 2,11 | 4,99 | 0,64 | 15,66 | 3,32 | 3 % | 30 % | 0,30 |
| **Keymap utilisateur** | **46,7** | **12,54** | 5,75 | 2,16 | 3,98 | 0,65 | **13,01** | 2,04 | 48 % | 18 % | **0,17** |
| POC libre | 40,8 | 9,60 | 4,27 | 1,37 | 3,62 | 0,34 | 10,00 | 2,78 | 27 % | 7 % | 0,29 |
| POC régulier | 38,1 | 10,52 | 4,59 | 1,52 | 3,97 | 0,43 | 10,90 | 1,55 | 72 % | 12 % | 0,19 |
| POC solidaire | 45,8 | 11,40 | 5,05 | 1,77 | 4,18 | 0,40 | 11,85 | 1,84 | 57 % | 17 % | 0,34 |

Dans l'ensemble brut, sans pondération (toutes notes confondues) : le keymap utilisateur donne 40,9 conflits/1000 et 12,72 de coût/note, contre 52,8 et 14,75 pour le clavier standard adapté.

## Résultats par école (pondérés par compositeur dans chaque école)

| École | Compositeurs | Pièces | Notes | Conflits/1000 utilisateur | Conflits/1000 standard | Coût utilisateur | Coût standard |
|---|---:|---:|---:|---:|---:|---:|---:|
| allemand | 3 | 258 | 211 953 | 40,7 | 45,0 | 12,31 | 14,67 |
| anglais | 3 | 7 | 3 646 | 46,6 | 88,4 | 11,25 | 15,07 |
| empfindsam_galant | 1 | 2 | 2 182 | 51,3 | 73,3 | 13,92 | 12,88 |
| français | 2 | 16 | 12 464 | 36,3 | 62,0 | 12,03 | 13,83 |
| italien | 4 | 12 | 12 646 | 58,7 | 70,5 | 13,19 | 14,89 |

Le keymap utilisateur fait mieux que le standard en conflits dans toutes les écoles. En coût ergonomique, il fait mieux partout sauf pour l'école `empfindsam_galant` (2 pièces seulement : indicateur peu stable).

## Résultats par compositeur

| Compositeur | École | Pièces | Notes | Conflits/1000 utilisateur | Coût utilisateur | Conflits/1000 standard | Coût standard |
|---|---|---:|---:|---:|---:|---:|---:|
| Johann Sebastian Bach | allemand | 231 | 200 066 | 41,6 | 12,90 | 51,1 | 14,76 |
| Georg Friedrich Händel | allemand | 26 | 11 046 | 29,5 | 11,62 | 37,7 | 14,27 |
| Dietrich Buxtehude | allemand | 1 | 841 | 51,1 | 12,42 | 46,4 | 14,98 |
| William Byrd | anglais | 4 | 1 778 | 65,8 | 11,86 | 133,3 | 15,19 |
| Orlando Gibbons | anglais | 2 | 1 525 | 42,0 | 9,42 | 53,1 | 14,73 |
| John Bull | anglais | 1 | 343 | 32,1 | 12,46 | 78,7 | 15,30 |
| Carl Philipp Emanuel Bach | empfindsam_galant | 2 | 2 182 | 51,3 | 13,92 | 73,3 | 12,88 |
| Pancrace Royer | français | 14 | 11 062 | 44,7 | 12,18 | 76,8 | 14,14 |
| Jean-Philippe Rameau | français | 2 | 1 402 | 27,8 | 11,88 | 47,1 | 13,51 |
| Baldassare Galuppi | italien | 6 | 9 892 | 22,9 | 11,16 | 50,0 | 16,27 |
| Johann Jakob Froberger | italien | 4 | 1 123 | 96,2 | 12,68 | 139,8 | 14,05 |
| Ascanio Mayone | italien | 1 | 702 | 104,0 | 13,59 | 68,4 | 14,58 |
| Pietro Domenico Paradisi | italien | 1 | 929 | 11,8 | 15,32 | 23,7 | 14,68 |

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
| Tempo 60, répétition 0 | 46,7 | 12,54 | 67,8 | 14,27 | 38,1 | 10,52 |
| Tempo 60, répétition 5 | 46,7 | 14,08 | 67,8 | 15,71 | 38,1 | 12,03 |
| Tempo 60, répétition 10 | 46,7 | 15,62 | 67,8 | 17,16 | 38,1 | 13,55 |
| Tempo 90, répétition 0 | 46,7 | 12,55 | 67,8 | 14,28 | 38,1 | 10,53 |
| Tempo 120, répétition 0 | 46,7 | 12,71 | 67,8 | 14,67 | 38,1 | 10,74 |

La pénalité de répétition coûte à peu près pareil à toutes les dispositions ; le classement reste identique. Le tempo change peu le coût (moins de 3 % entre 60 et 120 BPM). Détail dans `reports/2026-12-25_baseline_utilisateur/resultats/sensibilite_baseline_utilisateur_2026-12-25.json`.

## Limites et hypothèses

1. **Le keymap réel n'a pas la même structure que notre modèle courant.** Le clavier fourni a 29 touches par main (6 colonnes × 4 lignes + 5 pouces) et ses deux mains sont espacées d'environ deux octaves. Notre modèle actuel impose 31 touches accessibles par main et deux fenêtres qui se chevauchent sur 13 notes (gauche 36–66, droite 54–84), soit un écart de 18 demi-tons. L'adaptation (repliement d'octave, complétion) est donc une **déformation contrôlée** pour rendre la comparaison possible ; elle est documentée et testée en variante, mais elle n'est pas neutre.
2. **Touches de pouce.** Les 5 pouces réels ont été placés sur les 5 pouces centraux `p-2..p+2` ; le keymap ne dit pas où se situent exactement les deux pouces manquants du modèle. Un autre placement changerait légèrement le coût.
3. **Fenêtres de mains et doublons.** Les 13 notes communes aux deux mains sont une hypothèse du POC (fenêtres contiguës), pas une décision validée. Le keymap réel suggère plutôt un partage en deux octaves par main avec peu de chevauchement : il faudra trancher ce point avant de figer la baseline.
4. **Géométrie non validée.** Les efforts, agilités et positions de `_modele.yaml` restent des hypothèses (révisées le 25 décembre 2026 : agilité du pouce 0,9, de l'auriculaire 0,5, efforts c7/c8 renforcés). Les colonnes c1/c8 sont réservées par convention (ADR 0002).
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
  --keymap reports/archives/keymap_utilisateur_source.txt \
  --nom utilisateur \
  --sortie-dir reports/2026-12-25_baseline_utilisateur \
  --sortie-evaluation reports/2026-12-25_baseline_utilisateur/resultats/evaluation_baseline_utilisateur_2026-12-25.json \
  --geometry config/geometry/_modele.yaml \
  --ergonomie config/ergonomie.yaml \
  --colonnes-accessibles 2-7 \
  --repetition-penalite 0 --tempo-bpm 60 --date 2026-12-25

# Tests
python3 -m unittest discover -s tests
```
