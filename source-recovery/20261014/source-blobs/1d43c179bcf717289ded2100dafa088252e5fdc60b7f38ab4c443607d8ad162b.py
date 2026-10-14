from __future__ import annotations

import json
from pathlib import Path


def main() -> int:
    roots = [
        Path("packages/contracts/schemas"),
    ]
    checked = 0
    for root in roots:
        for path in root.rglob("*.json"):
            json.loads(path.read_text(encoding="utf-8"))
            checked += 1
    print(f"Validated {checked} JSON file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
