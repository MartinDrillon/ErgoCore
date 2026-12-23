# ErgoCore

Optimisation d'une disposition de notes pour jouer du clavecin sur un clavier split, main fixe.
L'utilisateur n'est ni développeur ni musicologue : réponds en français, simplement, et explicite les hypothèses.

## Conventions
- Hauteurs : MIDI, do central = do3 français = C4 = 60. Conserve toujours l'orthographe (ré♯ ≠ mi♭).
- Étendues : 4 octaves = 36-84 ; 5 octaves = 29-89. Signale les notes hors ambitus, ne les transpose jamais.
- Géométries et pénalités : uniquement dans `config/`, jamais codées en dur. `null` signifie inconnu : ne l'invente pas.
- YAML : point décimal (`19.5`), jamais de virgule.

## Règles de jeu
- Chaque main reste sur sa moitié. Elle peut prendre une note écrite pour l'autre si cette note existe de son côté.
- Aucun maintien électronique des notes.
- Un doigt peut presser deux touches voisines si les notes commencent et finissent ensemble.

## Corpus
- Toute conversion passe par un script déterministe de `src/`. Aucune note transcrite ou corrigée à la main.
- `corpus/raw/` : originaux jamais modifiés ni écrasés. `corpus/processed/` : généré, jamais édité.
- Aucun PDF comme source d'analyse. Les scripts ignorent `corpus/pdfs/`.

## Qui fait quoi
- `harness_master` : harnais, `docs/adr/`, schémas de `config/`.
- `analyste` : `src/`, `tests/`, `reports/`, modélisation ; accès web ponctuel pour vérifier une donnée précise, jamais pour chercher des sources du corpus.
- `corpus` : recherche internet des sources collectables, collecte, responsable unique de `corpus/catalogue.csv`, `corpus/sources_ecartees.csv` et `corpus/manifest.sha256`.
- `corpus_formats` : veille internet des formats et sources disponibles, inventaire dans `corpus/veille_formats.csv`, sans téléchargement de lots ni écriture au catalogue.

Le shell ne doit jamais servir à contourner une interdiction d'édition.

## Commandes
Bibliothèque standard Python par défaut (aucune dépendance externe requise actuellement) ; toute dépendance externe passe par `requirements.txt` ou `pyproject.toml` sur accord utilisateur.
- Environnement : `python3 -m venv .venv`
- Tests : `.venv/bin/python -m unittest discover -s tests` (ou `python3 -m unittest discover -s tests`)
- Conversion : `.venv/bin/python src/convert.py <dcmlab|dcmlab-batch|kern|musicxml> ...`
- Intégrité des originaux : `sha256sum --check --ignore-missing corpus/manifest.sha256`
