#!/usr/bin/env python3
"""Publication guidée d'une disposition ErgoCore vers Clavicore et LilyCore.

Déroulement (sans confirmation intermédiaire) :
1. choix interactif de la disposition dans ``reports/*/disposition/*.json`` ;
2. génération du bloc keymap firmware et de la section de règles LilyCore ;
3. remplacement des zones entre balises dans ``keymap.c`` et ``regles.txt`` ;
4. compilation du firmware Clavier (``cmake --build build/clavier``) ;
5. régénération des fichiers LilyPond du dossier configuré ;
6. affichage de ``git status`` et ``git diff --stat`` des trois dépôts ;
7. demande une seule confirmation globale avant commit et push.

La configuration est lue dans ``config/publication.yaml``. Aucun flash de
carte n'est effectué : la procédure Clavicore réserve le flash à l'utilisateur.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
import unicodedata
from datetime import date as date_jour
from pathlib import Path
from typing import Any

import dispositions
import regles_lilycore
from geometrie import charger_yaml

CONFIG_DEFAUT = Path(__file__).resolve().parents[1] / "config" / "publication.yaml"

_POSITION_KEYMAP = re.compile(r"\[(\d+)\]\s*=")
_POSITIONS_ATTENDUES = set(
    list(range(13, 25))
    + list(range(25, 37))
    + list(range(37, 49))
    + list(range(49, 61))
    + list(range(62, 72))
)
_RE_NOTE_REGLES = re.compile(
    r"^(do|re|mi|fa|sol|la|si)(#{1,2}|b{1,2})?\s*(-?\d+)$", re.IGNORECASE
)
_RE_NOTE_ERGOCORE = re.compile(
    r"^(do|re|mi|fa|sol|la|si)([#♯b♭]?)(-?\d+)$", re.IGNORECASE
)
_DEMIS_TONS_BASES = {"do": 0, "re": 2, "mi": 4, "fa": 5, "sol": 7, "la": 9, "si": 11}


class PublicationError(Exception):
    """Erreur bloquante avant commit/push."""


def _resoudre(racine: Path, chemin: str | Path) -> Path:
    chemin = Path(chemin)
    return chemin if chemin.is_absolute() else racine / chemin


def charger_config(chemin: str | Path = CONFIG_DEFAUT) -> dict[str, Any]:
    chemin = Path(chemin)
    if not chemin.is_file():
        raise PublicationError(f"configuration introuvable : {chemin}")
    config = charger_yaml(chemin)
    attendus = {
        "ergocore": ("racine", "geometry", "ergonomie", "colonnes_accessibles"),
        "bridge": ("geometrie",),
        "clavicore": (
            "racine", "keymap", "balise_debut", "balise_fin",
            "commande_build", "artefact_build",
        ),
        "lilycore": (
            "racine", "regles", "script_generation", "dossier_partitions",
            "balise_debut", "balise_fin",
        ),
        "git": ("message",),
    }
    for section, champs in attendus.items():
        bloc = config.get(section)
        if not isinstance(bloc, dict):
            raise PublicationError(f"{chemin}: section « {section} » absente")
        for champ in champs:
            if champ not in bloc:
                raise PublicationError(f"{chemin}: {section}.{champ} absent")
    commande = config["clavicore"]["commande_build"]
    if isinstance(commande, str):
        commande = [commande]
    if not isinstance(commande, list) or not commande:
        raise PublicationError(f"{chemin}: clavicore.commande_build invalide")
    config["clavicore"]["commande_build"] = [str(v) for v in commande]
    return config


def lister_dispositions(racine_ergocore: Path) -> list[dict[str, Any]]:
    """Dispositions publiables, de la plus récente à la plus ancienne."""
    resultats: list[dict[str, Any]] = []
    for chemin in (racine_ergocore / "reports").glob("*/disposition/*.json"):
        generation = chemin.parent.parent
        resultats.append(
            {
                "chemin": chemin,
                "nom": chemin.stem,
                "generation": generation,
                "dossier_generation": generation.name,
            }
        )
    resultats.sort(
        key=lambda d: (d["generation"].name, d["nom"]),
        reverse=True,
    )
    return resultats


def nom_ergocore_vers_midi(nom: str) -> int:
    """Convertit un nom de note ErgoCore (ex. ``sol♯0``) en MIDI."""
    texte = _sans_accents(str(nom).strip()).lower()
    correspondance = _RE_NOTE_ERGOCORE.match(texte)
    if not correspondance:
        raise ValueError(f"nom de note inconnu : {nom!r}")
    base, alteration, octave = (
        correspondance.group(1),
        correspondance.group(2),
        int(correspondance.group(3)),
    )
    demi = _DEMIS_TONS_BASES[base]
    if alteration in ("#", "♯"):
        demi += 1
    elif alteration in ("b", "♭"):
        demi -= 1
    # Convention ErgoCore : do3 (français) = MIDI 60.
    return 12 * (octave + 2) + demi


def choisir_disposition(dispositions_dispo: list[dict[str, Any]]) -> dict[str, Any]:
    if not dispositions_dispo:
        raise PublicationError("aucune disposition trouvée dans reports/*/disposition/*.json")
    print("Dispositions disponibles :")
    for index, dispo in enumerate(dispositions_dispo, start=1):
        print(
            f"  {index:2d}. {dispo['dossier_generation']} / {dispo['nom']}"
        )
    while True:
        try:
            reponse = input("Numéro de la disposition à publier (q pour quitter) : ").strip()
        except (EOFError, KeyboardInterrupt) as exc:
            raise PublicationError("choix de la disposition annulé") from exc
        if reponse.lower() in ("q", "quit"):
            raise PublicationError("choix de la disposition annulé")
        if reponse.isdigit() and 1 <= int(reponse) <= len(dispositions_dispo):
            return dispositions_dispo[int(reponse) - 1]
        print("Choix invalide.")


def _sans_accents(texte: str) -> str:
    decompose = unicodedata.normalize("NFD", texte)
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


def _est_ligne_note_regles(ligne: str) -> bool:
    texte = ligne.strip()
    if not texte or texte.startswith("#") or "=" not in texte:
        return False
    cle = texte.split("=", 1)[0].strip()
    if cle[:4].lower() == "clef":
        return True
    return bool(_RE_NOTE_REGLES.match(_sans_accents(cle).lower()))


def _ajouter_balises_keymap(
    texte: str, balise_debut: str, balise_fin: str, chemin: Path
) -> tuple[str, bool]:
    lignes = texte.splitlines()
    debuts = [i for i, ligne in enumerate(lignes) if ligne.strip() == balise_debut.strip()]
    fins = [i for i, ligne in enumerate(lignes) if ligne.strip() == balise_fin.strip()]
    if debuts or fins:
        return texte, False
    actives: list[tuple[int, int]] = []
    for index, ligne in enumerate(lignes):
        brute = ligne.strip()
        if brute.startswith("//") or brute.startswith("/*") or brute.startswith("*"):
            continue
        for correspondance in _POSITION_KEYMAP.finditer(ligne):
            position = int(correspondance.group(1))
            if position in _POSITIONS_ATTENDUES:
                actives.append((index, position))
    positions = {position for _, position in actives}
    if positions != _POSITIONS_ATTENDUES:
        raise PublicationError(
            f"{chemin}: balises « {balise_debut} » / « {balise_fin} » absentes et "
            "zone des positions [13]..[71] introuvable de façon sûre ; ajoute les "
            "deux balises autour des 5 lignes actives [13]..[71]."
        )
    premier = min(index for index, _ in actives)
    dernier = max(index for index, _ in actives)
    indentation = lignes[premier][: len(lignes[premier]) - len(lignes[premier].lstrip())]
    nouvelles = (
        lignes[:premier]
        + [f"{indentation}{balise_debut}"]
        + lignes[premier : dernier + 1]
        + [f"{indentation}{balise_fin}"]
        + lignes[dernier + 1 :]
    )
    return "\n".join(nouvelles) + ("\n" if texte.endswith("\n") else ""), True


def _ajouter_balises_regles(
    texte: str, balise_debut: str, balise_fin: str, chemin: Path
) -> tuple[str, bool]:
    lignes = texte.splitlines()
    debuts = [i for i, ligne in enumerate(lignes) if ligne.strip() == balise_debut.strip()]
    fins = [i for i, ligne in enumerate(lignes) if ligne.strip() == balise_fin.strip()]
    if debuts or fins:
        return texte, False
    notes = [i for i, ligne in enumerate(lignes) if _est_ligne_note_regles(ligne)]
    if not notes:
        raise PublicationError(
            f"{chemin}: balises « {balise_debut} » / « {balise_fin} » absentes et "
            "aucune règle de note trouvée pour les placer automatiquement."
        )
    premier = notes[0]
    # Inclure le commentaire « # Notes ... » juste au-dessus s'il existe.
    for index in range(premier - 1, max(-1, premier - 4), -1):
        if lignes[index].strip().lower().startswith("# notes"):
            premier = index
            break
    dernier = notes[-1]
    nouvelles = (
        lignes[:premier]
        + [balise_debut]
        + lignes[premier : dernier + 1]
        + [balise_fin]
        + lignes[dernier + 1 :]
    )
    return "\n".join(nouvelles) + ("\n" if texte.endswith("\n") else ""), True


def remplacer_zone(
    texte: str,
    balise_debut: str,
    balise_fin: str,
    contenu: str,
    chemin: Path,
    *,
    mode: str,
) -> tuple[str, bool]:
    """Remplace le contenu entre les balises (ou insère les balises si absentes).

    Renvoie (nouveau texte, balises_ajoutees).
    """
    if mode == "keymap":
        texte, ajoutees = _ajouter_balises_keymap(texte, balise_debut, balise_fin, chemin)
    elif mode == "regles":
        texte, ajoutees = _ajouter_balises_regles(texte, balise_debut, balise_fin, chemin)
    else:  # pragma: no cover - défensif
        raise ValueError(mode)
    lignes = texte.splitlines()
    debuts = [i for i, ligne in enumerate(lignes) if ligne.strip() == balise_debut.strip()]
    fins = [i for i, ligne in enumerate(lignes) if ligne.strip() == balise_fin.strip()]
    if len(debuts) != 1 or len(fins) != 1:
        raise PublicationError(
            f"{chemin}: il faut exactement une balise « {balise_debut} » et une "
            f"balise « {balise_fin} » (trouvé {len(debuts)} et {len(fins)})."
        )
    debut, fin = debuts[0], fins[0]
    if debut >= fin:
        raise PublicationError(
            f"{chemin}: la balise « {balise_debut} » doit précéder « {balise_fin} »."
        )
    nouvelles = lignes[: debut + 1] + contenu.splitlines() + lignes[fin:]
    separateur = "\r\n" if "\r\n" in texte else "\n"
    resultat = separateur.join(nouvelles)
    if texte.endswith(("\n", "\r")):
        resultat += separateur
    return resultat, ajoutees


def _contexte_export(config: dict[str, Any]) -> dispositions.ContexteMain:
    racine = _resoudre(Path(config["ergocore"]["racine"]), ".")
    modele = charger_yaml(_resoudre(racine, config["ergocore"]["geometry"]))
    ergonomie = charger_yaml(_resoudre(racine, config["ergocore"]["ergonomie"]))
    enchainements = ergonomie.get("enchainements")
    if isinstance(enchainements, dict) and enchainements.get("meme_touche_repetee") is None:
        enchainements = dict(enchainements)
        enchainements["meme_touche_repetee"] = 0.0
        ergonomie = dict(ergonomie)
        ergonomie["enchainements"] = enchainements
    return dispositions.ContexteMain(
        modele,
        ergonomie,
        dispositions.lire_colonnes_accessibles(
            str(config["ergocore"]["colonnes_accessibles"])
        ),
        repetition_penalite=0.0,
        tempo_bpm=60.0,
    )


def extraire_keymap_disposition(
    chemin_disposition: str | Path, config: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    """Construit le bloc keymap depuis les touches d'une disposition JSON.

    Seules les positions présentes dans le keymap firmware (58 positions,
    colonnes accessibles 2-7 et 5 pouces centraux) sont reprises. Les notes
    situées sur les autres positions de la disposition (colonnes 1/8, pouces
    extrêmes, commandes) sont ignorées ; les notes gardées peuvent sortir de la
    plage standard 4 octaves (ex. ``sol♯0``) tant qu'un keycode firmware existe.
    """
    chemin = Path(chemin_disposition)
    try:
        donnees = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PublicationError(f"disposition illisible : {chemin} : {exc}") from exc

    ctx = _contexte_export(config)
    correspondance = dispositions._position_physique_vers_modele(
        ctx, ctx.colonnes_accessibles
    )
    if sorted(correspondance) != dispositions.KEYMAP_FIRMWARE_POSITIONS:
        raise PublicationError(
            "les positions du keymap firmware ne correspondent pas au modèle de clavier"
        )
    cles_standard = set(correspondance.values())

    notes_par_main: dict[str, dict[str, int]] = {"G": {}, "D": {}}
    notes_ignorees: list[dict[str, Any]] = []
    for main_json, main in (("gauche", "G"), ("droite", "D")):
        touches = donnees.get("touches", {}).get(main_json, {})
        if not isinstance(touches, dict):
            raise PublicationError(f"{chemin}: touches « {main_json} » invalides")
        for cle, entree in touches.items():
            contenu = entree.get("contenu", "") if isinstance(entree, dict) else entree
            contenu = str(contenu).strip()
            if contenu in ("", "libre", "commande"):
                continue
            try:
                midi = nom_ergocore_vers_midi(contenu)
            except ValueError as exc:
                raise PublicationError(
                    f"{chemin}: touche {main_json}/{cle} : {exc}"
                ) from exc
            if cle not in cles_standard:
                notes_ignorees.append(
                    {"main": main, "touche": cle, "midi": midi, "nom": contenu}
                )
                continue
            if cle in notes_par_main[main]:
                raise PublicationError(
                    f"{chemin}: touche {main_json}/{cle} définie plusieurs fois"
                )
            notes_par_main[main][cle] = midi

    midi_par_position: dict[int, int] = {}
    notes_firmware_par_position: dict[int, str] = {}
    for position in sorted(correspondance):
        main = dispositions._hand_physique_keymap(position)
        cle = correspondance[position]
        if cle not in notes_par_main[main]:
            raise PublicationError(
                f"{chemin}: le slot keymap {position} ({main}/{cle}) n'a pas de note "
                "dans la disposition."
            )
        midi = notes_par_main[main][cle]
        if not 12 <= midi <= 119:
            raise PublicationError(
                f"{chemin}: note MIDI {midi} hors des keycodes firmware n_* "
                f"(12..119) sur le slot {position} ({main}/{cle})."
            )
        midi_par_position[position] = midi
        notes_firmware_par_position[position] = dispositions.midi_vers_note_keymap_utilisateur(
            midi
        )

    bloc = dispositions.formater_bloc_keymap_firmware(notes_firmware_par_position)
    diagnostic = {
        "midi_par_position": midi_par_position,
        "notes_firmware_par_position": notes_firmware_par_position,
        "positions_incluses": sorted(correspondance),
        "notes_ignorees": notes_ignorees,
    }
    return bloc, diagnostic


def preparer_contenus(
    disposition: dict[str, Any], config: dict[str, Any]
) -> dict[str, Any]:
    """Calcule le nouveau keymap et la nouvelle section de règles sans écrire."""
    bloc_keymap, diagnostic_keymap = extraire_keymap_disposition(
        disposition["chemin"], config
    )

    clavis = Path(config["clavicore"]["racine"])
    lilycore = Path(config["lilycore"]["racine"])
    ergocore = Path(config["ergocore"]["racine"])
    bridge_geometrie = Path(config["bridge"]["geometrie"])
    if not bridge_geometrie.is_absolute():
        bridge_geometrie = ergocore / bridge_geometrie
    cles_pont = regles_lilycore.charger_geometrie_pont(bridge_geometrie)
    midis = list(diagnostic_keymap["midi_par_position"].values())
    section_regles, diagnostic_regles = regles_lilycore.generer_section_notes_lilycore(
        diagnostic_keymap["midi_par_position"],
        cles_pont,
        source_geometrie=str(bridge_geometrie),
        midi_min=min(midis),
        midi_max=max(midis),
    )

    keymap_path = _resoudre(clavis, config["clavicore"]["keymap"])
    regles_path = _resoudre(lilycore, config["lilycore"]["regles"])
    keymap_ancien = keymap_path.read_text(encoding="utf-8")
    keymap_nouveau, keymap_balises_ajoutees = remplacer_zone(
        keymap_ancien,
        str(config["clavicore"]["balise_debut"]),
        str(config["clavicore"]["balise_fin"]),
        bloc_keymap,
        keymap_path,
        mode="keymap",
    )
    regles_ancien = regles_path.read_text(encoding="utf-8")
    regles_nouveau, regles_balises_ajoutees = remplacer_zone(
        regles_ancien,
        str(config["lilycore"]["balise_debut"]),
        str(config["lilycore"]["balise_fin"]),
        section_regles,
        regles_path,
        mode="regles",
    )
    return {
        "keymap_path": keymap_path,
        "keymap_nouveau": keymap_nouveau,
        "keymap_balises_ajoutees": keymap_balises_ajoutees,
        "regles_path": regles_path,
        "regles_nouveau": regles_nouveau,
        "regles_balises_ajoutees": regles_balises_ajoutees,
        "diagnostic_keymap": diagnostic_keymap,
        "diagnostic_regles": diagnostic_regles,
    }


def executer_commande(
    commande: list[str], cwd: Path, description: str
) -> subprocess.CompletedProcess[str]:
    print(f"→ {description} : {' '.join(commande)}")
    resultat = subprocess.run(
        commande,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        errors="replace",
    )
    if resultat.returncode != 0:
        lignes = (resultat.stdout + "\n" + resultat.stderr).splitlines()
        extrait = "\n".join(lignes[-40:])
        raise PublicationError(
            f"{description} : échec (code {resultat.returncode})\n{extrait}"
        )
    return resultat


def compiler_clavier(config: dict[str, Any]) -> Path:
    clavis = Path(config["clavicore"]["racine"])
    resultat = executer_commande(
        config["clavicore"]["commande_build"],
        clavis,
        "compilation du firmware Clavier",
    )
    lignes = [l for l in resultat.stdout.splitlines() if l.strip()]
    if lignes:
        print(lignes[-1])
    artefact = _resoudre(clavis, config["clavicore"]["artefact_build"])
    if not artefact.is_file():
        raise PublicationError(f"artefact firmware introuvable après build : {artefact}")
    print(f"Build OK : {artefact} ({artefact.stat().st_size} octets)")
    return artefact


def interpreter_sortie_lilypond(
    code: int, sortie: str
) -> tuple[bool, list[str], list[str]]:
    """Analyse le résultat d'un lot LilyCore.

    Renvoie (lot_reconnu, lignes_de_résumé, échecs_par_partition). Un lot
    comportant des partitions en échec reste non fatal : seules ces partitions
    sont ignorées. Une sortie sans résumé de lot et un code non nul restent une
    erreur d'invocation fatale.
    """
    lignes = sortie.splitlines()
    lot = any(ligne.strip() == "=== Résumé du lot ===" for ligne in lignes)
    if not lot:
        return False, [], []
    resume = [
        ligne.strip()
        for ligne in lignes
        if ligne.strip()
        and (
            "Partitions traitées" in ligne
            or "Succès :" in ligne
            or "Résultat global" in ligne
        )
    ]
    echecs: list[str] = []
    for ligne in lignes:
        correspondance = re.match(r"^\s*ERREUR\s*:\s*(.+?)\s*:\s*", ligne)
        if correspondance:
            nom = correspondance.group(1).strip()
            if nom and nom not in echecs:
                echecs.append(nom)
    return True, resume, echecs


def regenerer_lilypond(config: dict[str, Any]) -> None:
    lilycore = Path(config["lilycore"]["racine"])
    script = _resoudre(lilycore, config["lilycore"]["script_generation"])
    dossier = _resoudre(lilycore, config["lilycore"]["dossier_partitions"])
    regles = _resoudre(lilycore, config["lilycore"]["regles"])
    commande = [
        sys.executable,
        str(script),
        str(dossier),
        "--regles",
        str(regles),
    ]
    if config["lilycore"].get("recursif"):
        commande.append("--recursif")
    if not config["lilycore"].get("compiler_pdf", True):
        commande.append("--no-compile")
    print(f"→ régénération des fichiers LilyPond : {' '.join(commande)}")
    resultat = subprocess.run(
        commande,
        cwd=str(lilycore),
        capture_output=True,
        text=True,
        errors="replace",
    )
    sortie = resultat.stdout + "\n" + resultat.stderr
    lot, resume, echecs = interpreter_sortie_lilypond(resultat.returncode, sortie)
    if lot:
        for ligne in resume:
            print(ligne)
        if echecs:
            print(
                "Partition(s) ignorée(s) (échec de génération) : "
                + ", ".join(echecs)
            )
        if resultat.returncode == 0:
            print("Régénération LilyPond OK.")
        else:
            print(
                "Régénération LilyPond terminée avec des partitions ignorées ; "
                "la publication continue."
            )
        return
    if resultat.returncode != 0:
        extrait = "\n".join(sortie.splitlines()[-15:])
        raise PublicationError(
            f"régénération des fichiers LilyPond : échec (code {resultat.returncode})\n"
            f"{extrait}"
        )
    for ligne in resume:
        print(ligne)
    print("Régénération LilyPond OK.")


def _git(racine: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(racine),
        capture_output=True,
        text=True,
        errors="replace",
    )


def afficher_etat_git(racines: list[tuple[str, Path]]) -> None:
    print("\n=== État Git avant commit ===")
    for nom, racine in racines:
        branche = _git(racine, "branch", "--show-current").stdout.strip() or "(inconnue)"
        statut = _git(racine, "status", "--short", "--untracked-files=all").stdout.rstrip()
        diff_stat = _git(racine, "diff", "--stat").stdout.rstrip()
        print(f"\n--- {nom} ({racine}) — branche {branche} ---")
        print(statut if statut else "(aucune modification)")
        if diff_stat:
            print("--- git diff --stat ---")
            print(diff_stat)


def _stager_tout(racine: Path, exclusions: list[str]) -> None:
    resultat = _git(racine, "add", "-A")
    if resultat.returncode != 0:
        raise PublicationError(f"git add impossible dans {racine} : {resultat.stderr.strip()}")
    if not exclusions:
        return
    listing = _git(racine, "-c", "core.quotepath=false", "diff", "--cached", "--name-only")
    if listing.returncode != 0:
        raise PublicationError(f"git diff --cached impossible dans {racine}")
    a_retirer = [
        nom
        for nom in listing.stdout.splitlines()
        if nom.strip()
        and any(
            fnmatch.fnmatch(nom, motif) or fnmatch.fnmatch(Path(nom).name, motif)
            for motif in exclusions
        )
    ]
    if a_retirer:
        retrait = _git(racine, "reset", "-q", "--", *a_retirer)
        if retrait.returncode != 0:
            raise PublicationError(
                f"impossible de retirer les fichiers exclus de l'index dans {racine} : "
                f"{retrait.stderr.strip()}"
            )
        print(
            f"  ({len(a_retirer)} fichier(s) exclu(s) du commit dans {racine.name} : "
            f"{', '.join(a_retirer[:5])}{'…' if len(a_retirer) > 5 else ''})"
        )


def commiter_et_pousser(
    nom: str,
    racine: Path,
    message: str,
    pousser: bool,
    exclusions: list[str] | None = None,
) -> str:
    _stager_tout(racine, exclusions or [])
    difference = _git(racine, "diff", "--cached", "--quiet")
    if difference.returncode == 0:
        print(f"{nom} : aucune modification à commiter.")
        return "aucune modification"
    resultat_commit = _git(racine, "commit", "-m", message)
    if resultat_commit.returncode != 0:
        raise PublicationError(
            f"commit impossible dans {nom} ({racine}) :\n{resultat_commit.stdout}\n"
            f"{resultat_commit.stderr}"
        )
    print(f"{nom} : commit créé — {message}")
    if not pousser:
        return "commité (push désactivé)"
    upstream = _git(racine, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if upstream.returncode != 0 or not upstream.stdout.strip():
        raise PublicationError(
            f"{nom} ({racine}) : branche courante sans upstream ; push impossible."
        )
    resultat_push = _git(racine, "push")
    if resultat_push.returncode != 0:
        raise PublicationError(
            f"push impossible dans {nom} ({racine}) :\n"
            f"{resultat_push.stdout}\n{resultat_push.stderr}"
        )
    print(f"{nom} : push OK vers {upstream.stdout.strip()}")
    return "commité et poussé"


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument(
        "--config", default=str(CONFIG_DEFAUT),
        help="Fichier de configuration (défaut : config/publication.yaml)",
    )
    parseur.add_argument(
        "--simulation", action="store_true",
        help="Affiche le plan sans écrire, compiler, régénérer ni toucher à Git.",
    )
    args = parseur.parse_args(argv)
    try:
        config = charger_config(args.config)
        ergocore = Path(config["ergocore"]["racine"])
        clavis = Path(config["clavicore"]["racine"])
        lilycore = Path(config["lilycore"]["racine"])

        dispo = choisir_disposition(lister_dispositions(ergocore))
        print(f"\nDisposition choisie : {dispo['nom']} ({dispo['chemin']})")
        print(f"Dossier de génération : {dispo['generation']}")

        contenus = preparer_contenus(dispo, config)
        print(
            f"Keymap : {contenus['keymap_path']} "
            f"({len(contenus['diagnostic_keymap']['positions_incluses'])} positions)"
        )
        print(
            f"Règles LilyCore : {contenus['regles_path']} — "
            f"{contenus['diagnostic_regles']['notes_ecrites']} notes, "
            f"{contenus['diagnostic_regles']['regles_clef']} règles par clef "
            f"(plage MIDI {contenus['diagnostic_regles']['midi_min']}.."
            f"{contenus['diagnostic_regles']['midi_max']})"
        )
        ignorees = contenus["diagnostic_keymap"]["notes_ignorees"]
        if ignorees:
            print(
                f"  ({len(ignorees)} note(s) hors keymap ignorée(s) : positions "
                f"absentes du firmware 58 touches)"
            )
        if contenus["keymap_balises_ajoutees"]:
            print("  (balises ERGOCORE_KEYMAP ajoutées automatiquement)")
        if contenus["regles_balises_ajoutees"]:
            print("  (balises ERGOCORE_REGLES ajoutées automatiquement)")

        if args.simulation:
            print("\nSimulation : aucune écriture, compilation, régénération ni opération Git.")
            return 0

        contenus["keymap_path"].write_text(contenus["keymap_nouveau"], encoding="utf-8")
        print(f"Keymap écrit : {contenus['keymap_path']}")
        contenus["regles_path"].write_text(contenus["regles_nouveau"], encoding="utf-8")
        print(f"Règles écrites : {contenus['regles_path']}")

        compiler_clavier(config)
        regenerer_lilypond(config)

        racines = [
            ("ErgoCore", ergocore),
            ("Clavicore", clavis),
            ("LilyCore", lilycore),
        ]
        afficher_etat_git(racines)
        exclusions_lilycore = [
            str(m) for m in (config["git"].get("exclusions_lilycore") or [])
        ]
        if exclusions_lilycore:
            print(
                "\nNote : dans LilyCore, les fichiers correspondant à "
                f"{', '.join(exclusions_lilycore)} resteront hors du commit."
            )
        try:
            reponse = input(
                "\nConfirmer le commit et le push des trois dépôts ? [o/N] "
            ).strip().lower()
        except (EOFError, KeyboardInterrupt):
            reponse = ""
        if reponse not in ("o", "oui", "y", "yes"):
            print("Publication annulée avant Git (les fichiers modifiés et le build sont conservés).")
            return 0

        nom_dispo = dispo["nom"]
        message = str(config["git"]["message"]).format(
            nom=nom_dispo, date=date_jour.today().isoformat()
        )
        pousser = bool(config["git"].get("pousser", True))
        resultats = {
            "ErgoCore": commiter_et_pousser("ErgoCore", ergocore, message, pousser),
            "Clavicore": commiter_et_pousser("Clavicore", clavis, message, pousser),
            "LilyCore": commiter_et_pousser(
                "LilyCore", lilycore, message, pousser, exclusions_lilycore
            ),
        }
        print("\n=== Publication terminée ===")
        for nom, resultat in resultats.items():
            print(f"  {nom} : {resultat}")
        return 0
    except PublicationError as exc:
        print(f"\nERREUR : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
