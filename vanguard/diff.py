"""What a change holds, read from git: which lines it adds and removes, and the text around them.

The commands work on the repository that GIT_DIR names. In a review that is an empty one that only fetched the change
(.github/fetch-change.sh)."""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field

_HUNK = re.compile(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
MAX_BYTES = 20_000_000   # of one answer by git


class TooLarge(Exception):
    pass


@dataclass
class Line:
    kind: str    # "+" added, "-" removed, " " unchanged
    number: int  # line number in the new version; of a removed line, in the old one
    text: str


@dataclass
class FileDiff:
    path: str
    hunks: list[list[Line]] = field(default_factory=list)

    @property
    def added(self) -> dict[int, str]:
        return self._lines("+")

    @property
    def removed(self) -> dict[int, str]:
        """By their number in the old version."""
        return self._lines("-")

    def _lines(self, kind: str) -> dict[int, str]:
        return {line.number: line.text for hunk in self.hunks for line in hunk if line.kind == kind}


def git(*args: str) -> str:
    """git's answer. It is read up to the limit only, so a huge change can't fill the memory."""
    with subprocess.Popen(["git", "-c", "core.quotePath=false", *args], stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        answer = process.stdout.read(MAX_BYTES + 1)
        if len(answer) > MAX_BYTES:
            process.kill()
            raise TooLarge
    if process.returncode:
        raise subprocess.CalledProcessError(process.returncode, ["git", *args])
    return answer.decode("utf-8", errors="replace")


def merge_base(base: str, head: str) -> str:
    return git("merge-base", base, head).strip()


def is_ancestor(commit: str, head: str) -> bool:
    """False also when the commit no longer exists, as after a force push."""
    return subprocess.run(["git", "merge-base", "--is-ancestor", commit, head],
                          capture_output=True, check=False).returncode == 0


def changed(old: str, new: str, context: int = 0) -> dict[str, FileDiff]:
    """The text files that differ between two commits. Deleted and binary files are left out."""

    return parse(git("diff", "--no-color", "--no-ext-diff", "--find-renames", "--diff-filter=d",
                     "--src-prefix=a/", "--dst-prefix=b/", f"--unified={context}", old, new))


def names(old: str, new: str) -> dict[str, str]:
    """Every file that differs, also a deleted or a binary one, with git's letter for how: A, D, M, R and so on."""
    fields = iter(git("diff", "--name-status", "-z", "--find-renames", old, new).split("\0"))
    found = {}
    for status in filter(None, fields):
        path = next(fields)
        found[next(fields) if status[0] in "RC" else path] = status[0]   # these two name the old file first
    return found


def _name(written: str) -> str:
    """git ends a name that holds a space with a tab, and puts one with quotes or control characters in C quotes."""
    written = written.removesuffix("\t")
    if written.startswith('"'):
        written = written[1:-1].encode().decode("unicode_escape").encode("latin-1").decode("utf-8", errors="replace")
    return written[2:]


def parse(text: str) -> dict[str, FileDiff]:
    files: dict[str, FileDiff] = {}
    current: FileDiff | None = None
    old, new, in_hunk = 0, 0, False
    for raw in text.split("\n"):
        if raw.startswith("diff --git "):
            current, in_hunk = None, False
        elif not in_hunk and raw.startswith(("+++ b/", '+++ "b/')):
            path = _name(raw[4:])
            current = files.setdefault(path, FileDiff(path))
        elif current and (match := _HUNK.match(raw)):
            old, new, in_hunk = int(match[1]), int(match[2]), True
            current.hunks.append([])
        elif in_hunk and raw[:1] in ("+", "-", " "):
            current.hunks[-1].append(Line(raw[0], old if raw[0] == "-" else new, raw[1:].rstrip("\r")))
            old += raw[0] != "+"
            new += raw[0] != "-"
    return files
