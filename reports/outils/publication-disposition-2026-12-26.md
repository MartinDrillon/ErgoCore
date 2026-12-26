# Publication d'une disposition vers Clavicore et LilyCore — 26 décembre 2026

- Date : 26 décembre 2026
- Script : `src/publier_disposition.py`
- Configuration : `config/publication.yaml`
- Dépôts concernés : ErgoCore, Clavicore (`MetaClavicore/clavicore`) et LilyCore (`MetaClavicore/lilypond`)
- Pont utilisé en lecture seule : `MetaClavicore/bridge/config/geometry.yaml`

## Déroulement

Le script est lancé sans argument depuis ErgoCore :

```bash
python3 src/publier_disposition.py
```

Il enchaîne sans demander de confirmation intermédiaire :

1. **Choix interactif** de la disposition parmi `reports/*/disposition/*.json`.
   Pour une disposition étendue 4,5 octaves (37 touches par main), seules les
   positions qui existent dans le keymap firmware 58 touches sont reprises
   (colonnes accessibles 2–7 et 5 pouces centraux) ; les notes des positions
   hors keymap (colonnes 1/8, pouces extrêmes `p-3`/`p+3`, commandes) sont
   ignorées. Les notes gardées peuvent sortir de la plage 4 octaves standard
   (ex. `sol♯0` = MIDI 32) : le keymap firmware et les règles LilyCore
   acceptent alors une plage étendue (par ex. `sol1`–`do6` en notation
   LilyCore).
2. **Écriture du keymap Clavicore** : le bloc firmware `[13]`–`[71]` est inséré
   entre les balises `// ERGOCORE_KEYMAP_BEGIN` et `// ERGOCORE_KEYMAP_END` de
   `firmware/clavier/src/keymap.c`.
3. **Écriture des règles LilyCore** : la section des notes et des règles
   `ClefFa`/`ClefSol` est insérée entre les balises `# ERGOCORE_REGLES_BEGIN`
   et `# ERGOCORE_REGLES_END` de `regles.txt`. Les commentaires, paramètres de
   présentation et ornements hors balises sont conservés.
4. **Compilation du firmware Clavier** : `cmake --build build/clavier` depuis le
   dépôt Clavicore ; l'artefact attendu est `build/clavier/clavier.uf2`. Le
   firmware Moteur n'est pas compilé, les tests hôtes ne sont pas lancés et
   aucun flash n'est effectué.
5. **Régénération LilyPond** : `generer_paroles.py docs/exemple --regles regles.txt`
   depuis le dépôt LilyCore. Les PDF sont compilés, les `.ly` sources ne sont
   jamais écrasés. Une partition qui échoue (par ex. `preludes.ly`, qui n'est pas
   une partition) est ignorée : le script affiche le résumé du lot et le nom de
   la partition ignorée, sans détail d'erreur, puis poursuit la publication.
   Seule une erreur d'invocation sans résumé de lot reste bloquante.
6. **Aperçu Git** : `git status --short --untracked-files=all` et
   `git diff --stat` sont affichés pour les trois dépôts.
7. **Une seule confirmation globale** avant Git. Si elle est refusée, rien
   n'est commité ni poussé (les fichiers modifiés et le build restent en place).

En cas d'échec d'une étape (disposition, balises, build, régénération), le
script s'arrête avant Git.

## Commit et push

- Message : `publication disposition <nom> (<date du jour>)` dans chaque dépôt.
- Toutes les modifications de chaque dépôt sont commitées, y compris le dossier
  de génération complet d'ErgoCore.
- Exception : dans LilyCore, les fichiers correspondant à `*.pdf` ne sont pas
  commités (les PDF restent modifiés dans l'arbre de travail).
- Push vers la branche courante et son upstream, sans `--force`. Un dépôt sans
  modification n'est pas commité.

## Balises

Les balises peuvent être posées à la main avant la première publication. Si elles
sont absentes et que la zone est reconnaissable sans ambiguïté, le script les
ajoute automatiquement autour de la zone puis procède au remplacement. En cas de
doute (balises dupliquées ou zone introuvable), il s'arrête avec un message
explicite.

## Simulation

```bash
python3 src/publier_disposition.py --simulation
```

Affiche le choix, les chemins, le nombre de notes et les règles par clef générées
sans écrire de fichier, sans compiler, régénérer ni toucher à Git.

## Vérifications

- `python3 -m unittest discover -s tests` : 104 tests passent, dont les tests de
  `tests/test_publier_disposition.py` sur dépôts Git temporaires (sélection,
  remplacement par balises, ajout automatique des balises, build simulé,
  régénération LilyPond simulée, exclusion des PDF, commit, push et refus de la
  confirmation globale).
- Simulation exécutée sur la configuration réelle le 26 décembre 2026 : la
  disposition `candidat_armure` produit 58 positions keymap, 38 notes et 7 règles
  par clef ; les dispositions 4,5 octaves produisent également 58 positions
  keymap et ignorent 16 notes hors keymap (ex. `pertinents_sans_armure` :
  36 notes et 9 règles par clef, plage MIDI 32–83). Aucun fichier réel n'a été
  modifié.
