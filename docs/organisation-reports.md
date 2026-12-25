# Organisation des rapports

## Règle

**Une génération de disposition = un dossier dédié dans `reports/`.**

À chaque nouvelle disposition produite par une optimisation ou une adaptation,
créer :

```text
reports/<AAAA-MM-JJ>_<nom>/
  disposition/
    <nom>.json          # disposition complète (source)
    <nom>.keymap.txt    # bloc keymap firmware prêt à copier-coller
    <nom>.html          # schéma visuel de la disposition
  resultats/
    ...                 # évaluations JSON/CSV, sensibilité, rapport éventuel
```

Règles associées :

- ne jamais écraser une génération précédente : nouvelle date ou nouveau nom = nouveau dossier ;
- un fichier de disposition (JSON, HTML, keymap) n'est jamais écrit hors de son dossier de génération ;
- les résultats d'une génération restent dans le sous-dossier `resultats/` de cette génération ;
- les études transverses (comparaisons entre dispositions, géométrie, formats, décisions) vont dans `reports/etudes/` ;
- les schémas génériques et outils non liés à une génération vont dans `reports/outils/` ;
- les anciens fichiers conservés pour l'historique vont dans `reports/archives/`, jamais de suppression sans décision ;
- `reports/README.md` tient l'index des dossiers et des générations ;
- les scripts écrivent dans le dossier de génération courant ; aucun résultat ni keymap n'est laissé à la racine de `reports/`.

## Rôle du dossier de génération

Le dossier de génération est l'unité d'archive d'une tentative : il permet de
retrouver ensemble la disposition testée, son schéma, son keymap firmware et
les chiffres qui l'ont évaluée.
