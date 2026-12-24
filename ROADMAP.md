# Feuille de route

Objectif : proposer la disposition de notes la plus ergonomique, harmonieuse et facile à apprendre pour jouer du clavecin sur un clavier split, main fixe.

## 1. Harnais et structure
- [x] Agents, skills, règles permanentes et ADR créés (`0001`, `0002`, `0003`)
- [x] `config/geometry/_modele.yaml`, `config/ergonomie.yaml` et `config/perimetre_corpus.yaml` créés
- [x] `.gitignore` créé (`corpus/pdfs/`, `corpus/raw/local/`, `.venv/`), avant toute collecte
- [x] `corpus/catalogue.csv` et `corpus/sources_ecartees.csv` créés avec leurs en-têtes
- [ ] `kilo config check` et `kilo agent list` validés par l'utilisateur

## 2. Géométrie et ergonomie
- [ ] Géométries 8×4, 6×5 et 8×5 décrites dans `config/geometry/`
- [ ] `config/ergonomie.yaml` rempli
- [ ] Script de contrôle et schéma visuel de chaque géométrie

Fini quand : aucun `null` requis ne reste et l'utilisateur reconnaît son clavier sur le schéma.

## 3. Mini-chaîne, veille et convertisseurs de formats
Peut commencer sans attendre le jalon 2.
- [x] Commandes Python et tests documentées dans `AGENTS.md` (bibliothèque standard par défaut ; `.venv/` à initialiser)
- [x] Scripts d'empreinte, de contrôle et premiers convertisseurs testés (`dcmlab_tsv+mscx`, `kern`, `musicxml_mxl`)
- [x] Premier lot converti sans erreur (121 pièces : Frescobaldi, Scarlatti, Couperin)
- [ ] Étiqueter les notes de grâce en `ornement = note_de_grace` (ADR 0003) et documenter/corriger les limites restantes (reprises, opérations de portées `* ^ / * v`, développement des ornements)
- [ ] Veille des formats manquants par `corpus_formats` dans `corpus/veille_formats.csv` (priorité P1 puis P2)
- [x] Convertisseur `lilypond` validé (4 tests dédiés, pièces réelles Froberger, Rameau, Parthenia, Royer) et collecte ouverte ([ADR 0004](docs/adr/0004-validation-lilypond.md))
- [ ] Mettre à jour la docstring obsolète de `src/lilypond_notes.py` (limites et fonctionnalités prises en charge)
- [ ] Nouveaux convertisseurs déterministes et testés dans `src/`, dans l'ordre d'intérêt du corpus :
  1. `mscx` (MuseScore `.mscx`/`.mscz`) et `mei`
  2. `abc` (si la veille montre des pièces cibles réelles)
  3. `midi` (uniquement après décision explicite)
- [ ] Premières statistiques : fréquences, simultanéités, notes tenues, enchaînements
- [ ] Après le jalon 2 : premier score d'une baseline

Fini quand : une seule commande reproduit les résultats depuis les originaux.

## 4. Calibration sur le prototype
- [ ] Courts tests de frappe : répétition, enchaînements, écarts, trilles
- [ ] Pénalités ajustées sur les mesures

## 5. Corpus étendu et analyse
- [ ] Extension du corpus par école et par format (P1 italiens manquants, puis P2 français et virginalistes anglais), avec suivi du risque de biais d'édition (`edition_type = inconnu` par défaut)
- [ ] Lot LilyPond collecté en une passe par `corpus` : Froberger Suite VII (4 mouvements, 4 entrées même `raw_path`), Rameau *Les Sauvages* et *Les Tendres Plaintes* (sans *Le Tambourin*, déjà en PDMX), Parthenia (Bull, Gibbons, Byrd), Royer *Premier Livre* (14 pièces, `score.ily` + `global.ily`) ; réserves notées pour Parthenia et Royer, pistes IMSLP Mayone et Gibbons *In Nomine* signalées bloquées à part
- [ ] Corpus équilibré, avec pondération par compositeur et groupe de validation isolé
- [ ] Intérêt de la permutation à l'armure tranché
- [ ] Répartition des mains et intérêt des doublons mesurés

## 6. Dispositions et évaluation
- [ ] Baselines : clavier standard, Janko, Wicki-Hayden, essais custom de l'utilisateur
- [ ] Candidates : mains à l'octave, mains indépendantes, intermédiaires
- [ ] Coût de la régularité et coût du sous-ensemble 4/5 octaves chiffrés
- [ ] Finalistes contrôlées sur le groupe de validation, puis essayées sur le prototype

Fini quand : une disposition est choisie, avec ses compromis documentés.

## 7. Export neutre (hors v1)
- [ ] Export JSON/YAML vers le dépôt du keymap

## Contrainte structurante : 4 octaves ⊂ 5 octaves
Sur le 8×4, 13 doublons en 4 octaves occupent les 62 touches hors c1/c8. Cela **entre en conflit** avec un sous-ensemble exact de la version 5 octaves (61 notes pour 62 touches), sauf si les 12 notes ajoutées vont sur c1/c8 ou sur une 5e ligne (8×5). Détails : [ADR 0002](docs/adr/0002-etendue-et-doublons.md).

## Risques
| Risque | Réponse |
|---|---|
| Peu de sources structurées pour certains compositeurs (Valente, Pasquini) | Le constater tôt, pondérer et signaler les manques |
| Un gros recueil domine les statistiques | Pondération par compositeur et par école |
| Rythme écrit trompeur (préludes non mesurés, jeu libre) | Étiquette `rythme`, exclusion des statistiques de vitesse |
| Pénalités arbitraires | Calibration et analyse de sensibilité |
