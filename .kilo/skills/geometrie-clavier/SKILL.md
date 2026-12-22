---
name: geometrie-clavier
description: Lecture, création et contrôle des géométries de clavier et des règles ergonomiques d'ErgoCore. Utiliser quand il faut remplir ou valider un fichier config/geometry/*.yaml ou config/ergonomie.yaml, calculer la position des touches ou coder un coût de déplacement. Ne pas utiliser pour la collecte de partitions ou le catalogue du corpus.
---

# Géométries et règles ergonomiques

Référence : `config/geometry/_modele.yaml` (à copier, jamais à remplir) et `config/ergonomie.yaml`.

## Calculer les positions
Repère d'une main : x augmente avec le numéro de colonne (vers l'extérieur), y augmente en s'éloignant du poignet. Une main symétrique s'obtient par miroir de x ; cela ne dit rien de la disposition des notes.

- **Sans `anchor`** : la position vient de l'ancre générale.
  - `x = x_ancre + (colonne - colonne_ancre) * pas_mm`
  - `y = y_ancre + (ligne - ligne_ancre) * pas_mm + decalage(colonne) - decalage(colonne_ancre)`
- **Avec `anchor`** : `position = position(anchor) + position_mm`. L'ancre peut être une autre touche ancrée, sans boucle.

## Calculer l'effort
Ne confonds pas les deux composantes :

- `effort` d'une touche : accessibilité absolue depuis la position de repos.
- Déplacement : distance entre la touche précédente et la suivante **du même doigt**. Passer de la ligne -1 à la ligne 2 coûte plus que de 0 à 1.

`cout = (poids_effort * effort + poids_deplacement * (distance_mm / pas_mm) ^ exposant) / agilite`

L'agilité vaut 1.0 pour la référence ; un doigt moins agile a une valeur plus petite, donc un coût plus élevé. Après une pause d'au moins `retour_repos_s`, le doigt repart de sa touche de repos.

## Contrôler un fichier
- [ ] Nombres décimaux avec un point : `[0, -19.5]`. Avec une virgule, YAML lit trois nombres.
- [ ] Identifiants uniques ; ceux des touches de grille correspondent à leur colonne et à leur ligne.
- [ ] Toute touche de pouce a `anchor` et `position_mm` ; toutes les ancres existent, sans boucle.
- [ ] Deux touches ne se chevauchent pas : écart de `pas_mm` environ au minimum.
- [ ] Chaque doigt a exactement une touche de repos.
- [ ] `agilite` strictement positive ; `effort` de 1 à 10.
- [ ] Les paires de `deux_touches_un_doigt` existent et appartiennent au même doigt.
- [ ] Les `null` restants sont listés à l'utilisateur, jamais remplacés par une valeur inventée.
