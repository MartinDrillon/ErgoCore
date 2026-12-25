#!/usr/bin/env python3
"""Schéma 2D interactif d'un clavier décrit dans config/geometry/.

Le script lit une géométrie YAML (positions, doigts, efforts, touches de pouce)
et, facultativement, une disposition de touches YAML ou JSON (contenu de chaque
touche). Il produit une page HTML autonome avec un SVG interactif :

  python src/schema_clavier.py config/geometry/_modele.yaml
  # -> reports/outils/schema-clavier.html par défaut

  python src/schema_clavier.py config/geometry/_modele.yaml \
      --disposition reports/2026-12-25_essai/disposition/essai_01.json
  # -> reports/2026-12-25_essai/disposition/essai_01.html par défaut

La page permet de cliquer une touche pour modifier son contenu, mesurer une
distance en millimètres, exporter la disposition en JSON et l'importer à nouveau.
Aucune géométrie n'est codée en dur : tout vient du fichier de géométrie.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable

try:
    import yaml
except ImportError as exc:  # pragma: no cover - dépend de l'environnement
    raise SystemExit("PyYAML est nécessaire pour lire config/ (voir requirements.txt).") from exc

try:
    from geometrie import charger_yaml, doigt_touche, paires_un_doigt, positions
except ImportError:  # permet d'importer le module depuis un autre dossier
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from geometrie import charger_yaml, doigt_touche, paires_un_doigt, positions  # type: ignore


MAINS = ("droite", "gauche")
CHAMPS_DISPOSITION = {"nom", "description", "statut", "date", "touches"}
CHAMPS_TOUCHE = {"contenu", "couleur", "commentaire"}
COULEUR_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

COULEURS_DOIGTS = {
    "index": "#cfe3ff",
    "majeur": "#d8f2d0",
    "annulaire": "#ffe6b8",
    "auriculaire": "#f7d2e3",
    "pouce": "#ded3ff",
}
COULEUR_DEFAUT = "#e5e7eb"


def _touches_modele(modele: dict[str, Any]) -> dict[str, dict[str, Any]]:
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


def _mains_disponibles(modele: dict[str, Any]) -> list[str]:
    return ["droite", "gauche"] if bool(modele.get("symetrique", False)) else ["droite"]


def _texte_nombre(valeur: float | int) -> str:
    if isinstance(valeur, bool):
        return str(valeur)
    if isinstance(valeur, (int, float)):
        arrondi = round(float(valeur), 4)
        if arrondi == int(arrondi):
            return str(int(arrondi))
        return f"{arrondi:g}".replace(",", ".")
    return str(valeur)


def _contraste(couleur: str) -> str:
    """Choisit un texte sombre ou clair lisible sur une couleur hexadécimale."""
    c = couleur.lstrip("#")
    if len(c) == 3:
        c = "".join(caractere * 2 for caractere in c)
    try:
        r, g, b = (int(c[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return "#111827"
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "#111827" if luminance > 0.58 else "#ffffff"


def _normaliser_entree(brut: Any, ou: str) -> dict[str, Any]:
    if brut is None:
        return {}
    if isinstance(brut, (str, int, float)) and not isinstance(brut, bool):
        contenu = str(brut)
        return {"contenu": contenu} if contenu else {}
    if not isinstance(brut, dict):
        raise ValueError(f"{ou}: contenu de touche invalide (texte ou objet attendu)")
    inconnus = set(brut) - CHAMPS_TOUCHE
    if inconnus:
        raise ValueError(
            f"{ou}: champ(s) inconnu(s) {sorted(inconnus)} ; champs permis : {sorted(CHAMPS_TOUCHE)}"
        )
    entree: dict[str, Any] = {}
    if brut.get("contenu") is not None:
        entree["contenu"] = str(brut["contenu"])
    if brut.get("commentaire") is not None:
        entree["commentaire"] = str(brut["commentaire"])
    couleur = brut.get("couleur")
    if couleur is not None and str(couleur) != "":
        couleur = str(couleur)
        if not COULEUR_HEX.match(couleur):
            raise ValueError(f"{ou}: couleur invalide {couleur!r} (format #rgb ou #rrggbb attendu)")
        entree["couleur"] = couleur.lower()
    return {cle: valeur for cle, valeur in entree.items() if valeur not in ("", None)}


def normaliser_disposition(
    brut: dict[str, Any] | None,
    modele: dict[str, Any],
    nom_defaut: str = "sans_titre",
) -> dict[str, Any]:
    """Valide et met une disposition au format canonique (une carte par main)."""
    if brut is None:
        brut = {}
    if not isinstance(brut, dict):
        raise ValueError("une disposition doit être un objet YAML/JSON")
    inconnus = set(brut) - CHAMPS_DISPOSITION
    if inconnus:
        raise ValueError(
            f"champ(s) de disposition inconnu(s) : {sorted(inconnus)} ; "
            f"champs permis : {sorted(CHAMPS_DISPOSITION)}"
        )

    ids_connus = set(_touches_modele(modele))
    mains = _mains_disponibles(modele)
    touches_brutes = brut.get("touches") or {}
    if not isinstance(touches_brutes, dict):
        raise ValueError("disposition.touches doit être un objet")

    # Deux écritures acceptées :
    #   touches: {droite: {...}, gauche: {...}}   (recommandée, une main par bloc)
    #   touches: {c3_l0: "Do3", ...}               (raccourci appliqué aux mains décrites)
    par_main = bool(touches_brutes) and all(
        cle in MAINS and (valeur is None or isinstance(valeur, dict))
        for cle, valeur in touches_brutes.items()
    )
    if not touches_brutes:
        blocs: dict[str, dict[str, Any]] = {main: {} for main in mains}
    elif par_main:
        blocs = {}
        for main, contenu_main in touches_brutes.items():
            if main not in mains:
                raise ValueError(
                    f"la main {main!r} n'existe pas dans cette géométrie "
                    f"(mains disponibles : {mains})"
                )
            if contenu_main is None:
                contenu_main = {}
            if not isinstance(contenu_main, dict):
                raise ValueError(f"disposition.touches.{main} doit être un objet")
            blocs[main] = contenu_main
        for main in mains:
            blocs.setdefault(main, {})
    else:
        blocs = {main: dict(touches_brutes) for main in mains}

    touches_normalisees: dict[str, dict[str, dict[str, Any]]] = {}
    for main in mains:
        bloc = blocs.get(main, {})
        normalise: dict[str, dict[str, Any]] = {}
        for identifiant, entree in bloc.items():
            identifiant = str(identifiant)
            if identifiant not in ids_connus:
                raise ValueError(
                    f"disposition: touche inconnue {identifiant!r} pour la main {main}"
                )
            entree_normalisee = _normaliser_entree(
                entree, f"disposition.touches.{main}.{identifiant}"
            )
            if entree_normalisee:
                normalise[identifiant] = entree_normalisee
        touches_normalisees[main] = normalise

    return {
        "nom": str(brut.get("nom") or nom_defaut),
        "description": str(brut.get("description") or ""),
        "statut": str(brut.get("statut") or ""),
        "date": str(brut.get("date") or ""),
        "touches": touches_normalisees,
    }


def charger_disposition(
    chemin: str | Path | None,
    modele: dict[str, Any],
    nom_defaut: str | None = None,
) -> dict[str, Any]:
    if chemin is None:
        return normaliser_disposition({}, modele, nom_defaut or "sans_titre")
    chemin = Path(chemin)
    with open(chemin, encoding="utf-8") as fichier:
        if chemin.suffix.lower() == ".json":
            brut = json.load(fichier)
        else:
            brut = yaml.safe_load(fichier)
    return normaliser_disposition(brut or {}, modele, nom_defaut or chemin.stem)


def _enveloppe_convexe(points: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
    uniques = sorted({(round(x, 4), round(y, 4)) for x, y in points})
    if len(uniques) <= 2:
        return uniques

    def produit(o: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    bas: list[tuple[float, float]] = []
    for point in uniques:
        while len(bas) >= 2 and produit(bas[-2], bas[-1], point) <= 0:
            bas.pop()
        bas.append(point)
    haut: list[tuple[float, float]] = []
    for point in reversed(uniques):
        while len(haut) >= 2 and produit(haut[-2], haut[-1], point) <= 0:
            haut.pop()
        haut.append(point)
    return bas[:-1] + haut[:-1]


def _fmt_viewbox(points: Iterable[tuple[float, float]]) -> str:
    points = list(points)
    min_x = min(x for x, _ in points)
    max_x = max(x for x, _ in points)
    min_y = min(y for _, y in points)
    max_y = max(y for _, y in points)
    largeur = max(max_x - min_x, 1.0)
    hauteur = max(max_y - min_y, 1.0)
    return f"{min_x:.2f} {min_y:.2f} {largeur:.2f} {hauteur:.2f}"


def preparer_schema(
    modele: dict[str, Any],
    disposition: dict[str, Any] | None = None,
    espace_central_mm: float | None = None,
    taille_touche_mm: float | None = None,
) -> dict[str, Any]:
    """Calcule tout ce qu'il faut pour dessiner et manipuler le clavier."""
    pas = modele.get("pas_mm")
    if pas is None:
        raise ValueError("pas_mm est absent ou null : position impossible à calculer")
    pas = float(pas)
    if pas <= 0:
        raise ValueError("pas_mm doit être strictement positif")

    position_modele = positions(modele)
    touches_brutes = _touches_modele(modele)
    mains = _mains_disponibles(modele)
    disposition_normalisee = normaliser_disposition(disposition or {}, modele)

    # L'espace central ne change rien aux distances du modèle : c'est uniquement
    # une valeur d'affichage entre les deux moitiés du clavier split. Par défaut,
    # deux pas laissent une séparation lisible entre les deux enveloppes.
    if espace_central_mm is None:
        espace_central_mm = pas * 2
    espace_central_mm = float(espace_central_mm)
    if espace_central_mm < 0:
        raise ValueError("l'espace central d'affichage doit être positif ou nul")

    if taille_touche_mm is None:
        taille_touche_mm = pas * 0.92
    taille_touche_mm = float(taille_touche_mm)
    if taille_touche_mm <= 0:
        raise ValueError("la taille de touche doit être strictement positive")

    x_min = min(x for x, _ in position_modele.values())
    x_max = max(x for x, _ in position_modele.values())
    centre = (x_min + x_max) / 2.0
    symetrique = "gauche" in mains

    touches: list[dict[str, Any]] = []
    coordonnees_rendu: dict[str, tuple[float, float]] = {}
    for identifiant in sorted(touches_brutes):
        x_orig, y_orig = position_modele[identifiant]
        doigt = doigt_touche(modele, identifiant)
        touche_brute = touches_brutes[identifiant]
        effort = touche_brute.get("effort")
        effort_texte = "?" if effort is None else _texte_nombre(effort)
        statut = str(touche_brute.get("statut") or "note")
        if statut not in ("note", "commande", "optionnelle"):
            statut = "note"
        for main in mains:
            if symetrique:
                if main == "droite":
                    x = (x_orig - x_min) + espace_central_mm / 2.0
                else:
                    x = -(x_orig - x_min) - espace_central_mm / 2.0
            else:
                x = x_orig - centre
            y = -y_orig  # SVG descend ; dans le modèle, y augmente en s'éloignant du poignet
            cle = f"{main}:{identifiant}"
            coordonnees_rendu[cle] = (x, y)
            touches.append(
                {
                    "cle": cle,
                    "id": identifiant,
                    "main": main,
                    "doigt": doigt,
                    "x": x,
                    "y": y,
                    "x_original_mm": x_orig,
                    "y_original_mm": y_orig,
                    "effort": None if effort is None else float(effort),
                    "effort_texte": effort_texte,
                    "repos": touche_brute.get("repos") is True,
                    "statut": statut,
                    "colonne": touche_brute.get("colonne"),
                    "ligne": touche_brute.get("ligne"),
                    "largeur": taille_touche_mm,
                    "hauteur": taille_touche_mm,
                }
            )

    marge_enveloppe = pas * 0.22
    enveloppes: dict[str, list[list[float]]] = {}
    for main in mains:
        points: list[tuple[float, float]] = []
        for touche in touches:
            if touche["main"] != main:
                continue
            demi_l = touche["largeur"] / 2.0 + marge_enveloppe
            demi_h = touche["hauteur"] / 2.0 + marge_enveloppe
            for dx in (-demi_l, demi_l):
                for dy in (-demi_h, demi_h):
                    points.append((touche["x"] + dx, touche["y"] + dy))
        enveloppes[main] = [[round(x, 3), round(y, 3)] for x, y in _enveloppe_convexe(points)]

    paires: list[dict[str, Any]] = []
    for a, b in paires_un_doigt(modele):
        for main in mains:
            xa, ya = coordonnees_rendu[f"{main}:{a}"]
            xb, yb = coordonnees_rendu[f"{main}:{b}"]
            paires.append(
                {"main": main, "a": a, "b": b, "x1": xa, "y1": ya, "x2": xb, "y2": yb}
            )

    def points_vue(mains_vue: list[str]) -> list[tuple[float, float]]:
        points: list[tuple[float, float]] = []
        for main in mains_vue:
            points.extend((float(x), float(y)) for x, y in enveloppes.get(main, []))
        if not points:
            points = [(0.0, 0.0)]
        marge_vue = pas * 0.25
        xs = [x for x, _ in points]
        ys = [y for _, y in points]
        return [
            (min(xs) - marge_vue, min(ys) - marge_vue),
            (max(xs) + marge_vue, max(ys) + marge_vue),
        ]

    vues: dict[str, str] = {"droite": _fmt_viewbox(points_vue(["droite"]))}
    if symetrique:
        vues["gauche"] = _fmt_viewbox(points_vue(["gauche"]))
        vues["deux"] = _fmt_viewbox(points_vue(["droite", "gauche"]))

    return {
        "geometrie": {
            "nom": str(modele.get("nom") or "clavier"),
            "description": str(modele.get("description") or ""),
            "symetrique": symetrique,
            "pas_mm": pas,
            "espace_central_mm": espace_central_mm,
            "taille_touche_mm": taille_touche_mm,
            "marge_enveloppe_mm": marge_enveloppe,
            "nb_touches_par_main": len(touches_brutes),
            "mains": mains,
        },
        "disposition": disposition_normalisee,
        "touches": touches,
        "enveloppes": enveloppes,
        "paires": paires,
        "vues": vues,
        "couleurs_doigts": COULEURS_DOIGTS,
        "couleur_defaut": COULEUR_DEFAUT,
    }


def _taille_police_contenu(contenu: str, largeur_touche: float) -> float:
    longueur = max(len(contenu.replace("\n", " ").strip()), 1)
    usable = max(largeur_touche - 2.8, 1.0)
    return max(1.5, min(4.4, usable / (0.6 * longueur)))


def _points_svg(points: list[list[float]]) -> str:
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in points)


def rendre_svg(donnees: dict[str, Any]) -> str:
    """Produit le SVG initial (sans JavaScript) pour l'affichage et les tests."""
    geometrie = donnees["geometrie"]
    disposition = donnees["disposition"]
    marge = geometrie["taille_touche_mm"] * 0.16
    morceaux: list[str] = []

    vue_initiale = donnees["vues"].get("deux") or donnees["vues"]["droite"]
    morceaux.append(
        f'<svg id="schema" xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{vue_initiale}" role="img" '
        f'aria-label="Schéma du clavier {html.escape(geometrie["nom"])}">'
    )
    morceaux.append('<g id="calque-enveloppes">')
    for main in geometrie["mains"]:
        points = donnees["enveloppes"].get(main, [])
        if points:
            morceaux.append(
                f'<g class="groupe-enveloppe" data-main="{main}">'
                f'<polygon class="enveloppe" data-main="{main}" '
                f'points="{_points_svg(points)}"/></g>'
            )
    morceaux.append("</g>")

    morceaux.append('<g id="calque-paires" class="calque-paires">')
    for paire in donnees["paires"]:
        morceaux.append(
            f'<line class="paire" data-main="{paire["main"]}" '
            f'x1="{paire["x1"]:.2f}" y1="{paire["y1"]:.2f}" '
            f'x2="{paire["x2"]:.2f}" y2="{paire["y2"]:.2f}"/>'
        )
    morceaux.append("</g>")

    morceaux.append('<g id="calque-touches">')
    for touche in donnees["touches"]:
        main = touche["main"]
        identifiant = touche["id"]
        cle = touche["cle"]
        entree = disposition["touches"].get(main, {}).get(identifiant, {})
        contenu = str(entree.get("contenu") or "").replace("\n", " ")
        couleur = str(entree.get("couleur") or COULEURS_DOIGTS.get(touche["doigt"], COULEUR_DEFAUT))
        couleur_texte = _contraste(couleur)
        x, y = touche["x"], touche["y"]
        w, h = touche["largeur"], touche["hauteur"]
        classes = ["touche", f"statut-{touche['statut']}"]
        if touche["repos"]:
            classes.append("repos")
        nom_main = "Main droite" if main == "droite" else "Main gauche"
        titre = f"{nom_main} · {identifiant} · {touche['doigt']}"
        if touche["repos"]:
            titre += " · repos"
        titre += f" · effort {touche['effort_texte']}"
        if contenu:
            titre += f" · {contenu}"
        aria = titre
        morceaux.append(
            f'<g class="{" ".join(classes)}" tabindex="0" role="button" '
            f'data-main="{main}" data-id="{html.escape(identifiant)}" '
            f'data-cle="{html.escape(cle)}" aria-label="{html.escape(aria)}">'
        )
        morceaux.append(f"<title>{html.escape(titre)}</title>")
        morceaux.append(
            f'<rect class="touche-fond" x="{x - w / 2:.2f}" y="{y - h / 2:.2f}" '
            f'width="{w:.2f}" height="{h:.2f}" rx="{marge:.2f}" '
            f'style="fill:{html.escape(couleur)};color:{html.escape(couleur_texte)}"/>'
        )
        if touche["repos"]:
            morceaux.append(
                f'<circle class="touche-repos" cx="{x + w / 2 - 3.1:.2f}" '
                f'cy="{y - h / 2 + 3.1:.2f}" r="1.15"/>'
            )
        morceaux.append(
            f'<text class="touche-id" x="{x:.2f}" y="{y - h * 0.30:.2f}" '
            f'text-anchor="middle" dominant-baseline="middle" '
            f'style="fill:{html.escape(couleur_texte)}">{html.escape(identifiant)}</text>'
        )
        police = _taille_police_contenu(contenu, w)
        morceaux.append(
            f'<text class="touche-contenu" x="{x:.2f}" y="{y + 0.4:.2f}" '
            f'text-anchor="middle" dominant-baseline="middle" '
            f'style="font-size:{police:.2f}px;fill:{html.escape(couleur_texte)}">'
            f"{html.escape(contenu)}</text>"
        )
        morceaux.append(
            f'<text class="touche-effort" x="{x:.2f}" y="{y + h * 0.30:.2f}" '
            f'text-anchor="middle" dominant-baseline="middle" '
            f'style="fill:{html.escape(couleur_texte)};opacity:0.78">E{touche["effort_texte"]}</text>'
        )
        morceaux.append("</g>")
    morceaux.append("</g>")
    morceaux.append('<g id="calque-mesure" class="calque-mesure"></g>')
    morceaux.append("</svg>")
    return "\n".join(morceaux)


def _options_vues(donnees: dict[str, Any]) -> str:
    options = []
    if "deux" in donnees["vues"]:
        options.append(("deux", "Deux mains"))
        options.append(("droite", "Main droite"))
        options.append(("gauche", "Main gauche"))
    else:
        options.append(("droite", "Main décrite"))
    return "".join(
        f'<option value="{valeur}">{html.escape(libelle)}</option>' for valeur, libelle in options
    )


def generer_html(donnees: dict[str, Any], titre_page: str | None = None) -> str:
    geometrie = donnees["geometrie"]
    disposition = donnees["disposition"]
    titre = titre_page or f"Schéma clavier — {disposition['nom']}"
    sous_titre = f"{geometrie['nom']} · {geometrie['nb_touches_par_main']} touches par main"
    if geometrie["symetrique"]:
        sous_titre += " · affichage symétrique"
    description = disposition["description"] or "Disposition interactive"
    json_donnees = json.dumps(donnees, ensure_ascii=False, separators=(",", ":"))
    json_donnees = (
        json_donnees.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    svg = rendre_svg(donnees)
    page = TEMPLATE_HTML.replace("__BLOC_SCRIPT__", SCRIPT_JS)
    remplacements = {
        "__TITRE_PAGE__": html.escape(titre),
        "__TITRE__": html.escape(disposition["nom"]),
        "__SOUS_TITRE__": html.escape(sous_titre),
        "__DESCRIPTION__": html.escape(description),
        "__STATUT__": html.escape(disposition["statut"]),
        "__OPTIONS_VUE__": _options_vues(donnees),
        "__SVG__": svg,
        "__DONNEES__": json_donnees,
    }
    for cle, valeur in remplacements.items():
        page = page.replace(cle, valeur)
    return page


TEMPLATE_HTML = r"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITRE_PAGE__</title>
<style>
  :root {
    --fond: #f8fafc;
    --panneau: #ffffff;
    --bord: #cbd5e1;
    --texte: #0f172a;
    --doux: #475569;
    --accent: #2563eb;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    color: var(--texte);
    background: var(--fond);
    font-size: 14px;
    line-height: 1.4;
  }
  header.entete {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 16px;
    padding: 10px 16px;
    background: var(--panneau);
    border-bottom: 1px solid var(--bord);
  }
  header.entete h1 { margin: 0; font-size: 18px; }
  .sous-titre { margin: 2px 0 0; color: var(--doux); font-size: 12px; }
  .badges { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1px solid var(--bord);
    background: #f1f5f9;
    font-size: 12px;
    color: var(--doux);
  }
  #badge-statut { background: #fef3c7; border-color: #fcd34d; color: #78350f; }
  #stats { font-size: 12px; color: var(--doux); }
  .outils {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 14px;
    padding: 8px 16px;
    background: #ffffff;
    border-bottom: 1px solid var(--bord);
  }
  .outils label { display: inline-flex; align-items: center; gap: 4px; font-size: 13px; }
  .outils select {
    border: 1px solid var(--bord);
    border-radius: 5px;
    padding: 3px 5px;
    background: #fff;
    font: inherit;
  }
  button {
    font: inherit;
    border: 1px solid var(--bord);
    border-radius: 6px;
    background: #fff;
    color: var(--texte);
    padding: 5px 10px;
    cursor: pointer;
  }
  button:hover { background: #f1f5f9; }
  button:active { background: #e2e8f0; }
  button[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: #fff; }
  .atelier {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 370px;
    min-height: calc(100vh - 92px);
  }
  .zone-schema { min-width: 0; padding: 10px; display: flex; flex-direction: column; gap: 6px; }
  .svg-cadre {
    flex: 1;
    min-height: 420px;
    background: #ffffff;
    border: 1px solid var(--bord);
    border-radius: 8px;
    overflow: hidden;
    position: relative;
  }
  #schema {
    display: block;
    width: 100%;
    height: 100%;
    min-height: 420px;
    cursor: grab;
    touch-action: none;
    user-select: none;
  }
  #schema.mesure-active { cursor: crosshair; }
  .aide { margin: 0; color: var(--doux); font-size: 12px; }
  .panneau {
    background: var(--panneau);
    border-left: 1px solid var(--bord);
    padding: 12px 14px 24px;
    overflow: auto;
    max-height: calc(100vh - 92px);
  }
  .panneau section { border-bottom: 1px solid #e2e8f0; padding-bottom: 10px; margin-bottom: 10px; }
  .panneau section:last-child { border-bottom: 0; }
  .panneau h2 { font-size: 14px; margin: 0 0 6px; }
  .panneau h3 { font-size: 13px; margin: 10px 0 4px; }
  .panneau p { margin: 4px 0; }
  .vide { color: var(--doux); font-size: 13px; }
  .fiche { display: grid; gap: 6px; }
  .fiche dl {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 2px 8px;
    margin: 0;
    font-size: 12px;
  }
  .fiche dt { color: var(--doux); }
  .fiche dd { margin: 0; font-weight: 500; }
  .champ { display: grid; gap: 2px; font-size: 12px; color: var(--doux); }
  .champ input[type="text"], .champ textarea, .champ input[type="color"] {
    font: inherit;
    color: var(--texte);
    border: 1px solid var(--bord);
    border-radius: 5px;
    padding: 4px 6px;
    width: 100%;
    background: #fff;
  }
  .champ textarea { resize: vertical; }
  .ligne-couleur { display: flex; gap: 6px; align-items: center; }
  .ligne-couleur input[type="color"] { width: 42px; height: 30px; padding: 1px; flex: 0 0 auto; }
  .ligne-couleur button { flex: 1; }
  .boutons { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
  .note { color: var(--doux); font-size: 12px; }
  .legende { display: flex; flex-wrap: wrap; gap: 5px 10px; font-size: 12px; }
  .legende span.item { display: inline-flex; align-items: center; gap: 4px; }
  .pastille {
    display: inline-block;
    width: 12px;
    height: 12px;
    border-radius: 3px;
    border: 1px solid #64748b;
  }
  .pastille-repos { border-radius: 50%; background: #fff; border: 1.5px solid #374151; }
  .pastille-commande { background: #fff; border: 1px dashed #374151; }
  .pastille-optionnelle { background: #f1f5f9; border: 1px dotted #64748b; }
  #liste-distances { margin: 4px 0 0; padding-left: 18px; font-size: 12px; }
  .message { min-height: 18px; font-size: 12px; color: #166534; }

  /* SVG */
  .enveloppe {
    fill: #eef2f7;
    stroke: #94a3b8;
    stroke-width: 1.2;
    stroke-linejoin: round;
  }
  .calque-paires { display: none; }
  #schema.afficher-paires .calque-paires { display: inline; }
  .paire {
    stroke: #7c3aed;
    stroke-width: 0.55;
    stroke-dasharray: 1.2 0.9;
    opacity: 0.8;
  }
  .touche { cursor: pointer; outline: none; }
  .touche .touche-fond {
    stroke: #64748b;
    stroke-width: 0.7;
    transition: stroke-width 0.08s;
  }
  .touche:hover .touche-fond { stroke: var(--accent); stroke-width: 1.1; }
  .touche:focus-visible .touche-fond { stroke: var(--accent); stroke-width: 1.5; }
  .touche.selectionnee .touche-fond { stroke: #111827; stroke-width: 1.6; }
  .touche.statut-commande .touche-fond { stroke-dasharray: 1.4 1.0; }
  .touche.statut-optionnelle { opacity: 0.88; }
  .touche.repos .touche-fond { stroke-width: 1.15; }
  .touche-repos { fill: #ffffff; stroke: #374151; stroke-width: 0.6; }
  .touche-id { font-size: 2.25px; fill: #475569; pointer-events: none; }
  .touche-effort { font-size: 2.1px; fill: #64748b; pointer-events: none; }
  .touche-contenu { font-weight: 600; pointer-events: none; }
  #schema.masquer-ids .touche-id { display: none; }
  #schema.masquer-efforts .touche-effort { display: none; }
  #schema.masquer-enveloppes .enveloppe { display: none; }
  .mesure-ligne { stroke: #dc2626; stroke-width: 0.65; stroke-dasharray: 1.5 0.9; }
  .mesure-texte {
    font-size: 3.2px;
    font-weight: 600;
    fill: #991b1b;
    paint-order: stroke;
    stroke: #ffffff;
    stroke-width: 1.1;
  }
  .touche-mesure .touche-fond { stroke: #dc2626; stroke-width: 1.4; }
  @media (max-width: 900px) {
    .atelier { grid-template-columns: 1fr; }
    .panneau { border-left: 0; border-top: 1px solid var(--bord); max-height: none; }
    .svg-cadre { min-height: 360px; }
  }
</style>
</head>
<body>
<header class="entete">
  <div>
    <h1 id="titre-disposition">__TITRE__</h1>
    <p class="sous-titre">__SOUS_TITRE__</p>
  </div>
  <div class="badges">
    <span id="badge-statut" class="badge" hidden>__STATUT__</span>
    <span id="stats"></span>
  </div>
</header>

<div class="outils" role="toolbar" aria-label="Outils du schéma">
  <label>Vue <select id="choix-vue">__OPTIONS_VUE__</select></label>
  <label><input type="checkbox" id="case-ids" checked> Identifiants</label>
  <label><input type="checkbox" id="case-efforts"> Efforts</label>
  <label><input type="checkbox" id="case-enveloppe" checked> Enveloppe</label>
  <label><input type="checkbox" id="case-paires"> Paires à un doigt</label>
  <button type="button" id="bouton-mesure" aria-pressed="false">Mesurer (mm)</button>
  <button type="button" id="bouton-zoom-moins" title="Dézoomer">−</button>
  <button type="button" id="bouton-zoom-plus" title="Zoomer">+</button>
  <button type="button" id="bouton-reset-vue">Recentrer</button>
</div>

<main class="atelier">
  <section class="zone-schema">
    <div class="svg-cadre">
      __SVG__
    </div>
    <p class="aide">
      Cliquez une touche pour modifier son contenu. Glissez le fond pour déplacer la vue,
      molette pour zoomer. Activez « Mesurer (mm) » puis cliquez deux touches.
    </p>
  </section>

  <aside class="panneau">
    <section>
      <h2>Touche sélectionnée</h2>
      <p id="aucune-selection" class="vide">Cliquez une touche sur le schéma.</p>
      <div id="fiche-touche" class="fiche" hidden>
        <dl>
          <dt>Identifiant</dt><dd id="info-id"></dd>
          <dt>Main</dt><dd id="info-main"></dd>
          <dt>Doigt</dt><dd id="info-doigt"></dd>
          <dt>Position modèle</dt><dd id="info-position"></dd>
          <dt>Effort</dt><dd id="info-effort"></dd>
          <dt>Repos</dt><dd id="info-repos"></dd>
          <dt>Statut</dt><dd id="info-statut"></dd>
          <dt>Colonne / ligne</dt><dd id="info-grille"></dd>
        </dl>
        <label class="champ">Contenu de la touche
          <input type="text" id="champ-contenu" placeholder="ex. Do3, commande, silence…">
        </label>
        <label class="champ">Couleur personnalisée
          <span class="ligne-couleur">
            <input type="color" id="champ-couleur">
            <button type="button" id="bouton-couleur-doigt">Couleur du doigt</button>
          </span>
        </label>
        <label class="champ">Commentaire
          <textarea id="champ-commentaire" rows="2" placeholder="optionnel"></textarea>
        </label>
        <div class="boutons">
          <button type="button" id="bouton-effacer-touche">Effacer le contenu</button>
        </div>
        <div id="bloc-pouce" hidden>
          <h3>Distances aux autres touches de pouce</h3>
          <ul id="liste-distances"></ul>
        </div>
      </div>
    </section>

    <section>
      <h2>Disposition</h2>
      <label class="champ">Nom
        <input type="text" id="champ-nom">
      </label>
      <label class="champ" style="margin-top:6px">Statut / note
        <input type="text" id="champ-statut" placeholder="ex. testé le 24/12, à retester…">
      </label>
      <label class="champ" style="margin-top:6px">Description
        <textarea id="champ-description" rows="2"></textarea>
      </label>
      <div class="boutons">
        <button type="button" id="bouton-export">Exporter JSON</button>
        <button type="button" id="bouton-import">Importer JSON</button>
        <input type="file" id="fichier-import" accept=".json,application/json" hidden>
      </div>
      <p class="message" id="message"></p>
      <p class="note">
        Les modifications restent dans cet onglet jusqu'à sa fermeture : exportez le JSON
        pour conserver une copie (par exemple <code>essai_02.json</code>).
      </p>
    </section>

    <section>
      <h2>Légende</h2>
      <div class="legende" id="legende"></div>
      <p class="note" id="note-geometrie"></p>
    </section>

    <section>
      <h2>Aide</h2>
      <p class="note">
        Un clic sélectionne une touche. En mode mesure, deux clics affichent la distance
        en millimètres entre les centres des touches. Les distances affichées pour le pouce
        sont calculées depuis le fichier de géométrie, sans arrondi d'affichage.
      </p>
    </section>
  </aside>
</main>

<script>
__BLOC_SCRIPT__
</script>
</body>
</html>
"""


SCRIPT_JS = r"""const DATA = __DONNEES__;

const COULEURS_DOIGTS = DATA.couleurs_doigts || {};
const COULEUR_DEFAUT = DATA.couleur_defaut || "#e5e7eb";
const MAINS = DATA.geometrie.mains || ["droite"];
const CHAMPS_DISPOSITION = new Set(["nom", "description", "statut", "date", "touches"]);
const CHAMPS_TOUCHE = new Set(["contenu", "couleur", "commentaire"]);
const COULEUR_HEX = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;

const svg = document.getElementById("schema");
const calqueMesure = document.getElementById("calque-mesure");
const carteElements = new Map();
const touchesParCle = new Map();
for (const t of DATA.touches) touchesParCle.set(t.cle, t);
document.querySelectorAll("g.touche").forEach((g) => carteElements.set(g.dataset.cle, g));

const etat = {
  disposition: normaliserDispositionJS(DATA.disposition),
  selection: null,
  mesure: [],
  mesureDistance: null,
  modeMesure: false,
  vue: (DATA.vues.deux ? "deux" : "droite"),
  vueBase: null,
  zoom: { x: 0, y: 0, w: 1, h: 1 },
};

let panEnCours = null;
let enDeplacement = false;
let supprimerClic = false;

function cloneJSON(valeur) {
  return JSON.parse(JSON.stringify(valeur));
}

function normaliserEntreeJS(brut, ou) {
  if (brut === null || brut === undefined) return {};
  if (typeof brut === "string" || typeof brut === "number") {
    const contenu = String(brut);
    return contenu ? { contenu } : {};
  }
  if (typeof brut !== "object" || Array.isArray(brut)) {
    throw new Error(ou + " : contenu de touche invalide");
  }
  for (const cle of Object.keys(brut)) {
    if (!CHAMPS_TOUCHE.has(cle)) {
      throw new Error(ou + " : champ inconnu " + cle);
    }
  }
  const sortie = {};
  if (brut.contenu !== null && brut.contenu !== undefined) sortie.contenu = String(brut.contenu);
  if (brut.commentaire !== null && brut.commentaire !== undefined) {
    sortie.commentaire = String(brut.commentaire);
  }
  if (brut.couleur !== null && brut.couleur !== undefined && String(brut.couleur) !== "") {
    const couleur = String(brut.couleur);
    if (!COULEUR_HEX.test(couleur)) throw new Error(ou + " : couleur invalide " + couleur);
    sortie.couleur = couleur.toLowerCase();
  }
  for (const cle of Object.keys(sortie)) {
    if (sortie[cle] === "" || sortie[cle] === null) delete sortie[cle];
  }
  return sortie;
}

function normaliserDispositionJS(brut) {
  if (brut === null || brut === undefined) brut = {};
  if (typeof brut !== "object" || Array.isArray(brut)) {
    throw new Error("Une disposition doit être un objet JSON.");
  }
  for (const cle of Object.keys(brut)) {
    if (!CHAMPS_DISPOSITION.has(cle)) {
      throw new Error("Champ de disposition inconnu : " + cle);
    }
  }
  const idsConnus = new Set(
    DATA.touches.filter((t) => t.main === "droite").map((t) => t.id)
  );
  const touchesBrutes = brut.touches || {};
  if (typeof touchesBrutes !== "object" || Array.isArray(touchesBrutes)) {
    throw new Error("disposition.touches doit être un objet.");
  }
  const cles = Object.keys(touchesBrutes);
  const parMain = cles.length > 0 && cles.every((cle) =>
    (cle === "droite" || cle === "gauche") &&
    (touchesBrutes[cle] === null ||
      (typeof touchesBrutes[cle] === "object" && !Array.isArray(touchesBrutes[cle])))
  );
  const blocs = {};
  for (const main of MAINS) blocs[main] = {};
  if (cles.length > 0) {
    if (parMain) {
      for (const main of cles) {
        if (!MAINS.includes(main)) {
          throw new Error("La main " + main + " n'existe pas dans cette géométrie.");
        }
        const contenuMain = touchesBrutes[main] || {};
        if (typeof contenuMain !== "object" || Array.isArray(contenuMain)) {
          throw new Error("disposition.touches." + main + " doit être un objet.");
        }
        blocs[main] = contenuMain;
      }
    } else {
      for (const main of MAINS) blocs[main] = { ...touchesBrutes };
    }
  }
  const touches = {};
  for (const main of MAINS) {
    touches[main] = {};
    for (const [identifiant, entree] of Object.entries(blocs[main] || {})) {
      if (!idsConnus.has(identifiant)) {
        throw new Error(
          "Touche inconnue " + identifiant + " pour la main " + main + "."
        );
      }
      const normalisee = normaliserEntreeJS(
        entree,
        "disposition.touches." + main + "." + identifiant
      );
      if (Object.keys(normalisee).length > 0) touches[main][identifiant] = normalisee;
    }
  }
  return {
    nom: String(brut.nom || "sans_titre"),
    description: String(brut.description || ""),
    statut: String(brut.statut || ""),
    date: String(brut.date || ""),
    touches,
  };
}

function formaterNombre(valeur, decimales) {
  const n = Number(valeur);
  if (!Number.isFinite(n)) return "?";
  if (decimales === 0) return String(Math.round(n));
  return n.toFixed(decimales).replace(".", ",");
}

function couleurTexte(couleur) {
  let c = String(couleur || "").replace("#", "");
  if (c.length === 3) c = c.split("").map((x) => x + x).join("");
  if (!/^[0-9a-fA-F]{6}$/.test(c)) return "#111827";
  const r = parseInt(c.slice(0, 2), 16);
  const g = parseInt(c.slice(2, 4), 16);
  const b = parseInt(c.slice(4, 6), 16);
  const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  return luminance > 0.58 ? "#111827" : "#ffffff";
}

function couleurHex6(couleur) {
  let c = String(couleur || "#e5e7eb").replace("#", "");
  if (c.length === 3) c = c.split("").map((x) => x + x).join("");
  if (!/^[0-9a-fA-F]{6}$/.test(c)) return "#e5e7eb";
  return "#" + c.toLowerCase();
}

function taillePoliceContenu(contenu, largeurTouche) {
  const propre = String(contenu || "").replace(/\n/g, " ").trim();
  const longueur = Math.max(propre.length, 1);
  const usable = Math.max(largeurTouche - 2.8, 1);
  return Math.max(1.5, Math.min(4.4, usable / (0.6 * longueur)));
}

function couleurDoigt(touche) {
  return COULEURS_DOIGTS[touche.doigt] || COULEUR_DEFAUT;
}

function entreeDisposition(main, id) {
  const bloc = etat.disposition.touches[main];
  return (bloc && bloc[id]) || {};
}

function assurerEntree(main, id) {
  if (!etat.disposition.touches[main]) etat.disposition.touches[main] = {};
  if (!etat.disposition.touches[main][id]) etat.disposition.touches[main][id] = {};
  return etat.disposition.touches[main][id];
}

function nettoyerEntree(main, id) {
  const bloc = etat.disposition.touches[main];
  if (!bloc || !bloc[id]) return;
  for (const cle of Object.keys(bloc[id])) {
    if (bloc[id][cle] === "" || bloc[id][cle] === null || bloc[id][cle] === undefined) {
      delete bloc[id][cle];
    }
  }
  if (Object.keys(bloc[id]).length === 0) delete bloc[id];
}

function titreTouche(touche, entree) {
  const nomMain = touche.main === "droite" ? "Main droite" : "Main gauche";
  let titre = nomMain + " · " + touche.id + " · " + touche.doigt;
  if (touche.repos) titre += " · repos";
  titre += " · effort " + touche.effort_texte;
  if (entree.contenu) titre += " · " + String(entree.contenu).replace(/\n/g, " ");
  return titre;
}

function majTouche(touche) {
  const g = carteElements.get(touche.cle);
  if (!g) return;
  const entree = entreeDisposition(touche.main, touche.id);
  const couleur = entree.couleur || couleurDoigt(touche);
  const texteCouleur = couleurTexte(couleur);
  const fond = g.querySelector(".touche-fond");
  fond.style.fill = couleur;
  fond.style.color = texteCouleur;
  const contenu = String(entree.contenu || "").replace(/\n/g, " ");
  const elementContenu = g.querySelector(".touche-contenu");
  elementContenu.textContent = contenu;
  elementContenu.style.fontSize = taillePoliceContenu(contenu, touche.largeur).toFixed(2) + "px";
  elementContenu.style.fill = texteCouleur;
  const elementId = g.querySelector(".touche-id");
  if (elementId) elementId.style.fill = texteCouleur;
  const elementEffort = g.querySelector(".touche-effort");
  if (elementEffort) elementEffort.style.fill = texteCouleur;
  const titre = titreTouche(touche, entree);
  const titreSvg = g.querySelector("title");
  if (titreSvg) titreSvg.textContent = titre;
  g.setAttribute("aria-label", titre);
}

function majStats() {
  const remplies = DATA.touches.filter((t) => {
    const entree = entreeDisposition(t.main, t.id);
    return entree.contenu || entree.commentaire || entree.couleur;
  }).length;
  document.getElementById("stats").textContent =
    DATA.geometrie.nb_touches_par_main + " touches par main · " +
    remplies + "/" + DATA.touches.length + " renseignées";
}

function majEntete() {
  const nom = etat.disposition.nom || "sans_titre";
  document.getElementById("titre-disposition").textContent = nom;
  document.title = "Schéma clavier — " + nom;
  const badge = document.getElementById("badge-statut");
  if (etat.disposition.statut) {
    badge.textContent = etat.disposition.statut;
    badge.hidden = false;
  } else {
    badge.hidden = true;
  }
}

function majToutesTouches() {
  for (const touche of DATA.touches) majTouche(touche);
  majStats();
  majEntete();
  majLegende();
}

function majLegende() {
  const conteneur = document.getElementById("legende");
  conteneur.innerHTML = "";
  const ordre = ["index", "pouce", "majeur", "annulaire", "auriculaire"];
  for (const doigt of ordre) {
    if (!(doigt in COULEURS_DOIGTS)) continue;
    const item = document.createElement("span");
    item.className = "item";
    const pastille = document.createElement("span");
    pastille.className = "pastille";
    pastille.style.background = COULEURS_DOIGTS[doigt];
    item.appendChild(pastille);
    item.appendChild(document.createTextNode(" " + doigt));
    conteneur.appendChild(item);
  }
  for (const [classe, texte] of [
    ["pastille-repos", "touche de repos"],
    ["pastille-commande", "commande"],
    ["pastille-optionnelle", "optionnelle"],
  ]) {
    const item = document.createElement("span");
    item.className = "item";
    const pastille = document.createElement("span");
    pastille.className = "pastille " + classe;
    item.appendChild(pastille);
    item.appendChild(document.createTextNode(" " + texte));
    conteneur.appendChild(item);
  }
  const g = DATA.geometrie;
  document.getElementById("note-geometrie").textContent =
    "Pas " + formaterNombre(g.pas_mm, 1) + " mm · " +
    g.nb_touches_par_main + " touches par main · " +
    "espace central d'affichage " + formaterNombre(g.espace_central_mm, 1) +
    " mm (modifiable avec --espace-central-mm, sans effet sur le modèle).";
}

function sauvegarderSession() {
  try {
    const cle = "ergocore:schema:" + DATA.geometrie.nom + ":" + DATA.disposition.nom;
    sessionStorage.setItem(cle, JSON.stringify(etat.disposition));
  } catch (erreur) {
    /* stockage indisponible : l'export reste disponible */
  }
}

function chargerSession() {
  try {
    const cle = "ergocore:schema:" + DATA.geometrie.nom + ":" + DATA.disposition.nom;
    const brut = sessionStorage.getItem(cle);
    if (!brut) return null;
    return normaliserDispositionJS(JSON.parse(brut));
  } catch (erreur) {
    return null;
  }
}

function afficherMessage(texte, erreur) {
  const element = document.getElementById("message");
  element.textContent = texte || "";
  element.style.color = erreur ? "#b91c1c" : "#166534";
}

function selectionner(cle) {
  if (etat.selection && carteElements.get(etat.selection)) {
    carteElements.get(etat.selection).classList.remove("selectionnee");
  }
  etat.selection = cle;
  const fiche = document.getElementById("fiche-touche");
  const vide = document.getElementById("aucune-selection");
  if (!cle) {
    fiche.hidden = true;
    vide.hidden = false;
    return;
  }
  const touche = touchesParCle.get(cle);
  const g = carteElements.get(cle);
  if (!touche || !g) return;
  g.classList.add("selectionnee");
  fiche.hidden = false;
  vide.hidden = true;
  const entree = entreeDisposition(touche.main, touche.id);
  document.getElementById("info-id").textContent = touche.id;
  document.getElementById("info-main").textContent =
    touche.main === "droite" ? "Droite" : "Gauche";
  document.getElementById("info-doigt").textContent = touche.doigt;
  document.getElementById("info-position").textContent =
    "x = " + formaterNombre(touche.x_original_mm, 1) + " mm ; y = " +
    formaterNombre(touche.y_original_mm, 1) + " mm";
  document.getElementById("info-effort").textContent = touche.effort_texte;
  document.getElementById("info-repos").textContent = touche.repos ? "oui" : "non";
  document.getElementById("info-statut").textContent = touche.statut;
  document.getElementById("info-grille").textContent =
    touche.colonne !== null && touche.colonne !== undefined
      ? "col " + touche.colonne + " / ligne " + touche.ligne
      : "— (hors grille)";
  document.getElementById("champ-contenu").value = entree.contenu || "";
  document.getElementById("champ-commentaire").value = entree.commentaire || "";
  const couleur = entree.couleur || couleurDoigt(touche);
  document.getElementById("champ-couleur").value = couleurHex6(couleur);
  majDistancesPouce(touche);
}

function majDistancesPouce(touche) {
  const bloc = document.getElementById("bloc-pouce");
  const liste = document.getElementById("liste-distances");
  liste.innerHTML = "";
  if (touche.doigt !== "pouce") {
    bloc.hidden = true;
    return;
  }
  bloc.hidden = false;
  const autres = DATA.touches.filter((t) =>
    t.main === touche.main && t.doigt === "pouce" && t.id !== touche.id
  );
  if (autres.length === 0) {
    const li = document.createElement("li");
    li.textContent = "aucune autre touche de pouce";
    liste.appendChild(li);
    return;
  }
  const distances = autres.map((t) => ({
    id: t.id,
    distance: Math.hypot(
      t.x_original_mm - touche.x_original_mm,
      t.y_original_mm - touche.y_original_mm
    ),
  }));
  distances.sort((a, b) => a.distance - b.distance || a.id.localeCompare(b.id));
  for (const element of distances) {
    const li = document.createElement("li");
    li.textContent = element.id + " — " + formaterNombre(element.distance, 1) + " mm";
    liste.appendChild(li);
  }
}

function parseViewBox(vb) {
  const p = String(vb).trim().split(/\s+/).map(Number);
  return { x: p[0], y: p[1], w: p[2], h: p[3] };
}

function appliquerZoom() {
  svg.setAttribute(
    "viewBox",
    etat.zoom.x + " " + etat.zoom.y + " " + etat.zoom.w + " " + etat.zoom.h
  );
}

function reinitialiserVue() {
  etat.vueBase = parseViewBox(DATA.vues[etat.vue] || DATA.vues.droite);
  etat.zoom = { ...etat.vueBase };
  appliquerZoom();
}

function coordonneesSvg(clientX, clientY) {
  const rect = svg.getBoundingClientRect();
  const vb = etat.zoom;
  const echelle = Math.min(rect.width / vb.w, rect.height / vb.h);
  const offsetX = (rect.width - vb.w * echelle) / 2;
  const offsetY = (rect.height - vb.h * echelle) / 2;
  return {
    x: vb.x + (clientX - rect.left - offsetX) / echelle,
    y: vb.y + (clientY - rect.top - offsetY) / echelle,
    unitesParPixel: 1 / echelle,
  };
}

function zoomerVers(facteur, pointX, pointY) {
  const base = etat.vueBase || etat.zoom;
  const minW = base.w / 40;
  const maxW = base.w * 4;
  const nouveauW = Math.min(maxW, Math.max(minW, etat.zoom.w / facteur));
  const ratio = nouveauW / etat.zoom.w;
  const centreX = pointX !== undefined ? pointX : etat.zoom.x + etat.zoom.w / 2;
  const centreY = pointY !== undefined ? pointY : etat.zoom.y + etat.zoom.h / 2;
  const nouveauH = etat.zoom.h * ratio;
  etat.zoom.x = centreX - (centreX - etat.zoom.x) * ratio;
  etat.zoom.y = centreY - (centreY - etat.zoom.y) * ratio;
  etat.zoom.w = nouveauW;
  etat.zoom.h = nouveauH;
  appliquerZoom();
}

function changerVue(vue) {
  if (!DATA.vues[vue]) vue = MAINS[0];
  etat.vue = vue;
  document.getElementById("choix-vue").value = vue;
  for (const element of svg.querySelectorAll("[data-main]")) {
    const main = element.dataset.main;
    element.style.display = (vue === "deux" || main === vue) ? "" : "none";
  }
  etat.mesure = [];
  etat.mesureDistance = null;
  dessinerMesure();
  if (etat.selection) {
    const touche = touchesParCle.get(etat.selection);
    if (touche && vue !== "deux" && touche.main !== vue) selectionner(null);
  }
  reinitialiserVue();
}

function basculerMesure(actif) {
  etat.modeMesure = actif;
  etat.mesure = [];
  etat.mesureDistance = null;
  const bouton = document.getElementById("bouton-mesure");
  bouton.setAttribute("aria-pressed", actif ? "true" : "false");
  svg.classList.toggle("mesure-active", actif);
  dessinerMesure();
}

function clicMesure(cle) {
  if (etat.mesure.length >= 2) {
    etat.mesure = [];
    etat.mesureDistance = null;
  }
  if (etat.mesure.length === 1 && etat.mesure[0] === cle) return;
  etat.mesure.push(cle);
  if (etat.mesure.length === 2) {
    const a = touchesParCle.get(etat.mesure[0]);
    const b = touchesParCle.get(etat.mesure[1]);
    const memeMain = a.main === b.main;
    etat.mesureDistance = {
      memeMain,
      valeurModele: Math.hypot(
        a.x_original_mm - b.x_original_mm,
        a.y_original_mm - b.y_original_mm
      ),
      valeurAffichage: Math.hypot(a.x - b.x, a.y - b.y),
    };
  }
  dessinerMesure();
}

function dessinerMesure() {
  calqueMesure.innerHTML = "";
  for (const g of carteElements.values()) g.classList.remove("touche-mesure");
  for (const cle of etat.mesure) {
    const g = carteElements.get(cle);
    if (g) g.classList.add("touche-mesure");
  }
  if (etat.mesure.length !== 2) return;
  const a = touchesParCle.get(etat.mesure[0]);
  const b = touchesParCle.get(etat.mesure[1]);
  const ligne = document.createElementNS("http://www.w3.org/2000/svg", "line");
  ligne.setAttribute("class", "mesure-ligne");
  ligne.setAttribute("x1", a.x);
  ligne.setAttribute("y1", a.y);
  ligne.setAttribute("x2", b.x);
  ligne.setAttribute("y2", b.y);
  calqueMesure.appendChild(ligne);
  const info = etat.mesureDistance;
  const valeur = info.memeMain ? info.valeurModele : info.valeurAffichage;
  const texte = document.createElementNS("http://www.w3.org/2000/svg", "text");
  texte.setAttribute("class", "mesure-texte");
  texte.setAttribute("x", (a.x + b.x) / 2);
  texte.setAttribute("y", (a.y + b.y) / 2 - 2.2);
  texte.setAttribute("text-anchor", "middle");
  texte.textContent =
    formaterNombre(valeur, 1) + " mm" + (info.memeMain ? "" : " (affichage)");
  calqueMesure.appendChild(texte);
}

function appliquerCases() {
  svg.classList.toggle("masquer-ids", !document.getElementById("case-ids").checked);
  svg.classList.toggle("masquer-efforts", !document.getElementById("case-efforts").checked);
  svg.classList.toggle(
    "masquer-enveloppes",
    !document.getElementById("case-enveloppe").checked
  );
  svg.classList.toggle("afficher-paires", document.getElementById("case-paires").checked);
}

function dispositionExportable() {
  const sortie = {
    nom: etat.disposition.nom,
    description: etat.disposition.description,
    statut: etat.disposition.statut,
  };
  if (etat.disposition.date) sortie.date = etat.disposition.date;
  sortie.touches = {};
  for (const main of MAINS) {
    sortie.touches[main] = {};
    const bloc = etat.disposition.touches[main] || {};
    for (const [identifiant, entree] of Object.entries(bloc)) {
      const copie = {};
      if (entree.contenu) copie.contenu = entree.contenu;
      if (entree.couleur) copie.couleur = entree.couleur;
      if (entree.commentaire) copie.commentaire = entree.commentaire;
      if (Object.keys(copie).length > 0) sortie.touches[main][identifiant] = copie;
    }
  }
  return sortie;
}

function nomFichierDisposition() {
  const base = (etat.disposition.nom || "disposition")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return (base || "disposition") + ".json";
}

function exporterJSON() {
  const contenu = JSON.stringify(dispositionExportable(), null, 2) + "\n";
  const blob = new Blob([contenu], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const lien = document.createElement("a");
  lien.href = url;
  lien.download = nomFichierDisposition();
  document.body.appendChild(lien);
  lien.click();
  lien.remove();
  URL.revokeObjectURL(url);
  afficherMessage("Disposition exportée : " + nomFichierDisposition());
}

function majChampsDisposition() {
  document.getElementById("champ-nom").value = etat.disposition.nom || "";
  document.getElementById("champ-statut").value = etat.disposition.statut || "";
  document.getElementById("champ-description").value = etat.disposition.description || "";
}

function initialiserInterface() {
  const restauree = chargerSession();
  if (restauree) {
    etat.disposition = restauree;
    afficherMessage("Modifications de cet onglet restaurées.");
  }
  majChampsDisposition();
  majToutesTouches();
  appliquerCases();
  changerVue(etat.vue);

  document.getElementById("choix-vue").addEventListener("change", (evenement) => {
    changerVue(evenement.target.value);
  });
  for (const id of ["case-ids", "case-efforts", "case-enveloppe", "case-paires"]) {
    document.getElementById(id).addEventListener("change", appliquerCases);
  }
  document.getElementById("bouton-mesure").addEventListener("click", () => {
    basculerMesure(!etat.modeMesure);
  });
  document.getElementById("bouton-zoom-plus").addEventListener("click", () => {
    zoomerVers(1.25);
  });
  document.getElementById("bouton-zoom-moins").addEventListener("click", () => {
    zoomerVers(1 / 1.25);
  });
  document.getElementById("bouton-reset-vue").addEventListener("click", reinitialiserVue);

  for (const [cle, g] of carteElements) {
    const activer = () => {
      if (supprimerClic) {
        supprimerClic = false;
        return;
      }
      if (etat.modeMesure) clicMesure(cle);
      else selectionner(cle);
    };
    g.addEventListener("click", (evenement) => {
      evenement.stopPropagation();
      activer();
    });
    g.addEventListener("keydown", (evenement) => {
      if (evenement.key === "Enter" || evenement.key === " ") {
        evenement.preventDefault();
        activer();
      }
    });
  }

  document.getElementById("champ-contenu").addEventListener("input", (evenement) => {
    if (!etat.selection) return;
    const touche = touchesParCle.get(etat.selection);
    const entree = assurerEntree(touche.main, touche.id);
    if (evenement.target.value) entree.contenu = evenement.target.value;
    else delete entree.contenu;
    nettoyerEntree(touche.main, touche.id);
    majTouche(touche);
    majStats();
    sauvegarderSession();
  });
  document.getElementById("champ-commentaire").addEventListener("input", (evenement) => {
    if (!etat.selection) return;
    const touche = touchesParCle.get(etat.selection);
    const entree = assurerEntree(touche.main, touche.id);
    if (evenement.target.value) entree.commentaire = evenement.target.value;
    else delete entree.commentaire;
    nettoyerEntree(touche.main, touche.id);
    majStats();
    sauvegarderSession();
  });
  document.getElementById("champ-couleur").addEventListener("input", (evenement) => {
    if (!etat.selection) return;
    const touche = touchesParCle.get(etat.selection);
    const entree = assurerEntree(touche.main, touche.id);
    entree.couleur = evenement.target.value.toLowerCase();
    majTouche(touche);
    majStats();
    sauvegarderSession();
  });
  document.getElementById("bouton-couleur-doigt").addEventListener("click", () => {
    if (!etat.selection) return;
    const touche = touchesParCle.get(etat.selection);
    const entree = assurerEntree(touche.main, touche.id);
    delete entree.couleur;
    nettoyerEntree(touche.main, touche.id);
    document.getElementById("champ-couleur").value = couleurHex6(couleurDoigt(touche));
    majTouche(touche);
    majStats();
    sauvegarderSession();
  });
  document.getElementById("bouton-effacer-touche").addEventListener("click", () => {
    if (!etat.selection) return;
    const touche = touchesParCle.get(etat.selection);
    delete etat.disposition.touches[touche.main][touche.id];
    document.getElementById("champ-contenu").value = "";
    document.getElementById("champ-commentaire").value = "";
    document.getElementById("champ-couleur").value = couleurHex6(couleurDoigt(touche));
    majTouche(touche);
    majStats();
    sauvegarderSession();
  });

  document.getElementById("champ-nom").addEventListener("input", (evenement) => {
    etat.disposition.nom = evenement.target.value;
    majEntete();
    sauvegarderSession();
  });
  document.getElementById("champ-statut").addEventListener("input", (evenement) => {
    etat.disposition.statut = evenement.target.value;
    majEntete();
    sauvegarderSession();
  });
  document.getElementById("champ-description").addEventListener("input", (evenement) => {
    etat.disposition.description = evenement.target.value;
    sauvegarderSession();
  });

  document.getElementById("bouton-export").addEventListener("click", exporterJSON);
  document.getElementById("bouton-import").addEventListener("click", () => {
    document.getElementById("fichier-import").click();
  });
  document.getElementById("fichier-import").addEventListener("change", (evenement) => {
    const fichier = evenement.target.files && evenement.target.files[0];
    if (!fichier) return;
    const lecteur = new FileReader();
    lecteur.onload = () => {
      try {
        const brut = JSON.parse(String(lecteur.result));
        etat.disposition = normaliserDispositionJS(brut);
        etat.mesure = [];
        etat.mesureDistance = null;
        majChampsDisposition();
        majToutesTouches();
        if (etat.selection) selectionner(etat.selection);
        dessinerMesure();
        sauvegarderSession();
        afficherMessage("Disposition importée : " + etat.disposition.nom);
      } catch (erreur) {
        afficherMessage("Import impossible : " + erreur.message, true);
      }
    };
    lecteur.readAsText(fichier, "utf-8");
    evenement.target.value = "";
  });

  svg.addEventListener("pointerdown", (evenement) => {
    if (evenement.button !== 0) return;
    if (evenement.target.closest && evenement.target.closest("g.touche")) return;
    panEnCours = {
      clientX: evenement.clientX,
      clientY: evenement.clientY,
      vue: { ...etat.zoom },
    };
    enDeplacement = false;
    supprimerClic = false;
    try {
      svg.setPointerCapture(evenement.pointerId);
    } catch (erreur) {
      /* certains navigateurs ne supportent pas setPointerCapture ici */
    }
  });
  svg.addEventListener("pointermove", (evenement) => {
    if (!panEnCours) return;
    const dx = evenement.clientX - panEnCours.clientX;
    const dy = evenement.clientY - panEnCours.clientY;
    if (!enDeplacement && Math.hypot(dx, dy) > 4) enDeplacement = true;
    if (!enDeplacement) return;
    const rect = svg.getBoundingClientRect();
    const echelle = Math.min(
      rect.width / panEnCours.vue.w,
      rect.height / panEnCours.vue.h
    );
    etat.zoom = {
      x: panEnCours.vue.x - dx / echelle,
      y: panEnCours.vue.y - dy / echelle,
      w: panEnCours.vue.w,
      h: panEnCours.vue.h,
    };
    appliquerZoom();
  });
  const finPan = (evenement) => {
    if (!panEnCours) return;
    if (enDeplacement) supprimerClic = true;
    panEnCours = null;
    try {
      svg.releasePointerCapture(evenement.pointerId);
    } catch (erreur) {
      /* rien à faire */
    }
    setTimeout(() => {
      supprimerClic = false;
    }, 0);
  };
  svg.addEventListener("pointerup", finPan);
  svg.addEventListener("pointercancel", finPan);
  svg.addEventListener("wheel", (evenement) => {
    evenement.preventDefault();
    const point = coordonneesSvg(evenement.clientX, evenement.clientY);
    const facteur = evenement.deltaY < 0 ? 1.15 : 1 / 1.15;
    zoomerVers(facteur, point.x, point.y);
  }, { passive: false });
}

initialiserInterface();
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geometrie", help="fichier YAML de géométrie du clavier")
    parser.add_argument("--disposition", default=None, help="fichier YAML ou JSON de disposition")
    parser.add_argument(
        "--sortie",
        default=None,
        help="page HTML à écrire (défaut : à côté de la disposition, ou "
        "reports/outils/schema-clavier.html sans disposition)",
    )
    parser.add_argument(
        "--espace-central-mm",
        type=float,
        default=None,
        help="espace d'affichage entre les deux moitiés, en mm (défaut : 2 × pas_mm)",
    )
    parser.add_argument(
        "--taille-touche-mm",
        type=float,
        default=None,
        help="côté carré d'une touche à l'affichage, en mm (défaut : 0.92 × pas_mm)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.sortie:
            sortie = Path(args.sortie)
        elif args.disposition:
            sortie = Path(args.disposition).with_suffix(".html")
        else:
            sortie = Path("reports") / "outils" / "schema-clavier.html"
        modele = charger_yaml(args.geometrie)
        disposition = charger_disposition(
            args.disposition, modele, nom_defaut=sortie.stem if args.disposition is None else None
        )
        donnees = preparer_schema(
            modele,
            disposition,
            espace_central_mm=args.espace_central_mm,
            taille_touche_mm=args.taille_touche_mm,
        )
        page = generer_html(donnees)
        sortie.parent.mkdir(parents=True, exist_ok=True)
        sortie.write_text(page, encoding="utf-8")
    except (ValueError, FileNotFoundError, json.JSONDecodeError, yaml.YAMLError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1
    print(f"Schéma écrit : {sortie} ({donnees['geometrie']['nb_touches_par_main']} touches par main)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
