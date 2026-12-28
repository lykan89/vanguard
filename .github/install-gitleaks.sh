#!/usr/bin/env bash
# Puts gitleaks on the PATH of the steps after this one, checked against its checksum.
set -euo pipefail
version=8.30.1
curl -fsSLo "$RUNNER_TEMP/gitleaks.tgz" \
  "https://github.com/gitleaks/gitleaks/releases/download/v${version}/gitleaks_${version}_linux_x64.tar.gz"
echo "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  $RUNNER_TEMP/gitleaks.tgz" | sha256sum -c -
mkdir "$RUNNER_TEMP/bin"
tar -xzf "$RUNNER_TEMP/gitleaks.tgz" -C "$RUNNER_TEMP/bin" gitleaks
echo "$RUNNER_TEMP/bin" >> "$GITHUB_PATH"
