"""stifle — delete comments (and optionally docstrings) from Python code.

``strip_toml``/``verify_toml`` do the same for ``pyproject.toml``.

Library use::

    from stifle import ALL_TARGETS, strip_source, verify

    stripped = strip_source(src, {"own-line"})
    assert verify(src, stripped, {"own-line"})
"""

from stifle._core import ALL_TARGETS
from stifle._core import DEFAULT_KEEPS
from stifle._core import DOCSTRINGS
from stifle._core import ORPHAN_STRINGS
from stifle._core import OWN_LINE
from stifle._core import TARGETS
from stifle._core import TRAILING
from stifle._core import DocstringViolation
from stifle._core import docstring_violations
from stifle._core import file_line_count
from stifle._core import strip_source
from stifle._core import verify
from stifle._toml import strip_toml
from stifle._toml import verify_toml

__version__ = "2.0.0"

__all__ = [
    "OWN_LINE",
    "TRAILING",
    "DOCSTRINGS",
    "ORPHAN_STRINGS",
    "ALL_TARGETS",
    "TARGETS",
    "strip_source",
    "verify",
    "strip_toml",
    "verify_toml",
    "DEFAULT_KEEPS",
    "DocstringViolation",
    "docstring_violations",
    "file_line_count",
    "__version__",
]
