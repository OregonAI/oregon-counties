"""OregonAI/oregon-counties#131: CI runs this test suite, and cannot quietly run none of it.

Two things are pinned. The `tests` job in ci.yml must exist, run pytest, and install from
requirements.txt (the one place pypdf's version lives, #136) rather than naming a second pin. And
src/check_test_run.py, the step after pytest, must fail when zero tests ran or when more were
skipped than the three that need the gitignored raw snapshots.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "src" / "check_test_run.py"


def _tests_job() -> dict:
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    assert "tests" in wf["jobs"], "ci.yml has no `tests` job: the suite would run only locally"
    return wf["jobs"]["tests"]


def _run_steps() -> list[str]:
    return [s["run"] for s in _tests_job()["steps"] if "run" in s]


def test_workflow_runs_pytest_on_the_tests_directory():
    assert any("pytest" in r and "tests" in r for r in _run_steps())


def test_workflow_installs_from_requirements_not_a_second_pypdf_pin():
    runs = "\n".join(_run_steps())
    assert "pip install -r requirements.txt" in runs
    assert "pypdf" not in runs


def test_workflow_runs_the_zero_and_skip_gate_after_pytest():
    runs = _run_steps()
    pytest_at = next(i for i, r in enumerate(runs) if "pytest" in r and "check_test_run" not in r)
    gate_at = next(i for i, r in enumerate(runs) if "src/check_test_run.py" in r)
    assert gate_at > pytest_at
    assert "--max-skipped 3" in runs[gate_at]


def test_workflow_writes_the_junit_file_the_gate_reads():
    assert any("--junitxml" in r for r in _run_steps())


def _junit(tmp_path, tests, skipped, failures=0):
    p = tmp_path / "junit.xml"
    p.write_text(
        f'<?xml version="1.0"?><testsuites><testsuite name="pytest" errors="0" '
        f'failures="{failures}" skipped="{skipped}" tests="{tests}"/></testsuites>',
        encoding="utf-8")
    return p


def _gate(path, max_skipped=3):
    return subprocess.run(
        [sys.executable, str(GATE), str(path), "--max-skipped", str(max_skipped)],
        capture_output=True, text=True)


def test_gate_passes_when_tests_ran_and_skips_are_within_the_ceiling(tmp_path):
    assert _gate(_junit(tmp_path, tests=64, skipped=3)).returncode == 0


def test_gate_fails_when_zero_tests_ran(tmp_path):
    r = _gate(_junit(tmp_path, tests=0, skipped=0))
    assert r.returncode != 0 and "zero" in (r.stdout + r.stderr).lower()


def test_gate_fails_when_everything_was_skipped(tmp_path):
    assert _gate(_junit(tmp_path, tests=3, skipped=3)).returncode != 0


def test_gate_fails_when_skips_exceed_the_ceiling(tmp_path):
    r = _gate(_junit(tmp_path, tests=64, skipped=4))
    assert r.returncode != 0 and "4" in r.stdout + r.stderr


def test_gate_fails_when_the_junit_file_is_missing(tmp_path):
    assert _gate(tmp_path / "absent.xml").returncode != 0
