"""Render a saved RNA layout to PostScript or SVG."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from .render import render


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--format", choices=("svg", "ps"))
    args = parser.parse_args(argv)
    kind = args.format or args.output.suffix.removeprefix(".")
    pending = None
    try:
        if args.layout.resolve() == args.output.resolve():
            raise ValueError("Output would replace the input")
        payload = render(json.loads(args.layout.read_text(encoding="utf-8")), kind)
        with NamedTemporaryFile(dir=args.output.parent, prefix=".print2d-", mode="w",
                                encoding="utf-8", delete=False) as stream:
            pending = Path(stream.name)
            stream.write(payload)
        pending.replace(args.output)
        pending = None
    except (OSError, KeyError, TypeError, ValueError, UnicodeError) as exc:
        print(f"rna3d-print2d: {exc}", file=sys.stderr)
        return 1
    finally:
        if pending:
            pending.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
