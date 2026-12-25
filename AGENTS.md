# ErgoCore

Optimisation d'une disposition de notes pour jouer du clavecin sur un clavier split, main fixe.
L'utilisateur n'est ni développeur ni musicologue : réponds en français, simplement, et explicite les hypothèses.

## Conventions
- Hauteurs : MIDI, do central = do3 français = C4 = 60. Conserve toujours l'orthographe (ré♯ ≠ mi♭).
- Étendues : 4 octaves = 36-84 ; 5 octaves = 29-89. Signale les notes hors ambitus, ne les transpose jamais.
- Géométries et pénalités : uniquement dans `config/`, jamais codées en dur. `null` signifie inconnu : ne l'invente pas.
- YAML : point décimal (`19.5`), jamais de virgule.
- Rapports : une génération de disposition = un dossier `reports/<AAAA-MM-JJ>_<nom>/` avec le JSON, le keymap firmware et le HTML dans `disposition/`, les évaluations dans `resultats/` (voir `docs/organisation-reports.md`).
- Dépôts externes : ne pas les copier ; référencer URL, chemin et commit dans `docs/references-externes.md`.

## Règles de jeu
- Chaque main reste sur sa moitié. Elle peut prendre une note écrite pour l'autre si cette note existe de son côté.
- Aucun maintien électronique des notes.
- Un doigt peut presser deux touches voisines si les notes commencent et finissent ensemble.

## Corpus
- Toute conversion passe par un script déterministe de `src/`. Aucune note transcrite ou corrigée à la main. Un CSV à 0 note est refusé (`src/validate_processed.py`, `src/convert.py lilypond`).
- `corpus/raw/` : originaux jamais modifiés ni écrasés. `corpus/processed/` : généré, jamais édité.
- Aucun PDF comme source d'analyse. Les scripts ignorent `corpus/pdfs/`.
- Recherche de sources diversifiée : majorité des requêtes avec `-site:github.com`, cibler aussi archives/portails/sites personnels hors GitHub et requêtes multilingues (protocole détaillé dans `.kilo/skills/veille-formats/SKILL.md`). Ne pas réexplorer les sources déjà au catalogue ou écartées sans angle mort explicite.
- Toutes les licences sont acceptées (y compris « All rights reserved » et CC BY-NC) et notées verbatim, sans déduction. Un PDF compagnon est signalé.
- Blocages (HTTP 403, captcha, anti-bot) : ne jamais contourner ; tracer `acces_bloque` avec URL + nature dans `corpus/sources_ecartees.csv`. Une résolution ajoute une ligne `resolu` sans effacer l'historique.

## Qui fait quoi
- `harness_master` : harnais, `docs/adr/`, schémas de `config/`.
- `analyste` : `src/`, `tests/`, `reports/`, modélisation ; accès web ponctuel pour vérifier une donnée précise, jamais pour chercher des sources du corpus.
- `corpus` : recherche internet diversifiée des sources collectables, collecte, responsable unique de `corpus/catalogue.csv`, `corpus/sources_ecartees.csv` et `corpus/manifest.sha256`.
- `corpus_formats` : veille internet diversifiée des formats et sources disponibles (protocole hors GitHub), inventaire dans `corpus/veille_formats.csv`, sans téléchargement de lots ni écriture au catalogue.

Le shell ne doit jamais servir à contourner une interdiction d'édition.

## Passation à un autre agent
Lorsque le travail doit être poursuivi par un autre agent que celui de la session en cours, termine ton message, après l'éventuel compte rendu, par le prompt rédigé et prêt à être copié-collé.
- Juste avant, indique à l'utilisateur l'agent à sélectionner. Mets ensuite tout le prompt dans un seul bloc de code, sans autre bloc à l'intérieur, et n'écris rien après.
- Le prompt se suffit à lui-même, car le destinataire ne voit pas cette conversation : tâche à accomplir, état d'avancement, fichiers et décisions utiles, contraintes, critères de succès. Signale ce qui reste inconnu ; ne laisse aucun champ à compléter.
- Si le destinataire est un sous-agent, délègue-lui directement ; sinon, indique un agent sélectionnable autorisé à lui déléguer.
- Un prompt par agent destinataire. Inutile si le travail est terminé ou si tu as déjà délégué la tâche directement à un sous-agent.

## Commandes
Bibliothèque standard Python par défaut (aucune dépendance externe requise actuellement) ; toute dépendance externe passe par `requirements.txt` ou `pyproject.toml` sur accord utilisateur.
- Environnement : `python3 -m venv .venv`
- Tests : `.venv/bin/python -m unittest discover -s tests` (ou `python3 -m unittest discover -s tests`)
- Conversion : `.venv/bin/python src/convert.py <dcmlab|dcmlab-batch|kern|musicxml|lilypond|mscx> ...`
- LilyPond : `.venv/bin/python src/convert.py lilypond --input <fichier.ly> --piece-id <id> --out <csv> [--language italiano|catalan|english|nederlands|deutsch] [--movement N] [--global-file global.ily]`
- MuseScore : `.venv/bin/python src/convert.py mscx --input <fichier.mscx|.mscz> --piece-id <id> --out <csv> [--keysig N]`
- Contrôle des sorties : `.venv/bin/python src/validate_processed.py corpus/processed/<id>.csv`
- Intégrité des originaux : `sha256sum --check --ignore-missing corpus/manifest.sha256`
