import re
import tomllib

import pytest

from stifle import ALL_TARGETS
from stifle import strip_toml
from stifle import verify_toml
from stifle._cli import main

RUFF_SELECT = """\
[tool.ruff.lint]
# E/F/I/C90 are the baseline.
select = [
    "E",
    "F",
    # Detached asyncio task nobody holds a reference to.
    "RUF006",
    "B023",  # closure over a loop variable
]
ignore = ["F402"]  # trailing
"""

RUFF_SELECT_STRIPPED = """\
[tool.ruff.lint]
select = [
    "E",
    "F",
    "RUF006",
    "B023",
]
ignore = ["F402"]
"""


def _strip(src, targets=ALL_TARGETS, keep=None, default_keeps=True):
    out = strip_toml(src, targets, keep, default_keeps=default_keeps)
    assert verify_toml(
        src, out, targets, keep=keep, default_keeps=default_keeps
    )
    return out


def test_strips_own_line_and_trailing_inside_multiline_array():
    assert _strip(RUFF_SELECT) == RUFF_SELECT_STRIPPED


def test_own_line_only():
    out = _strip(RUFF_SELECT, {"own-line"})
    assert "# E/F/I" not in out
    assert '"B023",  # closure over a loop variable\n' in out
    assert 'ignore = ["F402"]  # trailing\n' in out


def test_trailing_only():
    out = _strip(RUFF_SELECT, {"trailing"})
    assert "# E/F/I/C90 are the baseline.\n" in out
    assert '    "B023",\n' in out
    assert 'ignore = ["F402"]\n' in out


@pytest.mark.parametrize(
    "src",
    [
        'a = "x # y"\n',
        'a = "esc \\" # still a string"\n',
        "a = 'x # y'\n",
        'a = """\n# not a comment\n"""\n',
        'a = """x \\""" # still in"""\n',
        "a = '''\n# not a comment\n'''\n",
        "a = '''x''''' \n",
        '"key # quoted" = 1\n',
    ],
)
def test_hash_inside_strings_is_untouched(src):
    assert _strip(src) == src


def test_comment_after_multiline_string_with_extra_closing_quotes():
    src = 'a = """x\n""""  # c\nb = "y # no"\n'
    assert _strip(src) == 'a = """x\n""""\nb = "y # no"\n'


def test_crlf_endings_are_preserved():
    src = "# c\r\na = 1  # t\r\nb = 2\r\n"
    assert _strip(src) == "a = 1\r\nb = 2\r\n"


def test_no_newline_at_end_of_file():
    assert _strip("a = 1  # t") == "a = 1"
    assert _strip("a = 1\n# last") == "a = 1\n"


def test_default_keeps_survive():
    src = "#:schema ./schema.json\n# noqa: E501\na = 1  # type: ignore\n"
    assert _strip(src) == src


def test_no_default_keeps_strips_pragmas():
    src = "#:schema ./schema.json\n# noqa\na = 1\n"
    assert _strip(src, default_keeps=False) == "a = 1\n"


def test_keep_regex():
    src = "# KEEP me\n# drop me\na = 1  # KEEP too\n"
    out = _strip(src, keep=re.compile("KEEP"))
    assert out == "# KEEP me\na = 1  # KEEP too\n"


def test_string_categories_do_not_apply():
    assert _strip(RUFF_SELECT, {"docstrings", "orphan-strings"}) == RUFF_SELECT


def test_strip_is_idempotent():
    once = _strip(RUFF_SELECT)
    assert _strip(once) == once


def test_invalid_toml_raises():
    with pytest.raises(tomllib.TOMLDecodeError):
        strip_toml("a = = 1\n")


def test_verify_rejects_changed_value():
    assert not verify_toml("a = 1  # c\n", "a = 2\n")


def test_verify_rejects_dropped_kept_comment():
    assert not verify_toml("#:schema x.json\na = 1\n", "a = 1\n")


def test_verify_compares_floats_by_text():
    assert verify_toml("a = nan  # c\n", "a = nan\n")
    assert not verify_toml("a = 1.0\n", "a = 1.00\n")


def _tree(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]  # c\nname = 'x'\n")
    (tmp_path / "other.toml").write_text("# c\na = 1\n")
    return tmp_path


def test_cli_walk_finds_pyproject_but_not_other_toml(tmp_path, capsys):
    _tree(tmp_path)
    assert main(["format", "--isolated", str(tmp_path)]) == 0
    assert (
        tmp_path / "pyproject.toml"
    ).read_text() == "[project]\nname = 'x'\n"
    assert (tmp_path / "other.toml").read_text() == "# c\na = 1\n"


def test_cli_explicit_toml_file_is_processed(tmp_path):
    _tree(tmp_path)
    other = tmp_path / "other.toml"
    assert main(["format", "--isolated", str(other)]) == 0
    assert other.read_text() == "a = 1\n"


def test_cli_exclude_skips_pyproject(tmp_path, capsys):
    _tree(tmp_path)
    argv = ["check", "--isolated", "--exclude", "pyproject.toml"]
    assert main([*argv, str(tmp_path)]) == 0
    assert "no files found" in capsys.readouterr().err


def test_cli_invalid_toml_is_skipped_with_exit_2(tmp_path, capsys):
    bad = tmp_path / "pyproject.toml"
    bad.write_text("a = = 1  # c\n")
    assert main(["format", "--isolated", str(bad)]) == 2
    assert bad.read_text() == "a = = 1  # c\n"
    assert "cannot parse" in capsys.readouterr().err


def test_cli_docstring_selection_leaves_toml_unchanged(tmp_path):
    _tree(tmp_path)
    pyproject = tmp_path / "pyproject.toml"
    argv = ["check", "--isolated", "--delete", "docstrings"]
    assert main([*argv, str(pyproject)]) == 0
    assert pyproject.read_text() == "[project]  # c\nname = 'x'\n"


def test_cli_check_reports_pyproject_comments(tmp_path, capsys):
    _tree(tmp_path)
    assert main(["check", "--isolated", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert (
        "would strip comments from: %s" % (tmp_path / "pyproject.toml") in out
    )
