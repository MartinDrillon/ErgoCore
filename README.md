# ErgoCore

Peut-on optimiser la position des notes sur un clavier musical comme le BÉPO optimise celle des lettres ?

ErgoCore cherche une disposition de notes ergonomique, logique et facile à apprendre pour jouer du clavecin sur un clavier split, sans déplacer les mains. La recherche s'appuie sur l'analyse d'un corpus de musique ancienne : Frescobaldi, Froberger, Valente, Couperin, Rameau, Scarlatti et d'autres.

## Démarche
1. Décrire le clavier et les règles d'ergonomie.
2. Réunir des partitions numériques structurées, avec leur source.
3. Les convertir par des scripts reproductibles.
4. Mesurer les notes simultanées, tenues et enchaînées.
5. Proposer des dispositions et les comparer au clavier standard, à Janko et à Wicki-Hayden.

## Où trouver quoi
| Emplacement | Contenu |
|---|---|
| `ROADMAP.md` | étapes, avancement et risques |
| `config/` | claviers, règles d'ergonomie, dispositions |
| `corpus/` | catalogue, originaux et données converties |
| `src/`, `tests/` | scripts et vérifications |
| `reports/` | résultats, organisés par génération de disposition (voir `docs/organisation-reports.md`) |
| `docs/adr/` | décisions importantes et leurs raisons |
| `docs/references-externes.md` | dépôts externes (firmware) et commits de référence |

Certains dossiers n'apparaissent qu'au fil des étapes.

## Agents Kilo
- `harness_master` : organisation du projet et règles des agents
- `analyste` : scripts, analyses et dispositions (vérifications ponctuelles seulement)
- `corpus` : recherche internet, collecte des partitions et responsable unique du catalogue
- `corpus_formats` : veille internet des formats et sources disponibles (sans téléchargement de lots)
