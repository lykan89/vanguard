"""The few GitHub calls the bot makes, and the hidden marks it leaves in its own comments."""
from __future__ import annotations

import json
import os
import re
import urllib.request

SUMMARY = "<!-- vanguard:summary -->"
_AI_SEEN = re.compile(r"<!-- vanguard:ai-seen=([0-9a-f]{40}) -->")
_FINDING = re.compile(r"<!-- vanguard:finding=([0-9a-f]{16}) -->")
MAX_PAGES = 30   # of 100 comments each; anybody can comment on a public repository
_SLUG = re.compile(r"[a-z0-9-]+")


def finding_mark(fingerprint: str) -> str:
    return f"<!-- vanguard:finding={fingerprint} -->"


def ai_seen_mark(commit: str) -> str:
    return f"<!-- vanguard:ai-seen={commit} -->"


class GitHub:
    def __init__(self, api: str, repo: str, number: int, token: str, bot: str):
        self.base, self.number, self.token = f"{api}/repos/{repo}", number, token
        self.bot = bot   # whom the App comments as; marks by anyone else are ignored

    @classmethod
    def from_env(cls) -> GitHub:
        env = os.environ
        if not _SLUG.fullmatch(env.get("APP_SLUG", "")):
            raise SystemExit("the variable APP_SLUG has to hold the App's short name (README, \"Set up\")")
        return cls(env["GITHUB_API_URL"], env["REPOSITORY"], int(env["PULL"]), env["GITHUB_TOKEN"],
                   f"{env['APP_SLUG']}[bot]")

    def call(self, method: str, path: str, body: dict | None = None):
        request = urllib.request.Request(
            f"{self.base}{path}", method=method, data=json.dumps(body).encode() if body else None,
            headers={"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                     "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read() or b"null")

    def pull(self) -> dict:
        return self.call("GET", f"/pulls/{self.number}")

    def _own_comments(self, path: str) -> list[dict]:
        """The oldest come first, and the summary is among them. Past the limit a finding could be repeated."""
        found = []
        for page in range(1, MAX_PAGES + 1):
            batch = self.call("GET", f"{path}?per_page=100&page={page}")
            found += [c for c in batch if (c.get("user") or {}).get("login") == self.bot]
            if len(batch) < 100:
                break
        return found

    def summary(self) -> dict | None:
        """The bot's one summary comment, if it has written it already."""
        return next((c for c in self._own_comments(f"/issues/{self.number}/comments") if SUMMARY in c["body"]), None)

    def ai_seen(self) -> str:
        """The last commit the AI review covered, or an empty string."""
        match = _AI_SEEN.search((self.summary() or {}).get("body", ""))
        return match[1] if match else ""

    def commented(self) -> dict[str, set[int | None]]:
        """The fingerprint of everything already commented on, resolved or not, and the lines where those comments
        stand now: GitHub moves a comment with its line. None is a comment whose line is gone."""
        found: dict[str, set[int | None]] = {}
        for c in self._own_comments(f"/pulls/{self.number}/comments"):
            for mark in _FINDING.findall(c["body"]):
                found.setdefault(mark, set()).add(c.get("line"))
        return found

    def write_summary(self, body: str) -> None:
        if existing := self.summary():
            self.call("PATCH", f"/issues/comments/{existing['id']}", {"body": body})
        else:
            self.call("POST", f"/issues/{self.number}/comments", {"body": body})

    def review(self, commit: str, body: str, comments: list[dict]) -> None:
        """One review holding all comments, so the author gets one notification. COMMENT: it neither approves nor
        blocks."""
        self.call("POST", f"/pulls/{self.number}/reviews",
                  {"commit_id": commit, "event": "COMMENT", "body": body, "comments": comments})
