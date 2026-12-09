"""Exercise the actual workflow scripts with mocked GitHub and HTTP clients."""

import json
from pathlib import Path
import shutil
import subprocess

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]


def test_codex_review_request_and_watchdog():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to exercise actions/github-script")
    workflows = ROOT / ".github" / "workflows"
    merge = yaml.safe_load((workflows / "slouceni.yml").read_text(encoding="utf-8"))
    watchdog = yaml.safe_load(
        (workflows / "codex-review-watchdog.yml").read_text(encoding="utf-8")
    )
    scripts = {
        "merge": merge["jobs"]["slouceni"]["steps"][0]["with"]["script"],
        "watchdog": watchdog["jobs"]["check-pending-reviews"]["steps"][0]["with"]["script"],
    }
    result = subprocess.run(
        [node, str(ROOT / "tests" / "codex_review_workflows.cjs")],
        input=json.dumps(scripts),
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "24 checks passed" in result.stdout
