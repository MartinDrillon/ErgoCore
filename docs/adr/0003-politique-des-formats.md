# ADR 0003 - Politique des formats musicaux et traitement transitoire des notes de grâce

- Statut : accepté
- Date : 2026-12-23
- Liens : [ADR 0001](0001-representation-des-notes.md), `config/perimetre_corpus.yaml`

## Contexte
Les trois premiers convertisseurs (`dcmlab_tsv+mscx`, `kern`, `musicxml_mxl`) ne couvrent encore que trois compositeurs et deux écoles. Une grande partie du répertoire cible (clavier italien P1, clavecinistes français et virginalistes anglais P2) est diffusée dans d'autres formats structurés (LilyPond, MuseScore `.mscx`/`.mscz`, MEI, parfois ABC).

Étendre les formats sans cadre expose le projet à quatre risques :
1. perte d'information musicale essentielle (orthographe ré♯ ≠ mi♭, armure, séparation des portées et des voix) ;
2. introduction de biais d'édition ou d'école via des transcriptions bénévoles d'éditions modernes ou pianistiques ;
3. doublons entre formats et écritures concurrentes dans `corpus/catalogue.csv` ;
4. incohérence sur les notes de grâce tant que les règles de développement des ornements ne sont pas écrites.

## Décision

### 1. Hiérarchie et vocabulaire contrôlé des formats
La colonne `format` de `corpus/catalogue.csv` et de `corpus/veille_formats.csv` n'accepte que les codes contrôlés définis dans `config/perimetre_corpus.yaml` :

| Niveau | Codes | Règle d'usage |
|---|---|---|
| Prioritaires | `musicxml_mxl`, `dcmlab_tsv+mscx`, `kern` | Convertisseurs validés dans `src/` ; collecte ouverte. |
| À intégrer après convertisseur | `lilypond`, `mscx`, `mei` | Veille autorisée (`corpus/veille_formats.csv`), collecte bloquée tant que le convertisseur `src/` n'est pas écrit et testé. Ordre de développement : `lilypond` d'abord, puis `mscx` et `mei`. |
| Accepté sous condition | `abc` | Après convertisseur `src/`, uniquement si la veille prouve des pièces cibles réelles avec orthographe et voix exploitables. |
| Dernier recours | `midi` | Perd l'orthographe, l'armure et souvent les voix ; jamais collecté ni converti sans décision explicite par pièce ou recueil. |
| Exclus | — | PDF seul, OCR/OMR, formats propriétaires (Finale, Sibelius, Capella), tout format sans convertisseur validé dans `src/` en phase de collecte. |

### 2. Exigence d'orthographe et place du MIDI
Conformément à l'ADR 0001, l'orthographe écrite (`Bb3` ≠ `A#3`) et l'armure sont nécessaires pour tester la permutation à l'armure. Le MIDI ne peut donc jamais remplacer un format noté ; s'il est accepté exceptionnellement en dernier recours, les pièces concernées doivent être identifiées et exclues des analyses qui dépendent de l'orthographe ou de l'armure.

### 3. Une pièce = une source canonique
Deux encodages d'une même pièce ne doivent jamais être comptés deux fois. Avant toute ingestion, l'agent `corpus` vérifie les doublons sur `compositeur + reference + titre + recueil` et retient une unique source canonique selon `source_canonique.ordre_preference_formats` dans `config/perimetre_corpus.yaml`. Seul l'agent `corpus` écrit dans `corpus/catalogue.csv`, `corpus/sources_ecartees.csv` et `corpus/manifest.sha256`.

### 4. Fidélité d'édition par défaut à `inconnu`
Les formats ne sont pas neutres : de nombreux fichiers LilyPond ou ABC sont des transcriptions bénévoles d'éditions modernes ou pianistiques. Toute source nouvellement inventoriée ou collectée reçoit `edition_type = inconnu` tant que sa conformité à une source ancienne n'est pas vérifiée. Les analyses doivent suivre la répartition par école, par format et par `edition_type` pour éviter tout biais caché.

### 5. Traitement transitoire des notes de grâce et ornements
Tant que les règles de développement des ornements (ADR 0001) ne sont pas écrites :
- les notes de grâce (petites notes sans valeur rythmique propre, comme dans `**kern`) sont conservées dans les CSV de `corpus/processed/` avec `duree = 0`, mais étiquetées **`ornement = note_de_grace`** (et non `ornement = non`) ;
- les scripts d'analyse excluent par défaut `ornement = note_de_grace` des statistiques de durée, de tenue et de vitesse, tout en pouvant mesurer séparément leur fréquence et leur impact ;
- les convertisseurs de `src/` (dont `src/kern_notes.py`) seront mis à jour par l'agent `analyste` pour appliquer cette étiquette de façon homogène.

## Alternatives rejetées
- **Collecter tous les formats avant d'avoir les convertisseurs** : accumule des fichiers non contrôlés, des doublons et un manifeste difficile à maintenir.
- **Laisser plusieurs agents écrire dans `corpus/catalogue.csv`** : risque élevé de doublons entre formats, de conflits d'écriture et de désynchronisation avec `corpus/manifest.sha256`.
- **Supprimer les notes de grâce dès la conversion ou les laisser en `ornement = non`** : la suppression perd une donnée utile pour les ornements futurs ; `ornement = non` mêle des notes de durée nulle aux notes ordinaires.
