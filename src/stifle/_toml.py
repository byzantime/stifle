"""Comment stripping for TOML files such as ``pyproject.toml``.

Same editing model as the Python engine: whole physical lines are deleted
or cut at the start column of a trailing comment, nothing is regenerated.
Only the ``own-line`` and ``trailing`` categories apply. Every edit is
checked by :func:`verify_toml`; refuse to persist unverified results.
"""

from __future__ import annotations

import re
import tomllib
from collections import Counter
from typing import Iterable
from typing import Iterator
from typing import NamedTuple
from typing import Optional
from typing import Pattern

from stifle._core import ALL_TARGETS
from stifle._core import OWN_LINE
from stifle._core import TRAILING
from stifle._core import _kept_comment
from stifle._core import _normalise_targets
from stifle._core import _physical_lines

__all__ = ["strip_toml", "verify_toml"]


TOML_KEEPS: "Pattern[str]" = re.compile(r"^#:schema\b")


class _Comment(NamedTuple):
    row: int
    col: int
    text: str


def _string_end(src: str, start: int, quotes: str) -> int:
    """Index just past the string whose opening *quotes* end at *start*.

    Basic strings (``"``) honour backslash escapes, literal ones do not.
    A multi-line string may close with up to two extra quote characters,
    which belong to its content.
    """
    q = quotes[0]
    escapes = q == '"'
    j = start
    n = len(src)
    while j < n:
        if escapes and src[j] == "\\":
            j += 2
        elif src.startswith(quotes, j):
            j += len(quotes)
            if len(quotes) == 3:
                extra = 0
                while extra < 2 and j < n and src[j] == q:
                    j += 1
                    extra += 1
            return j
        else:
            j += 1
    return n


def _comments(src: str) -> "Iterator[_Comment]":
    """Every ``#`` comment outside a string, as 1-based row, column, text."""
    i = 0
    n = len(src)
    row = 1
    line_start = 0
    while i < n:
        c = src[i]
        if c == "\n":
            row += 1
            line_start = i + 1
            i += 1
        elif c == "#":
            end = src.find("\n", i)
            end = n if end < 0 else end
            yield _Comment(row, i - line_start, src[i:end].rstrip("\r"))
            i = end
        elif c in "\"'":
            quotes = c * 3 if src.startswith(c * 3, i) else c
            j = _string_end(src, i + len(quotes), quotes)
            newlines = src.count("\n", i, j)
            if newlines:
                row += newlines
                line_start = src.rfind("\n", i, j) + 1
            i = j
        else:
            i += 1


def _kept(
    comment: _Comment, keep: "Optional[Pattern[str]]", default_keeps: bool
) -> bool:
    if default_keeps and TOML_KEEPS.match(comment.text):
        return True
    return _kept_comment(comment.text, comment.row, keep, default_keeps)


def strip_toml(
    src: str,
    targets: "Iterable[str]" = ALL_TARGETS,
    keep: "Optional[Pattern[str]]" = None,
    *,
    default_keeps: bool = True,
) -> str:
    """Return TOML *src* with the selected comment categories deleted.

    Only ``own-line`` and ``trailing`` apply; other categories are ignored.
    Kept comments (including ``#:schema``) always survive.  Raises
    ValueError on unknown names and :class:`tomllib.TOMLDecodeError` on
    invalid TOML.  Run the result through :func:`verify_toml`.
    """
    selected = _normalise_targets(targets)
    tomllib.loads(src)
    lines = _physical_lines(src)
    delete = set()
    replace = {}
    for comment in _comments(src):
        if _kept(comment, keep, default_keeps):
            continue
        index = comment.row - 1
        line = lines[index]
        before = line[: comment.col]
        if not before.strip():
            if OWN_LINE in selected:
                delete.add(index)
        elif TRAILING in selected:
            ending = line[len(line.rstrip("\r\n")) :]
            replace[index] = before.rstrip() + ending
    if not delete and not replace:
        return src
    return "".join(
        replace.get(i, line) for i, line in enumerate(lines) if i not in delete
    )


def _kept_comment_counts(
    src: str, keep: "Optional[Pattern[str]]", default_keeps: bool
) -> "Counter[str]":
    return Counter(
        c.text for c in _comments(src) if _kept(c, keep, default_keeps)
    )


def verify_toml(
    src: str,
    stripped: str,
    targets: "Iterable[str]" = ALL_TARGETS,
    *,
    keep: "Optional[Pattern[str]]" = None,
    default_keeps: bool = True,
) -> bool:
    """Recompute, from scratch, that *stripped* holds the same data as *src*.

    Both sides must parse to equal documents (floats compared by their
    exact text, so ``nan`` matches itself), and every kept comment must
    survive as often as it occurred.  *keep* and *default_keeps* must match
    those used for stripping.
    """
    _normalise_targets(targets)
    original = tomllib.loads(src, parse_float=str)
    if _kept_comment_counts(src, keep, default_keeps) - (
        _kept_comment_counts(stripped, keep, default_keeps)
    ):
        return False
    try:
        return original == tomllib.loads(stripped, parse_float=str)
    except tomllib.TOMLDecodeError:
        return False
