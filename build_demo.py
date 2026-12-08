"""Embed current checker output for the browser demo's built-in examples."""

import json
from pathlib import Path

from checker import check, find_missing_required_facts


ROOT = Path(__file__).resolve().parent
START = '<script id="example-data" type="application/json">\n'
END = "\n</script>"


def example_data() -> str:
    examples = []
    for folder in sorted((ROOT / "examples").iterdir()):
        if not folder.is_dir():
            continue
        reference = (folder / "reference.txt").read_text(encoding="utf-8")
        answer = (folder / "answer.txt").read_text(encoding="utf-8")
        example = {
            "reference": reference,
            "answer": answer,
            "claims": check(reference, answer),
            "missing": find_missing_required_facts(reference, answer),
        }
        examples.append(f"  {json.dumps(folder.name)}: {json.dumps(example)}")
    return ("{\n" + ",\n".join(examples) + "\n}").replace("<", r"\u003c")


if __name__ == "__main__":
    page = ROOT / "index.html"
    before, generated = page.read_text(encoding="utf-8").split(START, maxsplit=1)
    _, after = generated.split(END, maxsplit=1)
    page.write_text(before + START + example_data() + END + after, encoding="utf-8")
