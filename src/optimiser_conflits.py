"""Recherche sur les paires de notes ; vérification avec le simulateur complet."""
import argparse
import csv
import json
import math
import random
from itertools import combinations
from html import escape
from collections import Counter, defaultdict
from pathlib import Path

import dispositions as d


def catalogue(chemin, dossier):
    with open(chemin, encoding='utf8', newline='') as f:
        return {r['id']: r for r in csv.DictReader(f)
                if (Path(dossier) / (r['id'] + '.csv')).is_file()}


def partager(pieces, meta, graine):
    rng = random.Random(graine)
    lots = {'train': [], 'validation': []}
    libres = defaultdict(lambda: defaultdict(list))
    for p in sorted(pieces, key=lambda p: p['id']):
        r = meta[p['id']]
        if r['edition_type'] == 'pianistique':
            continue
        p['recueil'] = r['recueil']
        if r['groupe'] == 'non_classe':
            libres[p['compositeur']][p['recueil']].append(p)
        else:
            lots[r['groupe']].append(p)
    for livres in libres.values():
        blocs = list(livres.values())
        if len(blocs) == 1:
            blocs = [[p] for p in blocs[0]]
        rng.shuffle(blocs)
        k = math.ceil(len(blocs) / 5) if len(blocs) > 1 else 0
        for i, bloc in enumerate(blocs):
            lots['validation' if i < k else 'train'].extend(bloc)
    for lot in lots.values():
        if not lot:
            raise ValueError('Groupe vide : comparaison impossible')
        ponderer(lot)
    return lots


def ponderer(lot):
    # Moyennes imbriquées : école, compositeur, recueil, puis notes.
    auteurs, livres, effectif = defaultdict(set), defaultdict(set), Counter()
    for p in lot:
        e, c, r = p['ecole'], p['compositeur'], p['recueil']
        auteurs[e].add(c)
        livres[e, c].add(r)
        effectif[e, c, r] += p['notes']
    for p in lot:
        e, c, r = p['ecole'], p['compositeur'], p['recueil']
        p['poids_objectif'] = 1 / (len(auteurs) * len(auteurs[e]) * len(livres[e, c]) * effectif[e, c, r])


def interactions(lot, main, ctx):
    freq, tenues, accords, synchrones, proches, suites = (Counter() for _ in range(6))
    for p in lot:
        w = p['poids_objectif']
        actives, precedent = [], []
        for t, notes in p['groupes'][main]:
            actives = [(fin, a) for fin, a in actives if fin > t]
            for _, a in notes:
                freq[a] += w
                for _, b in actives:
                    tenues[tuple(sorted((a, b)))] += w
                for fin, b in precedent:
                    paire = tuple(sorted((a, b)))
                    proches[paire] += w
                    if t - fin < ctx.retour_repos_q:
                        suites[paire] += w * (ctx.multiplicateur_rapide if t - fin < ctx.seuil_rapide_q else 1)
            for (x, a), (y, b) in combinations(notes, 2):
                paire = tuple(sorted((a, b)))
                accords[paire] += w
                proches[paire] += w
                if abs(x - y) < 1e-9:
                    synchrones[paire] += w
            actives.extend(notes)
            precedent = notes
    return freq, tenues, accords, synchrones, proches, suites


def tables(stats, ctx, priorite, regularite):
    """Conflits exacts, effort depuis le repos et transitions approximatives."""
    freq, tenues, accords, synchrones, proches, suites = stats
    n = ctx.nb_cles
    repos = [d._evaluer_groupes([(0, [(1, 0)])], [i], ctx) for i in range(n)]
    simple = [[freq[a] * d.score_combine(r, ctx) for r in repos] for a in range(n)]
    double = [[None] * n for _ in range(n)]
    doigts = {frozenset((a, b)): v for a, b, v in ctx.paires_doigts}
    touches = []
    for i, j in combinations(range(n), 2):
        f, g = ctx.doigts[i], ctx.doigts[j]
        dist = ctx.distance_pas[i][j]
        geste = ctx.pen_diff + ctx.poids_deplacement * dist ** ctx.exposant / ctx.agilites[f]
        touches.append((i, j, f == g, (i, j) in ctx.paires_indices, dist,
                        geste, doigts.get(frozenset((f, g)), 0)))
    for a, b in combinations(range(n), 2):
        mat = [[0.] * n for _ in range(n)]
        double[a][b] = double[b][a] = mat
        conflit = priorite * (ctx.poids_conflit_tenue * tenues[a, b] + ctx.poids_conflit_accord * accords[a, b])
        exception = priorite * ctx.poids_conflit_accord * synchrones[a, b]
        reg = regularite / (2 * (n - 1)) if b == a + 1 else 0
        for i, j, meme, autorisee, dist, geste, pen in touches:
            v = reg * dist + proches[a, b] * pen
            if meme:
                v += conflit - exception * autorisee + suites[a, b] * geste
            mat[i][j] = mat[j][i] = v
    return simple, double


def delta(m, a, b, simple, double):
    i, j = m[a], m[b]
    v = simple[a][j] + simple[b][i] - simple[a][i] - simple[b][j]
    # L'interaction a-b est symétrique, elle ne change pas.
    for k, x in enumerate(m):
        if k != a and k != b:
            u, z = double[a][k], double[b][k]
            v += u[j][x] - u[i][x] + z[i][x] - z[j][x]
    return v


def optimiser(stats, ctx, args, graine):
    simple, double = tables(stats, ctx, args.priorite, args.poids_regularite)
    rng = random.Random(graine)
    indices = range(ctx.nb_cles)
    paires = list(combinations(indices, 2))
    meilleur = math.inf
    for _ in range(args.departs):
        m = rng.sample(indices, len(indices))
        valeur = sum(simple[i][m[i]] for i in indices) + sum(double[a][b][m[a]][m[b]] for a, b in paires)
        for tour in range(args.iterations):
            a, b = rng.choice(paires)
            diff = delta(m, a, b, simple, double)
            temperature = 0.1 * 0.0001 ** (tour / args.iterations)
            if diff < 0 or rng.random() < math.exp(-diff / temperature):
                m[a], m[b] = m[b], m[a]
                valeur += diff
            if valeur < meilleur:
                meilleur, solution = valeur, m.copy()
    return solution


def redistribuer(groupes, m, ctx):
    """Changer de main seulement si le nombre de conflits baisse sur toute la tenue."""
    bases = {h: f[0] for h, f in zip('GD', d.fenetres_etendue(ctx.nb_cles))}
    notes = sorted((t, fin, a + bases[h], h) for h in 'GD'
                   for t, accord in groupes[h] for fin, a in accord)
    mains = [h for _, _, _, h in notes]
    voisins = defaultdict(list)
    fixes = set()
    actives = []
    for i, (t, fin, a, h) in enumerate(notes):
        actives = [j for j in actives if notes[j][1] > t]
        for j in actives:
            if notes[j][2] == a:
                fixes.update((i, j))
            voisins[i].append(j)
            voisins[j].append(i)
        actives.append(i)

    def conflits(i, h):
        t, fin, a, _ = notes[i]
        x = m[h][a - bases[h]]
        total = 0
        for j in voisins[i]:
            if mains[j] != h:
                continue
            u, fin2, b, _ = notes[j]
            y = m[h][b - bases[h]]
            if ctx.doigts[x] == ctx.doigts[y]:
                if t == u and abs(fin - fin2) < 1e-9 and tuple(sorted((x, y))) in ctx.paires_indices:
                    continue
                total += 1
        return total

    communs = [i for i, (_, _, a, _) in enumerate(notes)
               if bases['D'] <= a < bases['G'] + ctx.nb_cles and i not in fixes]
    changement = True
    while changement:
        changement = False
        for i in communs:
            autre = 'G' if mains[i] == 'D' else 'D'
            if conflits(i, mains[i]) > conflits(i, autre):
                mains[i] = autre
                changement = True
    sortie = {h: defaultdict(list) for h in 'GD'}
    for (t, fin, a, _), h in zip(notes, mains):
        sortie[h][t].append((fin, a - bases[h]))
    return {h: list(accords.items()) for h, accords in sortie.items()}, sum(
        h != note[3] for h, note in zip(mains, notes))


def bilan(lot, m, ctx, flexible):
    totaux = defaultdict(Counter)
    usage = Counter()
    for p in lot:
        groupes, changes = redistribuer(p['groupes'], m, ctx) if flexible else (p['groupes'], 0)
        w = p['poids_objectif']
        valeurs = Counter(notes=p['notes'], changements=changes)
        for h in 'GD':
            res = d._evaluer_groupes(groupes[h], m[h], ctx)
            for doigt, nombre in res.pop('doigts_notes').items():
                usage[doigt] += w * nombre
            del res['notes']
            valeurs.update(res)
        for cle in ('global', p['ecole'], p['compositeur']):
            totaux[cle].update({k: w * v for k, v in valeurs.items()})
    resultat = {}
    for cle, chiffres in totaux.items():
        n = chiffres.pop('notes')
        mesures = {k: v / n * (1 if k.startswith('cout') else 1000) for k, v in chiffres.items()}
        mesures['cout'] = sum(v for k, v in mesures.items() if k.startswith('cout'))
        mesures['conflits'] = mesures['conflits_accord'] + mesures['conflits_tenue']
        resultat[cle] = {k: round(v, 5) for k, v in mesures.items()}
    reg = d.metriques_regularite(m, ctx, usage)
    resultat['regularite'] = reg['moyenne']
    resultat['equilibre'] = reg['equilibre_doigts']
    return resultat


def page(rapport, sortie):
    noms = {'duo': 'Duo', 'poc_regulier': 'POC régulier', 'baseline_utilisateur': 'Utilisateur adapté',
            'poc_libre': 'POC libre', 'baseline_standard_lineaire': 'Standard adapté',
            'baseline_janko_adapte': 'Janko adapté', 'baseline_wicki_hayden_adapte': 'Wicki-Hayden adapté'}
    lignes = []
    for n, titre in noms.items():
        fixe = rapport[n]['global']
        r = rapport[n + '_flex']
        v = r['global']
        lignes.append(f"<tr><th>{titre}</th><td>{fixe['conflits']:.2f}</td><td>{v['conflits']:.2f}</td>"
                      f"<td>{v['cout']:.2f}</td><td>{r['regularite']['part_demi_ton_voisin']:.0%}</td></tr>")
    details = []
    for groupe in sorted(rapport['duo_flex']):
        if groupe in ('global', 'regularite', 'equilibre'):
            continue
        cellules = ''
        for n in list(noms)[:3]:
            v = rapport[n + '_flex'][groupe]
            cellules += f"<td>{v['conflits']:.2f} / {v['cout']:.2f}</td>"
        details.append(f'<tr><th>{escape(groupe.replace("_", " "))}</th>{cellules}</tr>')
    sortie.write_text(f'''<!doctype html><html lang="fr"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>Duo — comparaison</title>
    <style>body{{font:17px/1.5 system-ui;color:#162b40;max-width:900px;margin:3% auto;padding:1em}}
    table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}td,th{{padding:.5em;text-align:right}}
    th:first-child{{text-align:left}}tr:nth-child(even){{background:#edf6f5}}div{{overflow:auto}}a{{color:#006859}}</style>
    <h1>Duo · quatre octaves</h1><a href="../disposition/duo.html">Voir les touches</a> ·
    <a href="../disposition/duo.json">Disposition JSON</a>
    <p>{len(rapport['pieces'])} pièces réservées, {rapport['notes']} notes. Le modèle a sept touches de pouce par main,
    contre cinq sur le clavier réel. La disposition utilisateur est adaptée. La main fixe désavantage les claviers
    conçus pour des mains mobiles.</p>
    <h2>Conflits pour 1 000 notes</h2><p>Avant : main écrite si possible. Après : une note commune peut changer de main
    si cela réduit les conflits sur toute sa durée. Même règle pour tous. Aucun maintien électronique.
    Un conflit compte une paire incompatible, pas nécessairement une note perdue.</p>
    <div><table><tr><th>Disposition</th><th>Avant</th><th>Après</th><th>Coût après / note</th><th>Demi-tons voisins</th></tr>
    {''.join(lignes)}</table></div><p>Coût simulé : plus bas est préférable. Voisins : au plus 1,5 pas entre deux
    notes successives de la gamme chromatique. Cette proximité ne mesure pas directement la facilité d’apprentissage.</p>
    <h2>Après redistribution : conflits / coût</h2><div><table><tr><th>École ou compositeur</th>
    <th>Duo</th><th>POC régulier</th><th>Utilisateur adapté</th></tr>{''.join(details)}</table></div>
    <p>Chaque école pèse autant, puis chaque compositeur dans son école, puis chaque recueil chez ce compositeur.
    Certains groupes ont très peu de pièces. Les anciens POC ont pu voir ces pièces. Les résultats ne sont pas
    des mesures de fatigue réelle.</p>
    <h2>Reproduire la recherche</h2><p>Recueils tirés par compositeur, ou pièces si un seul recueil ; environ un cinquième
    des blocs arrondi au supérieur, sauf bloc unique conservé pour apprendre. Aucun réglage sur la validation.
    Douze départs de 30 000 échanges par main, graines 20261225 et 20261226. Conflits calculés par paires,
    coût approché pendant la recherche puis recalculé par le simulateur complet. Sensibilité : 60 BPM, répétition
    inconnue simulée à zéro. Pas de permutation à l’armure. Notes hors étendue exclues, jamais transposées.</p>
    <code>python3 src/optimiser_conflits.py --repetition-penalite 0 --priorite 9 --poids-regularite 0.65</code><br>
    <code>python3 src/optimiser_conflits.py --evaluer validation --repetition-penalite 0</code></html>''', encoding='utf8')


def synthese(chemin):
    with open(chemin, encoding='utf8') as f:
        rapport = json.load(f)
    noms = ['baseline_utilisateur_flex', 'poc_regulier_flex', 'duo_flex']
    print(rapport['notes'], 'notes ; conflits / 1000 et coût / note :', *noms)
    for groupe, v in rapport['duo_flex'].items():
        if 'conflits' in v:
            mesures = [rapport[n][groupe] for n in noms]
            print(groupe, *(f"{r['conflits']:.1f} / {r['cout']:.2f}" for r in mesures))
    for n in noms:
        r = rapport[n]
        print(n, r['regularite']['distance_moyenne_demi_ton_pas'], r['equilibre']['coefficient_variation'])


def main():
    parser = argparse.ArgumentParser()
    d._arguments_communs(parser)
    parser.add_argument('--graine', type=int, default=20261225)
    parser.add_argument('--priorite', type=float, help='Multiplicateur de recherche des conflits')
    parser.add_argument('--evaluer', choices=['train', 'validation'])
    parser.add_argument('--synthese', type=Path)
    parser.add_argument('--page-duo', action='store_true', help='Publier le bilan de la passe de référence')
    parser.add_argument('--departs', type=int, default=12)
    parser.add_argument('--iterations', type=int, default=30000)
    parser.add_argument('--date', default='2026-12-25')
    parser.add_argument(
        '--sortie-dir', default=None,
        help='Dossier de génération (défaut : reports/<date>_duo)',
    )
    args = parser.parse_args()
    nom = 'duo'
    dossier = (
        Path(args.sortie_dir)
        if args.sortie_dir
        else d.dossier_generation(args.date, nom)
    )
    disposition_dir, resultats_dir = d.preparer_dossier_generation(dossier)
    if args.page_duo:
        with open(resultats_dir / 'duo_validation_60_0.json', encoding='utf8') as f:
            return page(json.load(f), resultats_dir / 'duo_bilan.html')
    if args.synthese:
        return synthese(args.synthese)
    if not args.evaluer and min(args.departs, args.iterations, args.priorite or 0) <= 0:
        parser.error('Départs, itérations et priorité doivent être positifs')
    ctx = d._contexte_depuis_args(args)
    pieces, stats = d.charger_corpus(args.corpus, args.catalogue, ctx)
    lots = partager(pieces, catalogue(args.catalogue, args.corpus), args.graine)
    print(stats, {k: len(v) for k, v in lots.items()}, flush=True)
    cible = disposition_dir / (nom + '.json')
    if args.evaluer:
        lot = lots[args.evaluer]
        rapport = {'parametres': vars(args), 'corpus': stats, 'pieces': [p['id'] for p in lot],
                   'notes': sum(p['notes'] for p in lot)}
        for disposition in ['duo', 'poc_regulier', 'baseline_utilisateur', 'poc_libre',
                            'baseline_standard_lineaire', 'baseline_janko_adapte', 'baseline_wicki_hayden_adapte']:
            chemin = cible if disposition == 'duo' else d.trouver_disposition(disposition)
            m = d.charger_mapping_disposition(chemin, ctx)
            for flexible in (False, True):
                cle = disposition + ('_flex' if flexible else '')
                r = rapport[cle] = bilan(lot, m, ctx, flexible)
                print(cle, *(r['global'][k] for k in ['conflits', 'cout', 'changements']),
                      round(r['regularite']['part_demi_ton_voisin'], 3), flush=True)
        d._sortie_json(
            resultats_dir / f'duo_{args.evaluer}_{ctx.tempo_bpm:g}_{ctx.repetition_penalite:g}.json',
            rapport,
        )
        return
    m = {h: optimiser(interactions(lots['train'], h, ctx), ctx, args, args.graine + i)
         for i, h in enumerate('GD')}
    description = (f'Priorité aux conflits ×{args.priorite}, régularité {args.poids_regularite}, '
                   f'graines G/D {args.graine}/{args.graine+1}, {ctx.tempo_bpm} BPM, '
                   f'répétition {ctx.repetition_penalite} (sensibilité).')
    d.ecrire_disposition(
        cible, nom, description, 'a_tester', args.date, m, ctx,
        bridge_geometry=args.bridge_geometry,
        modele_regles=args.modele_regles,
    )
    d.ecrire_schema_html(args.geometry, cible, disposition_dir / 'duo.html')


if __name__ == '__main__':
    main()
