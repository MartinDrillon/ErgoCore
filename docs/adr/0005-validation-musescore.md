# ADR 0005 - Validation du convertisseur MuseScore (`mscx`/`.mscz`)

- Statut : accepté
- Date : 2026-12-24
- Liens : [ADR 0001](0001-representation-des-notes.md), [ADR 0003](0003-politique-des-formats.md), [ADR 0004](0004-validation-lilypond.md), `config/perimetre_corpus.yaml`

## Contexte
MuseScore (`.mscx` et `.mscz`) est un format structuré répandu pour les partitions baroques, notamment les scores communautaires de `musescore.com`. `src/mscx_notes.py` (bibliothèque standard uniquement) et la sous-commande `mscx` de `src/convert.py` ont été écrits et testés. Le convertisseur a été validé sur 52 tests du dépôt et sur 56 paires réelles `.mscx` / `.notes.tsv` DCMLab locales, comparées à la conversion `dcmlab` de référence. `mscx` devient donc collectable, sous un sous-ensemble documenté et avec des limites connues.

## Décision

### 1. Sous-ensemble MuseScore validé
Sont pris en charge :
- fichiers `.mscx` et `.mscz` (archive zip contenant `score.mscx`) ;
- portées multiples `Staff`, mesures et voix multiples, accords ;
- durées `durationType` avec points, mesures entières, tuplets ;
- armures `KeySig`, changements de mesure `TimeSig`, décalages `<location>` ;
- orthographe par `tpc` (ré♯ ≠ mi♭ conservé) ;
- notes de grâce (`graceNotes`, `acciaccatura`, `appoggiatura`) ;
- liaisons simples ou `Spanner type="Tie"`.

Options de conversion : `--input`, `--piece-id`, `--out`, `--keysig` (surcharge explicite de l'armure).

### 2. Limites connues
- **Reprises** : non dépliées ; les signaux de reprise sont ignorés.
- **Ornements symboliques** : les ornements écrits comme symboles (et non comme notes de grâce) ne sont pas développés.
- **Numérotation** : séquentielle à partir de 1 ; les levées ne sont pas numérotées 0 pour l'instant.
- Toute nouvelle limite observée sur une pièce collectée est signalée dans les `notes` du catalogue et peut justifier une réserve.
- `src/validate_processed.py` refuse tout CSV à 0 note ; ne jamais inscrire une pièce vide au catalogue.

### 3. Validation sur les paires réelles DCMLab
- 56 paires `.mscx` / `.notes.tsv` DCMLab locales ont été converties et comparées à la conversion `dcmlab` : **55 conversions identiques** (notes, durées, orthographe, portées, voix, ornements).
- Écart unique : `06_sixieme_prelude`, imputé à une incohérence de colonne `tied` côté table DCMLab.
- Corrections associées : `as_fraction` ramène les décimaux flottants à la fraction musicale exacte (`0.3333…` → `1/3`) ; `dcmlab_notes.py` fusionne les chaînes de liaisons à 3 notes et plus (`tied = 1`, `0`, `-1`).
- Suite du dépôt : **52 tests** au vert au 2026-12-24.

### 4. Conventions de collecte
- Archiver le fichier `.mscz` tel quel, ou le `.mscx` extrait, dans `corpus/raw/local/` en conservant le nom d'origine ; vérifier l'empreinte au manifeste.
- Signaler dans les `notes` du catalogue la licence et la provenance du score communautaire. Toutes les licences sont acceptées (y compris « All rights reserved » et CC BY-NC) et notées verbatim, sans déduction.
- Le PDF compagnon éventuel est signalé sans jamais servir de source d'analyse.
- `musescore.com` renvoie HTTP 403 depuis l'environnement : ne pas contourner (pas de VPN, proxy, API parallèle ou miroir non officiel) ; tracer `acces_bloque` avec URL et nature du blocage pour vérification manuelle. Aucune pièce `mscx` MuseScore n'a été collectée à ce jour ; la validation repose sur les paires DCMLab locales.
- Contrôler chaque CSV produit avec `src/validate_processed.py` avant de passer le statut à `controle`.
- Les entrées `mscx` de `corpus/veille_formats.csv` passent de `pret_pour_convertisseur` à `collectable_maintenant`.

### 5. Documentation
- `config/perimetre_corpus.yaml` place `mscx` dans `formats.prioritaires` (`collectable_maintenant`) et porte le détail dans `formats.collecte_mscx` ; `mei` reste seul dans `apres_convertisseur`.
- Les skills `corpus-piece` et `veille-formats`, et les agents `corpus` et `corpus_formats`, appliquent ces conventions.

## Alternatives rejetées
- **Attendre le support complet des reprises et ornements** : bloque un format déjà validé sur 55/56 paires réelles DCMLab ; les limites sont documentées et les sorties régénérables sans nouveau téléchargement.
- **Se limiter aux tables DCMLab** : prive le corpus des sources MuseScore communautaires hors DCMLab, seul format structuré disponible pour plusieurs compositeurs cibles.
- **Contourner le HTTP 403 de `musescore.com`** : rejeté ; tracer l'URL et le blocage pour vérification manuelle.
