---
name: corpus-piece
description: Procédure de collecte, d'ingestion et de contrôle des pièces du corpus ErgoCore. Utiliser quand il faut chercher une source de partitions, ajouter une pièce, vérifier une licence ou un doublon, archiver un PDF compagnon ou mettre à jour le catalogue. Ne pas utiliser pour l'analyse statistique, la géométrie du clavier ou la conception de dispositions.
---

# Ajouter une pièce au corpus

## 0. Vérifier le périmètre
Lis `config/perimetre_corpus.yaml` : admission, priorités, exclusions, faux négatifs et étiquettes. Ce fichier fait référence en cas de contradiction avec cette skill.

Vérifie compositeur, œuvre ou numéro de catalogue, et clavier seul. La rubrique d'un site (« Piano », « Orgue », « Ensemble ») n'est jamais un motif de refus suffisant.

## 1. Choisir la source
Formats acceptés, par préférence : `**kern` ou MusicXML, puis LilyPond, puis MIDI en dernier recours (il perd l'orthographe des notes et souvent les voix).

LilyPond n'est retenu que si un script de `src/` sait le convertir. Une source qui ne propose **que** du PDF est écartée.

## 2. Contrôler la licence
Relève la licence du **fichier numérique**, pas seulement celle de l'œuvre : une édition moderne d'une pièce ancienne peut être protégée.

| Situation | Emplacement | `redistribuable` |
|---|---|---|
| Redistribution explicitement permise | `corpus/raw/libre/` | `oui` |
| Usage permis, redistribution interdite ou incertaine | `corpus/raw/local/` (ignoré par Git) | `non` ou `inconnu` |
| Téléchargement ou usage interdit | ne pas télécharger, journaliser | - |

## 3. Chercher les doublons
Compare compositeur, référence de catalogue (FbWV, K., etc.), titre et recueil. Deux encodages d'une même pièce ne comptent qu'une fois dans les statistiques : garde le meilleur et note l'autre dans `notes`.

## 4. Récupérer et protéger l'original
1. Vérifie que le chemin cible n'existe pas.
2. Télécharge le fichier sans le modifier.
3. Ajoute son empreinte à `corpus/manifest.sha256` avec le script prévu dans `src/`.
4. Contrôle : `sha256sum --check --ignore-missing corpus/manifest.sha256`.

Une empreinte différente est une anomalie à signaler, jamais à « réparer » en régénérant le manifeste. Une nouvelle version d'un fichier reçoit un nouveau nom.

## 5. Archiver le PDF compagnon (facultatif)
Seulement si l'archive structurée le fournit pour la même partition, et si sa licence permet le téléchargement. Range-le dans `corpus/pdfs/`, puis remplis `pdf_path_ou_url`, `pdf_sha256` et `pdf_licence`. Sinon, indique seulement l'URL. Aucun script d'analyse ou de conversion ne lit ce dossier.

## 6. Convertir et contrôler
Lance le script de conversion de `src/`. Une erreur musicale dans la source se corrige par une règle documentée dans un script, jamais dans l'original. Signale les notes hors ambitus sans les transposer.

## 7. Remplir le catalogue
Une ligne par pièce ou mouvement dans `corpus/catalogue.csv`. En-tête exact :

```csv
id,compositeur,titre,recueil,reference,date,epoque,priorite,ecole,forme,clavier_source,edition_type,groupe,rythme,source_url,format,licence,redistribuable,raw_path,raw_sha256,pdf_path_ou_url,pdf_sha256,pdf_licence,statut,notes
```

- `id` : `compositeur_reference_mouvement`, en minuscules ASCII, stable.
- `priorite`, `ecole`, `clavier_source`, `edition_type`, `groupe` : uniquement les valeurs définies dans `etiquettes` du fichier de périmètre.
- `priorite` et `ecole` : recopie celles du compositeur. Compositeur non listé : `priorite` vide et `statut` = `a_trancher`.
- `edition_type` : `fidele` seulement après vérification, sinon `inconnu`.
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
- `raison` : `id` d'une exclusion du fichier de périmètre, ou `pdf_seul`, `licence`, `acces_bloque`, `format_illisible`.
- `reexaminer_si` : ce qui justifierait d'y revenir.
