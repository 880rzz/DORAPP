"""Restrained, presentation-only emphasis for plain text in profile prose."""
import html
import re

_DATE = (
    r"(?:19|20)\d{2}[-./](?:0?[1-9]|1[0-2])[-./](?:0?[1-9]|[12]\d|3[01])"
    r"|(?:19|20)\d{2}\.\s*(?:január|február|március|április|május|június|július|augusztus|"
    r"szeptember|október|november|december)\s+\d{1,2}\.?"
    r"|(?:[01]?\d|2[0-3]):[0-5]\d(?:\s*[-–—]\s*(?:[01]?\d|2[0-3]):[0-5]\d)?"
    r"|(?:19|20)\d{2}/(?:\d{2}|(?:19|20)\d{2})(?:-as|-es|-ös|-os)?\s+tanév"
)
_PARTICIPATION = (
    r"előzetes\s+(?:regisztráci[oó]|jelentkez[eé]s)(?:val|sel)?"
    r"|regisztráció(?:hoz\s+kötött|\s+szükséges)|jelentkezés\s+szükséges"
    r"|ingyenes\s+(?:részvétel|belépés|foglalkozás)|szabadon\s+választható"
    r"|\d{1,2}(?:\s*[-–—]\s*\d{1,2})?\s*(?:éves(?:ek(?:nek)?)?|hónapos(?:ak(?:nak)?)?)"
    r"|(?:A1|A2|B1|B2|C1|C2)(?:\s+szint(?:ű|re|ig)|\s+nyelvkurzus)"
)
_PURPOSE = (
    r"magyar\s+(?:elsőnyelvi|anyanyelvi|nyelvi)\s+oktatás"
    r"|magyar\s+nyelvű\s+(?:oktatás|foglalkozás|képzés|istentisztelet)"
    r"|kétnyelvű\s+(?:oktatás|osztály|képzés)"
    r"|(?:hétvégi\s+magyar\s+iskola|magyar\s+nyelvtanfolyam|néptáncfoglalkozás)"
)
_HISTORY_YEAR = r"(?:18|19|20)\d{2}(?:-ben|-ban|-tól|-től|-ig)?"
_SENSITIVE = re.compile(r"(?:[\w.+-]+@[\w.-]+\.[A-Za-z]+|(?:https?://|www\.)\S+)", re.I)
_MARKUP = re.compile(r"</?[a-zA-Z][^>]*>|<!--")


def _matches(pattern, text):
    return re.finditer(r"(?<!\w)(?:" + pattern + r")(?!\w)", text, re.I)


def profile_emphasis(value, record=None, *, history=False, limit=2):
    """Wrap a few literal, bounded phrases; never parse or trust input as HTML."""
    text = str(value or "")
    plain = html.escape(text, quote=True)
    if len(text.strip()) < 24 or _MARKUP.search(text) or not limit:
        return plain

    record = record or {}
    candidates = []
    for priority, pattern in enumerate((_DATE, _PARTICIPATION, _PURPOSE)):
        candidates.extend((priority, *match.span()) for match in _matches(pattern, text))

    for key in ("venue", "city", "address", "type"):
        raw = record.get(key)
        if not isinstance(raw, str) or _SENSITIVE.search(raw):
            continue
        for part in raw.split(" / ") if key == "city" else (raw,):
            part = part.strip()
            if 3 <= len(part) <= 56 and part.casefold() not in {"online", "országos", "iskola"}:
                candidates.extend((3, *match.span()) for match in _matches(re.escape(part), text))

    if history:
        candidates.extend((4, *match.span()) for match in _matches(_HISTORY_YEAR, text))

    protected = [match.span() for match in _SENSITIVE.finditer(text)]
    selected = []
    used_text = set()
    budget = min(90, len(text.strip()) * 2 // 5)
    for _, start, end in sorted(candidates, key=lambda span: (span[0], span[1], -(span[2] - span[1]))):
        phrase = text[start:end].casefold()
        if end - start > budget or phrase in used_text:
            continue
        if any(start < right and end > left for left, right in (*protected, *selected)):
            continue
        selected.append((start, end))
        used_text.add(phrase)
        budget -= end - start
        if len(selected) == min(limit, 3):
            break

    if not selected:
        return plain
    parts = []
    previous = 0
    for start, end in sorted(selected):
        parts.extend((html.escape(text[previous:start], quote=True), '<strong class="profile-key">', html.escape(text[start:end], quote=True), '</strong>'))
        previous = end
    return "".join(parts) + html.escape(text[previous:], quote=True)
