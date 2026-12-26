# Index des rapports ErgoCore

Dernière mise à jour : 25 décembre 2026.

Ce dossier applique la règle de `docs/organisation-reports.md` : **une génération de disposition = un dossier `reports/<AAAA-MM-JJ>_<nom>/`** contenant :

- `disposition/` : le JSON de la disposition, son bloc firmware `.keymap.txt`, son schéma HTML et, si la table du pont est fournie, son fichier LilyCore `.regles.txt` ;
- `resultats/` : les évaluations JSON/CSV, les analyses de sensibilité et le rapport éventuel.

Les études transverses sont dans `etudes/`, les outils et schémas génériques dans `outils/`, et les anciens fichiers conservés pour l'historique dans `archives/`. Aucun fichier de disposition généré n'est laissé à la racine de `reports/`.

## Générations de dispositions

### `2026-12-24_poc/` — premier jet et baselines adaptées

- **Dispositions (`disposition/`)** : `baseline_standard_lineaire`, `baseline_janko_adapte`, `baseline_wicki_hayden_adapte`, `poc_libre`, `poc_regulier`, `poc_solidaire` (chacune avec `.json`, `.keymap.txt` et `.html`).
- **Résultats (`resultats/`)** :
  - `resultats_poc_2026-12-24.json` : première passe historique ;
  - `resultats_poc_2026-12-25.json` : recalcul après révision de la géométrie ;
  - `sensibilite_2026-12-24.json`, `sensibilite_2026-12-25.json` : sensibilité tempo/répétition ;
  - [`poc-disposition-2026-12-24.md`](2026-12-24_poc/resultats/poc-disposition-2026-12-24.md) : rapport du premier jet ;
  - [`recalcul-geometrie-2026-12-25.md`](2026-12-24_poc/resultats/recalcul-geometrie-2026-12-25.md) : rapport du recalcul.

### `2026-12-25_pareto/` — courbe de compromis λ

- **Dispositions (`disposition/`)** : `pareto_lam0.25`, `pareto_lam0.5`, `pareto_lam2.0`.
- **Résultats (`resultats/`)** : `resultats_pareto_lam0.25.json`, `resultats_pareto_lam0.5.json`, `resultats_pareto_lam2.0.json`.

### `2026-12-25_duo/` — disposition « duo »

- **Dispositions (`disposition/`)** : `duo` (JSON, keymap, schéma HTML).
- **Résultats (`resultats/`)** : `duo_train_60_0.json`, `duo_validation_60_0.json`, `duo_validation_60_2.json`, `duo_validation_100_0.json`, et la page de comparaison [`duo_bilan.html`](2026-12-25_duo/resultats/duo_bilan.html).

### `2026-12-25_baseline_utilisateur/` — keymap du clavier utilisateur

- **Dispositions (`disposition/`)** : `baseline_utilisateur` (JSON, keymap, schéma HTML).
- **Résultats (`resultats/`)** :
  - `evaluation_baseline_utilisateur_2026-12-25.json` ;
  - `sensibilite_baseline_utilisateur_2026-12-25.json` ;
  - [`baseline-utilisateur-2026-12-25.md`](2026-12-25_baseline_utilisateur/resultats/baseline-utilisateur-2026-12-25.md) : rapport détaillé.
- **Source** : keymap d'origine conservé dans [`archives/keymap_utilisateur_source.txt`](archives/keymap_utilisateur_source.txt).

### `2026-12-25_armure/` — candidat avec inversion à l'armure écrite

- **Dispositions (`disposition/`)** : `candidat_armure` (JSON, keymap firmware, schéma HTML, règles LilyCore `.regles.txt`).
- **Résultats (`resultats/`)** : `audit_armure.csv`, `audit_armure.json`, `exploration_train.csv`, `optimisation_armure.json`, `resultats_train.csv`, `resultats_train.json`, `resultats_train_candidat.csv`, `resultats_validation.csv`, `resultats_validation.json`, et [`optimisation-armure-2026-12-25.md`](2026-12-25_armure/resultats/optimisation-armure-2026-12-25.md).

### `2026-12-25_optimisation_45_octaves/` — optimisation 4,5 octaves (sol0..do5, 74 touches)

- **Dispositions (`disposition/`)** : `intermediaires_sans_armure`, `pertinents_sans_armure`, `intermediaires_avec_armure`, `pertinents_avec_armure` (chacune avec `.json`, `.html` et `.keymap.txt` ; clavier étendu 37 touches par main, commandes `c8_l2` et `c8_l-1`).
- **Résultats (`resultats/`)** : `optimisation_45_octaves.json`, `resultats_train.csv`, `resultats_validation.csv`, et [`optimisation-45-octaves-2026-12-25.md`](2026-12-25_optimisation_45_octaves/resultats/optimisation-45-octaves-2026-12-25.md).

## Études transverses

- [`etudes/inversion-armure-2026-12-25.md`](etudes/inversion-armure-2026-12-25.md) et données [`etudes/inversion_armure_2026-12-25/`](etudes/inversion_armure_2026-12-25/) : comparaison de toutes les dispositions sans/avec inversion à l'armure écrite.
- [`etudes/parametre-ton-voisin-2026-12-25.md`](etudes/parametre-ton-voisin-2026-12-25.md) et [`etudes/ton_voisin_2026-12-25.csv`](etudes/ton_voisin_2026-12-25.csv) : ajout et mesure du paramètre « ton voisin ».
- [`etudes/decisions-a-trancher-2026-12-25.md`](etudes/decisions-a-trancher-2026-12-25.md) : décisions sur les pièces du catalogue marquées `a_trancher`.
- [`etudes/decisions-convertisseurs-2026-12-24.md`](etudes/decisions-convertisseurs-2026-12-24.md) : décisions sur les convertisseurs et le lot du 24 décembre.
- [`etudes/decisions-lilypond-2026-12-24.md`](etudes/decisions-lilypond-2026-12-24.md) : décisions sur le lot LilyPond du 24 décembre.
- [`etudes/exploration-hors-github-2026-12-24.md`](etudes/exploration-hors-github-2026-12-24.md) : exploration de sources hors GitHub.
- [`etudes/sources-corpus-2026-12-23.md`](etudes/sources-corpus-2026-12-23.md) : sources structurées repérées pour le corpus.

## Outils et schémas génériques

- [`outils/schema-clavier.html`](outils/schema-clavier.html) et [`outils/schema-clavier.md`](outils/schema-clavier.md) : schéma interactif générique du clavier.
- [`outils/_modele.json`](outils/_modele.json) : modèle vide de disposition.
- [`outils/export-keymap-firmware-2026-12-25.md`](outils/export-keymap-firmware-2026-12-25.md) : documentation de l'export vers le keymap firmware (dépôt externe et commits dans `docs/references-externes.md`).
- [`outils/export-regles-lilycore-2026-12-25.md`](outils/export-regles-lilycore-2026-12-25.md) : documentation de l'export des dispositions vers `regles.txt` LilyCore (pont `bridge-` et projet `lilycore`).
- [`outils/publication-disposition-2026-12-26.md`](outils/publication-disposition-2026-12-26.md) : script de publication d'une disposition vers Clavicore (keymap + build) et LilyCore (règles + régénération), puis commit/push des trois dépôts.

## Archives

- [`archives/INDEX-dispositions-avant-reorganisation.md`](archives/INDEX-dispositions-avant-reorganisation.md) : ancien index des dispositions, conservé comme historique.
- [`archives/keymap_utilisateur_source.txt`](archives/keymap_utilisateur_source.txt) : keymap source fourni par l'utilisateur, utilisé pour produire `baseline_utilisateur`.

## Anciens emplacements et nouveaux emplacements

| Ancien chemin | Nouveau chemin |
|---|---|
| `reports/dispositions/baseline_*.json`, `poc_*.json`, `pareto_*.json`, `duo.json` | `reports/<date>_<génération>/disposition/` |
| `reports/schemas/*.html` | `reports/<date>_<génération>/disposition/` (ou `resultats/duo_bilan.html` pour la comparaison) |
| `reports/dispositions/armure_2026-12-25/` | `reports/2026-12-25_armure/` (disposition dans `disposition/`, résultats dans `resultats/`) |
| `reports/dispositions/inversion_armure_2026-12-25/` | `reports/etudes/inversion_armure_2026-12-25/` |
| `reports/dispositions/keymap_utilisateur_source.txt` | `reports/archives/keymap_utilisateur_source.txt` |
| `reports/schema-clavier.html`, `reports/schema-clavier.md` | `reports/outils/` |
| `reports/*.md` (études, décisions, paramètres) | `reports/etudes/` |
| `reports/dispositions/INDEX.md` | `reports/archives/INDEX-dispositions-avant-reorganisation.md` |

Les rapports historiques qui vivaient à la racine de `reports/` ont été déplacés dans les dossiers ci-dessus, sans suppression. Les keymaps et schémas HTML manquants ont été générés à partir des JSON existants pour que chaque disposition migrée dispose de ses trois fichiers.

## Commandes et chemins par défaut

- `python3 src/dispositions.py poc --date AAAA-MM-JJ` crée `reports/<date>_poc/` avec `disposition/` et `resultats/`.
- `python3 src/dispositions.py baselines --date AAAA-MM-JJ` crée `reports/<date>_baselines/`.
- `python3 src/dispositions.py optimiser --date AAAA-MM-JJ --nom <nom>` crée `reports/<date>_<nom>/`.
- `python3 src/dispositions.py baseline-utilisateur --keymap <fichier> --date AAAA-MM-JJ` crée `reports/<date>_baseline_<nom>/`.
- `python3 src/optimiser_conflits.py --date AAAA-MM-JJ` crée `reports/<date>_duo/`.
- `python3 src/optimiser_armure.py --date AAAA-MM-JJ` crée `reports/<date>_armure/`.
- `python3 src/optimiser_45_octaves.py --date AAAA-MM-JJ` crée `reports/<date>_optimisation_45_octaves/` (quatre scénarios sol0..do5, 74 touches utiles, 37 par main).
- `python3 src/evaluer_inversion_armure.py --date AAAA-MM-JJ` écrit dans `reports/etudes/inversion_armure_<date>/`.
- `python3 src/dispositions.py keymap-firmware --disposition <json> [--sortie <txt>]` conserve son comportement : la disposition JSON génère automatiquement son keymap voisin lors de l'écriture, et la commande reste disponible pour un export manuel ou un diagnostic.
- `python3 src/dispositions.py regles-lilycore --disposition <json> --bridge-geometry <yaml> [--modele-regles <regles.txt>] [--sortie <txt>]` génère le fichier `regles.txt` LilyCore ; les commandes qui écrivent une disposition acceptent aussi `--bridge-geometry` et `--modele-regles` pour écrire `.regles.txt` à côté du `.keymap.txt`.
- `python3 src/schema_clavier.py config/geometry/_modele.yaml` écrit par défaut `reports/outils/schema-clavier.html` ; avec `--disposition <json>`, il écrit le schéma à côté du JSON dans `disposition/`.
- `python3 src/publier_disposition.py` choisit une disposition dans `reports/*/disposition/*.json`, écrit le keymap Clavicore et les règles LilyCore entre balises, compile le firmware Clavier, régénère le dossier LilyPond configuré, puis commit et pousse les trois dépôts après une confirmation globale (configuration : `config/publication.yaml`).
