---
name: corpus-piece
description: Procédure de collecte, d'ingestion et de contrôle des pièces du corpus ErgoCore, réservée à l'agent corpus. Utiliser dans l'agent corpus quand il faut rechercher une source de partitions sur internet, ajouter une pièce, vérifier un doublon, archiver un PDF compagnon ou mettre à jour le catalogue. Ne pas utiliser dans l'agent analyste, ni pour l'analyse statistique, la géométrie du clavier ou la conception de dispositions.
---

# Ajouter une pièce au corpus

## 0. Vérifier le périmètre
Lis `config/perimetre_corpus.yaml` : admission, priorités, exclusions, faux négatifs et étiquettes. Ce fichier fait référence en cas de contradiction avec cette skill.

Vérifie compositeur, œuvre ou numéro de catalogue, et clavier seul. La rubrique d'un site (« Piano », « Orgue », « Ensemble ») n'est jamais un motif de refus suffisant.

## 1. Choisir la source
La recherche internet des sources collectables est faite par l'agent `corpus` lui-même à partir du périmètre ; ne pas attendre que `analyste` fournisse des URLs issues de sa propre recherche. La veille exploratoire sur des formats sans convertisseur relève de `corpus_formats` (`corpus/veille_formats.csv`, consultable en lecture seule).

Applique strictement la section `formats` de `config/perimetre_corpus.yaml` :
- **Collecte autorisée maintenant** (convertisseurs validés dans `src/`) : `musicxml_mxl`, `kern`, `dcmlab_tsv+mscx`.
- **Collecte bloquée tant qu'aucun convertisseur validé n'existe dans `src/`** : `lilypond`, `mscx`, `mei`, `abc`.
- **Dernier recours** (`midi`) : uniquement après décision explicite par pièce ou recueil (perd l'orthographe, l'armure et souvent les voix).
- **Exclus** : PDF seul, OCR/OMR, formats propriétaires (Finale, Sibelius, Capella).

## 2. Télécharger
Télécharge uniquement des fichiers d'un format disposant d'un convertisseur validé dans `src/` et range-les dans `corpus/raw/local/` (ignoré par Git). Si le téléchargement est bloqué, journalise la source dans `corpus/sources_ecartees.csv`.

## 3. Chercher les doublons (une pièce = une source canonique)
Avant toute ingestion, applique la section `source_canonique` de `config/perimetre_corpus.yaml` :
- Compare `compositeur + reference + titre + recueil` dans `corpus/catalogue.csv`.
- Une pièce ne compte qu'une seule fois dans les statistiques : retiens une **unique source canonique** selon `ordre_preference_formats` (et, à format égal, la fidélité d'édition connue).
- Si un encodage alternatif est écarté ou remplacé par une meilleure source, consigne-le dans `notes` sans supprimer l'original déjà présent dans `corpus/raw/`.

## 4. Récupérer et protéger l'original
1. Vérifie que le chemin cible n'existe pas.
2. Télécharge le fichier sans le modifier.
3. Ajoute son empreinte à `corpus/manifest.sha256` avec le script prévu dans `src/`.
4. Contrôle : `sha256sum --check --ignore-missing corpus/manifest.sha256`.

Une empreinte différente est une anomalie à signaler, jamais à « réparer » en régénérant le manifeste. Une nouvelle version d'un fichier reçoit un nouveau nom.

## 5. Archiver le PDF compagnon (facultatif)
Seulement si l'archive structurée le fournit pour la même partition. Range-le dans `corpus/pdfs/`, puis remplis `pdf_path_ou_url` et `pdf_sha256`. Sinon, indique seulement l'URL. Aucun script d'analyse ou de conversion ne lit ce dossier.

## 6. Convertir et contrôler
Lance le script de conversion de `src/`. Une erreur musicale dans la source se corrige par une règle documentée dans un script, jamais dans l'original. Signale les notes hors ambitus sans les transposer.

## 7. Remplir le catalogue
Seul l'agent `corpus` écrit dans `corpus/catalogue.csv`, `corpus/sources_ecartees.csv` et lance l'ajout d'empreintes dans `corpus/manifest.sha256`. Une ligne par pièce ou mouvement dans `corpus/catalogue.csv`. En-tête exact :

```csv
id,compositeur,titre,recueil,reference,date,epoque,priorite,ecole,forme,clavier_source,edition_type,groupe,rythme,source_url,format,raw_path,raw_sha256,pdf_path_ou_url,pdf_sha256,statut,notes
```

- `id` : `compositeur_reference_mouvement`, en minuscules ASCII, stable.
- `priorite`, `ecole`, `format`, `clavier_source`, `edition_type`, `groupe` : uniquement les valeurs définies dans `etiquettes` de `config/perimetre_corpus.yaml`.
  - `format` : `dcmlab_tsv+mscx`, `kern`, `musicxml_mxl`, `mscx`, `mei`, `lilypond`, `abc` ou `midi`.
- `priorite` et `ecole` : recopie celles du compositeur. Compositeur non listé : `priorite` vide et `statut` = `a_trancher`.
- `edition_type` : `fidele` seulement après vérification sur source ancienne, sinon `inconnu` (y compris pour toute transcription bénévole).
- `groupe` : `non_classe` par défaut. `train` et `validation` sont attribués par `analyste`.
- `epoque`, `forme` : réutilise les valeurs déjà présentes.
- `rythme` : `mesure`, `non_mesure` ou `libre`. Seul `mesure` entre dans les statistiques de vitesse.
- `statut` : `repere`, `telecharge`, `converti`, `controle` ou `a_trancher`.

Toute autre donnée non vérifiée vaut `inconnu`, ou `clavier_indetermine` pour `clavier_source`.

## 8. Journaliser les refus
Dans `corpus/sources_ecartees.csv`. En-tête exact :

```csv
date,source,url,perimetre_refuse,raison,reexaminer_si
```

- Une ligne par source et par motif, pas une par pièce.
- `perimetre_refuse` : ce qui est écarté dans cette source (« tout », « Chopin et Mozart », « BWV 525-530 »).
- `raison` : `id` d'une exclusion du fichier de périmètre, ou `pdf_seul`, `acces_bloque`, `format_illisible`.
- `reexaminer_si` : ce qui justifierait d'y revenir.
