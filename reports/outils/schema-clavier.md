# Schéma interactif du clavier

Le script `src/schema_clavier.py` lit une géométrie de `config/geometry/` et produit
une page HTML autonome, sans dépendance externe. Le schéma affiche les deux moitiés
du clavier split, l'enveloppe indicative de chaque moitié et les touches à l'échelle
en millimètres.

## Ouvrir le schéma

```bash
python3 src/schema_clavier.py config/geometry/_modele.yaml
# écrit par défaut reports/outils/schema-clavier.html
```

Ouvrir ensuite `reports/outils/schema-clavier.html` dans un navigateur. La commande a déjà
été lancée : le fichier existe dans `reports/outils/`.

## Vérifier les positions

- Les touches sont disposées à partir du seul fichier de géométrie (pas de position
  codée en dur dans le script).
- Cliquer une touche affiche son identifiant, sa main, son doigt, sa position dans le
  modèle et son effort. Le bouton « Efforts » affiche la valeur d'effort sur les touches.
- Cliquer une touche de pouce affiche la distance exacte aux six autres touches de
  pouce de la même main, calculée depuis le modèle.
- Le bouton « Mesurer (mm) » permet de cliquer deux touches et d'afficher leur
  distance. Entre deux touches d'une même main, la distance est celle du modèle.
  Entre deux mains, elle dépend de l'espace central d'affichage.
- Le bouton « Paires à un doigt » montre les paires déduites par `deux_touches_un_doigt`.

### Espace entre les deux moitiés

Le fichier de géométrie ne décrit qu'une main. Pour l'affichage, l'autre main est
obtenue par miroir et les deux moitiés sont séparées par un espace central purement
visuel, par défaut égal à deux pas (39 mm), pour que les deux enveloppes restent
distinctes. On peut le changer sans toucher au modèle :

```bash
python3 src/schema_clavier.py config/geometry/_modele.yaml \
    --espace-central-mm 40
```

Cet espace ne modifie aucune distance du modèle ni aucun calcul ergonomique.

## Modifier le contenu des touches

1. Cliquer une touche dans le schéma.
2. Saisir son contenu dans « Contenu de la touche » (texte libre : note, rôle,
   commande, silence…). La couleur du doigt sert de couleur par défaut ; une couleur
   personnalisée et un commentaire sont possibles.
3. Les modifications restent dans l'onglet ouvert. Utiliser « Exporter JSON » pour
   conserver une copie.

Le bouton « Importer JSON » recharge une copie exportée dans le même navigateur.

## Copies dédiées aux dispositions testées

Chaque essai est un fichier JSON (ou YAML pour les scripts) déposé dans le dossier
`disposition/` de sa génération, par exemple `reports/<AAAA-MM-JJ>_<nom>/disposition/`.
Un modèle vide est fourni : `reports/outils/_modele.json`.

Pour un essai testé, exporter le JSON depuis le navigateur, puis éventuellement
regénérer une page dédiée (par défaut à côté du JSON) :

```bash
python3 src/schema_clavier.py config/geometry/_modele.yaml \
    --disposition reports/2026-12-25_essai/disposition/essai_01.json
# -> reports/2026-12-25_essai/disposition/essai_01.html
```

Le champ `statut` de la disposition permet de noter par exemple `testé le 24/12` ou
`à retester` ; il apparaît en badge en haut de la page.

### Format d'une disposition

```json
{
  "nom": "essai_01",
  "description": "Première proposition",
  "statut": "teste",
  "touches": {
    "droite": {
      "c3_l0": { "contenu": "Do4", "couleur": "#cfe3ff", "commentaire": "repos" }
    },
    "gauche": {
      "c3_l0": "Do3"
    }
  }
}
```

- `touches` peut contenir deux blocs `droite` et `gauche`, car une même touche
  physique peut porter un rôle différent selon la main.
- Un raccourci plat, par exemple `"touches": {"c3_l0": "Do3"}`, applique le même
  contenu aux deux mains ; il sert surtout à tester un remplissage rapide.
- Champs acceptés pour une touche : `contenu` (texte), `couleur` (`#rgb` ou
  `#rrggbb`), `commentaire` (texte).
- Un identifiant de touche inconnu, une couleur invalide ou un champ inconnu
  arrêtent la lecture avec un message clair.

## Hypothèses et limites

- **Main décrite :** le modèle décrit la main droite ; la main gauche est son miroir
  physique lorsque `symetrique: true`. Le fichier reste actuellement
  `config/geometry/_modele.yaml` ; le renommer en géométrie nommée (par exemple
  `v2_8x4.yaml`) relève de `config/` et demande confirmation.
- **Enveloppe :** c'est l'enveloppe convexe des touches élargies d'une marge
  d'affichage. Elle donne l'allure générale de chaque moitié, pas le contour exact du
  boîtier.
- **Positions non déplaçables dans le navigateur :** pour corriger une distance ou
  une position de pouce, modifier le fichier de géométrie puis relancer la commande.
  Le schéma sert à repérer l'erreur et à mesurer.
- **Import navigateur :** JSON uniquement ; la ligne de commande accepte JSON et
  YAML.
- **Valeurs inconnues :** un `pas_mm` ou une position nulle arrête la génération avec
  un message ; un `effort` nul s'affiche `?`.
- **Touches de pouce actuelles :** les sept touches sont espacées horizontalement de
  19,5 mm dans le modèle fourni, avec de petits décalages verticaux. Les distances
  entre voisines vont d'environ 19,5 à 19,9 mm ; le schéma et le panneau du pouce
  permettent de les contrôler visuellement.
