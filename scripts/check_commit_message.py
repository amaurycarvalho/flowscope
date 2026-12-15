"""Validate Conventional Commits and attribution trailers for CI."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from scripts.conventional_commits import (
    parse_message,
    parse_trailers,
    validate_message,
    validate_trailers,
)

SEPARATOR = "\x1e"
FIELD_SEPARATOR = "\x1f"


def _git_log(range_spec: str) -> list[tuple[str, str]]:
    start, _, end = range_spec.partition("..")
    if not end:
        end = start
        start = ""
    if end and set(end) <= {"0"}:
        return []
    format_spec = f"--format=%H{FIELD_SEPARATOR}%s{FIELD_SEPARATOR}%b"
    if not start or set(start) <= {"0"}:
        args = ["git", "log", "-1", format_spec, end]
    else:
        args = ["git", "log", format_spec, range_spec]

    result = subprocess.run(args, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git log failed for {range_spec}")

    commits: list[tuple[str, str]] = []
    for record in result.stdout.split(SEPARATOR):
        record = record.strip("\n")
        if not record:
            continue
        fields = record.split(FIELD_SEPARATOR, 2)
        if len(fields) != 3:
            continue
        sha, subject, body = fields
        commits.append((sha, f"{subject}\n\n{body}" if body.strip() else subject))
    return commits


def _validate_range(range_spec: str, max_header_length: int) -> list[str]:
    errors: list[str] = []
    for sha, message in _git_log(range_spec):
        commit = parse_message(message)
        if commit.subject.startswith("Merge "):
            continue
        for error in validate_message(message, max_header_length=max_header_length):
            errors.append(f"{sha[:7]} {commit.subject}\n  - {error}")
    return errors


def _validate_title(title: str, max_header_length: int) -> list[str]:
    return [
        f"pull request title: {error}"
        for error in validate_message(title, max_header_length=max_header_length)
    ]


def _validate_body(body: str) -> list[str]:
    return [
        f"pull request body: {error}"
        for error in validate_trailers(parse_trailers(body))
    ]


def _read_message(path: str | None) -> str:
    if path:
        return Path(path).read_text(encoding="utf-8")
    return sys.stdin.read()


def main(argv: list[str] | None = None) -> int:
    """Run the validator and return a process exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message", help="commit message text")
    parser.add_argument("--message-file", help="file containing a commit message")
    parser.add_argument("--title", help="pull request title")
    parser.add_argument("--body", help="pull request body; validates trailers only")
    parser.add_argument("--range", help="git revision range, e.g. origin/main..HEAD")
    parser.add_argument("--max-header-length", type=int, default=72)
    args = parser.parse_args(argv)

    errors: list[str] = []
    has_structured_input = any(
        (
            args.range,
            args.title is not None,
            args.body is not None,
            args.message,
            args.message_file,
        )
    )
    if args.range:
        errors.extend(_validate_range(args.range, args.max_header_length))
    if args.title is not None:
        errors.extend(_validate_title(args.title, args.max_header_length))
    if args.body is not None:
        errors.extend(_validate_body(args.body))
    if not has_structured_input:
        message = _read_message(None)
        errors.extend(validate_message(message, max_header_length=args.max_header_length))
    elif args.message or args.message_file:
        message = args.message if args.message is not None else _read_message(args.message_file)
        errors.extend(validate_message(message, max_header_length=args.max_header_length))

    if errors:
        print("Commit policy violations:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print("Commit policy OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
