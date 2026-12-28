"""Job 1: collect the code the AI may read. Holds no key.

    python -m vanguard.prepare --base <sha> --head <sha> --out <file>

Only reads the change, as text. Writes the changed code, with every line that looks like a secret taken out. If that
can't be done the job fails, and no code goes to the model."""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from vanguard import diff
from vanguard.github import GitHub

GITLEAKS_RULES = Path(__file__).resolve().parents[1] / ".gitleaks.toml"
# What is read. Every other changed file is named in the summary, so that nobody takes it for reviewed.
SUFFIXES = {".py", ".sh", ".ps1", ".tf", ".hcl", ".rego", ".sql", ".kql", ".lua", ".go", ".yml", ".yaml", ".json",
            ".toml", ".ini", ".cfg", ".conf", ".tpl", ".html", ".css", ".js", ".mjs", ".jsx", ".ts", ".tsx"}
NAMES = {"Dockerfile"}
REQUIREMENTS = "requirements*.txt"
GENERATED = {"package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", ".terraform.lock.hcl"}   # long, by a tool
CONTEXT = 20          # unchanged lines shown around each change
MAX_CHARS = 120_000   # about 30,000 tokens


def is_code(path: str) -> bool:
    file = Path(path)
    return file.name not in GENERATED and (
        file.suffix in SUFFIXES or file.name in NAMES or file.match(REQUIREMENTS))


def not_read(base: str, head: str, files: dict[str, diff.FileDiff]) -> list[str]:
    """The files of the whole change that no review looks into, with the reason where the name doesn't show it.
    Documents come last, because the summary names the first ones only."""
    found = []
    for path, how in diff.names(base, head).items():
        if how == "D":
            found.append(f"{path} (deleted)")
        elif not is_code(path):
            found.append(path)
        elif path not in files:   # binary, empty, or only its name or its mode changed
            found.append(f"{path} (no lines to show)")
    return sorted(found, key=lambda name: name.endswith(".md"))


def seen_before(base: str, head: str, last_seen: str, files: dict[str, diff.FileDiff]) -> dict[str, set]:
    """The lines of each file that an earlier review covered, as (mark, number)."""
    if not last_seen or not diff.is_ancestor(last_seen, head):
        return {}
    since, touched = diff.changed(last_seen, head), diff.names(last_seen, head)
    # A removed line has its number from the base. When the base is newer than the last review, the two can't be
    # compared, and all removed lines are asked about again.
    earlier = diff.changed(base, last_seen) if diff.is_ancestor(base, last_seen) else {}
    seen = {}
    for path, file in files.items():
        if touched.get(path) == "R" or (path in touched and path not in since):
            continue   # it may not have been read then: under another name, or as a binary file
        added = file.added.keys() - (since[path].added.keys() if path in since else set())
        removed = file.removed.keys() & (earlier[path].removed.keys() if path in earlier else set())
        seen[path] = {("+", n) for n in added} | {("-", n) for n in removed}
    return seen


def changed_code(base: str, head: str, last_seen: str) -> dict:
    """The changed code, one block per file. "+" marks an added and "-" a removed line to review, "=" and "~" the ones
    that an earlier review covered."""
    files = diff.changed(base, head, context=CONTEXT)
    seen = seen_before(base, head, last_seen, files)
    blocks, left_out, size = {}, [], 0
    for path in filter(is_code, files):
        rows, fresh = [], False
        for hunk in files[path].hunks:
            rows.append("...")
            for line in hunk:
                kind = line.kind
                if (kind, line.number) in seen.get(path, ()):
                    kind = {"+": "=", "-": "~"}[kind]
                fresh = fresh or (kind in "+-" and bool(line.text.strip()))
                rows.append(f"{line.number:>5} {kind} {line.text}")
        if not fresh:
            continue
        length = sum(len(row) + 1 for row in rows)
        if size + length > MAX_CHARS:
            left_out.append(path)
        else:
            size += length
            blocks[path] = without_secrets(rows)
    return {"files": blocks, "left_out": left_out, "not_read": not_read(base, head, files)}


def without_secrets(rows: list[str]) -> str:
    """Unchanged lines are sent too, so the finished text is scanned, not just the changed lines."""
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "block.txt").write_text("\n".join(rows), encoding="utf-8")
        for first, last in secret_lines(folder):
            for i in range(first - 1, min(last, len(rows))):
                rows[i] = f"{rows[i][:7]} [line taken out: it looks like a secret]"
    return "\n".join(rows)


def secret_lines(folder: str) -> list[tuple[int, int]]:
    """First and last line of everything in the folder's one file that gitleaks takes for a secret."""
    with tempfile.TemporaryDirectory() as out:
        report = Path(out) / "report.json"
        subprocess.run(["gitleaks", "dir", folder, "--config", str(GITLEAKS_RULES), "--redact", "--no-banner",
                        "--log-level", "error", "--exit-code", "0", "--report-format", "json",
                        "--report-path", str(report)], timeout=300, check=True)
        return [(hit["StartLine"], hit["EndLine"]) for hit in json.loads(report.read_text(encoding="utf-8")) or []]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    try:
        last_seen = GitHub.from_env().ai_seen()
    except (OSError, KeyError, ValueError):
        last_seen = ""  # then the whole change is reviewed again; comments already made are not repeated
    try:
        code = changed_code(diff.merge_base(args.base, args.head), args.head, last_seen)
    except diff.TooLarge:
        code = {"files": {}, "left_out": [], "not_read": [], "stopped": "the change is too large to read"}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(code), encoding="utf-8")


if __name__ == "__main__":
    main()
