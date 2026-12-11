"""OregonAI/oregon-counties#131: CI runs this test suite, and cannot quietly run none of it.

Two things are pinned. The `tests` job in ci.yml must exist, run pytest, and install from
requirements.txt (the one place pypdf's version lives, #136) rather than naming a second pin. And
src/check_test_run.py, the step after pytest, must fail when zero tests ran or when more were
skipped than the three that need the gitignored raw snapshots.
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "src" / "check_test_run.py"


def _workflow() -> dict:
    return yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))


def _tests_job() -> dict:
    wf = _workflow()
    assert "tests" in wf["jobs"], "ci.yml has no `tests` job: the suite would run only locally"
    return wf["jobs"]["tests"]


def _run_steps() -> list[str]:
    return [s["run"] for s in _tests_job()["steps"] if "run" in s]


def _index(pred) -> int:
    runs = _run_steps()
    return next(i for i, r in enumerate(runs) if pred(r))


def _is_pytest(r: str) -> bool:
    return "-m pytest tests" in r


def _is_gate(r: str) -> bool:
    return "src/check_test_run.py" in r


def test_workflow_runs_pytest_on_the_tests_directory():
    assert any(_is_pytest(r) for r in _run_steps())


def test_workflow_installs_from_requirements_not_a_second_pypdf_pin():
    runs = "\n".join(_run_steps())
    assert "pip install -r requirements.txt" in runs
    assert "pypdf" not in runs


def test_workflow_installs_poppler_before_the_pip_step():
    # Three test_pdf_* tests run the system `pdftotext`; without it they error, not skip.
    poppler = _index(lambda r: "apt-get install" in r and "poppler-utils" in r)
    assert poppler < _index(lambda r: "pip install" in r)


def test_workflow_runs_the_zero_and_skip_gate_after_pytest():
    runs = _run_steps()
    assert _index(_is_gate) > _index(_is_pytest)
    assert re.search(r"--max-skipped[ =]3\b", runs[_index(_is_gate)])


def test_workflow_writes_the_junit_file_the_gate_reads():
    assert any("--junitxml" in r for r in _run_steps())


def test_nothing_can_disable_the_job_or_its_steps():
    job = _tests_job()
    assert "if" not in job and "continue-on-error" not in job
    for step in job["steps"]:
        assert "if" not in step, step
        assert "continue-on-error" not in step, step
    for r in _run_steps():
        assert "|| true" not in r, r


def test_workflow_triggers_on_pull_request():
    wf = _workflow()
    triggers = wf[True] if True in wf else wf["on"]  # PyYAML reads a bare `on:` as True
    assert "pull_request" in triggers


def _junit(tmp_path, tests, skipped, failures=0, errors=0):
    p = tmp_path / "junit.xml"
    p.write_text(
        f'<?xml version="1.0"?><testsuites><testsuite name="pytest" errors="{errors}" '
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


def test_gate_fails_when_tests_errored_even_if_the_rest_were_skipped(tmp_path):
    r = _gate(_junit(tmp_path, tests=3, skipped=2, errors=1))
    assert r.returncode != 0


def test_gate_fails_when_every_test_failed(tmp_path):
    assert _gate(_junit(tmp_path, tests=5, skipped=0, failures=5)).returncode != 0


def test_gate_fails_when_a_run_is_only_errors_and_skips(tmp_path):
    assert _gate(_junit(tmp_path, tests=4, skipped=3, errors=1)).returncode != 0


def test_gate_reports_errors_and_failures_in_its_summary(tmp_path):
    out = _gate(_junit(tmp_path, tests=10, skipped=1, failures=2, errors=3)).stdout
    assert "2 failed" in out and "3 errored" in out


def test_gate_malformed_count_is_a_clear_error_not_a_traceback(tmp_path):
    p = tmp_path / "junit.xml"
    p.write_text('<testsuite tests="" skipped="0" errors="0" failures="0"/>', encoding="utf-8")
    r = _gate(p)
    assert r.returncode != 0 and "Traceback" not in r.stderr
    assert "FAIL" in r.stdout
