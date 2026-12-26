# Export d'une disposition vers les règles LilyCore — 25 décembre 2026

- Date : 25 décembre 2026
- Script : `src/regles_lilycore.py` et commandes de `src/dispositions.py`
  (`regles-lilycore` et options `--bridge-geometry` / `--modele-regles`)
- Table du pont de référence : `https://github.com/MartinDrillon/bridge-`,
  fichier `config/geometry.yaml` (commit `9d4688f19df1818d22685b9d6a11cc5e8904c38a`)
- Modèle de règles LilyCore : `https://github.com/MartinDrillon/lilycore`,
  fichier `regles.txt` (commit `3baf5f2b7f842b3ffc79422f5aef1056ca796312`)
- Premier fichier généré :
  [`reports/2026-12-25_armure/disposition/candidat_armure.regles.txt`](../2026-12-25_armure/disposition/candidat_armure.regles.txt)

## Ce qui est généré

Un fichier `regles.txt` complet, prêt à copier-coller dans le projet LilyCore,
à côté du `.keymap.txt` de la disposition :

```
<disposition>.json
<disposition>.keymap.txt
<disposition>.regles.txt
```

Le fichier contient :

- les lignes fixes de présentation et d'ornements reprises du modèle LilyCore
  (`groupe_debut`, `groupe_fin`, `ordre_groupe`, `repli`, ornements) ;
- une règle générique par hauteur atteignable (notation scientifique LilyCore :
  **`do4` = MIDI 60**, comme le keymap firmware) ;
- pour chaque hauteur présente sur les deux mains, une règle générique (main
  gauche par défaut) et deux règles par clef : `ClefFa` = main gauche,
  `ClefSol` = main droite ;
- **aucune ligne pour les hauteurs non atteignables** depuis le clavier
  bureautique : LilyCore utilise alors son symbole de repli `✕`.

### Chaîne de correspondance

1. La disposition donne la note MIDI de chaque position physique du keymap
   firmware `[13]`–`[71]`.
2. La table `config/geometry.yaml` du pont associe chaque position Clavicore
   (positions de jeu `25`–`60` et `62`–`71`) à une touche du clavier
   bureautique (`bepo_label`).
3. Les symboles spéciaux sont appliqués :
   - `TAB → ↹`, `LAlt → ⥢`, `LCtrl → ⥒`, `Lower → ⥘`, `LShift → ⥣`,
     `BspcG → ⥥`, `BspcD → ⥕`, `Espace → ⥎`, `RShift → ⥓`, `RAlt → ⥤` ;
   - `, → ❟` et `' → ❜` ;
   - le second libellé `w` (position Clavicore `60`, après celui de la position
     `49`) devient `Ϟ`.

### Notes non atteignables

Les positions suivantes ne produisent aucune règle (repli `✕` dans LilyCore) :

- rangée haute du Clavicore `[13]`–`[24]`, absente de la table du pont ;
- pouces extrêmes `p-3` et `p+3`, absents du keymap firmware ;
- position `36` (`ç`), qui bascule le mode musique dans le pont et ne joue
  aucune note.

## Utilisation

### Pour une nouvelle disposition

Ajouter les deux options aux commandes qui écrivent une disposition :

```bash
python3 src/dispositions.py optimiser \
  --date 2026-12-26 --nom essai \
  --bridge-geometry /chemin/vers/bridge/config/geometry.yaml \
  --modele-regles /chemin/vers/lilycore/regles.txt
```

Le fichier `.regles.txt` est alors écrit automatiquement dans `disposition/` à
côté du `.keymap.txt`. Les options sont disponibles sur `baselines`,
`optimiser`, `poc`, `baseline-utilisateur`, ainsi que sur
`src/optimiser_conflits.py` et `src/optimiser_armure.py`.

### Pour une disposition existante

```bash
python3 src/dispositions.py regles-lilycore \
  --disposition reports/2026-12-25_armure/disposition/candidat_armure.json \
  --bridge-geometry /chemin/vers/bridge/config/geometry.yaml \
  --modele-regles /chemin/vers/lilycore/regles.txt \
  --sortie reports/2026-12-25_armure/disposition/candidat_armure.regles.txt
```

`keymap-firmware` accepte aussi `--bridge-geometry` (et
`--sortie-regles` optionnel) pour produire le keymap et le `regles.txt`
ensemble.

## Exemple : `candidat_armure`

Le fichier généré est
`reports/2026-12-25_armure/disposition/candidat_armure.regles.txt`.

- 38 hauteurs écrites sur les 49 de la plage `do2`–`do6` ;
- 7 hauteurs communes aux deux mains avec des touches différentes (règles
  `ClefFa` / `ClefSol`) ;
- 11 hauteurs sans touche atteignable depuis le clavier bureautique (repli
  LilyCore, non listées dans le fichier).

## Limites et points de vigilance

- Le format `regles.txt` ne distingue les deux mains que par la clef. Si une
  même hauteur apparaît dans la même clef avec les deux mains, une règle plus
  fine devra être ajoutée dans LilyCore.
- Le fichier dépend de la table `bridge-/config/geometry.yaml` utilisée : la
  mettre à jour (et épingler le commit) si le pont change.
- `docs/references-externes.md` et `docs/organisation-reports.md` relèvent de
  `harness_master` : il faut y ajouter les références `bridge-` et `lilycore`
  (URL, chemins, commits) et mentionner le `.regles.txt` dans la liste des
  fichiers d'une génération.

## Vérifications

- `python3 -m unittest discover -s tests` : tous les tests passent, dont les
  nouveaux tests de `tests/test_regles_lilycore.py` (noms scientifiques,
  symboles spéciaux, double `w`, règles `ClefFa`/`ClefSol`, repli, modèle de
  lignes fixes, génération automatique et commandes CLI).
- Sur `baseline_utilisateur`, les règles générées reprennent les symboles du
  `regles.txt` LilyCore actuel pour toutes les touches reliées au pont, avec
  les deux substitutions confirmées (`' → ❜`, second `w → Ϟ`).
