"""Command-line interface for corpus import, selection, extraction, and validation."""

import argparse
import json
from pathlib import Path

from .corpus import RELEASE, import_workspace
from .screen import select
from .validation import verify


def main():
    parser = argparse.ArgumentParser(prog="medileaf")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Repository root")
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import-workspace", help="Copy an existing local corpus into the checkout")
    importer.add_argument("workspace", type=Path)
    commands.add_parser("screen", help="Reproduce Step 3 selection from the reviewed manifest")
    validation = commands.add_parser("verify", help="Check metadata and optionally verify the local payloads")
    validation.add_argument("--require-local", action="store_true")
    validation.add_argument("--release", type=Path, default=RELEASE)
    extraction = commands.add_parser("extract", help="Regenerate both page-aware text collections")
    extraction.add_argument("--output", type=Path, default=Path("data/processed/regenerated"))
    extraction.add_argument("--native-only", action="store_true", help="Flag scan pages instead of running Windows OCR")
    passages = commands.add_parser("passages", help="Audit and chunk the local Step 4 direct collection")
    passages.add_argument("ids", nargs="*", help="Optional leaflet IDs for an isolated pilot")
    commands.add_parser("refine", help="Refine all sections of the existing 100-leaflet selection")
    args = parser.parse_args()
    try:
        if args.command == "import-workspace":
            result = import_workspace(args.workspace, args.repo)
        elif args.command == "refine":
            from .refine import run

            result = run(args.repo)
        elif args.command == "passages":
            from .passages import run

            result = run(args.repo, args.ids)
        elif args.command == "screen":
            result = select(args.repo)
        elif args.command == "verify":
            result = verify(args.repo, args.require_local, args.release)
        else:
            from .extract import extract_corpus

            result = extract_corpus(args.repo, args.output, args.native_only)
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        parser.exit(1, f"medileaf: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
