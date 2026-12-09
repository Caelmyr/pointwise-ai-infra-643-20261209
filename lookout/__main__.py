"""Launch a Paired Lookout session."""
import argparse
from pathlib import Path
import sys

from lookout.session.io import run
from lookout.session.audit import run_audit
from lookout.protocol.models import InputError


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python -m lookout')
    commands = parser.add_subparsers(dest='command', required=True)
    session = commands.add_parser('session', help='read NDJSON from stdin and write receipts to stdout')
    session.add_argument('--input', type=Path, help='read NDJSON from a local file')
    audit = commands.add_parser('audit', help='reconcile a saved receipt trace')
    audit.add_argument('--input', type=Path, help='read receipts from a local file')
    args = parser.parse_args(argv)
    processor = run_audit if args.command == 'audit' else run
    try:
        if args.input is None:
            processor(sys.stdin.buffer, sys.stdout)
        else:
            with args.input.open('rb') as source:
                processor(source, sys.stdout)
    except (OSError, InputError) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
