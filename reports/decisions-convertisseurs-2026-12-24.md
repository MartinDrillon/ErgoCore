# Décisions et validations — convertisseurs et lot du 2026-12-24

## 1. Nouveau format MuseScore (`mscx` / `.mscz`)

- `src/mscx_notes.py` écrit (bibliothèque standard uniquement) et branché dans `src/convert.py` (`python3 src/convert.py mscx --input ... --out ... --piece-id ...`).
- Sous-ensemble pris en charge : `.mscx` et `.mscz` (zip), portées multiples, voix multiples, accords, durées `durationType` avec points, mesures entières, tuplets, armures `KeySig`, changements de mètre `TimeSig`, décalages `<location>`, orthographe par `tpc`, notes de grâce (`graceNotes`, `acciaccatura`, `appoggiatura`), liaisons simples ou `Spanner type="Tie"`.
- Validation sur données réelles : 56 paires `.mscx` / `.notes.tsv` DCMLab locales comparées à la conversion `dcmlab` ; **55 conversions identiques** (notes, durées, orthographe, portées, voix, ornements). Écart unique : `06_sixieme_prelude`, dû à une incohérence de colonne `tied` côté table DCMLab.
- Corrections associées :
  - `as_fraction` ramène les décimaux flottants à la fraction musicale exacte (`0.3333…` → `1/3`) ;
  - `dcmlab_notes.py` fusionne les chaînes de liaisons à 3 notes et plus (`tied = 1`, `0`, `-1`).
- Limites connues : reprises non dépliées, ornements écrits comme symboles non développés, numérotation des mesures séquentielle à partir de 1 (levées non numérotées 0 pour l'instant).

## 2. Extension du convertisseur LilyPond

Corrections et ajouts dans `src/lilypond_notes.py` :
- chaînes Scheme `#"..."` dans les blocs `#(...)` (ex. `#":|.|:"`) sans avaler la suite du fichier ;
- portées encodées par `PianoStaff`/`ChoirStaff` avec contextes `Voice` imbriqués ;
- résolution récursive des `\include` locaux, y compris en recherchant dans les dossiers ancêtres (miroir `allengarvin/typeset`) ;
- durées `\breve*N`, `\longa*N`, accords `<...>\longa*1/2` ;
- incipits ignorés (ils ne sont pas comptés comme notes) ;
- changements de mètre avec numérotation conservée des mesures ;
- correction de propagation du mètre entre voix simultanées.

Tests : 45 tests passent dans `tests/`.

## 3. Pièces ajoutées au catalogue (lot LilyPond)

| id | compositeur | priorité | format | notes | statut |
| --- | --- | --- | --- | --- | --- |
| `mayone_recercar_quarto_tono` | Ascanio Mayone | P1 | lilypond | 713 notes, MIDI 38-79, 0 hors 4 octaves | controle |
| `gibbons_in_nomine` | Orlando Gibbons | P2 | lilypond | 852 notes, MIDI 38-81, 0 hors 4 octaves | controle |

Source : miroir GitHub `allengarvin/typeset`, licence CC BY-NC 4.0 (Allen Garvin / Hawthorne Early Music), arborescence complète des `\include` archivée, manifeste vérifié (796 fichiers, 0 anomalie).

### Décisions d'analyse
- **Mayone** : titre retenu `Recercar del quarto tono` (en-tête source), graphie *Recercare* signalée en notes ; recueil *Secondo libro di diversi capricci per sonare* (Naples, 1609) ; époque laissée `inconnu` (style source déclaré Renaissance, mais valeurs d'époque du catalogue limitées à baroque/inconnu) ; `clavier_source=clavier_indetermine` (en-tête « Keyboard intabulation ») ; seules les variables clavier sont converties, pas les 4 voix vocales.
- **Gibbons** : date `inconnu` avec mention « c. 1620, date non exacte » ; `clavier_source=epinette_virginal` par convention du recueil *The Cosyn Virginal Book* ; forme `inconnu` ; changements de mètre cachés 6/2 (mesure 34) puis 4/2 (mesure 35) documentés.
- **Réserve Gibbons** : les ornements `\shake` / `\slash` (macros Scheme de trille) sont ignorés par le convertisseur et ne sont pas inventés ; réserve inscrite dans les notes du catalogue. Aucun paramètre n'est réglé sur ces pièces.

## 4. Mises à jour de configuration

`config/perimetre_corpus.yaml` (avec confirmation utilisateur) :
- `mscx` déplacé dans `formats.prioritaires` (`collectable_maintenant`) avec section `collecte_mscx` (sous-ensemble, limites, conventions) ;
- `collecte_lilypond` actée pour la résolution des `\include` locaux et la réserve sur les macros Scheme d'ornement ;
- `mei` reste seul dans `apres_convertisseur`.

## 5. Points à reprendre

- `corpus/sources_ecartees.csv` : une ligne de résolution du 2026-12-24 utilise `raison=resolu`, valeur non prévue par la skill (`id` d'exclusion, `pdf_seul`, `acces_bloque`, `format_illisible`) ; à normaliser par `corpus` ou à documenter dans le harnais.
- `harness_master` : mettre à jour `docs/adr/0004-validation-lilypond.md` (nouveautés et limites), créer/mettre à jour l'ADR du convertisseur MuseScore et les skills `corpus-piece` / `veille-formats` pour refléter `mscx` collectable et la convention d'archivage des `\include`.
- `musescore.com` et `imslp.org` renvoient HTTP 403 depuis l'environnement : ne pas contourner ; tracer en `acces_bloque`. Tentative `corpus` du 2026-12-24 sur la page Pasquini 13183483 : HTTP 403 également ; aucune requête supplémentaire vers le domaine, ligne `acces_bloque` ajoutée dans `corpus/sources_ecartees.csv` pour les scores P1/P2 (Pasquini, Storace, Merula, d'Anglebert, Bull, Farnaby, Gibbons). Aucune pièce `mscx` MuseScore collectée ; le convertisseur reste validé sur les paires DCMLab locales.
- Suite à venir : sources alternatives P1/P2 et compositeurs P3 (veille en cours), puis collecte par priorité.

## 6. Lots P3 collectés (2026-12-24)

Après la veille P3 et les lots P1/P2 accessibles (Mayone, Gibbons ; MuseScore/IMSLP bloqués 403), les lots P3 collectables ont été archivés, convertis et validés :

- **Lot P3-A** : Händel DCMLab `handel_keyboard` (6 pièces), Händel Mutopia Aylesford (20), Buxtehude BuxWV 225 (1), CPE Bach H.220 et H.288 (2), Galuppi Sonata n°5 (3 mouvements), Galuppi Sonata Illy 28 `mbollmann` (3 mouvements), Paradisi Toccata P 893.06 (1).
- **Lot P3-B1** : Bach WTC I open-scores (38 mouvements valides sur 19 tons présents dans le dépôt ; BWV 865–869 absents de la source) et Inventions/Sinfonias BWV 772–801 (31 pièces, variante 772a incluse). Portées `ossia` ignorées.
- **Lot P3-B2** : Bach Partitas BWV 825–830 (41 mouvements) et Goldberg-Variationen BWV 988 (31 pièces réelles : aria + 30 variations ; gabarit vide 0N non collecté).
- **Lot P3-C** : Bach DCMLab `bach_en_fr_suites` (89 mouvements : 48 English Suites + 41 French Suites, format `dcmlab_tsv+mscx`, licence CC BY-NC-SA 4.0, DOI 10.5281/zenodo.14996489).

Corrections de convertisseur issues de ces lots (toutes testées, **52 tests** au total) :
- langue de noms de notes : `nederlands` par défaut LilyPond et `deutsch` ajoutés, détection des armures (`es\major` → -3, `bes\major` → -2) ;
- articulations collées aux notes (`-.`, doigtés) et commandes `\<`, `\>`, `\!` correctement tokenisées (plus de notes perdues ni de dérive d'octaves) ;
- `PianoStaff`/`ChoirStaff` avec `\new Voice` comme portées, `\score` affecté à une variable (mouvements isolés ou `--movement`), `\footnote`/`\markup` ignorés dans la musique ;
- durées `\breve*N`/`\longa*N`, accords `<...>\longa*1/2`, incipits ignorés, portées `ossia` ignorées ;
- `\repeat unfold` restaure l'état relatif à chaque répétition comme LilyPond ;
- `\relative { ... }` sans hauteur de référence (première note en absolu puis relatif, vérifié contre LilyPond) ;
- dans `\repeat volta` avec `\alternative`, l'état relatif des alternatives suit l'ordre du texte comme LilyPond (Goldberg Var. 16 revenue à MIDI 38-84, Var. 2 à 38-84) ;
- les CSV vides (0 note) sont refusés par `src/validate_processed.py` et `src/convert.py lilypond`.

État du corpus à la fin des trois périmètres :
- 437 lignes au catalogue, aucun identifiant en double ; 2075 fichiers bruts vérifiés au manifeste (0 anomalie) ;
- limites musicales documentées dans `notes` : ornements symboliques non développés, reprises non dépliées pour DCMLab, doigtés ignorés, éditions modernes `edition_type=inconnu` ;
- trous restants : P1 (Pasquini, Rossi hors MIDI, Storace, Merula), P2 (Louis Couperin, d'Anglebert, Tomkins) bloqués sur `musescore.com`/`imslp.org` (403) ; P3 sans source structurée accessible (Böhm, Kuhnau, Cabezón, Cabanilles, Soler, Zipoli) ; Sweelinck/Pachelbel en attente de décision pédalier (`a_evaluer`).
- Une passe d'exploration ciblée **hors GitHub** (multilingue, archives, sites personnels, friction conservée) a été menée par `corpus` ; résultats et suites dans `reports/exploration-hors-github-2026-12-24.md`. Aucune source structurée complète nouvelle n'a été confirmée pour les P1/P2 manquants ; pistes bloquées/manuelles et sources écartées tracées. Le harnais doit être adapté pour corriger le biais GitHub (prompt de passation `harness_master`).
