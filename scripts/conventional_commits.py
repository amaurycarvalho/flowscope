"""Conventional Commits parsing and attribution-trailer validation."""

from __future__ import annotations

import re
from dataclasses import dataclass

CONVENTIONAL_TYPES = frozenset(
    {
        "build",
        "chore",
        "ci",
        "docs",
        "feat",
        "fix",
        "perf",
        "refactor",
        "revert",
        "style",
        "test",
    }
)

HEADER_PATTERN = re.compile(
    r"^(?P<type>[A-Za-z]+)"
    r"(?:\((?P<scope>[^()\r\n]+)\))?"
    r"(?P<breaking>!)?: "
    r"(?P<description>\S.*)$"
)
TRAILER_PATTERN = re.compile(r"^(?P<token>[A-Za-z][A-Za-z0-9-]*):\s*(?P<value>.+)$")
COAUTHOR_PATTERN = re.compile(r"^(?P<name>.+?)\s*<(?P<email>[^<>]+)>$")
RELEASE_PATTERN = re.compile(
    r"^(?:"
    r"chore\(release\):\s*v(?P<legacy_version>\d+\.\d+\.\d+)"
    r"|"
    r"chore\([^()\r\n]+\):\s+release(?:\s+\S+)?\s+v?"
    r"(?P<release_please_version>\d+\.\d+\.\d+)"
    r")(?:\s+\(#\d+\))?$"
)
GITHUB_ACTIONS_BOT_COAUTHOR = (
    "github-actions[bot] "
    "<41898282+github-actions[bot]@users.noreply.github.com>"
)

TOOL_EXACT_NAMES = frozenset(
    {
        "aider",
        "amazon q",
        "chatgpt",
        "claude",
        "cline",
        "codeium",
        "codex",
        "continue",
        "copilot",
        "cursor",
        "devin",
        "gemini",
        "github copilot",
        "gpt",
        "jetbrains ai",
        "openai",
        "opencode",
        "sourcegraph cody",
        "tabnine",
        "windsurf",
    }
)
TOOL_PHRASE_PATTERN = re.compile(
    r"(?i)\b(copilot|opencode|chatgpt|claude code|codex|devin|gemini cli)\b"
)
TOOL_EMAIL_PATTERN = re.compile(
    r"(?i)("
    r"@anthropic\.com|"
    r"@openai\.com|"
    r"@opencode\.ai|"
    r"@cursor\.com|"
    r"@codeium\.com|"
    r"@sourcegraph\.com|"
    r"@tabnine\.com|"
    r"@devin\.ai|"
    r"@cognition\.ai|"
    r"@github\.com|"
    r"\[bot\]"
    r")"
)
BREAKING_FOOTER_PATTERN = re.compile(r"(?m)^BREAKING[ -]CHANGE:\s*\S")


@dataclass(frozen=True)
class ConventionalCommit:
    """A parsed commit message."""

    subject: str
    body: str
    type: str | None
    scope: str | None
    description: str
    breaking: bool
    trailers: dict[str, tuple[str, ...]]
    release_version: str | None

    @property
    def is_conventional(self) -> bool:
        """Return whether the subject follows the Conventional Commits format."""
        return self.type is not None

    @property
    def is_release(self) -> bool:
        """Return whether the commit is an automated release commit."""
        return self.release_version is not None


def parse_message(text: str) -> ConventionalCommit:
    """Parse a commit or pull-request message."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    lines = normalized.split("\n")
    subject = lines[0].strip() if lines else ""
    body = "\n".join(lines[1:]).strip("\n")

    header = HEADER_PATTERN.match(subject)
    release = RELEASE_PATTERN.match(subject)
    trailers = parse_trailers(body)
    breaking = bool(header and header.group("breaking")) or bool(
        BREAKING_FOOTER_PATTERN.search(body)
    )

    release_version = None
    if release:
        release_version = release.group("legacy_version") or release.group(
            "release_please_version"
        )

    return ConventionalCommit(
        subject=subject,
        body=body,
        type=header.group("type") if header else None,
        scope=header.group("scope") if header else None,
        description=header.group("description") if header else subject,
        breaking=breaking,
        trailers=trailers,
        release_version=release_version,
    )


def parse_trailers(body: str) -> dict[str, tuple[str, ...]]:
    """Extract Git trailers from the trailing footer block of a message body."""
    trailer_lines: list[str] = []
    for raw_line in reversed(body.splitlines()):
        stripped = raw_line.strip()
        if not stripped:
            trailer_lines.append("")
            continue
        if not TRAILER_PATTERN.match(stripped):
            break
        trailer_lines.append(stripped)

    trailers: dict[str, list[str]] = {}
    for line in reversed(trailer_lines):
        match = TRAILER_PATTERN.match(line)
        if not match:
            continue
        trailers.setdefault(match.group("token"), []).append(match.group("value").strip())
    return {token: tuple(values) for token, values in trailers.items()}


def is_tool_identity(name: str, email: str) -> bool:
    """Return whether a coauthor identity belongs to a tool or agent."""
    normalized = " ".join(name.strip().lower().split())
    if normalized in TOOL_EXACT_NAMES or normalized.endswith("[bot]"):
        return True
    if TOOL_PHRASE_PATTERN.search(normalized):
        return True
    return bool(TOOL_EMAIL_PATTERN.search(email))


def validate_trailers(trailers: dict[str, tuple[str, ...]]) -> list[str]:
    """Validate attribution trailers, enforcing the human-only Co-authored-by rule."""
    errors: list[str] = []
    for value in trailers.get("Co-authored-by", ()):
        coauthor = COAUTHOR_PATTERN.match(value)
        if not coauthor:
            errors.append(
                "Co-authored-by must use the 'Name <email>' format: "
                f"{value!r}"
            )
            continue
        name = coauthor.group("name")
        email = coauthor.group("email")
        if is_tool_identity(name, email):
            errors.append(
                "Co-authored-by is reserved for human coauthors; use "
                f"'Assisted-by: <tool-or-agent>' instead: {value!r}"
            )
    for value in trailers.get("Assisted-by", ()):
        if not value.strip():
            errors.append("Assisted-by must name the tool or agent that assisted")
    return errors


def _trailers_for_validation(commit: ConventionalCommit) -> dict[str, tuple[str, ...]]:
    """Ignore the bot coauthor GitHub adds to automated release commits."""
    trailers = commit.trailers
    if not commit.is_release:
        return trailers

    coauthors = trailers.get("Co-authored-by", ())
    filtered = tuple(
        value for value in coauthors if value != GITHUB_ACTIONS_BOT_COAUTHOR
    )
    if len(filtered) == len(coauthors):
        return trailers

    updated = dict(trailers)
    if filtered:
        updated["Co-authored-by"] = filtered
    else:
        updated.pop("Co-authored-by", None)
    return updated


def validate_message(
    text: str,
    *,
    max_header_length: int = 72,
    require_conventional: bool = True,
) -> list[str]:
    """Validate a complete commit message."""
    commit = parse_message(text)
    errors: list[str] = []

    if require_conventional:
        if not commit.is_conventional:
            errors.append(
                "subject must follow Conventional Commits: "
                "'<type>(<scope>)!: <description>'"
            )
        elif commit.type not in CONVENTIONAL_TYPES:
            allowed = ", ".join(sorted(CONVENTIONAL_TYPES))
            errors.append(f"unsupported commit type {commit.type!r}; allowed: {allowed}")
        if not commit.description.strip():
            errors.append("commit description must not be empty")
        if len(commit.subject) > max_header_length:
            errors.append(
                f"subject is {len(commit.subject)} characters; maximum is "
                f"{max_header_length}"
            )

    errors.extend(validate_trailers(_trailers_for_validation(commit)))
    return errors
