#!/usr/bin/env bash
# Fetches the two commits into an empty repository (GIT_DIR). None of its files is ever written to the disk, so none can
# run, be imported or say how git shows the change (.gitattributes). No token: the repository is public.
set -euo pipefail
git init --quiet --bare "$GIT_DIR"
GIT_TERMINAL_PROMPT=0 git fetch --quiet --no-tags "$GITHUB_SERVER_URL/$REPOSITORY" "$BASE" "$HEAD"
