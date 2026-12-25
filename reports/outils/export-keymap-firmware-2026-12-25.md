# Export d'une disposition vers le keymap du firmware — 25 décembre 2026

- Date : 25 décembre 2026
- Script : `src/dispositions.py` (commande `keymap-firmware`)
- Keymap firmware de référence : `MetaClavicore/clavicore/firmware/clavier/src/keymap.c` (commit `cf5960f` du dépôt `CLAVICORE`, état parent MetaClavicore `eaed067`)
- Liste des keycodes : `MetaClavicore/clavicore/firmware/clavier/src/keycode.h`
- Premier keymap généré : [`reports/2026-12-25_armure/disposition/candidat_armure.keymap.txt`](../2026-12-25_armure/disposition/candidat_armure.keymap.txt)

## Ce qui est généré

Un fichier texte contenant **uniquement** les 5 lignes du bloc `[13]` à `[71]`, dans le même ordre et avec la même mise en forme que le keymap du clavier :

- 6 colonnes × 4 lignes + 5 touches de pouce par main, soit **58 positions** ;
- aucune ligne de contrôle, aucun autre keycode, aucun extrait C autour ;
- les positions non représentées dans notre modèle sont **ignorées** : les deux pouces extrêmes `p-3` et `p+3` de chaque main n'existent pas sur le clavier réel (elles sont signalées dans le diagnostic de l'export) ;
- les positions du firmware hors bloc (`[1]`–`[12]`, contrôles `[72]`–`[84]`, `[77]`–`[80]`) ne sont pas incluses et restent inchangées dans le firmware.

Le nom des notes suit la convention du firmware : **`do4` = MIDI 60** (`n_do4`, `n_dod4`, `n_red5`, etc.). C'est la même convention MIDI que celle du keymap utilisateur d'origine ; le projet ErgoCore appelle cette note `do3`.

## Utilisation

### Pour une nouvelle disposition

Toute disposition écrite par `ecrire_disposition` (`src/dispositions.py`, `src/optimiser_conflits.py`, `src/optimiser_armure.py`) génère maintenant automatiquement un fichier voisin :

```
ma_disposition.json
ma_disposition.keymap.txt
```

### Pour une disposition existante ou un export manuel

```bash
python3 src/dispositions.py keymap-firmware \
  --disposition reports/2026-12-25_armure/disposition/candidat_armure.json \
  --sortie reports/2026-12-25_armure/disposition/candidat_armure.keymap.txt
```

Sans `--sortie`, le bloc est affiché sur la sortie standard (prêt à copier). L'option `--sortie-diagnostic fichier.json` écrit le détail des notes ignorées et la correspondance position → note.

### Mise à jour du firmware

1. Ouvrir le fichier `.keymap.txt` généré.
2. Dans `clavicore/firmware/clavier/src/keymap.c`, remplacer uniquement les 5 lignes de notes `[13]` à `[71]` (en conservant les éventuelles lignes vides et tout le reste du fichier).
3. Reflasher. Aucun autre code du firmware n'est modifié par l'export ; le script ne touche jamais le dépôt firmware.

## Exemple : disposition `candidat_armure`

Le keymap a été généré pour la disposition courante :

`reports/2026-12-25_armure/disposition/candidat_armure.keymap.txt`

Notes du modèle non représentées sur le clavier réel pour cette disposition (ignorées) :

| Main | Touche modèle ignorée | MIDI | Nom firmware |
|---|---|---:|---|
| Gauche | p+3 | 63 | n_red4 |
| Gauche | p-3 | 44 | n_sold2 |
| Droite | p+3 | 61 | n_dod4 |
| Droite | p-3 | 80 | n_sold5 |

## Faut-il copier l'autre dépôt ici pour la documentation ?

**Non, pas le dépôt entier.** Bonne pratique retenue :

1. **Une seule source de vérité par sujet** : le firmware et la liste des keycodes restent dans `MetaClavicore` (`clavicore/firmware/clavier/src/keymap.c` et `keycode.h`). Copier le dépôt dans ErgoCore créerait deux copies qui divergeraient.
2. **Référencer et épingler** : dans la documentation d'ErgoCore, indiquer l'URL du dépôt, le **chemin exact** des fichiers et le **commit utilisé** (`cf5960f` pour `CLAVICORE`, `eaed067` pour `MetaClavicore`). C'est ce qui est fait en tête de ce rapport.
3. **Ne conserver ici que le contrat minimal** : le format du bloc et la table de conversion MIDI → nom firmware (`n_do4`…), déjà dans `src/dispositions.py` et vérifiés par les tests. Pas besoin de copier `keymap.c` ni `keycode.h`.
4. **Si un accès hors ligne ou une reproduction stricte est nécessaire**, préférer un sous-module Git ou un clone voisin documenté plutôt qu'une copie manuelle ; ou archiver seulement un extrait daté et non modifiable avec sa provenance (dépôt, commit, licence).
5. **Mettre à jour le pin** quand le firmware change de format ou de keycodes ; le test d'export détecte alors les écarts. Pour la documentation elle-même, `docs/` et `AGENTS.md` relèvent de `harness_master` : lui demander d'ajouter une courte section « références externes » avec ces trois éléments (dépôt, chemin, commit). Je n'ai pas modifié `docs/`.

## Vérifications

- `python3 -m unittest discover -s tests` : tous les tests passent, dont deux nouveaux :
  - `test_export_keymap_firmware` : conversion MIDI → `n_*`, 5 lignes, 58 positions, aller-retour de lecture, positions ignorées ;
  - `test_ecriture_disposition_genere_keymap` : génération automatique du fichier `.keymap.txt` voisin.
- L'export de `baseline_utilisateur.json` reproduit sans erreur les positions inchangées du keymap source ; les positions modifiées par l'adaptation reflètent bien la disposition adaptée.
