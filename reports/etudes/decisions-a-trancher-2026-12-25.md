# Pièces « à trancher » du catalogue — décisions du 25 décembre 2026

- Date de la passe : 25 décembre 2026
- Objet : les **14 lignes** de `corpus/catalogue.csv` portant `statut = a_trancher`
- Décision transmise à l'agent `corpus` pour consignation dans `corpus/catalogue.csv`
- Aucune partition brute modifiée ; aucune note transcrite ou corrigée à la main

## 1. Résultat en un coup d'œil

| Décision | Nombre | Effet sur les analyses |
|---|---:|---|
| Admises (passage à `controle`) | **2** | entrent dans les statistiques |
| Écartées après décision (restent `a_trancher`) | **9** | restent archivées, hors statistiques |
| Déjà décidées avant cette passe (restent `a_trancher`) | **3** | restent archivées, hors statistiques |

Les pièces écartées ne sont pas supprimées : elles restent dans `corpus/raw/` et `corpus/processed/`, et la raison est inscrite dans `notes`. Le statut `a_trancher` reste le canal d'exclusion utilisé par `src/dispositions.py` et `src/optimiser_armure.py` ; le vocabulaire du catalogue n'a pas de statut « écarté ».

## 2. Tableau des 14 décisions

| id | compositeur / pièce | décision | statut cible | motif principal |
|---|---|---|---|---|
| `handel_hwv429_sarabande` | Händel, Sarabande en mi mineur | **admise** | `controle` | identification confirmée : Sarabande (4e mvt) de la Suite HWV 429 |
| `scarlatti_mutopia139_sonata_c` | Scarlatti, Sonata in C major (Mutopia 139) | **admise** | `controle` | sonate complète, 2 portées ; pas de numéro K/L mais source Senff 1880s identifiée |
| `farnaby_lord_zouche_maske` | Farnaby, Lord Zouche's Maske | écartée | `a_trancher` | encodage incomplet : une seule portée, sans basse |
| `couperin_soeur_monique` | Couperin, Sœur Monique | déjà écartée | `a_trancher` | OMR probable, source PDF, format exclu (décision du 25/12) |
| `rameau_l_egyptienne` | Rameau, L'Égyptienne | déjà écartée | `a_trancher` | OMR probable, mesures incohérentes, source PDF (décision du 25/12) |
| `rameau_minuetto` | Rameau, Minuetto | déjà écartée | `a_trancher` | arrangement facile, œuvre originale non établie (décision du 25/12) |
| `frescobaldi_preambulum` | Frescobaldi, Preambulum | écartée | `a_trancher` | œuvre non identifiée : titre générique, aucun recueil ni numéro F |
| `pachelbel_sarabande` | Pachelbel, Sarabande | écartée | `a_trancher` | œuvre et attribution non établies (aucun compositeur dans le XML) |
| `handel_fugueta_3` | Händel, Fugueta nº 3 | écartée | `a_trancher` | identifiée HWV Anh. B 555, mais attribution douteuse (Anhang B) |
| `handel_minuet_1` | Händel, 1. Minuet | écartée | `a_trancher` | œuvre non identifiée ; arrangement facile possible ; 2 parties fusionnées par le convertisseur |
| `handel_minuet_2` | Händel, 2. Minuet | écartée | `a_trancher` | œuvre non identifiée ; arrangement facile possible ; 2 parties fusionnées par le convertisseur |
| `scarlatti_cary703_fol12v` | Scarlatti, Sonate en la majeur (Cary 703, fol. 12v) | écartée | `a_trancher` | identification établie (K. deest), mais attribution contestée (Igoa 2020) |
| `galuppi_sonata_6_andante_t27` | Galuppi, Andante (Sonata VI, T. 27) | écartée | `a_trancher` | doublon confirmé de `galuppi_sonata_5_1_andante` ; transcription d'après enregistrement |
| `galuppi_andante` | Galuppi, Andante | écartée | `a_trancher` | œuvre non référencée ; piste IBG 76 non confirmée |

## 3. Détail des décisions

### Admises

#### `handel_hwv429_sarabande` — Händel, Sarabande en mi mineur

- **Identification confirmée** : Sarabande, 4e mouvement de la *Suite in E minor* HWV 429 (Suite n° 4 du recueil de 1720).
- **Preuves** : RISM (`sources/137229` et `sources/452014086`) décrit HWV 429 en mi mineur avec les cinq mouvements Allegro – Allemande – Courante – **Sarabande 3/4** – Gigue ; la notice PTNA de HWV 429 décrit la même progression harmonique (mi mineur, puis sol majeur, etc.). Le fichier est en mi mineur (1 dièse), 3/4, 32 mesures musicales (+ 2 mesures vides finales dans le XML), 278 notes, MIDI 38–79.
- **HWV 438 écartée** : la Sarabande de HWV 438 utilise l'octave courte avec une note grave de mi aux mesures 1–2, absente ici ; ce n'est donc pas la même œuvre.
- **Décision** : admise, statut `controle` ; `recueil` mis à jour en « Suite in E minor, HWV 429 » (suppression de « identification à confirmer »).
- **Réserves** : édition MuseScore non vérifiée (`edition_type = inconnu`), reprises non dépliées, ornements non développés.

#### `scarlatti_mutopia139_sonata_c` — Scarlatti, Sonata in C major (Mutopia 139)

- **Identification** : sonate en do majeur, 12/8, 47 mesures, 798 notes (dont notes de grâce), MIDI 36–81, deux portées de clavecin sans pédale, source déclarée **Bartholf Senff 1880s**, typeset Bas Wassink, licence Public Domain, notice Mutopia-2013/01/08-139.
- **Référence K/L** : la notice Mutopia indique « Opus : Not known » et « Date of composition : Not known » ; une fiche tierce (Assetto Ritmo) confirme qu'elle ne porte pas de numéro de catalogue. Aucune référence K/L n'est inventée : `reference` reste `inconnu`.
- **Décision** : admise, statut `controle`, avec la mention explicite que la référence K/L n'est pas établie.
- **Réserves** : édition du XIXe siècle non vérifiée sur source ancienne (`edition_type = inconnu`), ornements symboliques `\trill` non développés, notes de grâce intégrées.

### Écartées lors de cette passe

#### `farnaby_lord_zouche_maske` — Farnaby, Lord Zouche's Maske

- Une seule portée, sans basse (16 mesures dans le XML), pièce manifestement incomplète. Même si l'œuvre est bien dans le périmètre, cet encodage n'est pas exploitable.
- **Décision** : écartée des analyses, conservée archivée ; réexaminer seulement si une source complète est collectée.

#### `frescobaldi_preambulum` — Frescobaldi, Preambulum

- Titre générique, aucun recueil ni numéro F, attribution à Frescobaldi non vérifiée (simple crédit « Frescobaldi » sur un score MuseScore, source `musescore.com/user/31766891/scores/6054141`), 13 mesures en 4/4, 166 notes.
- **Décision** : écartée des analyses, conservée archivée ; réexaminer si une source documentée (recueil, numéro F) est trouvée.

#### `pachelbel_sarabande` — Pachelbel, Sarabande

- Aucun compositeur dans le fichier XML ; notice PDMX `composer=NA`, titre seul « Sarabande - Pachelbel », aucun recueil ni référence ; 16 mesures en 3/4, 3 dièses, 115 notes.
- **Décision** : écartée des analyses, conservée archivée ; réexaminer si une source documentée est trouvée.

#### `handel_fugueta_3` — Händel, Fugueta nº 3

- **Identification établie** : Fughetta n° 3 en ré majeur, **HWV Anh. B 555**, de la collection *A Collection of 7 Fughettas* (publiée vers 1776 dans les *12 Voluntaries and Fugues*, édition Diabelli vers 1830). IMSLP et le catalogue Baselt / Marx-Voss placent ces fughettas en annexe B « attribution douteuse ».
- **Décision** : écartée des analyses principales, conservée archivée ; référence et recueil renseignés dans le catalogue pour trace. Réexaminer si l'attribution à Händel est retenue pour le passage principal.

#### `handel_minuet_1` et `handel_minuet_2` — Händel, 1. Minuet / 2. Minuet

- Deux scores PDMX sans numéro HWV, sans suite ni recueil : « 1. Minuet » en sol majeur, 3/4, 24 mesures (48 avec reprises), 154 notes ; « 2. Minuet » en sol mineur, 3/4, 53 mesures (106 avec reprises), 332 notes. Les mêmes scores sont repris tels quels par ScoreFlip/Roove comme pièces faciles, sans référence d'œuvre (même situation que `rameau_minuetto`, déjà écarté).
- **Réserve technique** : ces fichiers contiennent deux parties d'une portée chacune. Le convertisseur MusicXML actuel fusionne les deux parties en portée 1 / main D (répartition des mains non fiable).
- **Décision** : écartées des analyses, conservées archivées ; réexaminer si une source documentée (suite, HWV) est trouvée **et** après correction du convertisseur pour les parties multiples.

#### `scarlatti_cary703_fol12v` — Scarlatti, Sonate en la majeur (Cary 703, fol. 12v)

- **Identification établie** : *Keyboard Sonata in A major*, manuscrit Cary 703 de la Morgan Library, fol. 12v–13r, non répertoriée K/L (K. deest) et également présente dans le manuscrit FCR/194.1 n° 25 (Lisbonne) d'après IMSLP et Wikipédia.
- **Attribution contestée** : Enrique Igoa (2020) cite cette sonate en la majeur (ff. 12v–13r) parmi les œuvres dont l'attribution à Scarlatti soulève de sérieux doutes.
- **Données converties** : 4 portées (partitura, usage admis par le périmètre), 76 mesures musicales (+ 34 mesures vides finales), 642 notes, MIDI 35–83 (2 notes sous 36), 171 notes de main estimée (portées 3–4).
- **Décision** : écartée des analyses principales, conservée archivée ; réexaminer si l'attribution est confirmée.

#### `galuppi_sonata_6_andante_t27` — Galuppi, Andante (Sonata VI, T. 27)

- **Doublon confirmé** : même mouvement que `galuppi_sonata_5_1_andante` (Andante en do majeur, 4/4, même thème et même contenu musical, séquence de hauteurs concordante). La source PDMX porte la mention « Typeset after a recording from Arturo Benedetti Michelangeli by D.W.J. Regtien » : transcription d'après enregistrement, édition non vérifiée. Le numéro est contradictoire dans la source elle-même (`work-title` « Sonate N0. 5 », crédits « Sonata VI in C Major / T. 27 From XXV Sonatas »).
- **Décision** : écartée des analyses comme doublon ; la source canonique reste `galuppi_sonata_5_1_andante` (déjà `controle`, édition Benvenuti). Ajouter l'alias T. 27 / Sonata VI dans les notes de la source canonique.

#### `galuppi_andante` — Galuppi, Andante

- Titre générique, aucune sonate ni numéro Illy, attribution non vérifiée ; instrument source « Organo », 2 portées sans pédale, sol majeur, 6/8, 58 mesures, 431 notes. Le même score est repris par ScoreFlip/Roove sans référence.
- **Piste non retenue** : l'*Andante pour orgue* en sol majeur, 3e mouvement de la *Keyboard Sonata in G major* (IBG 76) sur IMSLP, a la même tonalité, le même mètre et le même instrument, mais la correspondance n'est pas confirmée par l'incipit.
- **Décision** : écartée des analyses, conservée archivée ; réexaminer si l'identification est confirmée.

### Déjà décidées (inchangées)

- `couperin_soeur_monique` : écartée (OMR probable, source PDF, format exclu), conservée archivée.
- `rameau_l_egyptienne` : écartée (OMR probable, mesures incohérentes, source PDF), conservée archivée.
- `rameau_minuetto` : écartée (arrangement facile pour piano, œuvre originale non établie), conservée archivée.

## 4. Points techniques relevés pendant la passe

### A. Doublon Galuppi confirmé par comparaison musicale

Les deux fichiers `galuppi_sonata_5_1_andante.csv` et `galuppi_sonata_6_andante_t27.csv` partagent le même thème, la même tonalité, le même mètre et une séquence de hauteurs largement identique ; la différence de notation (valeurs doublées, reprises écrites ou non) et la mention « Typeset after a recording » confirment qu'il s'agit du même mouvement. Aucune fusion n'est faite dans le catalogue : le doublon reste archivé sous `a_trancher`.

### B. Limite du convertisseur MusicXML pour les parties multiples

Les fichiers MusicXML composés de **plusieurs `<part>` sans balise `<staff>`** (ou avec des valeurs de staff locales à chaque partie) voient toutes leurs notes attribuées à la portée 1 et à la main D. C'est le cas de `handel_minuet_1`, `handel_minuet_2`, mais aussi de pièces déjà `controle` comme `frescobaldi_toccata_terza`, `handel_hwv491_gavotte`, `handel_hwv609_fugue` (et de pièces `telecharge`). L'analyse redistribue ensuite une partie des notes par la fenêtre de hauteurs, mais la répartition écrite des mains n'est pas fidèle pour ces pièces. Ce point est hors des décisions de catalogue ci-dessus et demande une passe dédiée (test sur un petit extrait à deux parties + régression sur les pièces déjà converties).

### C. Dossiers de veille encore en attente (hors des 14 lignes du catalogue)

Trois lignes `a_evaluer` de `corpus/veille_formats.csv` posent une question de pédalier non incluse dans cette passe : Sweelinck *Fantasia chromatica* SwWV 258 (source open-scores 2 portées vs DCMLab avec portée Pedal), Pachelbel *Fugue sur le Magnificat III.7* et Pachelbel *Ein feste Burg* (mention Ped.). Elles ne sont pas encore entrées au catalogue.

## 5. Sources externes ponctuellement consultées

- Mutopia Project, notice du morceau 139 (Scarlatti, Sonata in C major) et fiche Assetto Ritmo : absence de numéro K/L, source Bartholf Senff 1880s.
- RISM Online, sources `137229` et `452014086` (Händel, Suite HWV 429 en mi mineur, Sarabande 3/4) ; PTNA Piano Music Encyclopedia, notices HWV 429 et HWV 438.
- IMSLP, *Suite in E minor, HWV 429* et *A Collection of 7 Fughettas* (HWV Anh. B 553–558), *Keyboard Sonata in A major, Cary 703* et *Keyboard Sonata in G major* (Galuppi, IBG 76).
- Encyclopedia article / notice de la Morgan Library sur le manuscrit Cary 703 et article d'Enrique Igoa (2020) sur les doutes d'attribution.
- Pages ScoreFlip/Roove des pièces « 1. Minuet », « 2. Minuet » et « Andante » de Galuppi : reprise exacte des nombres de notes et des incipits, sans référence d'œuvre.
