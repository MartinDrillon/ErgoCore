# Sources structurées repérées pour le corpus

Date : 2026-12-23. Recherche documentaire seulement ; aucun fichier original n'a été téléchargé.

## Sources vérifiées

| Source | Accès | Licence vérifiée | Contenu clavier seul | Format | Remarques |
|---|---|---|---|---|---|
| DCMLab `distant_listening_corpus` | `github.com/DCMLab/distant_listening_corpus` | CC BY-NC-SA 4.0 pour l'ensemble ; vérifier chaque sous-dépôt | Frescobaldi *Fiori Musicali*, Couperin *L'Art de toucher le clavecin*, Scarlatti (69 sonates), Sweelinck, CPE Bach (66), suites et pièces de Bach, Händel | `.mscx` + TSV `notes`, `measures`, `chords`, `harmonies` + `metadata.tsv` | `metadata.tsv` donne `KeySig`, `ambitus`, `staff_1_instrument`, `staff_2_instrument`, `composer`, `workTitle`, `movementTitle`, `copyright`. Les TSV `notes` sont directement convertibles. Exclure les *Concerts Royaux* et vérifier le pédalier pour Frescobaldi/Sweelinck. |
| DCMLab `couperin_clavecin` (sous-dépôt) | même organisation | CC BY-NC 4.0 d'après les métadonnées internes (Outremontaises) ; vérifier le README | *L'Art de toucher le clavecin* : 9 pièces (8 préludes + allemande) | TSV + `.mscx` | Exemple de conversion testé sur `00_allemande.notes.tsv`. |
| DCMLab `frescobaldi_fiori_musicali` | même organisation | à vérifier dans le dépôt ; une source MuseScore est notée `None` | *Fiori Musicali* | TSV + `.mscx` | Pièces d'orgue : séparer `manualiter` et pièces avec pédale. |
| `craigsapp/scarlatti-keyboard-sonatas` | GitHub | CC BY-NC-SA 4.0 (`LICENSE.txt`) | 65 sonates, édition Longo (Ricordi, 1906-1913) | `kern/*.krn` **kern | Fichiers vérifiés : 2 portées + dynamique, reprises, triolets, ornements. Édition Longo : `edition_type` à marquer avec prudence. |
| `humdrum-tools/humdrum-data` | GitHub | licence par sous-dépôt | méta-dépôt : 26 879 fichiers, 381 Mo ; `scarlatti-keyboard-sonatas`, `bach-wtc`, `bach-wtc-fugues`, etc. | **kern | Ne télécharger que les sous-dossiers utiles ; exclure chorals, offertoire musical, Brandebourgeois, sonates en trio d'orgue. |
| PDMX | Zenodo 15571083 / GitHub `pnlong/PDMX` | CC-BY 4.0 | 254 077 pièces, sous-ensembles `no_license_conflict` (222 856) et `all_valid` | `.mxl`, `.mid`, JSON, PDF, `PDMX.csv` 225 Mo | Ne jamais prendre le lot complet. `PDMX.csv` seul d'abord, filtrage par compositeur, genre clavier solo, `no_license_conflict`, `rated_deduplicated`. |
| Mutopia Project | `mutopiaproject.org` | par pièce (CC ou domaine public) | à confirmer : Froberger, Scarlatti, Couperin, Rameau, Buxtehude, Bach | LilyPond `.ly`, `.mid`, PDF | Format LilyPond : convertisseur dédié à prévoir. Vérifier le clavier solo et exclure orgue/luth. |
| Partitura Organum | `partitura.org` | Creative Commons | pièces rares, Sweelinck, Froberger (FbWV 416, ms. Am. B. 340) | LilyPond `.ly` | Distinguer manualiter et pédale, et les remaniements de Karges. |
| `nsceaux/nenuvar` | GitHub | à vérifier | baroque français | LilyPond `.ly` | Surtout opéras/vocal/orgue : inspection sélective. |
| ASAP Dataset | `CPJKU/asap-dataset` | à vérifier | majoritairement piano classique/romantique ; Bach et Scarlatti minoritaires | MusicXML + MIDI | Ne prendre que Bach et Scarlatti clavier solo. |
| IMSLP | `imslp.org` | selon édition | rubrique *Engraving files* uniquement | `.ly`, MusicXML rarement | Ignorer strictement les PDF seuls. |

## Conséquences pour les convertisseurs

Formats à homogénéiser, par ordre de rentabilité :

1. **DCMLab TSV** (`notes.tsv` + `metadata.tsv`) : implémenté et testé dans `src/dcmlab_notes.py` et `src/convert.py`.
2. **Humdrum `**kern`** : implémenté en première version dans `src/kern_notes.py` (portées, accords, silences, mesures, altérations à la clef). Points à contrôler : reprises, triolets, ornements, opérations `*^`/`*v`, assemblages `.pk` de Frescobaldi.
3. **MusicXML / MXL** (PDMX, ASAP) : implémenté en première version dans `src/musicxml_notes.py` (divisions, accords, `backup`/`forward`, altérations, portées, armure). À tester sur un échantillon PDMX.
4. **LilyPond** (Mutopia, Partitura Organum, nenuvar) : pas encore de convertisseur. Options : parseur LilyPond dédié ou conversion préalable via un outil externe, à décider après un échantillon.

## Limites connues des premières versions

- Les notes liées ne sont pas encore fusionnées en une note tenue.
- Les ornements ne sont pas développés ; les notes de grâce ne sont pas encore traitées de façon homogène.
- `main` est déduite de la portée (`1` -> droite, `2` -> gauche) et marquée `source` ; les pièces à plus de deux portées ou en partitura restent `inconnue`.
- La permutation à l'armure sera calculée à l'analyse, jamais écrite dans les fichiers convertis.

## Politique PDF

- **Source d'analyse** : aucun PDF. Pas d'OCR, pas d'OMR, pas de conversion depuis un PDF. Une source qui ne propose que du PDF est écartée.
- **PDF compagnon** : lorsqu'une archive structurée fournit aussi le PDF de la même partition, le télécharger dans `corpus/pdfs/`, sous la même règle de licence que le fichier numérique. Ce dossier est ignoré par Git.
- **Lien au catalogue** : renseigner `pdf_path_ou_url`, `pdf_sha256` et `pdf_licence` dans `corpus/catalogue.csv`. Si le PDF ne peut pas être téléchargé, mettre au moins son URL.
- **Scripts** : aucun script d'analyse ou de conversion ne lit `corpus/pdfs/`.

## Prochaine collecte recommandée

1. Télécharger d'abord un petit lot DCMLab de chaque sous-dépôt prioritaire (Frescobaldi, Couperin, Scarlatti, Sweelinck, CPE Bach), dans `corpus/raw/local/` tant que la licence n'est pas tranchée ou `corpus/raw/libre/` si elle autorise la redistribution. Récupérer aussi, lorsqu'ils sont fournis avec la partition structurée, les PDF compagnons dans `corpus/pdfs/` et renseigner les colonnes PDF du catalogue.
2. Convertir un échantillon par lot avec `src/convert.py`, contrôler avec `src/validate_processed.py`, puis seulement étendre.
3. Faire de même pour un échantillon `**kern` (Scarlatti et un `.pk` de Frescobaldi assemblé) et un échantillon PDMX filtré.
