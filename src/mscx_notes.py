"""Convertisseur MuseScore (.mscx, .mscz) vers le schéma ErgoCore (stdlib uniquement).

Sous-ensemble pris en charge : portées ``Staff`` multiples, mesures, voix
multiples, accords, silences, durées ``durationType`` avec points, mesures
entières (``measure``), triolets et autres tuplets, armures (``KeySig``),
changements de mesure (``TimeSig``), chiffrage rythmique, ornements écrits en
notes de grâce (``graceNotes``, ``acciaccatura``, ``appoggiatura``), liaisons
de prolongation simples ou par ``Spanner type="Tie"``, et orthographe par
``tpc`` (tonal pitch class) lorsque disponible.

Les blocs sans effet sur les notes (``Style``, ``LayoutBreak``, ``Spanner``
autres que les liaisons, ``Beam``, ``Dynamic``, ``Tempo``...) sont ignorés.
Le convertisseur est déterministe et ne dépend que de la bibliothèque
standard.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile
from fractions import Fraction
from pathlib import Path

from notes_schema import as_fraction, main_for_staff, merge_tied_rows, midi_pitch, note_name

DURATION_TYPES = {
    "long": Fraction(16),
    "breve": Fraction(8),
    "whole": Fraction(4),
    "half": Fraction(2),
    "quarter": Fraction(1),
    "eighth": Fraction(1, 2),
    "16th": Fraction(1, 4),
    "32nd": Fraction(1, 8),
    "64th": Fraction(1, 16),
    "128th": Fraction(1, 32),
    "256th": Fraction(1, 64),
    "512th": Fraction(1, 128),
}

TPC_STEPS = "FCGDAEB"
SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
SHARP_SPELLING = {
    0: ("C", 0), 1: ("C", 1), 2: ("D", 0), 3: ("D", 1), 4: ("E", 0),
    5: ("F", 0), 6: ("F", 1), 7: ("G", 0), 8: ("G", 1), 9: ("A", 0),
    10: ("A", 1), 11: ("B", 0),
}

GRACE_TAGS = {
    "graceNotes", "acciaccatura", "appoggiatura", "grace4", "grace8",
    "grace16", "grace32", "grace64",
}


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


def _children(element, name: str):
    return [child for child in element if _local(child.tag) == name]


def _first(element, name: str):
    for child in element:
        if _local(child.tag) == name:
            return child
    return None


def _text(element, name: str, default=None):
    child = _first(element, name)
    if child is None or child.text is None:
        return default
    return child.text.strip()


def _int_text(element, name: str, default=None):
    text = _text(element, name)
    if text in (None, ""):
        return default
    try:
        return int(float(text))
    except ValueError:
        return default


def _load_xml_bytes(path) -> bytes:
    path = Path(path)
    if path.suffix.lower() == ".mscz":
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            candidates = [n for n in names if n.lower().endswith(".mscx")]
            if not candidates:
                raise ValueError(f"aucun fichier .mscx dans l'archive {path}")
            preferred = [n for n in candidates if Path(n).name.lower() == "score.mscx"]
            root_name = preferred[0] if preferred else candidates[0]
            return archive.read(root_name)
    return path.read_bytes()


def _spelling_from_tpc(tpc: int, pitch: int) -> tuple[str, int, int]:
    """Déduit (lettre, altération, octave) du tpc MuseScore et du pitch MIDI.

    MuseScore stocke ``tpc = 14 + 7 * (position dans le cycle des quintes)`` :
    14 = do, 15 = sol, 13 = fa, 20 = fa♯, 12 = si♭, etc. L'octave est ajustée
    pour conservers la hauteur MIDI en cas d'enharmonie (ex. si♯3 = 60).
    """
    fifths = int(tpc) - 14
    letter_index = (fifths + 1) % 7
    step = TPC_STEPS[letter_index]
    alter = (fifths - (letter_index - 1)) // 7
    octave = (int(pitch) - SEMITONES[step] - alter) // 12 - 1
    return step, alter, octave


def _spelling_from_pitch(pitch: int) -> tuple[str, int, int]:
    pitch = int(pitch)
    pitch_class = pitch % 12
    step, alter = SHARP_SPELLING[pitch_class]
    octave = (pitch - SEMITONES[step] - alter) // 12 - 1
    return step, alter, octave


def _note_spelling(note, pitch: int) -> tuple[str, int, int]:
    tpc = _int_text(note, "tpc")
    if tpc is None:
        tpc = _int_text(note, "tpc2")
    if tpc is not None and 0 <= tpc <= 34:
        return _spelling_from_tpc(tpc, pitch)
    return _spelling_from_pitch(pitch)


def _is_grace(item) -> bool:
    for child in item:
        tag = _local(child.tag)
        if tag in GRACE_TAGS or "grace" in tag.lower() or "acciaccatura" in tag.lower() or "appoggiatura" in tag.lower():
            return True
    return False


def _base_duration(item, bar_len: Fraction) -> Fraction | None:
    duration_type = _text(item, "durationType")
    if duration_type == "measure":
        return bar_len
    if duration_type in DURATION_TYPES:
        value = DURATION_TYPES[duration_type]
    else:
        value = None
    if value is None:
        return None
    dots = _int_text(item, "dots", 0) or 0
    if dots > 0:
        value *= Fraction(2 ** (dots + 1) - 1, 2 ** dots)
    return value


def _tuplet_ratio(item) -> Fraction | None:
    """Lit un ratio de tuplet (actualNotes / normalNotes) dans un élément."""
    normal = _int_text(item, "normalNotes")
    actual = _int_text(item, "actualNotes")
    if normal and actual:
        return Fraction(normal, actual)
    return None


def _chord_tuplet_ratio(chord) -> tuple[Fraction | None, bool]:
    """Retourne (ratio éventuel, fin de tuplet après cet accord)."""
    ratio = None
    ends = False
    for child in chord:
        tag = _local(child.tag)
        if tag == "Tuplet":
            found = _tuplet_ratio(child)
            if found is not None:
                ratio = found
        elif tag in {"endTuplet", "TupletEnd"}:
            ends = True
    return ratio, ends


def _tie_flags(note) -> tuple[bool, bool]:
    """Retourne (début de liaison, fin de liaison) pour une Note MuseScore."""
    start = False
    end = False
    for child in note:
        tag = _local(child.tag)
        if tag == "Tie":
            value = (child.text or "").strip().lower()
            if value in {"start", "1", "true"}:
                start = True
            elif value in {"end", "stop", "2", "true"}:
                end = True
        elif tag == "Spanner" and "tie" in (child.get("type") or "").lower():
            for elem in child.iter():
                local = _local(elem.tag)
                if local == "next":
                    start = True
                elif local == "prev":
                    end = True
            if not start and not end:
                # Un Spanner Tie sans next/prev est un début de liaison dans
                # les fichiers MuseScore anciens.
                start = True
    return start, end


def _infer_tie_endings(rows) -> None:
    """Complète les fins de liaison manquantes quand seul le départ est écrit.

    Certains fichiers MuseScore n'écrivent explicitement que le ``Spanner``
    de départ. On marque alors la note suivante de même portée, voix et
    hauteur, exactement contiguë, comme fin de liaison.
    """
    groups = {}
    for row in rows:
        if row.get("ornement") == "note_de_grace":
            continue
        key = (row.get("portee", ""), row.get("voix", ""), row.get("midi", ""))
        groups.setdefault(key, []).append(row)
    for group in groups.values():
        def onset(row):
            try:
                return Fraction(row.get("debut") or "0")
            except ValueError:
                return Fraction(0)
        def duration(row):
            try:
                return Fraction(row.get("duree") or "0")
            except ValueError:
                return Fraction(0)
        group.sort(key=onset)
        for index, row in enumerate(group):
            if not row.get("_tie_start"):
                continue
            target = onset(row) + duration(row)
            if target <= onset(row):
                continue
            for following in group[index + 1:]:
                following_onset = onset(following)
                if following_onset < target:
                    continue
                if following_onset == target and not following.get("_tie_end"):
                    following["_tie_end"] = True
                    following.setdefault("_inferred_tie_end", True)
                break


def _staff_measures(staff):
    return _children(staff, "Measure")


def _measure_events(measure, staff_id: str, voice_index: int, measure_number: str,
                    measure_start: Fraction, bar_len: Fraction, keysig: int,
                    piece_id: str):
    """Interprète une voix d'une mesure et retourne (rows, longueur consommée)."""
    rows = []
    cursor = Fraction(0)
    max_cursor = Fraction(0)
    active_tuplet = Fraction(1)
    main, origin = main_for_staff(staff_id)
    for item in list(measure):
        tag = _local(item.tag)
        if tag == "voice":
            continue
        if tag in {"KeySig", "TimeSig", "Clef", "BarLine", "Dynamic", "Tempo",
                   "LayoutBreak", "StaffText", "RehearsalMark", "Spanner", "Breath",
                   "Fermata", "Articulation", "Harmony", "Symbol", "Text",
                   "InstrumentChange", "Marker", "Jump", "ClefList", "Ambitus",
                   "MultiMeasureRest", "MeasureRepeat"}:
            if tag == "MultiMeasureRest":
                # Une mesure de silence multi-mesures occupe toute sa durée,
                # mais le nombre de mesures est porté par l'attribut.
                continue
            continue
        if tag == "Tuplet":
            ratio = _tuplet_ratio(item)
            if ratio is not None:
                active_tuplet = ratio
            continue
        if tag in {"endTuplet", "TupletEnd"}:
            active_tuplet = Fraction(1)
            continue
        if tag == "location":
            # Décalage temporel explicite dans la voix. Les fractions MuseScore
            # sont exprimées en noires rondes (1 = 4 noires) ; ex. 9/16 = 9/4
            # noires. Un décalage négatif repositionne les éléments suivants.
            fractions_text = _text(item, "fractions")
            if fractions_text:
                try:
                    cursor += Fraction(fractions_text) * 4
                except (ValueError, ZeroDivisionError):
                    pass
            continue
        if tag == "Rest":
            duration = _base_duration(item, bar_len)
            ratio, ends = _chord_tuplet_ratio(item)
            if ratio is not None:
                active_tuplet = ratio
            if duration is None:
                if ends:
                    active_tuplet = Fraction(1)
                continue
            scale = ratio if ratio is not None else active_tuplet
            if ratio is None and active_tuplet != 1:
                scale = active_tuplet
            if _is_grace(item):
                if ends:
                    active_tuplet = Fraction(1)
                continue
            cursor += duration * scale
            if cursor > max_cursor:
                max_cursor = cursor
            if ends:
                active_tuplet = Fraction(1)
            continue
        if tag != "Chord":
            continue
        duration = _base_duration(item, bar_len)
        ratio, ends = _chord_tuplet_ratio(item)
        if ratio is not None:
            active_tuplet = ratio
        if duration is None:
            if ends:
                active_tuplet = Fraction(1)
            continue
        scale = ratio if ratio is not None else active_tuplet
        grace = _is_grace(item)
        if grace:
            event_duration = Fraction(0)
            onset = measure_start + cursor
        else:
            event_duration = duration * scale
            onset = measure_start + cursor
        for note in _children(item, "Note"):
            pitch_value = _int_text(note, "pitch")
            if pitch_value is None:
                continue
            step, alter, octave = _note_spelling(note, pitch_value)
            tie_start, tie_end = _tie_flags(note)
            rows.append({
                "piece_id": piece_id,
                "mesure": measure_number,
                "debut": as_fraction(onset),
                "duree": as_fraction(event_duration),
                "midi": str(midi_pitch(step, alter, octave)),
                "orthographe": note_name(step, alter, octave),
                "armure": str(keysig),
                "portee": staff_id,
                "voix": str(voice_index),
                "main": main,
                "main_origine": origin,
                "ornement": "note_de_grace" if grace else "non",
                "_tie_start": tie_start,
                "_tie_end": tie_end,
            })
        if not grace:
            cursor += event_duration
            if cursor > max_cursor:
                max_cursor = cursor
        if ends:
            active_tuplet = Fraction(1)
    return rows, max_cursor


def convert_mscx(path, piece_id: str, keysig_override: int | None = None) -> list[dict[str, str]]:
    root = ET.fromstring(_load_xml_bytes(path))
    score = _first(root, "Score")
    if score is None:
        # Certains fichiers racine sont directement le Score.
        score = root if _local(root.tag) == "Score" else None
    if score is None:
        raise ValueError("bloc <Score> introuvable dans le fichier MuseScore")
    staves = [child for child in score if _local(child.tag) == "Staff"]
    if not staves:
        raise ValueError("aucune portée <Staff> trouvée dans le fichier MuseScore")
    staff_ids = []
    for index, staff in enumerate(staves, start=1):
        staff_id = (staff.get("id") or str(index)).strip() or str(index)
        staff_ids.append(staff_id)
    measures_by_staff = [_staff_measures(staff) for staff in staves]
    measure_count = max((len(measures) for measures in measures_by_staff), default=0)

    state = {
        staff_id: {"keysig": 0, "bar_len": Fraction(4)}
        for staff_id in staff_ids
    }
    rows = []
    global_time = Fraction(0)
    for measure_index in range(measure_count):
        max_cursor = Fraction(0)
        for staff_id, measures in zip(staff_ids, measures_by_staff):
            if measure_index >= len(measures):
                continue
            measure = measures[measure_index]
            staff_state = state[staff_id]
            # Pré-lecture des attributs de mesure (armure, mètre).
            for descendant in measure.iter():
                tag = _local(descendant.tag)
                if tag == "KeySig":
                    accidental = _int_text(descendant, "accidental")
                    if accidental is None:
                        accidental = _int_text(descendant, "concertKey")
                    if accidental is not None:
                        staff_state["keysig"] = accidental
                elif tag == "TimeSig":
                    sig_n = _int_text(descendant, "sigN")
                    sig_d = _int_text(descendant, "sigD")
                    if sig_n and sig_d:
                        staff_state["bar_len"] = Fraction(4 * sig_n, sig_d)
            keysig = staff_state["keysig"]
            if keysig_override is not None:
                keysig = keysig_override
            bar_len = staff_state["bar_len"]
            measure_number = str(measure_index + 1)
            voices = _children(measure, "voice")
            if not voices:
                voices = [measure]
            for voice_index, voice in enumerate(voices, start=1):
                voice_rows, consumed = _measure_events(
                    voice, staff_id, voice_index, measure_number,
                    global_time, bar_len, keysig, piece_id,
                )
                rows.extend(voice_rows)
                if consumed > max_cursor:
                    max_cursor = consumed
        if max_cursor <= 0:
            max_cursor = Fraction(4)
        global_time += max_cursor
    _infer_tie_endings(rows)
    return merge_tied_rows(rows)
