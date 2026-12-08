import json
from pathlib import Path
import subprocess
import sys

from build_demo import END, START, example_data


ROOT = Path(__file__).resolve().parents[1]


def test_cli_reports_claims_and_missing_requirements():
    result = subprocess.run(
        [sys.executable, "grounded.py", "examples/mixed/reference.txt",
         "examples/mixed/answer.txt", "--missing"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    output = json.loads(result.stdout)
    assert output["claims"][2]["verdict"] == "CONTRADICTED"
    assert output["claims"][2]["evidence"] == "Exchanges are accepted within 14 days."
    assert output["missing_required_facts"] == [
        "Customers must include the original receipt.", "Items must be unopened.",
    ]


def test_browser_examples_match_current_checker():
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    embedded = page.split(START, 1)[1].split(END, 1)[0]
    assert embedded == example_data(), "Run python build_demo.py to refresh the demo examples."
