# ADR 0003 - Politique des formats musicaux et traitement transitoire des notes de grâce

- Statut : accepté (table des formats mise à jour par [ADR 0004](0004-validation-lilypond.md) pour `lilypond` et [ADR 0005](0005-validation-musescore.md) pour `mscx`)
- Date : 2026-12-23 (mise à jour 2026-12-24)
- Liens : [ADR 0001](0001-representation-des-notes.md), [ADR 0004](0004-validation-lilypond.md), [ADR 0005](0005-validation-musescore.md), `config/perimetre_corpus.yaml`

## Contexte
Les premiers convertisseurs (`dcmlab_tsv+mscx`, `kern`, `musicxml_mxl`) ne couvraient que trois compositeurs et deux écoles. Une grande partie du répertoire cible (clavier italien P1, clavecinistes français et virginalistes anglais P2) est diffusée dans d'autres formats structurés (LilyPond, MuseScore `.mscx`/`.mscz`, MEI, parfois ABC). LilyPond et MuseScore disposent désormais de convertisseurs validés ; MEI reste le seul format cible non encore converti.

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
| Prioritaires | `musicxml_mxl`, `dcmlab_tsv+mscx`, `kern`, `lilypond`, `mscx` | Convertisseurs validés dans `src/` ; collecte ouverte. Sous-ensemble et limites : [ADR 0004](0004-validation-lilypond.md) pour LilyPond, [ADR 0005](0005-validation-musescore.md) pour MuseScore. |
| À intégrer après convertisseur | `mei` | Seul format cible restant sans convertisseur. Veille autorisée (`corpus/veille_formats.csv`), collecte bloquée tant que le convertisseur `src/` n'est pas écrit et testé. |
| Accepté sous condition | `abc` | Après convertisseur `src/`, uniquement si la veille prouve des pièces cibles réelles avec orthographe et voix exploitables. |
| Dernier recours | `midi` | Perd l'orthographe, l'armure et souvent les voix ; **reporté à une session pilotée par l'utilisateur**, jamais collecté ni converti sans sa décision explicite par pièce ou recueil. |
| Exclus | — | PDF seul, OCR/OMR, formats propriétaires (Finale, Sibelius, Capella), tout format sans convertisseur validé dans `src/` en phase de collecte. |

### 2. Exigence d'orthographe et place du MIDI
Conformément à l'ADR 0001, l'orthographe écrite (`Bb3` ≠ `A#3`) et l'armure sont nécessaires pour tester la permutation à l'armure. Le MIDI ne peut donc jamais remplacer un format noté ; s'il est accepté exceptionnellement dans une session pilotée par l'utilisateur, les pièces concernées doivent être identifiées et exclues des analyses qui dépendent de l'orthographe ou de l'armure.

### 3. Une pièce = une source canonique
Deux encodages d'une même pièce ne doivent jamais être comptés deux fois. Avant toute ingestion, l'agent `corpus` vérifie les doublons sur `compositeur + reference + titre + recueil` et retient une unique source canonique selon `source_canonique.ordre_preference_formats` dans `config/perimetre_corpus.yaml`. Seul l'agent `corpus` écrit dans `corpus/catalogue.csv`, `corpus/sources_ecartees.csv` et `corpus/manifest.sha256`.

### 4. Fidélité d'édition par défaut à `inconnu`
Les formats ne sont pas neutres : de nombreux fichiers LilyPond ou ABC sont des transcriptions bénévoles d'éditions modernes ou pianistiques. Toute source nouvellement inventoriée ou collectée reçoit `edition_type = inconnu` tant que sa conformité à une source ancienne n'est pas vérifiée. Les analyses doivent suivre la répartition par école, par format et par `edition_type` pour éviter tout biais caché.

### 5. Traitement transitoire des notes de grâce et ornements
Tant que les règles de développement des ornements (ADR 0001) ne sont pas écrites :
- les notes de grâce (petites notes sans valeur rythmique propre, comme dans `**kern`) sont conservées dans les CSV de `corpus/processed/` avec `duree = 0`, mais étiquetées **`ornement = note_de_grace`** (et non `ornement = non`) ;
- les scripts d'analyse excluent par défaut `ornement = note_de_grace` des statistiques de durée, de tenue et de vitesse, tout en pouvant mesurer séparément leur fréquence et leur impact ;
- les convertisseurs de `src/` (dont `src/kern_notes.py`) seront mis à jour par l'agent `analyste` pour appliquer cette étiquette de façon homogène.

### 6. Licences et PDF compagnon
- **Toutes les licences sont acceptées** pour le corpus, y compris « All rights reserved », CC BY-NC et CC BY-NC-ND ; une licence restrictive n'est jamais un motif de refus.
- La licence est relevée **verbatim** (sans déduction ni interprétation) dans les `notes` du catalogue ou de la veille ; la provenance éditoriale est indiquée si elle est connue.
- `licence_floue` dans `corpus/sources_ecartees.csv` est réservé aux sources dont la licence ou la provenance est absente, contradictoire ou invérifiable, à clarifier avant utilisation.
- Un PDF compagnon est signalé (`pdf_path_ou_url`, `pdf_sha256`) mais ne sert jamais de source d'analyse ni de conversion.

### 7. Traçage des sources bloquées et résolues
Le vocabulaire de `raison` dans `corpus/sources_ecartees.csv` est contrôlé :
- `id` d'une exclusion de `config/perimetre_corpus.yaml` (`hors_style`, `pedalier`, `pas_clavier_seul`, `transcription_moderne`, `edition_pianistique`, `exercice_moderne`) ;
- motifs de forme ou d'accès : `pdf_seul`, `midi_seul`, `doublon`, `licence_floue`, `acces_bloque`, `hors_perimetre`, `format_illisible` ;
- `resolu` : ajouté lorsqu'une source précédemment écartée a été débloquée ou convertie.

Règles :
- `acces_bloque` mentionne toujours l'URL et la **nature du blocage** (HTTP 403, captcha, anti-bot JS, etc.) pour vérification manuelle ; aucun contournement (pas de VPN, proxy, API parallèle ou miroir non officiel). `imslp.org` et `musescore.com` sont bloqués 403 depuis l'environnement actuel.
- Une résolution ajoute une **nouvelle ligne `resolu`** décrivant ce qui a été débloqué et les pièces ajoutées au catalogue, **sans supprimer ni modifier la ligne historique** ; `reexaminer_si` indique alors « sans objet » et la référence à la ligne antérieure.
- Une ligne par source et par motif ; `reexaminer_si` énonce une condition concrète de réexamen.

## Alternatives rejetées
- **Collecter tous les formats avant d'avoir les convertisseurs** : accumule des fichiers non contrôlés, des doublons et un manifeste difficile à maintenir.
- **Laisser plusieurs agents écrire dans `corpus/catalogue.csv`** : risque élevé de doublons entre formats, de conflits d'écriture et de désynchronisation avec `corpus/manifest.sha256`.
- **Supprimer les notes de grâce dès la conversion ou les laisser en `ornement = non`** : la suppression perd une donnée utile pour les ornements futurs ; `ornement = non` mêle des notes de durée nulle aux notes ordinaires.
- **Refuser les licences restrictives ou « All rights reserved »** : rejeté ; l'utilisateur a accepté toutes les licences, à condition de les tracer verbatim.
- **Contourner un accès bloqué ou effacer l'historique d'un refus résolu** : rejeté ; le traçage `acces_bloque` / `resolu` conserve la piste pour vérification manuelle et l'historique des décisions.
