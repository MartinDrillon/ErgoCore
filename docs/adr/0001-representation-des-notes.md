# ADR 0001 - Représentation interne des notes

- Statut : accepté pour la mini-chaîne, à réviser après 20 à 30 pièces
- Date : 2026-12-22

## Contexte
L'analyse doit connaître les notes simultanées, tenues et enchaînées. Un numéro MIDI seul confond ré♯ et mi♭, ce qui empêche d'étudier la permutation à l'armure.

## Décision
Chaque pièce convertie est un fichier CSV dans `corpus/processed/`, avec une ligne par note jouée :

| Champ | Contenu |
|---|---|
| `piece_id` | identifiant du catalogue |
| `mesure` | numéro de mesure, vide si non mesuré |
| `debut`, `duree` | en noires, sous forme de fraction exacte (`3/2`) |
| `midi` | hauteur, do central = do3 français = C4 = 60 |
| `orthographe` | nom écrit, notation scientifique (`Bb3`) |
| `armure` | nombre d'altérations à la clef, négatif pour les bémols |
| `portee`, `voix` | telles que données par la source |
| `main` | `G`, `D` ou `inconnue` |
| `main_origine` | `source` ou `estimee` |
| `ornement` | `non`, `note_principale`, `note_de_grace` ou `developpe` |

- Les notes liées sont fusionnées en une seule note tenue.
- Les ornements sont développés par un script à règles documentées. On peut les exclure pour mesurer leur influence. Tant que ces règles ne sont pas écrites, les notes de grâce sont étiquetées `note_de_grace` avec `duree = 0` et exclues par défaut des statistiques de durée et de vitesse (voir [ADR 0003](0003-politique-des-formats.md)).
- Une note hors ambitus est conservée et signalée, jamais transposée.
- La permutation à l'armure est calculée à l'analyse, jamais écrite dans ces fichiers. Trois cas sont comparés : aucune permutation, armure écrite, tonalité réelle.

## Alternatives rejetées
- **MIDI seul** : perd l'orthographe, l'armure et souvent les voix.
- **MusicXML comme format d'analyse** : complet, mais trop difficile à relire et à contrôler.
