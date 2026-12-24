# Exploration ciblée hors GitHub — compte rendu du 2026-12-24

Passe réalisée par l'agent `corpus` après les trois périmètres (P1, P2, P3), sans téléchargement. Objectif : corriger le biais GitHub (ancrage de la liste initiale, requêtes anglaises orientées « dataset », abandon trop rapide des sites à friction) et chercher des sources structurées hors Git pour les trous P1/P2/P3.

## 1. Nouvelles pistes hors GitHub

| Site / archive | URL vérifiée | Compositeurs / œuvres pertinents | Priorité | Format structuré | PDF compagnon | Langue | Licence verbatim | Remarques |
|---|---|---|---|---|---|---|---|---|
| Zenodo — BMdataset (corpus LilyPond dérivé de baroquemusic.it) | `https://zenodo.org/records/18723290` (page directe 403 pour `webfetch` ; notice via `https://github.com/CSCPadova/lilybert`) | 391 pièces, 71 compositeurs, majoritairement ensembles/continuo ; 39 pièces mentionnant le clavecin ; Pasquini présent sur baroquemusic.it mais sans œuvre clavier solo visible ; **aucun** Storace, Merula, Rossi, Louis Couperin, d'Anglebert, Tomkins | P3 surtout ; P1/P2 non résolus | Archive 826,8 Mo (`bmdataset.json`, `dump.sqlite3`, `lilypond_projects.zip`), sources `.ly` par projet | Non vérifié dans l'archive | Italien (source) / anglais (notice) | **CC BY-NC-ND 4.0** (via README relayé par LilyBench ; à reconfirmer sur la page bloquée) | Corpus récent massif, mais licence ND (NoDerivatives) à faire valider avant conversion CSV ; contenu surtout ensemble/continuo. |
| Éditions Nicolas Sceaux | `http://nicolas.sceaux.free.fr/` et `http://nicolas.sceaux.free.fr/catalogue/couperin/lArtDeToucherLeClavecin` | François Couperin, *L'art de toucher le clavecin* (1716, méthode + pièces, 29 pages) ; catalogue aussi Rameau, Royer, Scarlatti ; Louis/Chambonnières absents | P2 (F. Couperin) | **PDF seul sur le site** ; notice IMSLP indique des sources LilyPond disponibles auprès de l'éditeur ; sources historiques dans `nenuvar` (GitHub, hors passe) | Oui (PDF) | Français | **« Licence CC BY-SA »** (lien creativecommons.org/licenses/by-sa/4.0) | Gravure LilyPond ancienne (2005/2008) de bonne qualité ; demander les sources `.ly` ou vérifier l'archive `nenuvar` ; n'apporte pas les manquants P1/P2. |
| Project Gutenberg — *The Pianoforte Sonata* (J. S. Shedlock, 1899) | `https://www.gutenberg.org/ebooks/17074` ; HTML `https://www.gutenberg.org/files/17074/17074-h/17074-h.htm` | Exemples musicaux sur Pasquini, Froberger, d'Anglebert, F. Couperin, etc. ; 95 fichiers `.ly` (`music/music001.ly` …) | P1/P2 (fragments) | **LilyPond** (fichiers statiques liés dans le HTML) | Non | Anglais | **Project Gutenberg License** (domaine public US pour le texte ; licence par extrait à vérifier) | Exemples pédagogiques courts, pas des œuvres complètes ; intérêt documentaire/témoins seulement. |
| Artform / jamescarterpiano.com | `https://jamescarterpiano.com/sheet-music/froberger/` | Froberger, Suite n° 7 en mi mineur FbWV 607, 4 mouvements | P1 (déjà couvert) | **MusicXML** | Non | Anglais | **« Every score here is public domain »** | **Doublon** des `froberger_suite7_*` (Mutopia) ; Pasquini testé en 404 ; aucun manquant supplémentaire. |
| Archive.org — miroirs IMSLP/WIMA | `https://archive.org/details/imslp-de-toucher-le-clavecin-couperin-franois` ; `https://archive.org/details/picesdeclaveci04coup` | F. Couperin, Louis Couperin, etc. : scans/PDF/OCR | P2/P3 | **PDF/images/OCR uniquement** | Oui | Anglais/français | Variable (domaine public ou notice IMSLP) | Miroir de scans, pas de format structuré. |

Autres constats :
- **Mutopia** : Pasquini, Storace, Merula, Rossi, Louis Couperin, d'Anglebert, Tomkins absents ; seuls F. Couperin, Rameau, Scarlatti, Froberger Suite 7 déjà connus.
- **Baroquemusic.it** : 1297 partitions LilyPond, licence « CC License 4.0 International, BY NC ND », accès par abonnement ; liste sans Storace/Merula/Rossi/Louis Couperin/d'Anglebert/Tomkins/Froberger ; Pasquini seulement en œuvres non clavier solo. C'est la source de BMdataset.
- **MuseData (CCARH)** : `https://www.musedata.org/list` en `.md2/.msd/.iff` (MuseData + PostScript), format non pris en charge par `src/` ; répertoire XVIIIe sans manquant P1/P2 identifié.

## 2. Pistes bloquées à vérifier manuellement

| URL | Blocage constaté | Intérêt potentiel |
|---|---|---|
| `https://zenodo.org/records/18723290` (BMdataset) | HTTP 403 sur `webfetch` | Vérifier licence exacte (CC BY-NC-ND 4.0 ?), présence réelle de pièces clavier solo et possibilité de dériver un CSV sous ND. |
| IMSLP : `Pieces_for_Organ_(Pasquini,_Bernardo)`, `Toccata_(Pasquini,_Bernardo)`, `Pièces_de_clavecin_du_manuscrit_Bauyn_(Couperin,_Louis)`, `Pièces_de_clavecin_(Anglebert,_Jean-Henri_d%27)`, recherche Tomkins | Accès direct IMSLP 403 (déjà tracé) ; seules les synthèses en cache sont disponibles | Vérifier manuellement les rubriques *Engraving files* ; les fragments en cache montrent surtout PDF/MusiXTeX/PMX/Sibelius/Finale ; un `.mxl/.xml/.ly` caché reste possible. |
| `https://html.duckduckgo.com/html/` | Captcha anti-bot | Moteur de secours indisponible sans accès humain. |
| Scoresynth (pages manquants) | Pages accessibles mais filtre `?format=musicxml` vide pour Pasquini et Louis Couperin ; notices non sourcées | À réexaminer seulement si MusicXML téléchargeable avec provenance/licence explicites. |

## 3. Sources écartées (ajoutées à `corpus/sources_ecartees.csv`)

8 lignes ajoutées (fichier à 23 lignes de données, historique conservé) :
1. **ScoreSynth** (Pasquini/Louis Couperin) — `pdf_seul`.
2. **Partitura Organum** (Froberger FbWV 416, 208, 513, 514, 638…) — `pdf_seul`, pièces avec pédalier ; licence site « CC BY-NC-SA 4.0 ».
3. **Lilypond Wiki (Miraheze)** — `licence_floue` (All Rights Reserved par défaut, pas de Froberger).
4. **free-scores.com** — `pdf_seul` (PDF/MP3/MIDI).
5. **kunstderfuge.com** — `midi_seul` (d'Anglebert et autres).
6. **IMSLP pages P1/P2 manquants** — `acces_bloque`, URLs notées pour vérification manuelle et formats observés en cache.
7. **OpenSheets.org** — `licence_floue` (exporte `.ly/.mxl/.xml`, notice « None (All rights reserved) », provenance non vérifiée).
8. **Artform / jamescarterpiano.com** — `doublon` (Froberger Suite VII déjà via Mutopia).

## 4. Journal synthétique des requêtes et trous restants

Requêtes/consultations : `site:zenodo.org` (BMdataset), `site:mutopiaproject.org` (compositeurs manquants + page Harpsichord), Partitura Organum, `site:baroquemusic.it` et liste compositeurs, `site:imslp.org` (Pasquini, Louis Couperin, d'Anglebert, Tomkins), recherches multilingues italien/allemand/français (`clavicembalo`/`spartito`/`LilyPond`, `Cembalo Noten`, `clavecin partition`), scoresynth filtré, free-scores, kunstderfuge, opensheets, LilyPond Wiki, Éditions Nicolas Sceaux, jamescarterpiano, archive.org, musedata.org.

**Conclusion** : aucune source hors GitHub vérifiée ne fournit aujourd'hui de fichier structuré exploitable (`.ly`, `.mxl/.xml`, `.krn`, MEI) pour les manquants **P1 Pasquini, Rossi (hors MIDI), Storace, Merula** ni **P2 Louis Couperin, d'Anglebert, Tomkins**. Les seuls fichiers structurés hors GitHub trouvés sont :
- BMdataset (LilyPond, licence ND, contenu ensemble/continuo, page Zenodo bloquée) ;
- les exemples LilyPond courts de Project Gutenberg (fragments) ;
- le MusicXML de la Suite VII de Froberger (doublon) ;
- les sources potentielles Nicolas Sceaux / `nenuvar` (PDF sur le site, sources `.ly` à demander ou à vérifier dans `nenuvar`).

**Trous restants** : P1 italiens précités et Froberger au-delà de la Suite VII restent bloqués par des formats PMX/MusiXTeX/Sibelius/PDF sur IMSLP/WIMA et par l'absence de dépôt structuré chez les clavecinistes/graveurs européens accessibles ; P2 Louis Couperin et d'Anglebert sont dans la même situation (manuscrit Bauyn et éditions modernes en PDF, MusiXTeX ou Sibelius), Tomkins uniquement en scans PDF.

**Options suivantes** (décision utilisateur du 2026-12-24 : aucune demande aux éditeurs) : filtrage ciblé de `PDMX.csv` seul (métadonnées, sans le lot complet) pour repérer d'éventuelles pièces clavier solo, et/ou transcription de pièces témoins en LilyPond à partir d'éditions anciennes librement disponibles. Aucun téléchargement n'a été effectué dans cette passe et `corpus/veille_formats.csv` n'a pas été modifié.
