"""Dump the FastAPI OpenAPI document for packages/contracts.

Byte-deterministic (sorted keys, fixed indent, trailing newline) so the CI
drift check can `git diff` the output: if the API surface changes without
regenerating contracts, CI fails.

Usage: uv run python -m app.export_openapi [output-path]
"""

import json
import sys
from pathlib import Path

from app.main import app


def render() -> str:
    return json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"


def main() -> None:
    document = render()
    if len(sys.argv) > 1:
        out = Path(sys.argv[1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(document, encoding="utf-8", newline="\n")
        print(f"wrote {out}", file=sys.stderr)
    else:
        sys.stdout.write(document)


if __name__ == "__main__":
    main()
