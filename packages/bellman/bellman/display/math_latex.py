"""LaTeX notation for the mathematics printed on a signature card."""

import re
import unicodedata

from bellman.syntax.vocabulary import PERCH_WORD

_SYMBOLS = {
    "ℝ": r"\mathbb{R}",
    "ℤ": r"\mathbb{Z}",
    "ℕ": r"\mathbb{N}",
    "𝒫": r"\mathcal{P}",
    "ℳ": r"\mathcal{M}",
    "→": r"\to ",
    "↦": r"\mapsto ",
    "∈": r"\in ",
    "∉": r"\notin ",
    "×": r"\times ",
    "⊗": r"\otimes ",
    "∣": r"\mid ",
    "|": r"\mid ",
    "∞": r"\infty ",
    "±": r"\pm ",
    "−": "-",
    "∩": r"\cap ",
    "∪": r"\cup ",
    "∖": r"\setminus ",
    "⊂": r"\subset ",
    "⊆": r"\subseteq ",
    "⟂": r"\perp ",
    "⊥": r"\perp ",
    "≥": r"\ge ",
    "≤": r"\le ",
    "≠": r"\ne ",
    "·": r"\cdot ",
    "∫": r"\int ",
    "∧": r"\land ",
    "∨": r"\lor ",
    "¬": r"\neg ",
    "∃": r"\exists ",
    "∀": r"\forall ",
    "∅": r"\varnothing ",
    "…": r"\ldots ",
    "′": "'",
    "″": "''",
    "{": r"\{",
    "}": r"\}",
    "_": r"\_",
    "^": r"\hat{}",
    "$": r"\$",
    "&": r"\&",
    "%": r"\%",
    "#": r"\#",
    "\\": r"\backslash ",
}
_GREEK = dict(
    zip(
        "αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΥΦΨΩϵϑϰϱςϕϖ",
        (
            "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi "
            "rho sigma tau upsilon phi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma "
            "Upsilon Phi Psi Omega varepsilon vartheta varkappa varrho varsigma varphi varpi"
        ).split(),
    )
)
_SUB = "₀₁₂₃₄₅₆₇₈₉₊₋ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ"
_SUP = "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻"
_PERCH = {"≺": r"\prec", "∼": r"\sim", "≻": r"\succ"}
_LABEL = re.compile(rf"(?:(?![{_SUB}{_SUP}])\w)+")
_WORD = re.compile(rf"(?:(?![{_SUB}{_SUP}_])[^\W_])+")
_NUMBER = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+−-]?[0-9]+)?")
# the words after the map of a population variable that name the perch whose
# information it is measurable in, which a card prints
KNOWN_AT = "known at the {perch} perch"
_DEFINED_WORDS = {
    **{
        KNOWN_AT.format(perch=word): r"\text{" + KNOWN_AT.format(perch=word) + "}"
        for word in PERCH_WORD.values()
    },
    "finite measure on": r"\text{finite measure on }",
    "constant": r"\text{constant}",
    "probability measure on": r"\text{probability measure on }",
    "argmax": r"\operatorname*{arg\,max}",
    "argmin": r"\operatorname*{arg\,min}",
    "solve": r"\operatorname{solve}",
    "if": r"\text{if }",
    "then": r"\text{ then }",
    "else": r"\text{ else }",
}
_WORD_PATTERN = re.compile(r"(?<!\w)(?:" + "|".join(_DEFINED_WORDS) + r")(?![^\W_])")
_RULE_CLAUSE = re.compile(r"(?:[ \t]{2,}|\n\s*)(on|at|where)\s+")


def _symbol(char):
    if char in _SYMBOLS:
        return _SYMBOLS[char]
    normal = unicodedata.normalize("NFKC", char)
    greek = _GREEK.get(normal)
    return "\\" + greek + " " if greek else normal


def _group(text, start):
    """The body and end of a balanced group."""
    opener = text[start]
    closer = {"{": "}", "(": ")", "[": "]"}[opener]
    depth = 1
    for index in range(start + 1, len(text)):
        char = text[index]
        depth += (char == opener) - (char == closer)
        if depth == 0:
            return text[start + 1 : index], index + 1
    return None


def _script(text, index):
    """Read a single suffix of the preceding symbol."""
    char = text[index]
    start = index + 1
    if char in _PERCH:
        return "_", _PERCH[char], start
    if char in _SUB + _SUP:
        alphabet = _SUB if char in _SUB else _SUP
        end = start
        while end < len(text) and text[end] in alphabet:
            end += 1
        return "_" if char in _SUB else "^", unicodedata.normalize("NFKC", text[index:end]), end
    if start == len(text) or char not in "_^":
        return None
    if text[start] == "{" or (char == "^" and text[start] == "("):
        group = _group(text, start)
        if group is not None:
            body, end = group
            return char, math_latex(body), end
    match = (
        _LABEL.match(text, start)
        if char == "_"
        else _NUMBER.match(text, start) or _WORD.match(text, start)
    )
    if match is None:
        return None
    label = match.group()
    converted = "".join(map(_symbol, label))
    if char == "_" and len(label) > 1 and label.isascii():
        converted = r"\mathrm{" + converted + "}"
    end = match.end()
    if char == "^":
        # A bare exponent can itself be a name with a field or perch label.
        converted, end = _suffixes(text, end, converted, allow_power=False)
        while end < len(text) and text[end] in "([":
            group = _group(text, end)
            if group is None:
                break
            body, following = group
            converted += text[end] + math_latex(body) + text[following - 1]
            end = following
    return char, converted, end


def _suffixes(text, index, base, *, allow_power=True):
    scripts = {"_": [], "^": []}
    while index < len(text):
        char = text[index]
        if char in "\u0304\u0305":
            base = r"\overline{" + base + "}"
            index += 1
            continue
        if not allow_power and char in "^" + _SUP:
            break
        script = _script(text, index)
        if script is None:
            break
        token, body, index = script
        scripts[token].append(body)
    for token, parts in scripts.items():
        if parts:
            base += token + "{" + r"\,".join(parts) + "}"
    return base, index


def math_latex(text, *, upright=False):
    """Render native mathematics as LaTeX without math-mode delimiters. With
    `upright`, the letters that open the text are set upright, as the name of
    a variable is written beside its italic function:
    `\\mathrm{V}_{\\succ}`."""
    parts = []
    index = 0
    opening = _WORD.match(text) if upright else None
    if opening:
        base = r"\mathrm{" + "".join(map(_symbol, opening.group())) + "}"
        rendered, index = _suffixes(text, opening.end(), base)
        parts.append(rendered)
    while index < len(text):
        clause = _RULE_CLAUSE.match(text, index)
        if clause:
            parts.append(r"\quad\text{" + clause[1] + " }")
            index = clause.end()
            continue
        word = _WORD_PATTERN.match(text, index)
        if word:
            rendered, index = _DEFINED_WORDS[word.group()], word.end()
        else:
            rendered = _symbol(text[index])
            index += 1
        if rendered.isspace():
            if parts and parts[-1] != " ":
                parts.append(" ")
            continue
        rendered, index = _suffixes(text, index, rendered)
        parts.append(rendered)
    return "".join(parts)
