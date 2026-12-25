# Premier jet de disposition ergonomique — proof of concept

> **Mise à jour du 25 décembre 2026 :** les paramètres de `config/geometry/_modele.yaml` ont été révisés. Les dispositions POC et les évaluations ont été recalculées ; voir le compte rendu [`recalcul-geometrie-2026-12-25.md`](recalcul-geometrie-2026-12-25.md) et les résultats `reports/2026-12-24_poc/resultats/resultats_poc_2026-12-25.json`. Les chiffres ci-dessous restent ceux de la passe historique du 24 décembre.

- Date de la passe : 24–25 décembre 2026
- Script : `src/dispositions.py`
- Graine d'optimisation : `20261224`
- Géométrie utilisée : `config/geometry/_modele.yaml` (modèle 8 × 4 + 7 pouces, encore à valider)
- Règles : `config/ergonomie.yaml`
- Page graphique principale : [`reports/2026-12-24_poc/disposition/poc_regulier.html`](../disposition/poc_regulier.html)
- Résultats détaillés : [`reports/2026-12-24_poc/resultats/resultats_poc_2026-12-24.json`](resultats_poc_2026-12-24.json)

## En bref

Le corpus contient maintenant **295 pièces exploitables** (242 891 notes sonnantes après nettoyage). Ce premier jet compare trois baselines adaptées à la géométrie et trois dispositions optimisées par recuit simulé.

La disposition proposée est **`poc_regulier`** : deux mains indépendantes, avec un compromis explicite entre ergonomie et régularité locale des hauteurs. Par rapport au clavier standard adapté, elle affiche :

- **39,5 conflits pour 1 000 notes** au lieu de 67,8 ;
- un **coût ergonomique de 9,69 par note** au lieu de 13,31 ;
- **72 % des demi-tons sur des touches voisines** (≤ 1,5 pas), au lieu de 23 % pour l'optimum libre sans contrainte de logique.

L'optimum purement ergonomique (`poc_libre`) descend encore à 9,08 de coût et 39,1 conflits, mais il est beaucoup moins régulier : seulement 23 % des demi-tons sont voisins et 8 % seulement partagent le même déplacement spatial. La régularité coûte donc environ **6 à 7 % de coût ergonomique** dans ce prototype, tout en rapprochant les notes voisines sur le clavier.

**Limite importante :** aucun groupe `validation` n'est encore isolé (toutes les pièces sont `non_classe`). Les chiffres ci-dessus sont donc **dans l'échantillon** et optimistes. Ils servent à valider la chaîne de calcul et à dégrossir une disposition, pas à choisir définitivement.

## Ce que j'ai supposé (à confirmer)

1. **Étendue et touches accessibles.** Quatre octaves, MIDI 36–84 (do1–do5, do central = do3 = MIDI 60). Par main : colonnes 2 à 7 et 7 touches de pouce, soit **31 touches** utilisables. Les colonnes 1 et 8 (8 touches par main) sont laissées libres / réservées aux commandes, conformément à l'ADR 0002.
2. **Répartition entre les mains.** Fenêtres contiguës : main gauche **36–66** (do1–fa♯3), main droite **54–84** (fa♯2–do5). Les **13 notes communes** sont MIDI 54–66 : fa♯2, sol2, sol♯2, la2, la♯2, si2, do3, do♯3, ré3, ré♯3, mi3, fa3, fa♯3. Chaque main peut les jouer ; la main notée dans la source est utilisée en priorité.
3. **Conséquence structurelle.** Avec 31 touches par main et 49 notes, l'écart entre les deux fenêtres est de 18 demi-tons, pas de 12. Une vraie **« mains à l'octave »** est donc impossible en 4 octaves avec cette capacité, sauf à utiliser les colonnes extérieures ou à changer le nombre de doublons. J'ai testé à la place une variante **solidaire** : le même doigté relatif transposé pour les deux mains.
4. **Doublons.** Les 13 notes communes sont fixées par les fenêtres contiguës ; je n'ai pas encore cherché à choisir d'autres notes à doubler.
5. **Redistribution.** Une note écrite pour une main mais hors de sa fenêtre est jouée par l'autre main (5 069 notes écrites à gauche passent à droite, 1 030 notes écrites à droite passent à gauche). En revanche, je ne redistribue pas encore les notes d'un accord entre les deux mains pour résoudre un conflit.
6. **Altérations à la clef.** Le mapping utilise les hauteurs MIDI ; la permutation à l'armure décrite dans le cahier des charges n'est pas encore appliquée. Les noms affichés dans le schéma sont des noms français canoniques (dièses), pas les orthographes des partitions.
7. **Tempo.** Les fichiers convertis ne contiennent pas de tempo. Le calcul utilise **60 BPM** comme référence pour convertir les seuils en secondes (`retour_repos_s`, `seuil_rapide_s`). Une sensibilité à 90 et 120 BPM est fournie.
8. **Pénalité de répétition inconnue.** `enchainements.meme_touche_repetee` vaut `null` dans `config/ergonomie.yaml`. Je ne l'ai pas inventée : le terme est neutralisé (0) pour ce jet, et une sensibilité à 5 et 10 est fournie. Le classement des dispositions ne change pas.
9. **Régularité.** Le poids λ de la distance moyenne entre demi-tons successifs vaut **1,0** pour la disposition proposée. Ce paramètre n'est pas dans `config/` ; il est passé explicitement en ligne de commande et une courbe de compromis λ = 0 à 2 est fournie.
10. **Modélisation des suites de doigts.** Le multiplicateur rapide s'applique aux pénalités d'enchaînement, pas au coût de déplacement lui-même. Les paires de doigts peu indépendantes sont comptées lorsqu'elles jouent ensemble ou sur deux groupes de notes consécutifs. Le coût d'entrée/sortie d'une paire simultanée à un doigt est simplifié (cas rare).
11. **Nettoyage du corpus.** Les notes de grâce sont exclues des statistiques de durée et de vitesse. Les notes hors 36–84 sont signalées et écartées, jamais transposées. Les unissons qui se chevauchent sont fusionnés. La pièce non mesurée (`gibbons_fantazia_of_foure_parts`) est exclue conformément au risque identifié dans la feuille de route.
12. **Géométrie.** Les efforts et touches de repos de `_modele.yaml` restent les hypothèses actuelles. Le fichier ne marque pas encore les colonnes 1 et 8 comme touches de commande : j'ai passé `--colonnes-accessibles 2-7`. Un renommage en géométrie nommée et un marquage des commandes relèvent de `harness_master` (voir demandes en fin de rapport).

## Corpus analysé

| Indicateur | Valeur |
|---|---:|
| Pièces analysées | 295 |
| Pièce écartée (rythme non mesuré) | 1 |
| Lignes brutes lues | 247 638 |
| Notes de grâce écartées | 1 092 |
| Lignes à temps vide/invalide écartées | 290 (dans 19 fichiers) |
| Notes hors 4 octaves écartées | 511 |
| Notes conservées avant fusion | 245 745 |
| Unissons fusionnés | 2 854 |
| **Notes analysées après fusion** | **242 891** |
| Redistributions gauche → droite | 5 069 |
| Redistributions droite → gauche | 1 030 |

Les 290 lignes à temps vide viennent de 19 fichiers de conversion (surtout des pièces DCMLab) : c'est un défaut de données à reprendre plus tard, pas une correction manuelle. Il représente environ 0,12 % des lignes.

### Pondération

Pour éviter qu'un gros recueil domine :

- chaque **école** pèse pareil dans le résultat global ;
- chaque **compositeur** pèse pareil dans son école ;
- à l'intérieur d'un compositeur, les notes sont regroupées (une pièce très longue pèse selon son nombre de notes).

Le tableau « global pondéré » est la moyenne des écoles ; le tableau par école est la moyenne des compositeurs de l'école ; le tableau par compositeur regroupe toutes ses pièces. Les effectifs sont très inégaux : 231 pièces de Bach contre 1 pièce pour Buxtehude, Bull, Mayone ou Paradisi. Les résultats par compositeur sont donc à lire avec prudence pour les petits effectifs.

## Méthode d'évaluation

Trois dimensions sont toujours séparées :

1. **Taux de conflits** : paires de notes simultanées sur le même doigt non autorisées, et notes qui commencent pendant qu'un même doigt tient déjà une autre note. Compté en événements de conflit pour 1 000 notes. L'optimisation utilise les poids `conflits` de `config/ergonomie.yaml` (10 et 10).
2. **Coût ergonomique par note** : formule de `config/ergonomie.yaml` (effort des touches, distance en pas, agilité du doigt, pénalités d'enchaînement et paires de doigts). Le détail effort / distance / enchaînement / paires de doigts est conservé.
3. **Régularité** : distance moyenne entre deux demi-tons successifs (en pas de 19,5 mm), part des demi-tons situés sur des touches voisines (≤ 1,5 pas), part du vecteur de déplacement dominant (mesure du caractère isomorphique), et équilibre d'utilisation des doigts (coefficient de variation, plus bas = plus équilibré).

Optimisation : recuit simulé + polissage local par échange de touches, `2000` itérations par main sur un sous-ensemble déterministe de 40 pièces équilibré par compositeur, puis évaluation sur les 295 pièces. Graine `20261224` consignée.

Les baselines sont des **adaptations à la grille rectangulaire** (clavier chromatique linéaire par rangées, Janko à tons entiers par rangée avec octave toutes les deux rangées, Wicki-Hayden avec +2 demi-tons horizontalement et +7 par rangée, pouces pour compléter). Ce ne sont pas les dispositions commerciales exactes, et surtout elles sont **désavantagées par la règle « main fixe »** : leurs auteurs les pensent pour une main mobile.

## Résultats globaux pondérés

| Disposition | Conflits /1000 notes | Coût ergo /note | effort | distance | enchaîn. | paires doigts | Score combiné | Demi-ton moyen (pas) | Demi-tons voisins | Vecteur dominant | CV doigts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Clavier standard (adapté) | 67,8 | 13,31 | 5,92 | 2,04 | 4,76 | 0,59 | 13,99 | 1,52 | 87 % | 70 % | 0,51 |
| Janko (adapté) | 53,6 | 18,45 | 8,52 | 3,22 | 6,13 | 0,58 | 18,98 | 1,52 | 93 % | 40 % | 0,36 |
| Wicki-Hayden (adapté) | 76,4 | 13,84 | 6,26 | 1,95 | 4,99 | 0,64 | 14,61 | 3,32 | 3 % | 30 % | 0,30 |
| POC libre (sans régularité) | 39,1 | 9,08 | 3,96 | 1,27 | 3,60 | 0,25 | 9,47 | 3,05 | 23 % | 8 % | 0,27 |
| **POC régulier (proposé)** | **39,5** | **9,69** | 4,16 | 1,34 | 3,81 | 0,38 | **10,09** | 1,67 | 72 % | 17 % | 0,23 |
| POC solidaire (même doigté relatif) | 42,4 | 11,21 | 4,70 | 1,84 | 4,31 | 0,36 | 11,63 | 1,63 | 53 % | 13 % | 0,32 |

Lecture : pour tous ces indicateurs, **plus bas est meilleur**, sauf « demi-tons voisins » et « vecteur dominant » où plus haut signifie plus régulier.

- Le **POC régulier** divise presque par deux le taux de conflits du clavier standard adapté (39,5 contre 67,8) et baisse son coût ergonomique de 27 % (9,69 contre 13,31).
- Le **Janko adapté** a de bons conflits (53,6) mais un coût ergonomique très élevé (18,45), car sa logique de rangées place les notes sous des doigts et des touches coûteuses sur cette géométrie fixe.
- Le **Wicki-Hayden adapté** a le plus mauvais taux de conflits (76,4), cohérent avec les quintes/quartes voisines sous un même doigt ; ses demi-tons sont très éloignés (3,32 pas, 3 % de voisins).
- Le **POC solidaire** reste meilleur que les baselines, mais perd environ 16 % de coût ergonomique par rapport au POC régulier indépendant et équilibre moins bien les doigts (CV 0,32 contre 0,23). Il n'apporte qu'un seul doigté à apprendre, mais ce n'est pas une vraie mains-à-l'octave.
- Dans l'ensemble brut (toutes notes confondues, sans pondération), le POC régulier donne 36,5 conflits/1000 et 10,44 de coût/note, contre 52,8 et 13,71 pour le standard adapté.

### Coût de la régularité

Courbe obtenue en faisant varier le poids λ de la distance moyenne entre demi-tons successifs (mêmes graine et données ; chaque λ réoptimisé) :

| Poids λ | Conflits/1000 | Coût ergo/note | Score combiné | Demi-ton moyen (pas) | Demi-tons voisins | Vecteur dominant | CV doigts |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 39,1 | 9,08 | 9,47 | 3,05 | 23 % | 8 % | 0,27 |
| 0,25 | 40,2 | 9,37 | 9,77 | 2,30 | 37 % | 12 % | 0,26 |
| 0,5 | 37,9 | 9,48 | 9,86 | 2,07 | 52 % | 12 % | 0,23 |
| 1 | 39,5 | 9,69 | 10,09 | 1,67 | 72 % | 17 % | 0,23 |
| 2 | 36,1 | 10,13 | 10,49 | 1,59 | 70 % | 12 % | 0,30 |

Le compromis λ = 1,0 a été retenu pour le premier jet : il rapproche nettement les demi-tons (1,67 pas, 72 % de voisins) sans trop renchérir le coût. λ = 2 baisse encore les conflits et la distance moyenne, mais dégrade un peu l'équilibre des doigts et le coût. λ = 0,5 est un peu moins coûteux et moins conflictuel que λ = 1, mais sa régularité locale est plus faible (2,07 pas, 52 % de voisins). Aucun de ces réglages n'est validé sur un groupe de validation : λ reste à choisir avec l'utilisateur.

### Répartition des usages de doigts (POC régulier)

| Doigt | Part des notes |
|---|---:|
| Index | 25,4 % |
| Pouce | 23,3 % |
| Auriculaire | 21,4 % |
| Majeur | 17,4 % |
| Annulaire | 12,6 % |

L'annulaire et le majeur sont moins agiles dans le modèle ; l'optimisation les charge donc moins. L'équilibre reste perfectible (l'idéal serait 20 % par doigt), mais il est meilleur que pour le standard adapté (CV 0,23 contre 0,51).

## Résultats par école

| École | Compositeurs | Pièces | Notes | Conflits/1000 (proposé) | Conflits/1000 (standard) | Coût ergo (proposé) | Coût ergo (standard) |
|---|---|---:|---:|---:|---:|---:|---:|
| italien | Ascanio Mayone, Baldassare Galuppi, Johann Jakob Froberger, Pietro Domenico Paradisi | 12 | 12 646 | 49,0 | 70,5 | 10,39 | 13,87 |
| français | Jean-Philippe Rameau, Pancrace Royer | 16 | 12 464 | 38,0 | 62,0 | 9,44 | 13,02 |
| anglais | John Bull, Orlando Gibbons, William Byrd | 7 | 3 646 | 38,3 | 88,4 | 8,49 | 13,96 |
| allemand | Dietrich Buxtehude, Georg Friedrich Händel, Johann Sebastian Bach | 258 | 211 953 | 34,4 | 45,0 | 9,84 | 13,74 |
| empfindsam_galant | Carl Philipp Emanuel Bach | 2 | 2 182 | 37,6 | 73,3 | 10,30 | 11,96 |

Le POC régulier améliore les deux indicateurs dans toutes les écoles. L'école italienne reste la plus conflictuelle (49,0), avec seulement 12 pièces et 4 compositeurs ; c'est un signal à revoir quand le corpus P1 sera plus fourni. L'école anglaise a un coût bas mais seulement 7 pièces (dont 1 de Bull).

## Résultats par compositeur

| Compositeur | École | Pièces | Notes | Conflits/1000 (proposé) | Conflits/1000 (standard) | Coût ergo (proposé) | Coût ergo (standard) |
|---|---|---:|---:|---:|---:|---:|---:|
| Johann Sebastian Bach | allemand | 231 | 200 066 | 36,5 | 51,1 | 10,62 | 13,71 |
| Georg Friedrich Händel | allemand | 26 | 11 046 | 25,1 | 37,7 | 9,80 | 13,31 |
| Dietrich Buxtehude | allemand | 1 | 841 | 41,6 | 46,4 | 9,10 | 14,19 |
| William Byrd | anglais | 4 | 1 778 | 48,4 | 133,3 | 7,73 | 14,23 |
| Orlando Gibbons | anglais | 2 | 1 525 | 49,2 | 53,1 | 9,83 | 13,50 |
| John Bull | anglais | 1 | 343 | 17,5 | 78,7 | 7,90 | 14,14 |
| Carl Philipp Emanuel Bach | empfindsam_galant | 2 | 2 182 | 37,6 | 73,3 | 10,30 | 11,96 |
| Pancrace Royer | français | 14 | 11 062 | 54,7 | 76,8 | 10,27 | 13,30 |
| Jean-Philippe Rameau | français | 2 | 1 402 | 21,4 | 47,1 | 8,61 | 12,74 |
| Baldassare Galuppi | italien | 6 | 9 892 | 20,2 | 50,0 | 8,63 | 15,14 |
| Johann Jakob Froberger | italien | 4 | 1 123 | 80,1 | 139,8 | 10,54 | 12,85 |
| Pietro Domenico Paradisi | italien | 1 | 929 | 12,9 | 23,7 | 12,39 | 13,75 |
| Ascanio Mayone | italien | 1 | 702 | 82,6 | 68,4 | 10,01 | 13,76 |

Les compositeurs à un seul morceau (Buxtehude, Bull, Mayone, Paradisi) fournissent des points très instables. Mayone est le seul cas où le POC régulier fait un peu moins bien que le standard adapté en conflits (82,6 contre 68,4) ; cela mérite un contrôle sur davantage de pièces italiennes. Bach, malgré ses 231 pièces, ne domine pas le global pondéré, mais il domine largement le tableau brut — d'où l'importance de la pondération.

## Sensibilité aux hypothèses

| Scénario | Conflits proposé | Coût ergo proposé | Conflits standard | Coût ergo standard |
|---|---:|---:|---:|---:|
| Tempo 60 BPM, répétition 0 | 39,5 | 9,69 | 67,8 | 13,31 |
| Tempo 60 BPM, répétition 5 | 39,5 | 11,21 | 67,8 | 14,75 |
| Tempo 60 BPM, répétition 10 | 39,5 | 12,73 | 67,8 | 16,20 |
| Tempo 90 BPM, répétition 0 | 39,5 | 9,70 | 67,8 | 13,32 |
| Tempo 120 BPM, répétition 0 | 39,5 | 9,99 | 67,8 | 13,66 |

- La pénalité de répétition inconnue ajoute environ 1,5 de coût par note tous les 5 points ; le classement reste identique et le POC régulier reste devant les baselines.
- Le tempo ne change pas les conflits (qui dépendent des durées, pas des seuils de vitesse) et ne modifie le coût que de 3 % entre 60 et 120 BPM. Le classement reste identique.
- Les résultats complets des scénarios sont dans `reports/2026-12-24_poc/resultats/sensibilite_2026-12-24.json`.

## La disposition proposée en images

Ouvrir dans un navigateur :

- **Disposition proposée :** `reports/2026-12-24_poc/disposition/poc_regulier.html`
- Optimum libre sans régularité : `reports/2026-12-24_poc/disposition/poc_libre.html`
- Variante solidaire : `reports/2026-12-24_poc/disposition/poc_solidaire.html`
- Baselines : `reports/2026-12-24_poc/disposition/baseline_standard_lineaire.html`, `reports/2026-12-24_poc/disposition/baseline_janko_adapte.html`, `reports/2026-12-24_poc/disposition/baseline_wicki_hayden_adapte.html`

Les pages utilisent le schéma graphique existant (`src/schema_clavier.py`) : on y voit les deux moitiés, les couleurs par doigt, les touches de repos, les efforts, les paires à un doigt, les distances et le contenu de chaque touche. Les touches des colonnes extérieures sont grisées « libre » ; les 13 notes communes sont signalées dans le commentaire de la touche. Les fichiers de disposition correspondants sont dans `reports/2026-12-24_poc/disposition/*.json`.

## Limites et questions ouvertes

### Limites de ce jet

1. **Pas de groupe de validation.** Toutes les pièces sont `non_classe`. L'optimisation a utilisé 40 pièces d'entraînement, mais l'évaluation porte sur le même corpus global : les chiffres sont optimistes et ne prouvent pas la généralisation. Il faudra attribuer `train` et `validation` avant de trancher.
2. **Géométrie non validée.** `_modele.yaml` reste un modèle avec des efforts et des touches de repos hypothétiques ; le clavier final n'est pas figé. Le script accepte d'autres géométries, mais aucune autre n'a été testée ici.
3. **Colonnes extérieures non marquées dans `config/`.** Le choix `2-7` est passé en ligne de commande ; il faudrait le porter dans la géométrie (statut `commande` ou paramètre dédié) via `harness_master`.
4. **Corpus déséquilibré et hétérogène.** 231 pièces de Bach sur 295 ; éditions toutes `edition_type = inconnu` ; les ornements ne sont pas développés ; la permutation à l'armure n'est pas appliquée ; les 290 lignes à temps vide ne sont pas corrigées ; une pièce non mesurée est exclue.
5. **Choix de modélisation non calibrés.** Le multiplicateur rapide, les paires de doigts, le coût des paires simultanées à un doigt et le comptage des conflits par paires sont des interprétations du fichier de config. Les seuils en secondes supposent un tempo de 60 BPM, faute de tempo dans le corpus. La pénalité de répétition est inconnue (`null`) et n'a pas été inventée.
6. **Redistribution limitée.** Seule la redistribution liée aux fenêtres de hauteur est faite. Un accord trop dense pour une main n'est pas réparti entre les deux mains, même si une note commune existe de l'autre côté : le taux de conflits est donc probablement surestimé.
7. **Baselines désavantagées.** Les versions adaptées de Janko et Wicki-Hayden ne sont pas les dispositions d'origine, et la main fixe les pénalise structurellement. La comparaison reste utile comme repère, pas comme verdict sur ces layouts.
8. **Régularité partielle.** Le POC régulier rapproche les demi-tons (72 % de voisins), mais n'a pas encore un motif isomorphique unique (17 % seulement partagent le même vecteur). Il reste plus « enroulé » qu'un clavier standard ; l'apprentissage réel n'est pas testé.

### Questions à trancher à ton réveil

1. **Fenêtres des mains et 13 doublons :** valides-tu les fenêtres contiguës gauche 36–66 / droite 54–84, ou veux-tu que l'optimisation choisisse aussi quelles 13 notes sont doublées ?
2. **Priorité régularité / ergonomie :** préfères-tu λ = 0 (optimum ergonomique, peu lisible), λ = 1 (compromis proposé) ou λ = 2 (plus conflictuel mais plus proche localement) ? Le choix final devra être testé sur le prototype.
3. **Mains indépendantes ou solidaires :** le POC solidaire est moins bon mais n'a qu'un seul doigté à apprendre. Faut-il le garder comme candidat ?
4. **Tempo et répétition :** peux-tu fournir une plage de tempos réaliste et, après quelques essais, une pénalité de répétition ? En attendant, 60 BPM et 0 restent des hypothèses de travail.
5. **Touches de commande :** quelles touches des colonnes 1 et 8 doivent être des commandes (changement d'altération, etc.) ? Cela permettra de les marquer dans `config/` et de les exclure proprement.
6. **Validation :** faut-il isoler dès maintenant un groupe `validation` (par exemple 20 % des pièces, ou des compositeurs entiers) avant de régler λ et les paramètres ?

## Demandes à `harness_master` (je n'ai pas modifié `config/` ni `docs/`)

- Marquer dans `config/geometry/` les touches réservées aux commandes, ou ajouter un champ de colonnes accessibles, pour ne plus passer `--colonnes-accessibles 2-7` en ligne de commande.
- Copier `_modele.yaml` vers une géométrie nommée et validée par l'utilisateur.
- Après décision, ajouter dans `config/ergonomie.yaml` un paramètre de régularité (ou documenter que le poids reste une option d'analyse) et remplir `meme_touche_repetee` une fois calibré.

## Reproduire

```bash
# Première passe complète (baselines + libre + régulier + solidaire + HTML)
python3 src/dispositions.py poc \
  --iterations 2000 --max-pieces 40 --graine 20261224 \
  --tempo-bpm 60 --repetition-penalite 0 --poids-regularite 1.0 \
  --sortie-dir reports/2026-12-24_poc \
  --date 2026-12-24

# Sensibilité tempo / répétition
python3 src/dispositions.py sensibilite \
  --repetition-penalite 0 --tempo-bpm 60 \
  --tempos 60,90,120 --repetitions 0,5,10 \
  --sortie-dir reports/2026-12-24_poc --date 2026-12-24

# Tests
python3 -m unittest discover -s tests
```
