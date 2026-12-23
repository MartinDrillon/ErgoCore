---
name: veille-formats
description: Procédure de veille et d'inventaire des formats et sources numériques de partitions pour ErgoCore, réservée à l'agent corpus_formats. Utiliser dans l'agent corpus_formats quand il faut rechercher les collections disponibles pour des compositeurs manquants, évaluer un format (LilyPond, MuseScore, MEI, ABC, etc.) et remplir corpus/veille_formats.csv sans télécharger de lots. Ne pas utiliser pour télécharger des pièces dans corpus/raw/, mettre à jour corpus/catalogue.csv, écrire un convertisseur ou analyser des partitions.
---

# Veille et inventaire des formats du corpus

## 0. Lire le périmètre et l'existant
1. Lis `config/perimetre_corpus.yaml` en entier : priorités (P1, P2, P3), exclusions, anti-faux-négatifs et section `formats`.
2. Consulte `corpus/catalogue.csv` (pièces déjà présentes), `corpus/sources_ecartees.csv` (sources déjà rejetées) et `corpus/veille_formats.csv` s'il existe déjà.

## 1. Ce que la veille fait (et ne fait pas)
- **Oui** : rechercher les dépôts, archives et collections proposant des partitions numériques structurées pour les compositeurs manquants ; relever les formats disponibles ; inspecter la structure sur une page web ou un court extrait d'un fichier exemple via `webfetch`.
- **Non** : ne télécharge jamais de lots dans `corpus/raw/` ni `corpus/pdfs/`, ne modifie jamais `corpus/catalogue.csv`, `corpus/sources_ecartees.csv` ni `corpus/manifest.sha256`.
- **Formats exclus** (ne pas inventorier comme pistes de conversion) : PDF seul, OCR/OMR, formats propriétaires (Finale, Sibelius, Capella).
- **MIDI** : ne le noter qu'en dernier recours explicite, quand aucun autre format structuré n'existe pour un compositeur ou recueil cible.

## 2. Remplir `corpus/veille_formats.csv`
Si le fichier n'existe pas encore, crée-le avec cet en-tête exact :

```csv
date,compositeur,ecole,priorite,oeuvre_ou_recueil,format,source,url,edition_provenance,fidelite_connue,nb_pieces_estime,orthographe,armure,portees,voix,liaisons,ornements,reprises,mesures,exemple_url,difficultes,statut_veille,notes
```

Une ligne = une source / un recueil / un format pour un compositeur (ne pas créer une ligne par pièce).

Règles de remplissage :
- `date` : `AAAA-MM-JJ`.
- `ecole`, `priorite`, `format` : uniquement les valeurs définies dans `etiquettes` de `config/perimetre_corpus.yaml` (`dcmlab_tsv+mscx`, `kern`, `musicxml_mxl`, `mscx`, `mei`, `lilypond`, `abc`, `midi`).
- `edition_provenance` : édition ou source déclarée (ex. « Ricordi 1906 », « transcription bénévole Mutopia »), ou `inconnu`.
- `fidelite_connue` : `fidele` (uniquement si vérifiée sur source ancienne), `pianistique` ou `inconnu` (valeur par défaut, notamment pour toute transcription bénévole LilyPond ou ABC).
- `nb_pieces_estime` : entier estimé ou plage (ex. `12`, `30-40`, `inconnu`).
- Indicateurs structurels (`orthographe`, `armure`, `portees`, `voix`, `liaisons`, `ornements`, `reprises`, `mesures`) : uniquement `oui`, `non`, `partiel` ou `inconnu`, observés sur un exemple réel.
- `exemple_url` : lien direct vers un fichier exemple représentatif (sans télécharger le lot).
- `difficultes` : particularités techniques pour un futur convertisseur (ex. macros LilyPond personnalisées, `\include`, 4 portées partitura, clés anciennes, notes de grâce, reprises imbriquées).
- `statut_veille` :
  - `collectable_maintenant` : format déjà pris en charge par `src/` (`dcmlab_tsv+mscx`, `kern`, `musicxml_mxl`), à transmettre à l'agent `corpus`.
  - `pret_pour_convertisseur` : format cible non encore converti (`lilypond`, `mscx`, `mei`, `abc`), suffisamment documenté avec un exemple pour permettre à `analyste` d'écrire le convertisseur.
  - `a_evaluer` : piste repérée, exemple non encore inspecté.
  - `dernier_recours` : MIDI seul disponible, nécessite une décision explicite.
  - `ecarte` : source inexploitable ou hors périmètre (préciser pourquoi dans `notes`).

## 3. Politesse réseau et coordination
- Espace les requêtes unitaires d'au moins 1 à 2 s.
- N'envoie jamais de requêtes concurrentes massives sur un même domaine ; évite les domaines déjà activement parcourus par `corpus`.
- Sur HTTP `429` ou `403`, arrête immédiatement les requêtes vers ce domaine et signale-le dans le compte rendu.
