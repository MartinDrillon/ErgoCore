"""Convertisseur minimal **kern (Humdrum) vers le schéma ErgoCore.

Prend en charge les fichiers à plusieurs portées, les accords dans une
colonne, les silences, les mesures, les altérations à la clef, les liaisons
`[`/`]` et les ornements de base. Les opérations de spine *^/*v sont suivies
de façon approximative et les reprises ne sont pas dépliées ; à contrôler sur
chaque corpus.
"""
from __future__ import annotations

import re
from fractions import Fraction

from notes_schema import as_fraction, main_for_staff, merge_tied_rows, midi_pitch, note_name

BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
PITCH_RE = re.compile(r"([A-Ga-g]+)([#\-n]*)")
DURATION_RE = re.compile(r"([0-9]+)(\.*)")


def parse_duration(reciprocal: str, dots: str = "") -> Fraction:
    if reciprocal == "00":
        base = Fraction(16, 1)
    elif reciprocal == "0":
        base = Fraction(8, 1)
    else:
        base = Fraction(4, int(reciprocal))
    if dots:
        factor = Fraction(2 ** (len(dots) + 1) - 1, 2 ** len(dots))
        return base * factor
    return base


def parse_pitch(letters: str, accidental: str) -> tuple[str, int, int]:
    first = letters[0]
    letter = first.upper()
    # Convention **kern : c = do central (C4), cc = C5, C = C3, CC = C2.
    if first.islower():
        octave = 4 + len(letters) - 1
    else:
        octave = 3 - (len(letters) - 1)
    alter = accidental.count("#") - accidental.count("-")
    spelling = note_name(letter, alter, octave)
    midi = midi_pitch(letter, alter, octave)
    return spelling, midi, octave


def parse_token(token: str):
    token = token.strip()
    if token == "" or token == "." or token.startswith("!"):
        return None
    grace = "q" in token
    duration_match = DURATION_RE.search(token)
    if duration_match:
        reciprocal, dots = duration_match.groups()
        duration = Fraction(0) if grace else parse_duration(reciprocal, dots)
    elif grace:
        reciprocal, dots, duration = "", "", Fraction(0)
    else:
        return None

    pitch_match = PITCH_RE.search(token)
    if pitch_match:
        pitch, accidental = pitch_match.groups()
        spelling, midi, _octave = parse_pitch(pitch, accidental)
        return {
            "rest": False,
            "duration": duration,
            "grace": grace,
            "midi": midi,
            "spelling": spelling,
            "_tie_start": "[" in token,
            "_tie_end": "]" in token or "_" in token,
        }
    if re.search(r"(?<![A-Za-z])r", token) or re.fullmatch(r"[^A-Za-z]*r.*", token):
        return {"rest": True, "duration": duration, "grace": grace}
    return None


def keysig_from_kern(token: str) -> int | None:
    match = re.search(r"\*k\[([^\]]*)\]", token)
    if not match:
        return None
    content = match.group(1)
    return content.count("#") - content.count("b")


def convert_kern(text: str, piece_id: str) -> list[dict[str, str]]:
    lines = text.splitlines()
    spines = []
    keysig = ""
    measure = ""
    current_time = Fraction(0)
    rows = []

    for line in lines:
        if not line.strip():
            continue
        if line.startswith("**"):
            tokens = line.split("\t")
            spines = []
            voice = 0
            for token in tokens:
                is_kern = token.startswith("**kern")
                if is_kern:
                    voice += 1
                spines.append({"kern": is_kern, "staff": "", "voice": voice if is_kern else ""})
            continue
        if line.startswith("!"):
            continue
        if line.startswith("="):
            match = re.match(r"=(\d+)", line)
            measure = match.group(1) if match else ""
            continue
        if line.startswith("*"):
            tokens = line.split("\t")
            if "*k[" in line:
                value = keysig_from_kern(line)
                if value is not None:
                    keysig = str(value)
            # Mise à jour des portées et des voix.
            for index, token in enumerate(tokens):
                if index >= len(spines):
                    spines.append({"kern": True, "staff": "", "voice": index + 1})
                match = re.search(r"\*staff(\d+)", token)
                if match:
                    spines[index]["staff"] = match.group(1)
            if "*^" in line:
                for index, token in enumerate(tokens):
                    if "*^" in token and index < len(spines):
                        copy = dict(spines[index])
                        copy["voice"] = f"{copy.get('voice', '')}+"
                        spines.insert(index + 1, copy)
            if "*v" in line and len(spines) > len(tokens):
                spines = spines[:len(tokens)]
            continue
        if not spines:
            continue
        tokens = line.split("\t")
        if len(tokens) > len(spines):
            while len(spines) < len(tokens):
                copy = dict(spines[-1]) if spines else {"kern": True, "staff": "", "voice": 1}
                spines.append(copy)
        elif len(tokens) < len(spines):
            spines = spines[:len(tokens)]

        step_durations = []
        parsed_cells = []
        for index, cell in enumerate(tokens):
            if index >= len(spines) or not spines[index]["kern"]:
                parsed_cells.append([])
                continue
            cell_items = []
            for subtoken in cell.split():
                parsed = parse_token(subtoken)
                if parsed is None:
                    continue
                if not parsed["grace"] and parsed["duration"] > 0:
                    step_durations.append(parsed["duration"])
                cell_items.append(parsed)
            parsed_cells.append(cell_items)

        for index, items in enumerate(parsed_cells):
            spine = spines[index]
            for item in items:
                if item.get("rest"):
                    continue
                staff = spine["staff"]
                main, origin = main_for_staff(staff)
                rows.append({
                    "piece_id": piece_id,
                    "mesure": measure,
                    "debut": as_fraction(current_time),
                    "duree": as_fraction(item["duration"]),
                    "midi": str(item["midi"]),
                    "orthographe": item["spelling"],
                    "armure": keysig,
                    "portee": staff,
                    "voix": str(spine.get("voice", "")),
                    "main": main,
                    "main_origine": origin,
                    "ornement": "note_de_grace" if item.get("grace") else "non",
                    "_tie_start": item.get("_tie_start", False),
                    "_tie_end": item.get("_tie_end", False),
                })

        if step_durations:
            current_time += min(step_durations)

    return merge_tied_rows(rows)


def convert_kern_file(path, piece_id: str) -> list[dict[str, str]]:
    return convert_kern(open(path, encoding="utf-8").read(), piece_id)
