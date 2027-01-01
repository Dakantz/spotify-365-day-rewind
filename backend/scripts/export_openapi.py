"""Write the OpenAPI spec the frontend client is generated from.

    uv run python -m scripts.export_openapi            # writes ../frontend/openapi.json
    uv run python -m scripts.export_openapi --check    # exit 1 if the file is out of date

Then regenerate the TypeScript types: ``cd frontend && npm run api:generate``.
"""

import argparse
import json
import sys
from pathlib import Path

from app.main import create_app

DEFAULT_OUT = Path(__file__).resolve().parents[2] / "frontend" / "openapi.json"


def render() -> str:
    return json.dumps(create_app().openapi(), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true", help="fail if the file is stale")
    args = parser.parse_args()
    spec = render()
    if args.check:
        current = args.out.read_text() if args.out.exists() else ""
        if current != spec:
            print(f"{args.out} is out of date: run `uv run python -m scripts.export_openapi`")
            return 1
        print(f"{args.out} is up to date")
        return 0
    args.out.write_text(spec)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
