# ADR 0004 - Validation du convertisseur LilyPond et convention de collecte

- Statut : accepté (capacités étendues le 2026-12-24)
- Date : 2026-12-24
- Liens : [ADR 0001](0001-representation-des-notes.md), [ADR 0003](0003-politique-des-formats.md), [ADR 0005](0005-validation-musescore.md), `config/perimetre_corpus.yaml`

## Contexte
`src/lilypond_notes.py` et la sous-commande `lilypond` de `src/convert.py` ont été écrits et testés, puis étendus sur les lots P1/P2 et P3 (suite du dépôt à 52 tests au 2026-12-24). Ils ont été validés sur des pièces réelles : Froberger Suite VII (4 mouvements), Rameau *Les Sauvages* et *Les Tendres Plaintes*, Parthenia (Bull, Byrd, Gibbons), Royer *Allemande* avec `global.ily`, Mayone *Recercar del quarto tono*, Gibbons *In Nomine* (arborescence d'includes locaux), ainsi que les lots Händel, Buxtehude, CPE Bach, Galuppi, Paradisi et Bach (WTC, Inventions/Sinfonias, Partitas, Goldberg, suites anglaises/françaises). LilyPond est donc collectable, sous un ensemble de fonctionnalités documenté et avec des limites connues.

## Décision

### 1. Sous-ensemble LilyPond validé
Sont pris en charge :
- `\relative` avec ou sans hauteur de référence (première note en absolu, vérifié contre LilyPond) et mode absolu `\notemode`, accords ;
- voix simultanées `<< >>` et `\simultaneous`, variables et contextes, portées `PianoStaff`/`ChoirStaff` avec `\new Voice` ; portées `ossia` ignorées ;
- tags, `\times`, `\repeat unfold` (état relatif restauré à chaque répétition comme LilyPond), `\repeat volta` avec `\alternative` (état relatif des alternatives conforme à l'ordre du texte LilyPond), `\skip`, `\time`, `\partial`, `\key` avec modes ; mètre propagé entre voix simultanées et numérotation conservée aux changements de mètre ;
- durées `\breve` et `\longa` (avec `*N`), accords `<...>\longa*1/2`, articulations collées aux notes, doigtés et marqueurs de trémolo anciens tolérés, commandes de nuance `\<`, `\>`, `\!` ;
- `\change Staff`, liaisons fusionnées (y compris chaînes de 3 notes et plus), notes de grâce (`ornement = note_de_grace`, ADR 0003) ;
- `\score` affecté à une variable collecté comme mouvement (fichier isolé ou `--movement`) ; `\footnote`, `\markup`, `\incipit` et portées `ossia` ignorés et non comptés ;
- fichiers `score.ily` + `global.ily` voisins et résolution récursive des `\include` locaux, y compris dans les dossiers ancêtres ; les includes de langue et de mise en page absents restent ignorés ;
- langues de notes `italiano`, `catalan`, `english`, `nederlands` (défaut LilyPond) et `deutsch` (détection automatique ou `--language`), y compris les armures associées (`es\major` → -3, `bes\major` → -2) ;
- chaînes Scheme `#"..."` dans les blocs `#(...)` (ex. `#":|.|:"`) sans avaler la suite du fichier.

Options de conversion : `--input`, `--piece-id`, `--out`, `--language`, `--movement`, `--global-file`.

### 2. Limites connues
- **Ornements symboliques et doigtés** : `\shake`, `\slash`, `\prall`, `\turn`, etc. et les doigtés ne sont pas développés ; ils sont ignorés sans inventer de notes et signalés en réserve dans `notes` du catalogue.
- **Macros Scheme personnalisées** : non prises en charge.
- **Royer** : reprises et alternatives portées par `global.ily` non dépliées dans `score.ily`.
- **Parthenia (Byrd, Gibbons)** : numérotation des mesures après changements internes de `\global` ou commandes `\meas` encore approximative.
- **Reprises DCMLab** : non dépliées (limite des tables DCMLab, pas du convertisseur LilyPond).
- **Sortie vide** : `src/convert.py lilypond` échoue explicitement (`aucune note convertie`, code 1) et `src/validate_processed.py` refuse tout CSV à 0 note.
- Les sorties `corpus/processed/` concernées par ces limites portent une note de réserve et pourront être régénérées après amélioration du convertisseur, sans nouveau téléchargement.

### 3. Convention de collecte en une passe
L'agent `corpus` télécharge en **une seule passe** toutes les sources LilyPond identifiées pour un lot, puis convertit et contrôle :
- **Mutopia simple** : fichier `.ly` unique par pièce.
- **Froberger Suite VII** : un seul `.ly`, 4 mouvements sélectionnés par `--movement 1..4` ; 4 entrées catalogue partageant le même `raw_path` (règle « une ligne par mouvement »).
- **Parthenia** : `.ly` autonome accepté même si les includes de mise en page (`mrlUtil`, `mrlSwash`) ne sont pas disponibles ; ils ne portent pas la musique.
- **Royer** : conserver la structure `score.ily` + `global.ily` dans le même dossier ; archiver au minimum ces deux fichiers, idéalement l'archive complète du recueil.
- **Includes locaux** : pour un fichier dont la musique est portée par des `\include` locaux (ex. miroir `allengarvin/typeset`), archiver l'arborescence complète des fichiers inclus en conservant les chemins relatifs ; vérifier avant conversion que l'arborescence est complète et signaler tout include externe introuvable.
- Avant conversion, vérifier qu'aucun `\include` non résolu ne cache de la musique ; sinon signaler et classer `a_trancher`.
- Toute sortie à 0 note est refusée par `src/validate_processed.py` et `src/convert.py lilypond` ; ne jamais inscrire une pièce vide au catalogue.
- Les pistes IMSLP et `musescore.com` bloquées (HTTP 403, captcha, anti-bot) ne sont pas contournées : tracer `acces_bloque` avec URL et nature du blocage pour vérification manuelle.
- Les licences sont toutes acceptées (y compris « All rights reserved » et CC BY-NC) et notées verbatim, sans déduction ; le PDF compagnon est signalé sans servir de source d'analyse.

### 4. Lots validés
- Lot initial : Froberger Suite VII (4 mouvements), Rameau *Les Sauvages* et *Les Tendres Plaintes*, Parthenia (Bull, Byrd, Gibbons), Royer *Premier Livre* (14 pièces), puis Mayone et Gibbons *In Nomine* (arborescence d'includes).
- Lots P3 : Händel, Buxtehude, CPE Bach, Galuppi, Paradisi, Bach (WTC I, Inventions/Sinfonias, Partitas, Goldberg, `bach_en_fr_suites` DCMLab).

### 5. Documentation et veille
- `config/perimetre_corpus.yaml` porte `lilypond` et `mscx` en `collectable_maintenant`, avec le détail dans `formats.collecte_lilypond` et `formats.collecte_mscx` ; `mei` reste seul dans `apres_convertisseur`.
- Les skills `corpus-piece` et `veille-formats` appliquent ces conventions ; les entrées LilyPond déjà présentes dans `corpus/veille_formats.csv` peuvent être transmises à `corpus`.
- Les lignes de `corpus/sources_ecartees.csv` visant LilyPond pour absence de convertisseur sont réexaminées par `corpus`, et leur résolution est tracée par une ligne `resolu` sans effacer l'historique.

## Alternatives rejetées
- **Garder LilyPond en veille jusqu'à un support complet** (reprises, numérotation exacte, includes arbitraires) : bloque inutilement un lot important et reporte la collecte ; les limites sont mesurables et les pièces régénérables sans retéléchargement.
- **Télécharger au fil des essais de conversion** : multiplie les requêtes et les risques de doublons ; la collecte en une passe protège le quota réseau et fige l'original avant conversion.
- **Déplier les reprises au prix d'un état relatif incorrect** : rejeté ; l'état relatif doit suivre l'ordre du texte LilyPond.
- **Contourner les blocages HTTP 403 ou anti-bot** : rejeté ; tracer l'URL et la nature du blocage pour vérification manuelle.
