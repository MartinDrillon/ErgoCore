"""Convertisseur MusicXML / MXL vers le schéma ErgoCore (stdlib uniquement)."""
from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile
from fractions import Fraction
from pathlib import Path

from notes_schema import as_fraction, main_for_staff, merge_tied_rows, midi_pitch, note_name


def _load_xml_bytes(path) -> bytes:
    path = Path(path)
    if path.suffix.lower() == ".mxl":
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            root_file = None
            if "META-INF/container.xml" in names:
                container = ET.fromstring(archive.read("META-INF/container.xml"))
                for elem in container.iter():
                    if elem.tag.endswith("rootfile") and elem.get("full-path"):
                        root_file = elem.get("full-path")
                        break
            if root_file is None:
                candidates = [n for n in names if n.endswith((".xml", ".musicxml")) and "META-INF" not in n]
                root_file = candidates[0] if candidates else names[0]
            return archive.read(root_file)
    return path.read_bytes()


def _int_text(parent, tag, default=None):
    elem = parent.find(tag)
    if elem is None or elem.text is None:
        return default
    try:
        return int(float(elem.text.strip()))
    except ValueError:
        return default


def _tie_types(note) -> tuple[bool, bool]:
    """Retourne (début de liaison, fin de liaison) pour une note MusicXML."""
    values = []
    for child in note:
        tag = child.tag.split("}")[-1]
        if tag == "tie":
            values.append(child.get("type", ""))
        elif tag == "notations":
            for elem in child:
                if elem.tag.split("}")[-1] == "tied":
                    values.append(elem.get("type", ""))
    return "start" in values, "stop" in values


def _movement_blocks(measures):
    """Découpe les mesures en mouvements lorsque la numérotation repart à 1.

    Un fichier qui n'a pas de redémarrage à 1 reste un seul bloc. Le cas d'une
    mesure 0 (levée) suivie d'une mesure 1 n'est pas traité comme un nouveau
    mouvement.
    """
    blocks = []
    current = []
    for measure in measures:
        number = (measure.get("number") or "").strip()
        if (
            current
            and number == "1"
            and any((m.get("number") or "").strip() not in {"", "0"} for m in current)
        ):
            blocks.append(current)
            current = []
        current.append(measure)
    if current:
        blocks.append(current)
    return blocks


def _initial_attributes(measures) -> tuple[int, int]:
    """Récupère divisions et armure en vigueur avant un bloc de mesures."""
    divisions = 1
    keysig = 0
    for measure in measures:
        for child in measure:
            if child.tag.split("}")[-1] != "attributes":
                continue
            new_div = _int_text(child, "divisions")
            if new_div:
                divisions = new_div
            key = child.find("key")
            if key is not None:
                fifths = _int_text(key, "fifths")
                if fifths is not None:
                    keysig = fifths
    return divisions, keysig


def convert_musicxml(path, piece_id: str, keysig_override: int | None = None,
                     ignore_parts=None, movement: int | None = None) -> list[dict[str, str]]:
    root = ET.fromstring(_load_xml_bytes(path))
    ignore_parts = {str(part_id) for part_id in (ignore_parts or [])}
    selected = []
    movement_count = None
    for part in root.findall("part"):
        if part.get("id") in ignore_parts:
            continue
        measures = part.findall("measure")
        preceding = []
        if movement is not None:
            blocks = _movement_blocks(measures)
            if movement_count is None:
                movement_count = len(blocks)
            elif movement_count != len(blocks):
                raise ValueError(
                    f"nombre de mouvements incohérent entre les parties ({movement_count} vs {len(blocks)})"
                )
            if not 1 <= movement <= len(blocks):
                raise ValueError(
                    f"mouvement {movement} demandé mais {len(blocks)} disponible(s)"
                )
            preceding_count = sum(len(block) for block in blocks[:movement - 1])
            preceding = measures[:preceding_count]
            measures = blocks[movement - 1]
        selected.append((part, measures, preceding))

    rows = []
    for _part, measures, preceding in selected:
        divisions, current_keysig = _initial_attributes(preceding)
        part_time = Fraction(0)
        for measure in measures:
            measure_number = measure.get("number", "")
            local_cursor = 0
            max_cursor = 0
            last_onset = 0
            for child in measure:
                tag = child.tag.split("}")[-1]
                if tag == "attributes":
                    new_div = _int_text(child, "divisions")
                    if new_div:
                        divisions = new_div
                    key = child.find("key")
                    if key is not None:
                        fifths = _int_text(key, "fifths")
                        if fifths is not None:
                            current_keysig = fifths
                elif tag == "backup":
                    local_cursor -= _int_text(child, "duration", 0)
                elif tag == "forward":
                    local_cursor += _int_text(child, "duration", 0)
                    max_cursor = max(max_cursor, local_cursor)
                elif tag == "note":
                    is_grace = child.find("grace") is not None
                    is_chord = child.find("chord") is not None
                    if is_grace:
                        duration_div = 0
                        onset_div = local_cursor
                    else:
                        duration_div = _int_text(child, "duration", 0) or 0
                        onset_div = last_onset if is_chord else local_cursor
                        if not is_chord:
                            max_cursor = max(max_cursor, local_cursor + duration_div)
                            last_onset = local_cursor
                    if child.find("rest") is not None:
                        if not is_chord and not is_grace:
                            local_cursor += duration_div
                        continue
                    pitch = child.find("pitch")
                    if pitch is None:
                        if not is_chord and not is_grace:
                            local_cursor += duration_div
                        continue
                    step = pitch.findtext("step", "").strip().upper()
                    octave_text = pitch.findtext("octave", "").strip()
                    if not step or not octave_text:
                        if not is_chord and not is_grace:
                            local_cursor += duration_div
                        continue
                    alter = _int_text(pitch, "alter", 0) or 0
                    octave = int(octave_text)
                    staff = child.findtext("staff", "1").strip() or "1"
                    voice = child.findtext("voice", "1").strip() or "1"
                    main, origin = main_for_staff(staff)
                    onset = part_time + Fraction(onset_div, divisions)
                    duration = Fraction(duration_div, divisions)
                    tie_start, tie_end = _tie_types(child)
                    rows.append({
                        "piece_id": piece_id,
                        "mesure": measure_number,
                        "debut": as_fraction(onset),
                        "duree": as_fraction(duration),
                        "midi": str(midi_pitch(step, alter, octave)),
                        "orthographe": note_name(step, alter, octave),
                        "armure": str(keysig_override if keysig_override is not None else current_keysig),
                        "portee": staff,
                        "voix": voice,
                        "main": main,
                        "main_origine": origin,
                        "ornement": "note_de_grace" if is_grace else "non",
                        "_tie_start": tie_start,
                        "_tie_end": tie_end,
                    })
                    if not is_chord and not is_grace:
                        local_cursor += duration_div
            part_time += Fraction(max_cursor, divisions)
    return merge_tied_rows(rows)
