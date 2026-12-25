# Décisions analyste — lot LilyPond du 2026-12-24

Réponse aux ambiguïtés remontées par l'agent `corpus` après la collecte Froberger / Rameau / Parthenia / Royer.

## 1. Décisions sur les ambiguïtés de catalogue

| Sujet | Décision | Justification |
| --- | --- | --- |
| Parthenia, `epoque` | laisser `inconnu` | 1612/13 est à la charnière Renaissance / début baroque ; le dépôt n'utilise que `baroque` ou `inconnu`. L'époque n'entre dans aucune statistique actuelle ; on ne tranche pas un label non documenté dans `config/`. |
| `gibbons_fantazia_of_foure_parts`, `rythme` | confirmer `non_mesure` | aucune commande `\time` ; les longueurs de mesures sont fixées par les commandes `\meas` (variables). Ce n'est ni un prélude libre ni une métrique fixe ; la pièce reste hors des statistiques de vitesse. |
| Parthenia, `clavier_source` | confirmer `epinette_virginal` | Parthenia est le recueil de virginal ; les en-têtes ne déclarent pas d'instrument, mais l'étiquette `epinette_virginal` est établie pour ce recueil (« recueil Parthenia pour virginal »). |
| Rameau, `forme` (Les Sauvages, Les Tendres Plaintes) | laisser `inconnu` | les en-têtes Mutopia ne déclarent pas la forme ; on ne l'invente pas. Des valeurs `rondeau` seraient plausibles musicalement mais non sourcées. |
| Rameau, `edition_type` | confirmer `inconnu` | transcription bénévole Mutopia d'après Durand 1895, fidélité non vérifiée. |
| Parthenia Byrd/Gibbons, sorties `processed` | utilisables après correction du convertisseur, sous réserve de numérotation des mesures | voir §2 ; validation `validate_processed.py` désormais sans erreur. La colonne `mesure` reste approximative près des changements internes de `\global` / commandes `\meas` ; ne pas l'utiliser comme numérotation exacte de mesure. |
| Royer, reprises/alternatives | maintien de la réserve | les reprises sont portées par `global.ily` (`\alternatives`) sans être dépliées dans `score.ily` ; les sorties sont valides comme musique écrite une fois, pas comme durée d'exécution avec reprises. |

## 2. Corrections apportées au convertisseur LilyPond (`src/lilypond_notes.py`)

Les anomalies Parthenia ne venaient pas de la source mais du convertisseur :

1. **Syntaxe ancienne (LilyPond 2.10)** : les jetons de note avec doigté ou trémolo accolés (`c-1`, `e4.-2`, `a4:16`, `g''4-3-5`, `fa4-`, etc.) étaient rejetés, ce qui supprimait des notes, cassait le calcul relatif des octaves et produisait des MIDI négatifs. Le certificat de jeton accepte désormais ces marqueurs sans modifier la hauteur ni la durée écrite (`:16` est traité comme marqueur de trémolo, la durée reste celle d'avant les deux-points).
2. **`\repeat volta … \alternative`** : le corps répété était soit non déplié, soit rejoué en enchaînant les hauteurs relatives de la fin du bloc (dérive d'octave). Le convertisseur déplie maintenant les reprises et alternatives, en réinitialisant le contexte relatif au début de chaque passage tout en faisant avancer le temps.

Deux tests de régression ont été ajoutés dans `tests/test_converters.py` :
- `test_lilypond_fingerings_and_tremolo_markers` ;
- `test_lilypond_repeat_volta_alternatives`.

Les 20 tests de `test_converters.py` passent.

## 3. Sorties `corpus/processed/` régénérées et contrôlées

Les 27 pièces du lot ont été reconverties avec le convertisseur corrigé. `src/validate_processed.py` ne signale plus aucune erreur sur les 27 fichiers. Changements notables pour Parthenia :

| Pièce | Avant | Après |
| --- | --- | --- |
| `gibbons_queenes_command` | 576 notes, MIDI -13 à 81, 23 erreurs | 675 notes, MIDI 36-81, 0 erreur |
| `byrd_pavana` | 100 notes, MIDI 33-79, 4 notes hors 4 oct. | 294 notes, MIDI 40-76, 0 hors 4 oct. |
| `byrd_galiardo` | 164 notes, MIDI 49-76 | 436 notes, MIDI 40-79 |
| `byrd_galiardo_secundo` | 373 notes, MIDI -8 à 77, 4 erreurs | 892 notes, MIDI 40-79, 0 erreur |
| `byrd_preludium` | 178 notes, MIDI 43-77 | inchangé |
| `bull_preludium_no_9` | 344 notes, MIDI 43-81 | inchangé |
| `gibbons_fantazia_of_foure_parts` | 1585 notes, MIDI 33-81, 1 hors 4 oct. | inchangé |

Réserves restantes :
- Parthenia Byrd/Gibbons : numérotation des mesures après `\meas` / changements internes de `\global` encore approximative ; sorties régénérables sans nouveau téléchargement après amélioration dédiée.
- Royer : reprises/alternatives de `global.ily` non dépliées dans `score.ily` ; réserve maintenue.
- Froberger, Rameau, Bull : aucune réserve de conversion supplémentaire ; notes hors 4 octaves signalées dans les `notes` du catalogue sans transposition.

## 4. Mise à jour à faire par `corpus`

Les notes de catalogue de quatre pièces Parthenia décrivent l'ancienne sortie invalide/`incomplète` et doivent être remplacées :
- `gibbons_queenes_command` ;
- `byrd_pavana` ;
- `byrd_galiardo` ;
- `byrd_galiardo_secundo`.

Conserver la phrase de réserve demandée sur la numérotation des mesures pour les Byrd et Gibbons, ainsi que la provenance, l'instrument et la mention des includes indisponibles.

## 5. Documentation

`docs/adr/0004-validation-lilypond.md` liste encore comme non pris en charge la syntaxe ancienne et ne mentionne pas `\repeat volta` / `\alternative`. Une mise à jour par `harness_master` est souhaitable ; le sous-ensemble `config/perimetre_corpus.yaml` reste valable (les réserves Parthenia/Royer inchangées, le reste compatible).
