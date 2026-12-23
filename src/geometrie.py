#!/usr/bin/env python3
"""Géométrie, paires à un doigt et coût d'un geste.

Exemples :
  python src/geometrie.py paires config/geometry/_modele.yaml
  python src/geometrie.py valider config/geometry/_modele.yaml --ergonomie config/ergonomie.yaml
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - dépend de l'environnement
    raise SystemExit("PyYAML est nécessaire pour lire config/ (voir requirements.txt).") from exc


def charger_yaml(chemin: str | Path) -> dict[str, Any]:
    with open(chemin, encoding="utf-8") as fichier:
        donnees = yaml.safe_load(fichier)
    if donnees is None:
        return {}
    if not isinstance(donnees, dict):
        raise ValueError(f"{chemin}: un objet YAML est attendu")
    return donnees


def _touches(modele: dict[str, Any]) -> dict[str, dict[str, Any]]:
    touches: dict[str, dict[str, Any]] = {}
    for source in ("touches", "touches_pouce"):
        for touche in modele.get(source) or []:
            if not isinstance(touche, dict) or "id" not in touche:
                raise ValueError(f"{source}: chaque touche doit être un objet avec un id")
            identifiant = str(touche["id"])
            if identifiant in touches:
                raise ValueError(f"identifiant de touche en double : {identifiant}")
            touches[identifiant] = touche
    if not touches:
        raise ValueError("le modèle ne contient aucune touche")
    return touches


def _index_colonnes(modele: dict[str, Any]) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for doigt, colonnes in (modele.get("doigts_colonnes") or {}).items():
        for colonne in colonnes:
            numero = int(colonne)
            if numero in mapping and mapping[numero] != str(doigt):
                raise ValueError(f"colonne {numero} attribuée à plusieurs doigts")
            mapping[numero] = str(doigt)
    return mapping


def _ids_pouce(modele: dict[str, Any]) -> set[str]:
    return {str(touche["id"]) for touche in (modele.get("touches_pouce") or [])}


def doigt_touche(modele: dict[str, Any], touche_id: str) -> str:
    touches = _touches(modele)
    if touche_id not in touches:
        raise ValueError(f"touche inconnue : {touche_id}")
    touche = touches[touche_id]
    if touche.get("doigt") is not None:
        return str(touche["doigt"])
    if touche.get("colonne") is not None:
        colonnes = _index_colonnes(modele)
        try:
            return colonnes[int(touche["colonne"])]
        except KeyError as exc:
            raise ValueError(f"la colonne {touche['colonne']} de {touche_id} n'a pas de doigt") from exc
    if touche_id in _ids_pouce(modele):
        return "pouce"
    raise ValueError(f"impossible de déterminer le doigt de {touche_id}")


def touches_repos(modele: dict[str, Any]) -> list[str]:
    touches = _touches(modele)
    return sorted(touche_id for touche_id, touche in touches.items() if touche.get("repos") is True)


def touche_repos_doigt(modele: dict[str, Any], doigt: str) -> str:
    candidates = [tid for tid in touches_repos(modele) if doigt_touche(modele, tid) == doigt]
    if len(candidates) != 1:
        raise ValueError(
            f"le doigt {doigt} doit avoir exactement une touche de repos, trouvé : {candidates}"
        )
    return candidates[0]


def positions(modele: dict[str, Any]) -> dict[str, tuple[float, float]]:
    touches = _touches(modele)
    pas = modele.get("pas_mm")
    if pas is None:
        raise ValueError("pas_mm est absent ou null : position impossible à calculer")
    pas = float(pas)
    if pas <= 0:
        raise ValueError("pas_mm doit être strictement positif")
    decalage = {
        int(colonne): float(valeur)
        for colonne, valeur in (modele.get("decalage_colonnes_mm") or {}).items()
    }
    ancre = modele.get("ancre_generale")
    if not isinstance(ancre, dict):
        raise ValueError("ancre_generale est absente")
    ancre_id = str(ancre.get("touche"))
    if ancre_id not in touches:
        raise ValueError(f"touche d'ancre générale inconnue : {ancre_id}")
    touche_ancre = touches[ancre_id]
    if "colonne" not in touche_ancre or "ligne" not in touche_ancre:
        raise ValueError("l'ancre générale doit être une touche de grille avec colonne et ligne")
    colonne_ancre = int(touche_ancre["colonne"])
    ligne_ancre = int(touche_ancre["ligne"])
    position_brute = ancre.get("position_mm")
    if not isinstance(position_brute, (list, tuple)) or len(position_brute) != 2:
        raise ValueError("ancre_generale.position_mm doit contenir deux nombres")
    x_ancre = float(position_brute[0])
    y_ancre = float(position_brute[1])

    cache: dict[str, tuple[float, float]] = {}

    def calculer(touche_id: str, pile: tuple[str, ...] = ()) -> tuple[float, float]:
        if touche_id in cache:
            return cache[touche_id]
        if touche_id in pile:
            raise ValueError(f"boucle d'ancrage autour de {touche_id}")
        if touche_id not in touches:
            raise ValueError(f"ancre inconnue : {touche_id}")
        touche = touches[touche_id]
        if touche.get("anchor") is not None:
            parent = str(touche["anchor"])
            px, py = calculer(parent, pile + (touche_id,))
            delta = touche.get("position_mm")
            if not isinstance(delta, (list, tuple)) or len(delta) != 2:
                raise ValueError(f"{touche_id}: position_mm est absent ou null")
            position = (px + float(delta[0]), py + float(delta[1]))
        else:
            if "colonne" not in touche or "ligne" not in touche:
                raise ValueError(f"{touche_id}: ni anchor ni colonne/ligne")
            colonne = int(touche["colonne"])
            ligne = int(touche["ligne"])
            x = x_ancre + (colonne - colonne_ancre) * pas
            y = (
                y_ancre
                + (ligne - ligne_ancre) * pas
                + decalage.get(colonne, 0.0)
                - decalage.get(colonne_ancre, 0.0)
            )
            position = (x, y)
        cache[touche_id] = position
        return position

    return {touche_id: calculer(touche_id) for touche_id in touches}


def _ajouter_paire(
    paires: set[tuple[str, str]],
    modele: dict[str, Any],
    touches: dict[str, dict[str, Any]],
    a: str,
    b: str,
    source: str,
) -> None:
    if a not in touches or b not in touches:
        raise ValueError(f"{source}: touche inconnue dans la paire {a} / {b}")
    if a == b:
        raise ValueError(f"{source}: une paire ne peut pas contenir deux fois {a}")
    doigt_a = doigt_touche(modele, a)
    doigt_b = doigt_touche(modele, b)
    if doigt_a != doigt_b:
        raise ValueError(
            f"{source}: {a} ({doigt_a}) et {b} ({doigt_b}) n'appartiennent pas au même doigt"
        )
    paires.add(tuple(sorted((a, b))))


def _index_grille(touches: dict[str, dict[str, Any]]) -> dict[tuple[int, int], str]:
    index: dict[tuple[int, int], str] = {}
    for touche_id, touche in touches.items():
        if "colonne" not in touche or "ligne" not in touche:
            continue
        cle = (int(touche["colonne"]), int(touche["ligne"]))
        if cle in index:
            raise ValueError(f"deux touches occupent la colonne {cle[0]}, ligne {cle[1]}")
        index[cle] = touche_id
    return index


def paires_un_doigt(modele: dict[str, Any]) -> list[tuple[str, str]]:
    configuration = modele.get("deux_touches_un_doigt")
    touches = _touches(modele)
    paires: set[tuple[str, str]] = set()

    if configuration is None:
        return []
    if isinstance(configuration, list):
        for paire in configuration:
            if not isinstance(paire, (list, tuple)) or len(paire) != 2:
                raise ValueError("deux_touches_un_doigt: chaque paire doit contenir deux identifiants")
            _ajouter_paire(paires, modele, touches, str(paire[0]), str(paire[1]), "liste explicite")
        return sorted(paires)
    if not isinstance(configuration, dict):
        raise ValueError("deux_touches_un_doigt doit être une liste ou un objet avec 'regles'")

    regles = configuration.get("regles") or []
    if not isinstance(regles, list):
        raise ValueError("deux_touches_un_doigt.regles doit être une liste")

    index_grille = _index_grille(touches)
    repos = touches_repos(modele)
    positions_cache: dict[str, tuple[float, float]] | None = None

    for regle in regles:
        if not isinstance(regle, dict):
            raise ValueError("chaque règle de deux_touches_un_doigt doit être un objet")
        type_regle = regle.get("type")

        if type_regle == "repos_et_voisins":
            if regle.get("meme_doigt", True) is not True:
                raise ValueError("repos_et_voisins: meme_doigt doit rester true")
            ecart_ligne = int(regle.get("ecart_ligne", 1))
            ecart_colonne = int(regle.get("ecart_colonne", 1))
            if ecart_ligne < 1 or ecart_colonne < 1:
                raise ValueError("repos_et_voisins: les écarts doivent être positifs")
            for repos_id in repos:
                touche_repos = touches[repos_id]
                if "colonne" not in touche_repos or "ligne" not in touche_repos:
                    continue
                colonne = int(touche_repos["colonne"])
                ligne = int(touche_repos["ligne"])
                doigt = doigt_touche(modele, repos_id)
                for touche_id, touche in touches.items():
                    if touche_id == repos_id or "colonne" not in touche or "ligne" not in touche:
                        continue
                    dc = abs(int(touche["colonne"]) - colonne)
                    dl = abs(int(touche["ligne"]) - ligne)
                    if (dc == 0 and dl == ecart_ligne) or (dl == 0 and dc == ecart_colonne):
                        if doigt_touche(modele, touche_id) != doigt:
                            continue
                        _ajouter_paire(
                            paires, modele, touches, repos_id, touche_id, "repos_et_voisins"
                        )
            continue

        if type_regle == "paires_verticales":
            colonnes_cfg = regle.get("colonnes")
            if colonnes_cfg == "repos":
                colonnes = sorted(
                    {
                        int(touches[repos_id]["colonne"])
                        for repos_id in repos
                        if "colonne" in touches[repos_id]
                    }
                )
            elif isinstance(colonnes_cfg, list):
                colonnes = sorted({int(colonne) for colonne in colonnes_cfg})
            else:
                raise ValueError("paires_verticales: colonnes doit être 'repos' ou une liste")
            lignes = [int(ligne) for ligne in (regle.get("lignes") or [])]
            if len(lignes) < 2:
                raise ValueError("paires_verticales: il faut au moins deux lignes")
            for ligne_a, ligne_b in zip(lignes, lignes[1:]):
                if abs(ligne_b - ligne_a) != 1:
                    raise ValueError("paires_verticales: les lignes doivent être voisines")
                for colonne in colonnes:
                    a = index_grille.get((colonne, ligne_a))
                    b = index_grille.get((colonne, ligne_b))
                    if a is None or b is None:
                        continue
                    _ajouter_paire(paires, modele, touches, a, b, "paires_verticales")
            continue

        if type_regle == "pouces_juxtaposes":
            pouces = [str(touche["id"]) for touche in (modele.get("touches_pouce") or [])]
            if len(pouces) < 2:
                continue
            if positions_cache is None:
                positions_cache = positions(modele)
            pouces.sort(key=lambda tid: (positions_cache[tid][0], positions_cache[tid][1]))
            for a, b in zip(pouces, pouces[1:]):
                _ajouter_paire(paires, modele, touches, a, b, "pouces_juxtaposes")
            continue

        raise ValueError(f"type de règle inconnu pour deux_touches_un_doigt : {type_regle}")

    return sorted(paires)


def _nombre_connu(valeur: Any, chemin: str) -> float:
    if valeur is None:
        raise ValueError(f"{chemin} est absent ou null dans la configuration : valeur inconnue")
    return float(valeur)


def effort_touche(modele: dict[str, Any], touche_id: str) -> float:
    touches = _touches(modele)
    if touche_id not in touches:
        raise ValueError(f"touche inconnue : {touche_id}")
    effort = touches[touche_id].get("effort")
    if effort is None:
        raise ValueError(f"l'effort de la touche {touche_id} est null : valeur inconnue")
    effort = float(effort)
    if not 1.0 <= effort <= 10.0:
        raise ValueError(f"l'effort de {touche_id} doit être entre 1 et 10, trouvé {effort}")
    return effort


def agilite_doigt(modele: dict[str, Any], doigt: str) -> float:
    agilites = modele.get("agilite") or {}
    if doigt not in agilites:
        raise ValueError(f"agilité inconnue pour le doigt {doigt}")
    agilite = _nombre_connu(agilites[doigt], f"agilite.{doigt}")
    if agilite <= 0:
        raise ValueError(f"agilite.{doigt} doit être strictement positive")
    return agilite


def distance_mm(
    modele: dict[str, Any],
    a: str,
    b: str,
    positions_cache: dict[str, tuple[float, float]] | None = None,
) -> float:
    if positions_cache is None:
        positions_cache = positions(modele)
    if a not in positions_cache or b not in positions_cache:
        raise ValueError(f"touche inconnue pour la distance : {a} ou {b}")
    xa, ya = positions_cache[a]
    xb, yb = positions_cache[b]
    return math.hypot(xb - xa, yb - ya)


def _poids(ergonomie: dict[str, Any]) -> tuple[float, float, float]:
    deplacement = ergonomie.get("deplacement")
    if not isinstance(deplacement, dict):
        raise ValueError("ergonomie: la section deplacement est absente")
    return (
        _nombre_connu(deplacement.get("poids_effort"), "deplacement.poids_effort"),
        _nombre_connu(deplacement.get("poids_deplacement"), "deplacement.poids_deplacement"),
        _nombre_connu(deplacement.get("exposant"), "deplacement.exposant"),
    )


def cout_geste(
    modele: dict[str, Any],
    ergonomie: dict[str, Any],
    doigt: str,
    de: str,
    vers: str,
    simultane: bool = False,
) -> float:
    """Coût d'un geste du même doigt entre deux touches différentes."""
    if de == vers:
        raise ValueError(
            "cout_geste attend deux touches différentes ; utiliser cout_repetition pour une répétition"
        )
    if doigt_touche(modele, de) != doigt or doigt_touche(modele, vers) != doigt:
        raise ValueError(f"{de} et {vers} ne relèvent pas toutes deux du doigt {doigt}")
    poids_effort, poids_deplacement, exposant = _poids(ergonomie)
    effort_de = effort_touche(modele, de)
    effort_vers = effort_touche(modele, vers)
    distance = 0.0 if simultane else distance_mm(modele, de, vers)
    pas = _nombre_connu(modele.get("pas_mm"), "pas_mm")
    if pas <= 0:
        raise ValueError("pas_mm doit être strictement positif")
    if exposant <= 0:
        raise ValueError("deplacement.exposant doit être strictement positif")
    cout = (
        poids_effort * (effort_de + effort_vers)
        + poids_deplacement * (distance / pas) ** exposant
    )
    return cout / agilite_doigt(modele, doigt)


def cout_repetition(
    modele: dict[str, Any], ergonomie: dict[str, Any], doigt: str, touche: str
) -> float:
    """Coût de base d'une touche répétée : un seul effort, sans terme de distance."""
    if doigt_touche(modele, touche) != doigt:
        raise ValueError(f"{touche} ne relève pas du doigt {doigt}")
    poids_effort, _, _ = _poids(ergonomie)
    return poids_effort * effort_touche(modele, touche) / agilite_doigt(modele, doigt)


def cout_paire_simultane(
    modele: dict[str, Any], ergonomie: dict[str, Any], a: str, b: str
) -> float:
    doigt = doigt_touche(modele, a)
    if doigt_touche(modele, b) != doigt:
        raise ValueError(f"{a} et {b} n'appartiennent pas au même doigt")
    paires = {tuple(sorted(paire)) for paire in paires_un_doigt(modele)}
    if tuple(sorted((a, b))) not in paires:
        raise ValueError(f"la paire {a} / {b} n'est pas autorisée par deux_touches_un_doigt")
    return cout_geste(modele, ergonomie, doigt, a, b, simultane=True)


def _nulls(valeur: Any, prefixe: str) -> list[str]:
    trouves: list[str] = []
    if isinstance(valeur, dict):
        for cle, contenu in valeur.items():
            chemin = f"{prefixe}.{cle}"
            if contenu is None:
                trouves.append(chemin)
            else:
                trouves.extend(_nulls(contenu, chemin))
    elif isinstance(valeur, list):
        for index, contenu in enumerate(valeur):
            chemin = f"{prefixe}[{index}]"
            if contenu is None:
                trouves.append(chemin)
            else:
                trouves.extend(_nulls(contenu, chemin))
    return trouves


def valider_modele(
    modele: dict[str, Any], ergonomie: dict[str, Any] | None = None
) -> dict[str, Any]:
    touches = _touches(modele)
    positions_cache = positions(modele)
    paires = paires_un_doigt(modele)

    repos_par_doigt: dict[str, list[str]] = {}
    for repos_id in touches_repos(modele):
        doigt = doigt_touche(modele, repos_id)
        repos_par_doigt.setdefault(doigt, []).append(repos_id)
    doigts_attendus = set((modele.get("agilite") or {}).keys()) | set(repos_par_doigt)
    for doigt in sorted(doigts_attendus):
        identifiants = repos_par_doigt.get(doigt, [])
        if len(identifiants) != 1:
            raise ValueError(
                f"le doigt {doigt} doit avoir exactement une touche de repos, trouvé : {identifiants}"
            )

    for touche_id, touche in touches.items():
        if touche.get("effort") is not None:
            effort_touche(modele, touche_id)

    for doigt, agilite in (modele.get("agilite") or {}).items():
        if agilite is not None and float(agilite) <= 0:
            raise ValueError(f"agilite.{doigt} doit être strictement positive")

    nulls = _nulls(modele, "geometrie")
    if ergonomie is not None:
        nulls.extend(_nulls(ergonomie, "ergonomie"))
    return {
        "touches": len(touches),
        "positions": positions_cache,
        "paires": paires,
        "nulls": nulls,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="commande", required=True)

    p = sub.add_parser("paires", help="Afficher les paires à un doigt déduites des règles")
    p.add_argument("modele")

    p = sub.add_parser("valider", help="Contrôler un modèle de géométrie")
    p.add_argument("modele")
    p.add_argument("--ergonomie", default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    modele = charger_yaml(args.modele)
    if args.commande == "paires":
        paires = paires_un_doigt(modele)
        for a, b in paires:
            print(f"{a} + {b}")
        print(f"{len(paires)} paires")
        return 0
    if args.commande == "valider":
        ergonomie = charger_yaml(args.ergonomie) if args.ergonomie else None
        resultat = valider_modele(modele, ergonomie)
        print(f"{resultat['touches']} touches, {len(resultat['paires'])} paires à un doigt")
        if resultat["nulls"]:
            print("Valeurs encore inconnues (null) :")
            for chemin in resultat["nulls"]:
                print(f"  - {chemin}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
