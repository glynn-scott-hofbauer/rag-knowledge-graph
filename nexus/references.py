"""Read explicit same-repository references from a pull request description.

Only issue numbers and the kind of reference leave this module. The text is discarded.
"""

import re

MAX_REFERENCES = 50

_HIDDEN = re.compile(r"<!--.*?(?:-->|\Z)|(?P<fence>`{3,}|~{3,}).*?(?:(?P=fence)|\Z)|`[^`]*`", re.S)
_LINK = re.compile(r"\[[^\[\]]*\]\(\s*<?([^\s()<>]*)[^()]*\)")
_HREF = re.compile(r"""\shref\s*=\s*["']?([^"'\s>]*)""", re.I)
_REFERENCE = re.compile(
    r"(?:(?<![\w-])(?P<closes>close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+)?"
    r"(?<![\w/.#&-])(?:(?P<short>[\w.-]+/[\w.-]+)?#|https://github\.com/(?P<url>[\w.-]+/[\w.-]+)/(?:issues|pull)/)"
    r"(?P<number>[1-9][0-9]{0,8})(?![\w])", re.I)


def _targets(text: str) -> str:
    """Replace each link by its target, so a label like #12 for another project is not ours."""
    parts = text.split("</a>")
    for index, part in enumerate(parts[:-1]):
        start = part.lower().rfind("<a ")
        if start >= 0:
            href = _HREF.search(part[start:])
            parts[index] = part[:start] + " " + (href[1] if href else "") + " "
    return _LINK.sub(r" \1 ", "".join(parts))


def read_references(text: str | None, full_name: str) -> tuple[list[dict[str, str | int]], bool]:
    """Return references ordered by number, and whether all of them fit the limit.

    `closes` means the description uses one of GitHub's closing keywords. It is a statement
    by the author. Every other explicit reference is a `mentions`.
    """
    found: dict[int, str] = {}
    for match in _REFERENCE.finditer(_targets(_HIDDEN.sub(" ", text or ""))):
        repository = match["short"] or match["url"]
        if repository and repository.lower() != full_name.lower():
            continue
        number = int(match["number"])
        if match["closes"] or number not in found:
            found[number] = "closes" if match["closes"] else "mentions"
    # Keep statements of closure ahead of mentions if the limit is reached.
    kept = sorted(found, key=lambda n: (found[n] != "closes", n))[:MAX_REFERENCES]
    return [{"number": n, "relation": found[n]} for n in sorted(kept)], len(kept) == len(found)
