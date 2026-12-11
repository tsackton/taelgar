"""Command line and compatibility imports for numbered Taelgar bundles."""
import argparse
import sys
from pathlib import Path

from taelgar.sessions import (
    BUNDLE, PREFIX, bundle_parts, numbered_bundles, registered_bundle_identity, resolve_bundle,
    select_bundle, session_identity, session_manifest, session_number,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Print the destination for a numbered vault bundle.")
    parser.add_argument("campaign", help="Registered campaign ID")
    parser.add_argument("session", help="Session number, e.g. 12.4")
    parser.add_argument("--prefix", help="Prefix to use when none is established")
    parser.add_argument("--vault", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    vault = args.vault.resolve()
    try:
        destination = resolve_bundle(vault, args.campaign, args.session, create=True,
                                     prefix=args.prefix, prompt=sys.stdin.isatty())
        print(destination.relative_to(vault).as_posix())
    except (ValueError, OSError, EOFError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
