"""OregonAI/oregon-counties#136: pypdf is pinned to the version the committed text came from.

Under pypdf 7.2.0, 245 of 310 sampled non-OCR documents extracted differently from their
committed `.txt` from the same raw PDF ("S tatement" for "Statement"); under 6.14.2 all 310
reproduced. The source bytes had not changed, the extractor had. An unpinned `pypdf` therefore
lets a re-ingest rewrite most PDF-derived documents (text, hashes, `retrieved`) for nothing.

This pins two things: requirements.txt names one exact pypdf version, and the pypdf that is
installed is that version. The second fails in CI and locally the moment the environment drifts
from the pin, instead of surfacing as a rewritten corpus. Moving the pin is a deliberate act:
re-extract the corpus in one reviewed PR, then change EXTRACTED_WITH in src/check_guardrails.py
(the one place the version lives) and requirements.txt.
"""
from __future__ import annotations

import pathlib
import re

import pypdf

ROOT = pathlib.Path(__file__).resolve().parent.parent


# The same rule is a CI gate: tests/ is not run by ci.yml, but `src/check_guardrails.py` is,
# in the `generated` job right after `pip install -r requirements.txt`.
def _guard_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "check_guardrails", ROOT / "src" / "check_guardrails.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod



_MOD = _guard_module()
PINNED = _MOD.EXTRACTED_WITH
_guard = lambda: _MOD.pypdf_pin_problems


def _requirement() -> str | None:
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"\s*pypdf\s*(==\s*[^\s#]+)?\s*(#.*)?", line)
        if m:
            return (m.group(1) or "").replace("==", "").strip() or None
    raise AssertionError("requirements.txt has no pypdf line")


def test_the_expected_version_is_the_one_the_corpus_was_extracted_with():
    assert PINNED == "6.14.2"


def test_requirements_pin_pypdf_exactly():
    assert _requirement() == PINNED


def test_installed_pypdf_is_the_pinned_version():
    assert pypdf.__version__ == PINNED, (
        f"pypdf {pypdf.__version__} is installed but the committed text was extracted with "
        f"{PINNED}; install the pinned version (pip install -r requirements.txt)")


def test_guardrail_accepts_the_pin_when_installed_matches():
    assert _guard()("pypdf==6.14.2\nPyYAML\n", "6.14.2") == []


def test_guardrail_rejects_an_unpinned_requirement():
    problems = _guard()("pypdf\nPyYAML\n", "6.14.2")
    assert len(problems) == 1 and "pin" in problems[0]


def test_guardrail_rejects_a_range_as_not_a_pin():
    assert len(_guard()("pypdf>=6\n", "6.14.2")) == 1


def test_guardrail_rejects_an_installed_version_that_differs_from_the_pin():
    problems = _guard()("pypdf==6.14.2\n", "7.2.0")
    assert len(problems) == 1 and "7.2.0" in problems[0] and "6.14.2" in problems[0]


def test_guardrail_rejects_a_missing_pypdf_line():
    assert len(_guard()("PyYAML\n", "6.14.2")) == 1


def test_guardrail_ignores_a_commented_pypdf_mention():
    # requirements.txt's own comment says "src/ingest_counties.py extracts ... pypdf".
    assert _guard()("# pypdf is used here\npypdf==6.14.2\n", "6.14.2") == []


def test_guardrail_rejects_a_requirement_moved_to_another_version():
    # A PR that edits the line to pypdf==7.2.0 installs 7.2.0 in CI, so installed == requirement;
    # only the constant held in the guardrail catches it.
    problems = _guard()("pypdf==7.2.0\n", "7.2.0")
    assert len(problems) == 1 and "7.2.0" in problems[0] and PINNED in problems[0]


def test_guardrail_messages_name_the_remedy():
    remedy = "pip install -r requirements.txt"
    assert remedy in _guard()("pypdf==6.14.2\n", "7.2.0")[0]
    assert remedy in _guard()("pypdf==7.2.0\n", "7.2.0")[0]


def test_guardrail_reads_sensibly_when_pypdf_is_not_installed():
    problems = _guard()("pypdf==6.14.2\n", None)
    assert len(problems) == 1 and "not installed" in problems[0] and "None" not in problems[0]
