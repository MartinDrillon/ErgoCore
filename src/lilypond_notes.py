"""Convertisseur LilyPond (.ly) vers le schéma ErgoCore (stdlib uniquement).

Sous-ensemble pris en charge : ``\\relative``, accords ``<...>``, silences
``r``, espacements ``s``, durées héritées, portées multiples ``PianoStaff``,
voix ``<< ... >>`` et ``\\simultaneous``, variables ``nom = { ... }``,
``\\key``, ``\\time``, ``\\partial``, ``\\change Staff``, liaisons ``~``,
notes de grâce (ADR 0003) et langues de notes ``italiano``, ``catalan`` et
``english``.

Ne sont pas encore pris en charge : macros Scheme personnalisées, syntaxe
LilyPond 2.10 ancienne (Parthenia), reprises et triolets. Les blocs
``\\header``, ``\\layout``, ``\\midi`` et ``\\markup`` sont ignorés.
"""
from __future__ import annotations

import re
from fractions import Fraction

from notes_schema import as_fraction, main_for_staff, merge_tied_rows, midi_pitch, note_name

LETTERS = "CDEFGAB"
LETTER_INDEX = {letter: index for index, letter in enumerate(LETTERS)}
MAJOR_BASE_FIFTHS = {"C": 0, "D": 2, "E": 4, "F": -1, "G": 1, "A": 3, "B": 5}

ITALIAN_ROOTS = {"do": "C", "re": "D", "mi": "E", "fa": "F", "sol": "G", "la": "A", "si": "B"}
NOTE_LANGUAGES = {
    "italiano": {
        "roots": ITALIAN_ROOTS,
        "accidentals": (("dd", 2), ("bb", -2), ("d", 1), ("b", -1)),
    },
    "catalan": {
        "roots": ITALIAN_ROOTS,
        "accidentals": (("dd", 2), ("bb", -2), ("d", 1), ("b", -1)),
    },
    "english": {
        "roots": {letter.lower(): letter for letter in LETTERS},
        "accidentals": (("ss", 2), ("ff", -2), ("s", 1), ("f", -1)),
    },
}


# ---------------------------------------------------------------------------
# Lecture du texte : commentaires, chaînes, jetons
# ---------------------------------------------------------------------------

def _strip_comments(text: str) -> str:
    out = []
    index = 0
    length = len(text)
    in_string = False
    while index < length:
        char = text[index]
        if in_string:
            out.append(char)
            index += 1
            if char == "\\" and index < length:
                out.append(text[index])
                index += 1
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == "%":
            if index + 1 < length and text[index + 1] == "{":
                end = text.find("%}", index + 2)
                index = length if end < 0 else end + 2
            else:
                end = text.find("\n", index)
                index = length if end < 0 else end + 1
                out.append("\n")
            continue
        out.append(char)
        index += 1
    return "".join(out)


def _skip_scheme(text: str, index: int) -> int:
    length = len(text)
    if index < length and text[index] == "#":
        index += 1
    if index < length and text[index] == "'":
        index += 1
    if index >= length or text[index] != "(":
        return index
    depth = 0
    while index < length:
        char = text[index]
        if char == '"':
            index += 1
            while index < length and text[index] != '"':
                if text[index] == "\\" and index + 1 < length:
                    index += 2
                    continue
                index += 1
            index += 1
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return length


def tokenize(text: str) -> list[str]:
    """Découpe le texte LilyPond en jetons structurants et mots musicaux."""
    text = _strip_comments(text)
    tokens = []
    index = 0
    length = len(text)
    delimiters = '{}<>|=\\"'
    while index < length:
        char = text[index]
        if char.isspace():
            index += 1
            continue
        if char == '"':
            end = index + 1
            while end < length:
                if text[end] == "\\" and end + 1 < length:
                    end += 2
                    continue
                if text[end] == '"':
                    end += 1
                    break
                end += 1
            tokens.append(text[index:end])
            index = end
            continue
        if char == "#" and index + 1 < length and text[index + 1] in "'(":
            index = _skip_scheme(text, index)
            continue
        if char == "\\":
            if index + 1 < length and text[index + 1] == "\\":
                tokens.append("\\\\")
                index += 2
                continue
            end = index + 1
            while end < length and (text[end].isalpha() or text[end] in "@-"):
                end += 1
            tokens.append(text[index:end])
            index = end
            continue
        if char in "{}<>|=":
            if char == "<" and index + 1 < length and text[index + 1] == "<":
                tokens.append("<<")
                index += 2
                continue
            if char == ">" and index + 1 < length and text[index + 1] == ">":
                tokens.append(">>")
                index += 2
                continue
            tokens.append(char)
            index += 1
            continue
        end = index
        while end < length:
            current = text[end]
            if current.isspace() or current in delimiters or current == "#":
                break
            end += 1
        if end == index:
            index += 1
            continue
        tokens.append(text[index:end])
        index = end
    return tokens


def _strip_quotes(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] == '"':
        return token[1:-1]
    return token


def detect_language(text: str, hint: str | None = None) -> str:
    candidates = ("italiano", "catalan", "english")
    if hint:
        for candidate in candidates:
            if candidate in hint.lower():
                return candidate
    match = re.search(r'\\language\s+"([^"]+)"', text)
    if match:
        for candidate in candidates:
            if candidate in match.group(1).lower():
                return candidate
    if re.search(r"(?:^|\s)(?:do|re|mi|fa|sol|la|si)[#?!',0-9]", text):
        return "italiano"
    return "english"
# ---------------------------------------------------------------------------
# Analyse syntaxique : arbre des blocs, accords et expressions
# ---------------------------------------------------------------------------

def _parse_until(tokens, pos, end_token):
    nodes = []
    length = len(tokens)
    while pos < length:
        token = tokens[pos]
        if token == end_token:
            return nodes, pos + 1
        if token == "{":
            children, pos = _parse_until(tokens, pos + 1, "}")
            nodes.append(("seq", children))
            continue
        if token == "<<":
            children, pos = _parse_until(tokens, pos + 1, ">>")
            nodes.append(("sim", children))
            continue
        if token == "<":
            parts = []
            cursor = pos + 1
            while cursor < length and tokens[cursor] != ">":
                parts.append(tokens[cursor])
                cursor += 1
            pos = cursor + 1 if cursor < length else cursor
            suffix = ""
            if pos < length and (re.match(r"^\d", tokens[pos]) or tokens[pos] in ("\\breve", "\\longa")):
                suffix = tokens[pos]
                pos += 1
            nodes.append(("chord", parts, suffix))
            continue
        if token in ("}", ">>", ">"):
            pos += 1
            continue
        nodes.append(token)
        pos += 1
    return nodes, pos


def _parse_single_node(tokens, pos):
    if pos >= len(tokens):
        return None, pos
    token = tokens[pos]
    if token == "{":
        children, pos = _parse_until(tokens, pos + 1, "}")
        return ("seq", children), pos
    if token == "<<":
        children, pos = _parse_until(tokens, pos + 1, ">>")
        return ("sim", children), pos
    if token == "<":
        parts = []
        cursor = pos + 1
        while cursor < len(tokens) and tokens[cursor] != ">":
            parts.append(tokens[cursor])
            cursor += 1
        cursor = cursor + 1 if cursor < len(tokens) else cursor
        suffix = ""
        if cursor < len(tokens) and (re.match(r"^\d", tokens[cursor]) or tokens[cursor] in ("\\breve", "\\longa")):
            suffix = tokens[cursor]
            cursor += 1
        return ("chord", parts, suffix), cursor
    return token, pos + 1


def _parse_music_expression(tokens, pos):
    if pos >= len(tokens):
        return None, pos
    token = tokens[pos]
    if token in ("\\relative", "\\fixed") and pos + 1 < len(tokens):
        start_token = tokens[pos + 1]
        if _parse_any_language_note(start_token) is not None:
            expr, next_pos = _parse_single_node(tokens, pos + 2)
            kind = "relative" if token == "\\relative" else "fixed"
            return (kind, start_token, expr), next_pos
    return _parse_single_node(tokens, pos)


def parse_top_level(tokens):
    """Retourne (scores, indice de langue) ; l'environnement est capturé par score."""
    env = {}
    scores = []
    language_hint = None
    pos = 0
    length = len(tokens)
    while pos < length:
        token = tokens[pos]
        if token == "\\include" and pos + 1 < length:
            language_hint = _strip_quotes(tokens[pos + 1])
            pos += 2
            continue
        if token == "\\version" and pos + 1 < length:
            pos += 2
            continue
        if token == "\\score" and pos + 1 < length:
            expr, pos = _parse_single_node(tokens, pos + 1)
            scores.append((expr, dict(env), language_hint))
            continue
        if token in ("\\header", "\\markup", "\\layout", "\\midi", "\\paper") and pos + 1 < length:
            _, pos = _parse_single_node(tokens, pos + 1)
            continue
        if (
            not token.startswith("\\")
            and token not in ("{", "}", "<<", ">>", "<", ">", "\\\\")
            and pos + 1 < length
            and tokens[pos + 1] == "="
        ):
            name = token
            expr, pos = _parse_music_expression(tokens, pos + 2)
            env[name] = expr
            continue
        pos += 1
    return scores, language_hint


def _scan_staff_contexts(nodes):
    found = []
    index = 0
    while index < len(nodes):
        node = nodes[index]
        if (
            isinstance(node, str)
            and node in ("\\context", "\\new")
            and index + 1 < len(nodes)
            and isinstance(nodes[index + 1], str)
        ):
            context_type = nodes[index + 1]
            if context_type == "Staff":
                cursor = index + 2
                name = None
                if cursor + 1 < len(nodes) and nodes[cursor] == "=":
                    name = _strip_quotes(str(nodes[cursor + 1]))
                    cursor += 2
                content = nodes[cursor] if cursor < len(nodes) else None
                found.append((name, content))
                index = cursor + 1
                continue
            index += 2
            continue
        if isinstance(node, tuple) and node[0] in ("seq", "sim"):
            found.extend(_scan_staff_contexts(node[1]))
        index += 1
    return found


def _extract_staff_contexts(score_node):
    if isinstance(score_node, tuple) and score_node[0] == "seq":
        return _scan_staff_contexts(score_node[1])
    if isinstance(score_node, tuple) and score_node[0] == "sim":
        return _scan_staff_contexts(score_node[1])
    return []
# ---------------------------------------------------------------------------
# Hauteurs, durées, silences et tonalités
# ---------------------------------------------------------------------------

def _duration_value(reciprocal: str, dots: str = "", factor_num=None, factor_den=None) -> Fraction:
    if reciprocal == "00":
        base = Fraction(16, 1)
    elif reciprocal == "0":
        base = Fraction(8, 1)
    else:
        base = Fraction(4, int(reciprocal))
    if dots:
        base *= Fraction(2 ** (len(dots) + 1) - 1, 2 ** len(dots))
    if factor_num:
        denominator = int(factor_den) if factor_den else 1
        base *= Fraction(int(factor_num), denominator)
    return base


def _parse_duration_text(text: str):
    if text == "\\breve":
        return Fraction(8, 1), False
    if text == "\\longa":
        return Fraction(16, 1), False
    match = re.match(r"^(\d+)(\.*)(?:\*(\d+)(?:/(\d+))?)?", text)
    if not match:
        return None, False
    reciprocal, dots, factor_num, factor_den = match.groups()
    return _duration_value(reciprocal, dots, factor_num, factor_den), "~" in text[match.end():]


def parse_note_token(token: str, language):
    """Analyse un jeton de note simple ; retourne None si ce n'est pas une note."""
    if not isinstance(token, str) or not token or token.startswith(("\\", '"')):
        return None
    roots = language["roots"]
    pattern = "|".join(re.escape(root) for root in sorted(roots, key=len, reverse=True))
    match = re.match(rf"^({pattern})", token, flags=re.IGNORECASE)
    if not match:
        return None
    root = match.group(1).lower()
    if root not in roots:
        return None
    letter = roots[root]
    rest = token[match.end():]
    alter = 0
    for suffix, value in language["accidentals"]:
        if rest.startswith(suffix):
            alter = value
            rest = rest[len(suffix):]
            break
    apostrophes = 0
    commas = 0
    while rest and rest[0] in "',!?":
        if rest[0] == "'":
            apostrophes += 1
        elif rest[0] == ",":
            commas += 1
        rest = rest[1:]
    duration = None
    if rest and rest[0].isdigit():
        duration_match = re.match(r"^(\d+)(\.*)(?:\*(\d+)(?:/(\d+))?)?", rest)
        if not duration_match:
            return None
        reciprocal, dots, factor_num, factor_den = duration_match.groups()
        duration = _duration_value(reciprocal, dots, factor_num, factor_den)
        rest = rest[duration_match.end():]
    if rest and not re.fullmatch(r"[~()\[\]^_!?\-:<>]*", rest):
        return None
    return {
        "letter": letter,
        "alter": alter,
        "apostrophes": apostrophes,
        "commas": commas,
        "duration": duration,
        "tie": "~" in rest,
    }


def _parse_any_language_note(token: str):
    for language in NOTE_LANGUAGES.values():
        descriptor = parse_note_token(token, language)
        if descriptor is not None:
            return descriptor
    return None


def _parse_rest_token(token: str):
    if not isinstance(token, str) or not token or token.startswith(("\\", '"')):
        return None
    match = re.match(r"^([rsR])(\d*)(\.*)(?:\*(\d+)(?:/(\d+))?)?", token)
    if not match:
        return None
    symbol, reciprocal, dots, factor_num, factor_den = match.groups()
    rest = token[match.end():]
    if rest and not re.fullmatch(r"[~()\[\]^_!?\-:<>]*", rest):
        return None
    duration = None
    if reciprocal:
        duration = _duration_value(reciprocal, dots, factor_num, factor_den)
    return {"spacer": symbol == "s", "duration": duration}


def _absolute_diatonic(descriptor) -> int:
    octave = 3 + descriptor["apostrophes"] - descriptor["commas"]
    return octave * 7 + LETTER_INDEX[descriptor["letter"]]


def _key_fifths(root_descriptor, mode: str) -> int:
    major = MAJOR_BASE_FIFTHS[root_descriptor["letter"]] + 7 * root_descriptor["alter"]
    if mode.lower() in ("minor", "mineur", "mol"):
        return major - 3
    return major
# ---------------------------------------------------------------------------
# Interprétation en événements datés
# ---------------------------------------------------------------------------

class _State:
    __slots__ = (
        "staff", "voice", "time", "duration", "relative", "prev_diatonic",
        "keysig", "bar_len", "pickup", "last_rows", "tie_pending",
    )

    def __init__(self, staff, voice, time=Fraction(0), duration=Fraction(1),
                 relative=False, prev_diatonic=None, keysig=0,
                 bar_len=Fraction(4), pickup=Fraction(0)):
        self.staff = staff
        self.voice = voice
        self.time = time
        self.duration = duration
        self.relative = relative
        self.prev_diatonic = prev_diatonic
        self.keysig = keysig
        self.bar_len = bar_len
        self.pickup = pickup
        self.last_rows = []
        self.tie_pending = {}

    def copy_for_branch(self, voice):
        return _State(
            self.staff, voice, time=self.time, duration=self.duration,
            relative=self.relative, prev_diatonic=self.prev_diatonic,
            keysig=self.keysig, bar_len=self.bar_len, pickup=self.pickup,
        )


class _Interpreter:
    def __init__(self, env, language, staff_map, piece_id):
        self.env = env
        self.language = language
        self.staff_map = staff_map
        self.piece_id = piece_id
        self.rows = []
        self.voice_counter = 0

    def new_voice(self) -> str:
        self.voice_counter += 1
        return str(self.voice_counter)

    def measure_number(self, state, onset: Fraction) -> str:
        if state.bar_len <= 0:
            return ""
        if state.pickup and onset < state.pickup:
            return "0"
        base = onset - state.pickup if state.pickup else onset
        return str(1 + int(base // state.bar_len))

    def resolve_pitch(self, descriptor, state):
        letter = descriptor["letter"]
        letter_index = LETTER_INDEX[letter]
        marks = descriptor["apostrophes"] - descriptor["commas"]
        if state.relative and state.prev_diatonic is not None:
            octave_guess = state.prev_diatonic // 7
            candidate = octave_guess * 7 + letter_index
            diff = candidate - state.prev_diatonic
            while diff > 3:
                candidate -= 7
                diff -= 7
            while diff < -3:
                candidate += 7
                diff += 7
            candidate += 7 * marks
        else:
            octave = 3 + marks
            candidate = octave * 7 + letter_index
        state.prev_diatonic = candidate
        octave = candidate // 7
        spelling = note_name(letter, descriptor["alter"], octave)
        midi = midi_pitch(letter, descriptor["alter"], octave)
        return spelling, midi

    def emit_notes(self, state, pitches, duration, onset, grace=False, tie_flag=False):
        main, origin = main_for_staff(str(state.staff))
        row_duration = Fraction(0) if grace else duration
        event_rows = []
        for spelling, midi in pitches:
            tie_end = False
            if not grace:
                pending_end = state.tie_pending.get(midi)
                if pending_end is not None and pending_end == onset:
                    tie_end = True
                    state.tie_pending.pop(midi, None)
            row = {
                "piece_id": self.piece_id,
                "mesure": self.measure_number(state, onset),
                "debut": as_fraction(onset),
                "duree": as_fraction(row_duration),
                "midi": str(midi),
                "orthographe": spelling,
                "armure": str(state.keysig),
                "portee": str(state.staff),
                "voix": state.voice,
                "main": main,
                "main_origine": origin,
                "ornement": "note_de_grace" if grace else "non",
                "_tie_start": bool(tie_flag and not grace),
                "_tie_end": tie_end,
            }
            self.rows.append(row)
            event_rows.append(row)
        state.last_rows = event_rows
        if tie_flag and not grace:
            for _spelling, midi in pitches:
                state.tie_pending[midi] = onset + row_duration
        return event_rows

    def mark_tie(self, state):
        for row in state.last_rows:
            row["_tie_start"] = True
            midi = int(row["midi"])
            state.tie_pending[midi] = Fraction(row["debut"]) + Fraction(row["duree"])

    def emit_note_descriptor(self, descriptor, state, grace):
        duration = descriptor["duration"] if descriptor["duration"] is not None else state.duration
        onset = state.time
        spelling, midi = self.resolve_pitch(descriptor, state)
        self.emit_notes(state, [(spelling, midi)], duration, onset, grace=grace,
                        tie_flag=descriptor.get("tie", False))
        if not grace:
            state.time += duration
            state.duration = duration

    def emit_rest(self, rest, state, grace=False):
        duration = rest["duration"] if rest["duration"] is not None else state.duration
        if not grace:
            state.time += duration
            state.duration = duration
        state.last_rows = []
        state.tie_pending.clear()

    def interpret_chord(self, node, state, grace=False):
        parts, suffix = node[1], node[2]
        duration = state.duration
        tie_flag = False
        if suffix:
            parsed_duration, tie_from_suffix = _parse_duration_text(suffix)
            if parsed_duration is not None:
                duration = parsed_duration
            tie_flag = tie_from_suffix
        pitches = []
        first_diatonic = None
        for token in parts:
            if not isinstance(token, str) or token.startswith(("\\", '"')):
                continue
            descriptor = parse_note_token(token, self.language)
            if descriptor is not None:
                pitches.append(self.resolve_pitch(descriptor, state))
                if first_diatonic is None:
                    first_diatonic = state.prev_diatonic
        if not pitches:
            return
        # En mode relatif, les notes d'un accord sont calculées l'une après
        # l'autre, mais la musique suivante repart de la première note de
        # l'accord (comportement vérifié avec LilyPond 2.26).
        if first_diatonic is not None:
            state.prev_diatonic = first_diatonic
        onset = state.time
        self.emit_notes(state, pitches, duration, onset, grace=grace, tie_flag=tie_flag)
        if not grace:
            state.time += duration
            state.duration = duration
    def interpret_item(self, node, state, grace=False):
        if node is None:
            return
        if isinstance(node, tuple):
            kind = node[0]
            if kind == "seq":
                self.interpret_nodes(node[1], state, grace)
            elif kind == "sim":
                self.interpret_sim(node[1], state, grace)
            elif kind == "chord":
                self.interpret_chord(node, state, grace)
            elif kind in ("relative", "fixed"):
                start_descriptor = parse_note_token(node[1], self.language)
                if start_descriptor is not None:
                    state.relative = kind == "relative"
                    if state.relative:
                        state.prev_diatonic = _absolute_diatonic(start_descriptor)
                self.interpret_item(node[2], state, grace)
            return
        if not isinstance(node, str):
            return
        if node.startswith("\\"):
            name = node[1:]
            if name in self.env:
                self.interpret_item(self.env[name], state, grace)
            return
        if node.startswith('"') or node in ("|", "=", "\\\\", ">>", "}", ">"):
            return
        if node == "~":
            self.mark_tie(state)
            return
        descriptor = parse_note_token(node, self.language)
        if descriptor is not None:
            self.emit_note_descriptor(descriptor, state, grace)
            return
        rest = _parse_rest_token(node)
        if rest is not None:
            self.emit_rest(rest, state, grace)

    def _interpret_branches(self, branches, state, grace=False):
        if not branches:
            return
        end = state.time
        relative = state.relative
        previous_diatonic = state.prev_diatonic
        last_child = None
        for branch_nodes in branches:
            child = state.copy_for_branch(self.new_voice())
            # En mode relatif, LilyPond enchaîne les voix simultanées dans
            # l'ordre du texte : chaque voix part de la dernière hauteur de
            # la voix précédente, et la musique suivante part de la dernière
            # voix.
            child.relative = relative
            child.prev_diatonic = previous_diatonic
            self.interpret_nodes(branch_nodes, child, grace)
            relative = child.relative
            previous_diatonic = child.prev_diatonic
            last_child = child
            if child.time > end:
                end = child.time
        state.time = end
        state.relative = relative
        state.prev_diatonic = previous_diatonic
        if last_child is not None:
            state.duration = last_child.duration

    def interpret_sim(self, children, state, grace=False):
        if any(isinstance(child, str) and child == "\\\\" for child in children):
            branches = []
            current = []
            for child in children:
                if isinstance(child, str) and child == "\\\\":
                    if current:
                        branches.append(current)
                        current = []
                else:
                    current.append(child)
            if current:
                branches.append(current)
        else:
            branches = [[child] for child in children if child is not None]
        self._interpret_branches(branches, state, grace)

    def interpret_simultaneous(self, node, state, grace=False):
        if isinstance(node, tuple) and node[0] == "seq":
            branches = [
                [item] for item in node[1]
                if not (isinstance(item, str) and item in ("|", "\\\\"))
            ]
        else:
            branches = [[node]]
        self._interpret_branches(branches, state, grace)

    def interpret_nodes(self, nodes, state, grace=False):
        index = 0
        while index < len(nodes):
            node = nodes[index]
            if not isinstance(node, str):
                self.interpret_item(node, state, grace)
                index += 1
                continue
            if node in ("|", "=", "\\\\", ">>", "}", ">"):
                index += 1
                continue
            if node == "~":
                self.mark_tie(state)
                index += 1
                continue
            if node.startswith('"'):
                index += 1
                continue
            if node.startswith("\\"):
                name = node[1:]
                if name in self.env:
                    self.interpret_item(self.env[name], state, grace)
                    index += 1
                    continue
                if name in ("relative", "fixed"):
                    start_descriptor = None
                    expr_index = index + 1
                    if index + 1 < len(nodes) and isinstance(nodes[index + 1], str):
                        start_descriptor = parse_note_token(nodes[index + 1], self.language)
                        if start_descriptor is not None:
                            expr_index = index + 2
                    if start_descriptor is not None:
                        state.relative = name == "relative"
                        if state.relative:
                            state.prev_diatonic = _absolute_diatonic(start_descriptor)
                    if expr_index < len(nodes):
                        self.interpret_item(nodes[expr_index], state, grace)
                        index = expr_index + 1
                    else:
                        index = expr_index
                    continue
                if name == "key" and index + 2 < len(nodes):
                    root_descriptor = parse_note_token(nodes[index + 1], self.language)
                    mode = nodes[index + 2]
                    if root_descriptor is not None:
                        mode_name = mode[1:] if isinstance(mode, str) and mode.startswith("\\") else str(mode)
                        state.keysig = _key_fifths(root_descriptor, mode_name)
                    index += 3
                    continue
                if name == "time" and index + 1 < len(nodes):
                    match = re.match(r"^(\d+)/(\d+)$", str(nodes[index + 1]))
                    if match:
                        numerator, denominator = map(int, match.groups())
                        state.bar_len = Fraction(numerator * 4, denominator)
                    index += 2
                    continue
                if name == "partial" and index + 1 < len(nodes):
                    duration, _ = _parse_duration_text(str(nodes[index + 1]))
                    if duration is not None:
                        state.pickup = duration
                    index += 2
                    continue
                if name == "change":
                    cursor = index + 1
                    if cursor < len(nodes) and nodes[cursor] == "Staff":
                        cursor += 1
                    if cursor < len(nodes) and nodes[cursor] == "=":
                        cursor += 1
                    if cursor < len(nodes) and isinstance(nodes[cursor], str):
                        target = _strip_quotes(nodes[cursor])
                        fallback = {"md": 1, "up": 1, "right": 1, "mg": 2, "down": 2, "left": 2}
                        state.staff = self.staff_map.get(target, fallback.get(target, state.staff))
                        cursor += 1
                    index = cursor
                    continue
                if name in ("clef", "bar", "tempo", "set", "override", "revert"):
                    index += 2 if index + 1 < len(nodes) else 1
                    continue
                if name in ("grace", "appoggiatura", "acciaccatura"):
                    if index + 1 < len(nodes):
                        self.interpret_item(nodes[index + 1], state, grace=True)
                        index += 2
                    else:
                        index += 1
                    continue
                if name == "afterGrace":
                    if index + 1 < len(nodes):
                        self.interpret_item(nodes[index + 1], state, grace)
                        index += 2
                    else:
                        index += 1
                        continue
                    cursor = index
                    while (
                        cursor < len(nodes)
                        and isinstance(nodes[cursor], str)
                        and nodes[cursor].startswith("\\")
                    ):
                        cursor += 1
                    if cursor < len(nodes):
                        self.interpret_item(nodes[cursor], state, grace=True)
                        index = cursor + 1
                    else:
                        index = cursor
                    continue
                if name == "simultaneous":
                    if index + 1 < len(nodes):
                        self.interpret_simultaneous(nodes[index + 1], state, grace)
                        index += 2
                    else:
                        index += 1
                    continue
                if name == "rest":
                    index += 1
                    continue
                index += 1
                continue
            lookahead_rest = (
                index + 1 < len(nodes)
                and isinstance(nodes[index + 1], str)
                and nodes[index + 1] == "\\rest"
            )
            if lookahead_rest:
                descriptor = parse_note_token(node, self.language)
                if descriptor is not None:
                    duration = descriptor["duration"] if descriptor["duration"] is not None else state.duration
                    if not grace:
                        state.time += duration
                        state.duration = duration
                    state.last_rows = []
                    state.tie_pending.clear()
                index += 2
                continue
            descriptor = parse_note_token(node, self.language)
            if descriptor is not None:
                self.emit_note_descriptor(descriptor, state, grace)
                index += 1
                continue
            rest = _parse_rest_token(node)
            if rest is not None:
                self.emit_rest(rest, state, grace)
            index += 1


# ---------------------------------------------------------------------------
# Points d'entrée
# ---------------------------------------------------------------------------

def convert_lilypond_text(text: str, piece_id: str, language: str | None = None,
                          movement: int | None = None) -> list[dict[str, str]]:
    tokens = tokenize(text)
    scores, language_hint = parse_top_level(tokens)
    if not scores:
        raise ValueError("aucun bloc \\score trouvé")
    if movement is not None:
        if not 1 <= movement <= len(scores):
            raise ValueError(f"mouvement {movement} demandé mais {len(scores)} bloc(s) \\score")
        selected = [scores[movement - 1]]
    elif len(scores) == 1:
        selected = scores
    else:
        raise ValueError(
            f"{len(scores)} blocs \\score trouvés : préciser movement (1 à {len(scores)})"
        )
    language_name = language or detect_language(text, language_hint)
    if language_name not in NOTE_LANGUAGES:
        raise ValueError(f"langue de notes non prise en charge : {language_name}")
    note_language = NOTE_LANGUAGES[language_name]
    rows = []
    for score_node, env, hint in selected:
        staves = _extract_staff_contexts(score_node)
        if not staves:
            raise ValueError("aucun contexte Staff trouvé dans le bloc \\score")
        staff_map = {}
        for number, (name, _content) in enumerate(staves, start=1):
            if name:
                staff_map[name] = number
        for name, number in (("md", 1), ("up", 1), ("right", 1), ("mg", 2), ("down", 2), ("left", 2)):
            staff_map.setdefault(name, number)
        interpreter = _Interpreter(env, note_language, staff_map, piece_id)
        for number, (_name, content) in enumerate(staves, start=1):
            state = _State(staff=number, voice=interpreter.new_voice())
            if content is not None:
                interpreter.interpret_item(content, state)
        rows.extend(merge_tied_rows(interpreter.rows))
    return rows


def convert_lilypond_file(path, piece_id: str, language: str | None = None,
                          movement: int | None = None) -> list[dict[str, str]]:
    text = open(path, encoding="utf-8").read()
    return convert_lilypond_text(text, piece_id, language=language, movement=movement)

