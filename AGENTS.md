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
- Ne commite que des fichiers dont la licence permet la redistribution.

## Qui fait quoi
- `harness_master` : harnais, `docs/adr/`, schémas de `config/`.
- `analyste` : `src/`, `tests/`, `reports/`, modélisation.
- `corpus` : collecte, licences, catalogue.

Le shell ne doit jamais servir à contourner une interdiction d'édition.

## Commandes
Python dans `.venv/`. Commandes d'installation et de test : à définir au jalon 3 de `ROADMAP.md`.
