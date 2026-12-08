"""Command-line interface for Grounded or Not."""

import argparse
import json
from pathlib import Path

from checker import check, find_missing_required_facts


def main() -> None:
    parser = argparse.ArgumentParser(description="Check answer claims against a policy document.")
    parser.add_argument("reference", type=Path, help="UTF-8 reference text file")
    parser.add_argument("answer", type=Path, help="UTF-8 answer text file")
    parser.add_argument("--missing", action="store_true", help="Include omitted explicit requirements")
    args = parser.parse_args()

    try:
        reference = args.reference.read_text(encoding="utf-8-sig")
        answer = args.answer.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        parser.error(str(error))

    results = check(reference, answer)
    if args.missing:
        output = {"claims": results, "missing_required_facts": find_missing_required_facts(reference, answer)}
    else:
        output = results
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
