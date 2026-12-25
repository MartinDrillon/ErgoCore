"""Convertisseur LilyPond (.ly) vers le schéma ErgoCore (stdlib uniquement).

Sous-ensemble pris en charge : ``\\relative`` et mode absolu ``\\notemode``,
accords ``<...>``, silences ``r``, espacements ``s``, durées héritées,
portées multiples ``PianoStaff``, voix ``<< ... >>`` et ``\\simultaneous``,
variables et contextes, tags, ``\\times``, ``\\repeat unfold`` (état relatif
restauré à chaque répétition comme LilyPond) et ``\\repeat volta`` avec
``\\alternative`` (état relatif des alternatives dans l'ordre du texte, comme
LilyPond), ``\\key``, ``\\time`` et
changements de mètre (numérotation conservée), durées ``\\breve``/``\\longa``
avec multiplicateur, ``\\partial``, ``\\change Staff``, liaisons ``~``, notes
de grâce (``ornement = note_de_grace``, ADR 0003), syntaxe ancienne avec
doigtés et marqueurs de trémolo accolés, chaînes Scheme ``#"..."`` dans les
blocs ``#(...)``, langues de notes ``italiano``, ``catalan``, ``english``,
``nederlands`` (défaut LilyPond) et ``deutsch``, articulations et liaisons
collées aux notes (``-.``, ``--``, doigtés), commandes de nuance ``\\<``,
``\\>``, ``\\!``, ``\\score`` affecté à une variable puis invoqué (ou collecté
comme mouvement isolé), notes de bas de page ``\\footnote`` et ``\\markup``
ignorées dans la musique, fichiers ``score.ily`` + ``global.ily`` voisins,
portées encodées par ``PianoStaff``/``ChoirStaff`` avec contextes ``Voice``
imbriqués, portées ``ossia`` ignorées, ``\\relative`` sans hauteur de
référence (première note en absolu, puis relatif), incipits ignorés, et
résolution récursive des ``\\include`` locaux
portant des variables ou de la musique (y compris dans les dossiers ancêtres ;
les includes de langue ou de mise en page absents restent ignorés).

Ne sont pas encore pris en charge : macros Scheme personnalisées (ex.
ornements ``\\shake``/``\\slash``, ``\\prall``, ``\\turn``, ignorés sans
inventer de notes), reprises non dépliées portées par un ``global.ily``
externe, numérotation exacte des mesures après commandes ``\\meas``
(Parthenia). Les blocs ``\\header``, ``\\layout``, ``\\midi`` et ``\\markup``
sont ignorés.
"""
from __future__ import annotations

import re
from fractions import Fraction
from pathlib import Path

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


def _dutch_note_names() -> dict[str, tuple[str, int]]:
    names: dict[str, tuple[str, int]] = {}
    for letter in "cdefgab":
        base = letter.upper()
        names[letter] = (base, 0)
        names[f"{letter}is"] = (base, 1)
        names[f"{letter}isis"] = (base, 2)
        names[f"{letter}es"] = (base, -1)
        names[f"{letter}eses"] = (base, -2)
    # Graphies néerlandaises usuelles : es, as, bes et leurs variantes.
    names.update({
        "es": ("E", -1), "ees": ("E", -1),
        "eses": ("E", -2), "eeses": ("E", -2),
        "as": ("A", -1), "aes": ("A", -1),
        "ases": ("A", -2), "aeses": ("A", -2),
        "bes": ("B", -1), "beses": ("B", -2),
    })
    return names


def _german_note_names() -> dict[str, tuple[str, int]]:
    names: dict[str, tuple[str, int]] = {}
    for letter in "cdefg":
        base = letter.upper()
        names[letter] = (base, 0)
        names[f"{letter}is"] = (base, 1)
        names[f"{letter}isis"] = (base, 2)
        names[f"{letter}es"] = (base, -1)
        names[f"{letter}eses"] = (base, -2)
    names.update({
        "e": ("E", 0), "eis": ("E", 1), "eisis": ("E", 2),
        "es": ("E", -1), "eses": ("E", -2),
        "a": ("A", 0), "ais": ("A", 1), "aisis": ("A", 2),
        "as": ("A", -1), "asas": ("A", -2), "ases": ("A", -2),
        "b": ("B", -1), "heses": ("B", -2),
        "h": ("B", 0), "his": ("B", 1), "hisis": ("B", 2),
    })
    return names


def _names_language(names: dict[str, tuple[str, int]]) -> dict:
    pattern = "|".join(
        re.escape(name) for name in sorted(names, key=len, reverse=True)
    )
    return {
        "names": names,
        "pattern": re.compile(rf"^({pattern})", flags=re.IGNORECASE),
    }


NOTE_LANGUAGES["nederlands"] = _names_language(_dutch_note_names())
NOTE_LANGUAGES["deutsch"] = _names_language(_german_note_names())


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
    """Saute un jeton Scheme : #(...), #'(...), #'symbole, #4, ##t, #"..."."""
    length = len(text)
    if index < length and text[index] == "#":
        index += 1
    if index < length and text[index] == "'":
        index += 1
        if index >= length or text[index] != "(":
            while (
                index < length
                and not text[index].isspace()
                and text[index] not in '{}<>|()"'
            ):
                index += 1
            return index
    if index < length and text[index] == '"':
        index += 1
        while index < length:
            if text[index] == "\\" and index + 1 < length:
                index += 2
                continue
            if text[index] == '"':
                return index + 1
            index += 1
        return index
    if index >= length or text[index] != "(":
        while (
            index < length
            and not text[index].isspace()
            and text[index] not in '{}<>|()"'
        ):
            index += 1
        return index
    depth = 0
    while index < length:
        char = text[index]
        if char == '"':
            index += 1
            while index < length:
                if text[index] == "\\" and index + 1 < length:
                    index += 2
                    continue
                if text[index] == '"':
                    index += 1
                    break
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
        if char == "#":
            index = _skip_scheme(text, index)
            tokens.append("#()")
            continue
        if char == "\\":
            if index + 1 < length and text[index + 1] == "\\":
                tokens.append("\\\\")
                index += 2
                continue
            end = index + 1
            while end < length and (text[end].isalpha() or text[end] in "@-"):
                end += 1
            if end == index + 1 and end < length and text[end] in "<>!()[]":
                end += 1
            tokens.append(text[index:end])
            index = end
            continue
        if char in "{}<>|=[]()~":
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
            if current.isspace() or current in delimiters or current in "[]()~" or current == "#":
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
    candidates = ("italiano", "catalan", "english", "nederlands", "deutsch")
    if hint:
        for candidate in candidates:
            if candidate in hint.lower():
                return candidate
    for pattern in (r'\\language\s+"([^"]+)"', r'\\include\s+"([^"]+)"'):
        for match in re.finditer(pattern, text):
            for candidate in candidates:
                if candidate in match.group(1).lower():
                    return candidate
    if re.search(r"(?:^|\s)(?:do|re|mi|fa|sol|la|si)[#?!',0-9]", text):
        return "italiano"
    # LilyPond utilise les noms néerlandais par défaut en l'absence de déclaration.
    return "nederlands"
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
                if suffix in ("\\breve", "\\longa") and pos < length and re.match(
                    r"^\*\d+(?:/\d+)?$", str(tokens[pos])
                ):
                    suffix += tokens[pos]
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
            if suffix in ("\\breve", "\\longa") and cursor < len(tokens) and re.match(
                r"^\*\d+(?:/\d+)?$", str(tokens[cursor])
            ):
                suffix += tokens[cursor]
                cursor += 1
        return ("chord", parts, suffix), cursor
    return token, pos + 1


def _parse_music_expression(tokens, pos):
    if pos >= len(tokens):
        return None, pos
    token = tokens[pos]
    if token == "\\score" and pos + 1 < len(tokens):
        expr, next_pos = _parse_single_node(tokens, pos + 1)
        return ("score", expr), next_pos
    if token in ("\\relative", "\\fixed") and pos + 1 < len(tokens):
        kind = "relative" if token == "\\relative" else "fixed"
        start_token = None
        expr_pos = pos + 1
        candidate = tokens[pos + 1]
        if isinstance(candidate, str) and _parse_any_language_note(candidate) is not None:
            start_token = candidate
            expr_pos = pos + 2
        # Sans hauteur de référence, LilyPond octalise la première note en
        # absolu puis fait suivre le reste en relatif : on représente cela
        # avec une référence None (voir resolve_pitch).
        expr, next_pos = _parse_single_node(tokens, expr_pos)
        return (kind, start_token, expr), next_pos
    if token in ("\\context", "\\new") and pos + 1 < len(tokens):
        # Conserver l'enveloppe de contexte dans les variables : certaines
        # partitions affectent des portées entières à une variable
        # (SopraneStaff = \context Staff = ...), indispensable pour retrouver
        # les deux portées du \score.
        prefix = [token, tokens[pos + 1]]
        cursor = pos + 2
        if cursor + 1 < len(tokens) and tokens[cursor] == "=":
            prefix.extend(["=", tokens[cursor + 1]])
            cursor += 2
        if cursor < len(tokens) and tokens[cursor] == "\\with":
            with_expr, cursor = _parse_single_node(tokens, cursor + 1)
            prefix.extend(["\\with", with_expr])
        if cursor >= len(tokens):
            return ("seq", prefix), cursor
        content, cursor = _parse_music_expression(tokens, cursor)
        return ("seq", prefix + [content]), cursor
    if token in ("\\tag", "\\removeWithTag", "\\keepWithTag", "\\unfoldRepeats"):
        return _parse_music_expression(tokens, pos + 1)
    return _parse_single_node(tokens, pos)


def parse_top_level(tokens):
    """Retourne (scores, indice de langue) ; l'environnement est capturé par score."""
    env = {}
    scores = []
    score_variables = []
    language_hint = None
    pos = 0
    length = len(tokens)
    while pos < length:
        token = tokens[pos]
        if token == "\\include" and pos + 1 < length:
            include_name = _strip_quotes(tokens[pos + 1])
            if any(
                candidate in include_name.lower()
                for candidate in ("italiano", "catalan", "english", "nederlands", "deutsch")
            ):
                language_hint = include_name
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
            if pos + 3 < length and tokens[pos + 3] == "=":
                env[name] = None
                pos += 2
                continue
            expr, pos = _parse_music_expression(tokens, pos + 2)
            if isinstance(expr, tuple) and expr and expr[0] == "score":
                # Un \score affecté à une variable capture l'environnement de
                # sa définition (plusieurs fichiers inclus peuvent réutiliser
                # les mêmes noms de variables, ex. upper/lower).
                env[name] = ("score", expr[1], dict(env))
                score_variables.append(name)
            else:
                env[name] = expr
            continue
        if token.startswith("\\"):
            name = token[1:]
            value = env.get(name)
            if isinstance(value, tuple) and value and value[0] == "score":
                scores.append((value[1], value[2], language_hint))
                pos += 1
                continue
        pos += 1
    if not scores:
        for name in score_variables:
            value = env.get(name)
            if isinstance(value, tuple) and value and value[0] == "score":
                scores.append((value[1], value[2], language_hint))
    return scores, language_hint


WRAPPER_CONTEXTS = {
    "PianoStaff", "ChoirStaff", "GrandStaff", "StaffGroup", "Score",
    "Book", "BookPart",
}


def _context_name_and_content(nodes, start):
    """Après ``\\new Type`` ou ``\\context Type``, sépare nom et contenu."""
    cursor = start
    name = None
    if cursor + 1 < len(nodes) and nodes[cursor] == "=":
        if isinstance(nodes[cursor + 1], str):
            name = _strip_quotes(nodes[cursor + 1])
        cursor += 2
    if cursor < len(nodes) and nodes[cursor] == "\\with":
        cursor += 1
        if cursor < len(nodes):
            cursor += 1
    content = nodes[cursor] if cursor < len(nodes) else None
    return name, content, cursor + 1


def _scan_staff_contexts(nodes, env=None, seen=None, allow_voices=False):
    env = env or {}
    seen = set(seen or ())
    found = []
    index = 0
    while index < len(nodes):
        node = nodes[index]
        if isinstance(node, str) and node.startswith("\\") and node[1:] in env and node[1:] not in seen:
            variable = node[1:]
            found.extend(
                _scan_value_for_staff_contexts(
                    env[variable], env, seen | {variable}, allow_voices
                )
            )
            index += 1
            continue
        if (
            isinstance(node, str)
            and node in ("\\context", "\\new")
            and index + 1 < len(nodes)
            and isinstance(nodes[index + 1], str)
        ):
            context_type = nodes[index + 1]
            name, content, next_index = _context_name_and_content(nodes, index + 2)
            if context_type == "Staff":
                found.append((name, content))
                index = next_index
                continue
            if context_type in WRAPPER_CONTEXTS:
                if content is not None:
                    found.extend(
                        _scan_value_for_staff_contexts(content, env, seen, allow_voices)
                    )
                index = next_index
                continue
            if allow_voices and context_type in ("Voice", "MensuralVoice"):
                found.append((name, content))
                index = next_index
                continue
            index += 2
            continue
        if isinstance(node, tuple) and node[0] in ("seq", "sim"):
            found.extend(_scan_staff_contexts(node[1], env, seen, allow_voices))
        index += 1
    return found


def _scan_value_for_staff_contexts(value, env, seen, allow_voices=False):
    if isinstance(value, tuple) and value[0] in ("seq", "sim"):
        return _scan_staff_contexts(value[1], env, seen, allow_voices)
    if isinstance(value, str) and value.startswith("\\") and value[1:] in env and value[1:] not in seen:
        variable = value[1:]
        return _scan_value_for_staff_contexts(
            env[variable], env, seen | {variable}, allow_voices
        )
    if isinstance(value, str):
        return _scan_staff_contexts([value], env, seen, allow_voices)
    return []


def _extract_staff_contexts(score_node, env=None):
    if isinstance(score_node, tuple) and score_node[0] in ("seq", "sim"):
        nodes = score_node[1]
    elif isinstance(score_node, str):
        nodes = [score_node]
    else:
        return []
    staves = _scan_staff_contexts(nodes, env)
    if not staves:
        # Certaines partitions encodent chaque portée par un contexte Voice
        # directement dans PianoStaff/ChoirStaff (sans \new Staff).
        staves = _scan_staff_contexts(nodes, env, allow_voices=True)
    if staves:
        main_staves = [
            entry for entry in staves
            if "ossia" not in (entry[0] or "").lower()
        ]
        if main_staves:
            return main_staves
    return staves


def _contains_command(node, command: str) -> bool:
    if isinstance(node, str):
        return node == command
    if isinstance(node, tuple):
        for part in node:
            if isinstance(part, list):
                if any(_contains_command(item, command) for item in part):
                    return True
            elif _contains_command(part, command):
                return True
    return False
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


def _lookahead_duration_command(nodes, index):
    """Lit une durée accolée séparée par le tokenizer : ``\\breve*4``, ``\\longa*1/2``."""
    if (
        index < len(nodes)
        and isinstance(nodes[index], str)
        and nodes[index] in ("\\breve", "\\longa")
    ):
        written, _ = _parse_duration_text(nodes[index])
        cursor = index + 1
        if (
            cursor < len(nodes)
            and isinstance(nodes[cursor], str)
            and re.match(r"^\*\d+(?:/\d+)?$", nodes[cursor])
        ):
            written *= _parse_factor_text(nodes[cursor])
            cursor += 1
        return written, cursor
    return None, index


def _parse_factor_text(text: str) -> Fraction:
    match = re.match(r"^\*(\d+)(?:/(\d+))?$", text)
    if not match:
        return Fraction(1)
    numerator, denominator = match.groups()
    return Fraction(int(numerator), int(denominator) if denominator else 1)


def _parse_duration_text(text: str):
    command_match = re.match(
        r"^\\(breve|longa)(\.*)(?:\*(\d+)(?:/(\d+))?)?", text
    )
    if command_match:
        name, dots, factor_num, factor_den = command_match.groups()
        base = Fraction(8, 1) if name == "breve" else Fraction(16, 1)
        if dots:
            base *= Fraction(2 ** (len(dots) + 1) - 1, 2 ** len(dots))
        if factor_num:
            base *= Fraction(int(factor_num), int(factor_den) if factor_den else 1)
        return base, "~" in text[command_match.end():]
    match = re.match(r"^(\d+)(\.*)(?:\*(\d+)(?:/(\d+))?)?", text)
    if not match:
        return None, False
    reciprocal, dots, factor_num, factor_den = match.groups()
    return _duration_value(reciprocal, dots, factor_num, factor_den), "~" in text[match.end():]


def parse_note_token(token: str, language):
    """Analyse un jeton de note simple ; retourne None si ce n'est pas une note."""
    if not isinstance(token, str) or not token or token.startswith(("\\", '"')):
        return None
    names = language.get("names")
    if names is not None:
        match = language["pattern"].match(token)
        if not match:
            return None
        letter, alter = names[match.group(1).lower()]
        rest = token[match.end():]
    else:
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
    # Après la durée peuvent suivre des marques de liaison, de doigté, de
    # trémolo ou des articulations collées à la note (ex. ``g4-.``, ``fis8-1``).
    if rest and not re.fullmatch(r"[~()\[\]^_!?<>\-:.\d]*", rest):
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
    if rest and not re.fullmatch(r"[~()\[\]^_!?\-:<>.\d]*", rest):
        return None
    duration = None
    if reciprocal:
        duration = _duration_value(reciprocal, dots, factor_num, factor_den)
    return {"spacer": symbol == "s", "duration": duration}


def _absolute_diatonic(descriptor) -> int:
    octave = 3 + descriptor["apostrophes"] - descriptor["commas"]
    return octave * 7 + LETTER_INDEX[descriptor["letter"]]


MODE_OFFSETS = {
    "major": 0,
    "ionian": 0,
    "minor": -3,
    "aeolian": -3,
    "dorian": -2,
    "phrygian": -4,
    "lydian": 1,
    "mixolydian": -1,
    "locrian": -5,
}


def _key_fifths(root_descriptor, mode: str) -> int:
    major = MAJOR_BASE_FIFTHS[root_descriptor["letter"]] + 7 * root_descriptor["alter"]
    name = mode.lower()
    if len(name) >= 3 and name[:3] in ("min", "mol"):
        name = "minor"
    elif len(name) >= 3 and name[:3] in ("maj", "maj"):
        name = "major"
    return major + MODE_OFFSETS.get(name, 0)
# ---------------------------------------------------------------------------
# Interprétation en événements datés
# ---------------------------------------------------------------------------

class _State:
    __slots__ = (
        "staff", "voice", "time", "duration", "relative", "prev_diatonic",
        "keysig", "bar_len", "bar_origin", "bar_offset", "pickup",
        "last_rows", "tie_pending", "scale",
    )

    def __init__(self, staff, voice, time=Fraction(0), duration=Fraction(1),
                 relative=False, prev_diatonic=None, keysig=0,
                 bar_len=Fraction(4), pickup=Fraction(0), scale=Fraction(1),
                 bar_origin=Fraction(0), bar_offset=0):
        self.staff = staff
        self.voice = voice
        self.time = time
        self.duration = duration
        self.relative = relative
        self.prev_diatonic = prev_diatonic
        self.keysig = keysig
        self.bar_len = bar_len
        self.bar_origin = bar_origin
        self.bar_offset = bar_offset
        self.pickup = pickup
        self.last_rows = []
        self.tie_pending = {}
        self.scale = scale

    def copy_for_branch(self, voice):
        return _State(
            self.staff, voice, time=self.time, duration=self.duration,
            relative=self.relative, prev_diatonic=self.prev_diatonic,
            keysig=self.keysig, bar_len=self.bar_len, pickup=self.pickup,
            scale=self.scale, bar_origin=self.bar_origin,
            bar_offset=self.bar_offset,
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
        relative = base - state.bar_origin
        if relative < 0:
            relative = base
        return str(state.bar_offset + 1 + int(relative // state.bar_len))

    def set_time_signature(self, state, new_bar_len: Fraction) -> None:
        """Change de mètre en conservant la numérotation des mesures déjà écrites."""
        old_bar_len = state.bar_len
        if old_bar_len > 0:
            base_now = state.time - state.pickup if state.pickup else state.time
            elapsed = (base_now - state.bar_origin) / old_bar_len
            if elapsed > 0:
                state.bar_offset += int(elapsed)
            state.bar_origin = base_now
        state.bar_len = new_bar_len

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
        written = descriptor["duration"] if descriptor["duration"] is not None else state.duration
        duration = written * state.scale
        onset = state.time
        spelling, midi = self.resolve_pitch(descriptor, state)
        self.emit_notes(state, [(spelling, midi)], duration, onset, grace=grace,
                        tie_flag=descriptor.get("tie", False))
        if not grace:
            state.time += duration
            state.duration = written

    def emit_rest(self, rest, state, grace=False):
        written = rest["duration"] if rest["duration"] is not None else state.duration
        duration = written * state.scale
        if not grace:
            state.time += duration
            state.duration = written
        state.last_rows = []
        state.tie_pending.clear()

    def interpret_chord(self, node, state, grace=False):
        parts, suffix = node[1], node[2]
        written = state.duration
        tie_flag = False
        if suffix:
            parsed_duration, tie_from_suffix = _parse_duration_text(suffix)
            if parsed_duration is not None:
                written = parsed_duration
            tie_flag = tie_from_suffix
        duration = written * state.scale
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
            state.duration = written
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
                state.relative = kind == "relative"
                if node[1] is None:
                    state.prev_diatonic = None
                else:
                    start_descriptor = parse_note_token(node[1], self.language)
                    if start_descriptor is not None and state.relative:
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
        start_time = state.time
        end = state.time
        relative = state.relative
        previous_diatonic = state.prev_diatonic
        keysig = state.keysig
        shared_bar = (state.bar_len, state.bar_origin, state.bar_offset)
        end_bar = shared_bar
        pickup = state.pickup
        scale = state.scale
        last_child = None
        for branch_nodes in branches:
            child = state.copy_for_branch(self.new_voice())
            # En mode relatif, LilyPond enchaîne les voix simultanées dans
            # l'ordre du texte : chaque voix part de la dernière hauteur de
            # la voix précédente, et la musique suivante part de la dernière
            # voix. Les commandes de contexte (\global : armure, mesure,
            # levée) se propagent de la même façon aux voix suivantes.
            child.relative = relative
            child.prev_diatonic = previous_diatonic
            child.keysig = keysig
            # Chaque voix simultanée part du mètre en vigueur au début du
            # bloc, et non de celui où une voix précédente s'est arrêtée : une
            # voix plus longue peut avoir changé de mètre entre-temps.
            child.bar_len, child.bar_origin, child.bar_offset = shared_bar
            child.pickup = pickup
            child.scale = scale
            self.interpret_nodes(branch_nodes, child, grace)
            relative = child.relative
            previous_diatonic = child.prev_diatonic
            keysig = child.keysig
            pickup = child.pickup
            scale = child.scale
            if child.time == start_time:
                # Seules les branches sans avancée de temps (ex. \global) font
                # partager leur mètre aux voix suivantes du même bloc.
                shared_bar = (child.bar_len, child.bar_origin, child.bar_offset)
            if child.time >= end:
                end = child.time
                end_bar = (child.bar_len, child.bar_origin, child.bar_offset)
            last_child = child
        state.time = end
        state.relative = relative
        state.prev_diatonic = previous_diatonic
        state.keysig = keysig
        state.bar_len, state.bar_origin, state.bar_offset = end_bar
        state.pickup = pickup
        state.scale = scale
        if last_child is not None:
            state.duration = last_child.duration

    @staticmethod
    def _without_incipits(children):
        filtered = []
        skip_next = False
        for child in children:
            if skip_next:
                skip_next = False
                continue
            if isinstance(child, str) and child == "\\incipit":
                skip_next = True
                continue
            filtered.append(child)
        return filtered

    def interpret_sim(self, children, state, grace=False):
        children = self._without_incipits(children)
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
                [item] for item in self._without_incipits(node[1])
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
                    state.relative = name == "relative"
                    if state.relative:
                        state.prev_diatonic = (
                            _absolute_diatonic(start_descriptor)
                            if start_descriptor is not None else None
                        )
                    if expr_index < len(nodes):
                        self.interpret_item(nodes[expr_index], state, grace)
                        index = expr_index + 1
                    else:
                        index = expr_index
                    continue
                if name in ("key", "oldKey", "newKey") and index + 2 < len(nodes):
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
                        self.set_time_signature(
                            state, Fraction(numerator * 4, denominator)
                        )
                    index += 2
                    continue
                if name == "partial" and index + 1 < len(nodes):
                    duration, _ = _parse_duration_text(str(nodes[index + 1]))
                    if duration is not None:
                        state.pickup = duration
                    index += 2
                    continue
                if name == "skip" and index + 1 < len(nodes):
                    written, _ = _parse_duration_text(str(nodes[index + 1]))
                    if written is not None:
                        if not grace:
                            state.time += written * state.scale
                            state.duration = written
                        state.last_rows = []
                        state.tie_pending.clear()
                    index += 2
                    continue
                if name == "times" and index + 2 < len(nodes):
                    fraction_match = re.match(r"^(\d+)/(\d+)$", str(nodes[index + 1]))
                    if fraction_match:
                        factor = Fraction(int(fraction_match.group(1)), int(fraction_match.group(2)))
                        previous_scale = state.scale
                        state.scale = previous_scale * factor
                        self.interpret_item(nodes[index + 2], state, grace)
                        state.scale = previous_scale
                        index += 3
                    else:
                        index += 2
                    continue
                if (
                    name == "repeat"
                    and index + 3 < len(nodes)
                    and str(nodes[index + 1]).strip('"') == "unfold"
                ):
                    count_text = str(nodes[index + 2])
                    try:
                        count = int(count_text)
                    except ValueError:
                        count = 0
                    if count > 0:
                        start_context = (
                            state.staff, state.duration, state.relative,
                            state.prev_diatonic, state.keysig, state.bar_len,
                            state.bar_origin, state.bar_offset,
                            state.pickup, state.scale,
                        )
                        for pass_index in range(count):
                            if pass_index > 0:
                                (
                                    state.staff, state.duration, state.relative,
                                    state.prev_diatonic, state.keysig,
                                    state.bar_len, state.bar_origin,
                                    state.bar_offset, state.pickup,
                                    state.scale,
                                ) = start_context
                            self.interpret_item(nodes[index + 3], state, grace)
                    index += 4
                    continue
                if (
                    name == "repeat"
                    and index + 3 < len(nodes)
                    and str(nodes[index + 1]).strip('"') == "volta"
                ):
                    count_text = str(nodes[index + 2])
                    try:
                        count = int(count_text)
                    except ValueError:
                        count = 0
                    body = nodes[index + 3]
                    cursor = index + 4
                    alternatives = []
                    if (
                        cursor + 1 < len(nodes)
                        and nodes[cursor] == "\\alternative"
                    ):
                        alt_node = nodes[cursor + 1]
                        if isinstance(alt_node, tuple) and alt_node[0] == "seq":
                            alternatives = [
                                child for child in alt_node[1]
                                if isinstance(child, tuple)
                                or (isinstance(child, str) and child not in ("|", "\\"))
                            ]
                        else:
                            alternatives = [alt_node]
                        cursor += 2
                    if count > 0:
                        start_context = (
                            state.staff, state.duration, state.relative,
                            state.prev_diatonic, state.keysig, state.bar_len,
                            state.bar_origin, state.bar_offset,
                            state.pickup, state.scale,
                        )

                        def pitch_state():
                            return (
                                state.relative, state.prev_diatonic,
                                state.duration, state.scale,
                            )

                        def restore_pitch(saved):
                            (
                                state.relative, state.prev_diatonic,
                                state.duration, state.scale,
                            ) = saved

                        # LilyPond parse les alternatives dans l'ordre du texte :
                        # la branche alternative 2 part de l'état relatif laissé
                        # par la branche 1, même si elle est jouée au 2e passage
                        # après une nouvelle exécution du corps.
                        alt_entry_states = []
                        for pass_index in range(count):
                            if pass_index > 0:
                                (
                                    state.staff, state.duration, state.relative,
                                    state.prev_diatonic, state.keysig,
                                    state.bar_len, state.bar_origin,
                                    state.bar_offset, state.pickup,
                                    state.scale,
                                ) = start_context
                            self.interpret_item(body, state, grace)
                            if alternatives:
                                branch_index = min(pass_index, len(alternatives) - 1)
                                if branch_index < len(alt_entry_states):
                                    restore_pitch(alt_entry_states[branch_index])
                                else:
                                    alt_entry_states.append(pitch_state())
                                self.interpret_item(
                                    alternatives[branch_index], state, grace
                                )
                                if (
                                    len(alt_entry_states) == branch_index + 1
                                    and branch_index + 1 < len(alternatives)
                                ):
                                    alt_entry_states.append(pitch_state())
                    index = cursor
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
                if name in ("tag", "removeWithTag", "keepWithTag", "unfoldRepeats"):
                    if index + 1 < len(nodes):
                        self.interpret_item(nodes[index + 1], state, grace)
                        index += 2
                    else:
                        index += 1
                    continue
                if name in ("context", "new"):
                    cursor = index + 1
                    if cursor < len(nodes):
                        cursor += 1  # nom du contexte (ex. Voice)
                    if cursor + 1 < len(nodes) and nodes[cursor] == "=":
                        cursor += 2
                    if cursor < len(nodes) and nodes[cursor] == "\\with":
                        cursor += 1
                        if cursor < len(nodes):
                            cursor += 1
                    index = cursor
                    continue
                if name in ("grace", "slashedGrace", "appoggiatura", "acciaccatura"):
                    if index + 1 < len(nodes):
                        self.interpret_item(nodes[index + 1], state, grace=True)
                        index += 2
                    else:
                        index += 1
                    continue
                if name == "footnote":
                    cursor = index + 1
                    for _ in range(2):
                        if cursor < len(nodes):
                            cursor += 1
                    if cursor < len(nodes) and nodes[cursor] == "\\markup":
                        cursor += 2 if cursor + 1 < len(nodes) else 1
                    index = cursor
                    continue
                if name == "markup":
                    index += 2 if index + 1 < len(nodes) else 1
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
                if name == "incipit":
                    index += 2 if index + 1 < len(nodes) else 1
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
                    # Dans LilyPond, la hauteur écrite d'un ``note\rest`` entre
                    # tout de même dans le calcul de la hauteur relative.
                    self.resolve_pitch(descriptor, state)
                    written = descriptor["duration"] if descriptor["duration"] is not None else state.duration
                    if not grace:
                        state.time += written * state.scale
                        state.duration = written
                    state.last_rows = []
                    state.tie_pending.clear()
                index += 2
                continue
            duration_override, next_index = _lookahead_duration_command(nodes, index + 1)
            descriptor = parse_note_token(node, self.language)
            if descriptor is not None:
                if duration_override is not None:
                    descriptor["duration"] = duration_override
                self.emit_note_descriptor(descriptor, state, grace)
                index = next_index if duration_override is not None else index + 1
                continue
            rest = _parse_rest_token(node)
            if rest is not None:
                if duration_override is not None:
                    rest["duration"] = duration_override
                self.emit_rest(rest, state, grace)
                index = next_index if duration_override is not None else index + 1
                continue
            index += 1


# ---------------------------------------------------------------------------
# Points d'entrée
# ---------------------------------------------------------------------------

def _parse_extra_definitions(global_text: str) -> dict:
    tokens = tokenize(global_text)
    nodes, _ = _parse_until(tokens, 0, "\x00")
    return {"global": ("seq", nodes)}


def convert_lilypond_text(text: str, piece_id: str, language: str | None = None,
                          movement: int | None = None,
                          extra_definitions: dict | None = None) -> list[dict[str, str]]:
    tokens = tokenize(text)
    scores, language_hint = parse_top_level(tokens)
    if not scores:
        raise ValueError("aucun bloc \\score trouvé")
    musical_scores = [
        score for score in scores
        if not (_contains_command(score[0], "\\midi") and not _contains_command(score[0], "\\layout"))
    ]
    if not musical_scores:
        musical_scores = scores
    if movement is not None:
        if not 1 <= movement <= len(musical_scores):
            raise ValueError(f"mouvement {movement} demandé mais {len(musical_scores)} bloc(s) \\score")
        selected = [musical_scores[movement - 1]]
    elif len(musical_scores) == 1:
        selected = musical_scores
    else:
        raise ValueError(
            f"{len(musical_scores)} blocs \\score trouvés : préciser movement (1 à {len(musical_scores)})"
        )
    language_name = language or detect_language(text, language_hint)
    if language_name not in NOTE_LANGUAGES:
        raise ValueError(f"langue de notes non prise en charge : {language_name}")
    note_language = NOTE_LANGUAGES[language_name]
    rows = []
    for score_node, env, hint in selected:
        if extra_definitions:
            merged_env = dict(extra_definitions)
            merged_env.update(env)
            env = merged_env
        staves = _extract_staff_contexts(score_node, env)
        if not staves:
            raise ValueError("aucun contexte Staff trouvé dans le bloc \\score")
        staff_map = {}
        for number, (name, _content) in enumerate(staves, start=1):
            if name:
                staff_map[name] = number
        for name, number in (("md", 1), ("up", 1), ("right", 1), ("mg", 2), ("down", 2), ("left", 2),
                             ("treble", 1), ("bass", 2)):
            staff_map.setdefault(name, number)
        interpreter = _Interpreter(env, note_language, staff_map, piece_id)
        for number, (_name, content) in enumerate(staves, start=1):
            state = _State(staff=number, voice=interpreter.new_voice())
            if content is not None:
                interpreter.interpret_item(content, state)
        rows.extend(merge_tied_rows(interpreter.rows))
    return rows


_LANGUAGE_INCLUDES = {
    "english.ly", "italiano.ly", "catalan.ly", "deutsch.ly", "nederlands.ly",
    "francais.ly", "français.ly", "espanol.ly", "español.ly", "portugues.ly",
    "português.ly", "suomi.ly", "svenska.ly", "dansk.ly", "norsk.ly",
    "polski.ly", "russian.ly", "vlaams.ly",
}
_INCLUDE_PATTERN = re.compile(r'\\include\s+"([^"]+)"')


def _read_with_includes(path, seen=None) -> str:
    """Lit un fichier LilyPond et remplace récursivement ses ``\\include`` locaux.

    Les includes de langue (``english.ly``, ``italiano.ly``...) ou introuvables
    sont laissés dans le texte : ils servent d'indice de langue et ne cassent
    pas la conversion. Un include local existant portant des variables ou de la
    musique est inséré à sa place ; les cycles sont rompus par l'ensemble
    ``seen``.
    """
    path = Path(path)
    resolved = path.resolve()
    seen = set(seen or ())
    if resolved in seen:
        return ""
    seen.add(resolved)
    text = _strip_comments(path.read_text(encoding="utf-8"))

    def replace(match):
        name = match.group(1).strip()
        basename = Path(name).name
        if basename.lower() in _LANGUAGE_INCLUDES:
            return match.group(0)
        candidate = path.parent / name
        if not candidate.is_file():
            # Recherche dans les dossiers ancêtres : certains dossiers de
            # pièces ne portent pas de lien vers le dossier include/ racine du
            # dépôt et incluent ``../include/...`` depuis un sous-dossier.
            candidate = None
            for ancestor in path.parent.parents:
                probe = (ancestor / name)
                if probe.is_file():
                    candidate = probe
                    break
            if candidate is None:
                return match.group(0)
        if candidate.resolve() in seen:
            return ""
        included = _read_with_includes(candidate, seen)
        return "\n" + included + "\n"

    return _INCLUDE_PATTERN.sub(replace, text)


def convert_lilypond_file(path, piece_id: str, language: str | None = None,
                          movement: int | None = None,
                          global_file: str | None = None) -> list[dict[str, str]]:
    path = Path(path)
    text = _read_with_includes(path)
    extra_definitions = None
    if global_file:
        extra_definitions = _parse_extra_definitions(_read_with_includes(Path(global_file)))
    else:
        sibling = path.parent / "global.ily"
        if sibling.exists() and "\\global" in text:
            extra_definitions = _parse_extra_definitions(_read_with_includes(sibling))
    return convert_lilypond_text(
        text, piece_id, language=language, movement=movement,
        extra_definitions=extra_definitions,
    )

