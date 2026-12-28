"""Job 1, first step: may this pull request be reviewed, and which commits is it about?

    python -m vanguard.start      (writes name, skip, base and head to GITHUB_OUTPUT)

The relay has asked most of this already. It is asked again here, because a run can also be started by hand and because
GitHub's answer counts, not the message that started the run."""
from __future__ import annotations

import os
import re

from vanguard.github import GitHub

REPOSITORY = re.compile(r"([A-Za-z0-9-]+)/([A-Za-z0-9_-][A-Za-z0-9._-]*)")
NUMBER = re.compile(r"[1-9][0-9]{0,8}")
COMMIT = re.compile(r"[0-9a-f]{40}")


def checked_name(repository: str, number: str, owner: str) -> str:
    match = REPOSITORY.fullmatch(repository)
    if not match or not NUMBER.fullmatch(number):
        raise SystemExit("repository has to be owner/name, and pull a number")
    if match[1] != owner:
        raise SystemExit("only this account's own repositories are reviewed")
    return match[2]


def reason_to_skip(pull: dict) -> str:
    if pull["state"] != "open":
        return "it is closed"
    if pull["draft"]:
        return "it is a draft"
    if (pull["head"]["repo"] or {}).get("full_name") != pull["base"]["repo"]["full_name"]:
        return "it comes from a fork, and anybody could spend the key's money that way"
    return ""


def main() -> None:
    env = os.environ
    name = checked_name(env["REPOSITORY"], env["PULL"], env["GITHUB_REPOSITORY_OWNER"])
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        out.write(f"name={name}\n")
        pull = GitHub.from_env().pull()
        if pull["base"]["repo"]["private"] is not False:
            out.write("skip=true\n")
            raise SystemExit("a private repository is not reviewed: the runs and files here are public")
        if reason := reason_to_skip(pull):
            out.write("skip=true\n")
            print(f"Not reviewed: {reason}.")
            return
        base, head = pull["base"]["sha"], pull["head"]["sha"]
        if not (COMMIT.fullmatch(base) and COMMIT.fullmatch(head)):
            raise SystemExit("GitHub named no commit")
        out.write(f"skip=false\nbase={base}\nhead={head}\n")


if __name__ == "__main__":
    main()
