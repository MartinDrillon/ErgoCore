# ADR 0002 - Quatre octaves incluses dans cinq octaves

- Statut : contrainte acceptée, solution à choisir après mesure
- Date : 2026-12-22

## Contexte
- Version 4 octaves : do1-do5, MIDI 36-84, 49 notes.
- Version 5 octaves : fa0-fa5, MIDI 29-89, 61 notes, soit 7 graves et 5 aiguës de plus.

Pour ne rien réapprendre, la version 4 octaves doit être un **sous-ensemble exact** de la version 5 octaves : chaque touche déjà apprise garde sa note, doublons compris.

## Conflit
Touches disponibles pour les deux mains, avant de réserver les commandes :

| Géométrie | Total | Sans c1 ni c8 |
|---|---|---|
| 8 × 4 + 7 pouces | 78 | 62 |
| 8 × 5 + 7 pouces | 94 | 74 |
| 6 × 5 + 7 pouces | 74 | à définir |

Avec 13 doublons, la version 4 octaves occupe les 62 touches accessibles du 8 × 4. Il n'y reste **aucune place** pour les 12 notes supplémentaires. Inversement, 61 notes sur 62 touches ne laissent qu'un seul doublon.

## Décision
Les 13 doublons ne sont compatibles avec le sous-ensemble exact que si les 12 notes supplémentaires vont :

1. sur les colonnes extérieures c1/c8 : 74 touches sur 78, donc 4 au plus pour les commandes ;
2. ou sur une 5e ligne (8 × 5) : 74 touches, soit exactement la capacité sans c1 ni c8. Les commandes iraient alors sur c1/c8.

Sinon, il faut réduire le nombre de doublons. L'analyse comparera ces trois options et chiffrera le coût du sous-ensemble exact.

## Alternative écartée par défaut
Transformer des doublons de la version 4 octaves en notes nouvelles dans la version 5 octaves : une touche apprise changerait de note.
