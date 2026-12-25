# Références externes et dépôts voisins

## Principe

Un autre dépôt reste la **source de vérité** de son propre contenu. On ne le copie
pas dans ErgoCore : on référence son URL, le chemin exact des fichiers utiles et
le commit épinglé. Une copie locale ne sert qu'au développement ou à la
reproduction hors ligne ; elle est alors un clone voisin ou un sous-module
documenté, jamais une copie manuelle non tracée.

## Dépôts utilisés

### MetaClavicore (firmware du clavier)

- Dépôt parent : `https://github.com/MartinDrillon/meta-clavicore.git`
- Commit parent de référence : `eaed067`
- Sous-dépôt `clavicore/` : `https://github.com/MartinDrillon/CLAVICORE.git`
- Commit `clavicore` de référence : `cf5960f`
- Fichiers utiles :
  - `clavicore/firmware/clavier/src/keymap.c` : keymap actif, bloc `[13]` à `[71]` ;
  - `clavicore/firmware/clavier/src/keycode.h` : liste des keycodes `n_*` (convention `do4 = MIDI 60`).
- Clone local de travail : `/home/martin/MetaClavicore` (hors dépôt ErgoCore).

Règle de mise à jour : quand le format du keymap ou les keycodes changent,
vérifier le nouveau commit, mettre à jour le pin ci-dessus et l'export
`src/dispositions.py keymap-firmware`. Ne jamais modifier `keymap.c` depuis un
script ErgoCore : l'export produit seulement un bloc `.keymap.txt` à copier-coller.

## Vérifier le pin

```bash
git -C /home/martin/MetaClavicore rev-parse --short HEAD
git -C /home/martin/MetaClavicore/clavicore rev-parse --short HEAD
```

Si le résultat diffère du pin, noter le nouveau commit, relire les fichiers
utiles et mettre à jour cette page avant de régénérer un keymap.
