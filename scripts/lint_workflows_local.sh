#!/usr/bin/env bash
# Run the same actionlint + zizmor checks as .github/workflows/workflow-lint.yml
# locally before pushing workflow edits. Downloads are pinned to the same
# versions and sha256 digests as the workflow; binaries cache under
# $XDG_CACHE_HOME/vibebb-workflow-lint (or ~/.cache/vibebb-workflow-lint).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

tooldir="${XDG_CACHE_HOME:-$HOME/.cache}/vibebb-workflow-lint"
mkdir -p "$tooldir"

# actionlint (same pin and sha256 as workflow-lint.yml, from
# actionlint_1.7.12_checksums.txt on the v1.7.12 release).
tarball="actionlint_1.7.12_linux_amd64.tar.gz"
if [ ! -x "$tooldir/actionlint" ]; then
  curl --fail --location --silent --show-error --retry 8 --retry-delay 20 \
    --retry-max-time 600 --retry-all-errors \
    --output "$tooldir/$tarball" \
    "https://github.com/rhysd/actionlint/releases/download/v1.7.12/$tarball"
  echo "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8  $tooldir/$tarball" \
    | sha256sum -c -
  tar -xzf "$tooldir/$tarball" -C "$tooldir" actionlint
fi
"$tooldir/actionlint" -oneline

# zizmor (same pinned wheel and sha256 as workflow-lint.yml).
wheel="zizmor-1.33.1-py3-none-manylinux_2_28_x86_64.whl"
if [ ! -f "$tooldir/$wheel" ]; then
  curl --fail --location --silent --show-error --retry 8 --retry-delay 20 \
    --retry-max-time 600 --retry-all-errors \
    --output "$tooldir/$wheel" \
    "https://files.pythonhosted.org/packages/49/bf/89961bcb9034e7c25af39f6e9d65d37eff9314b49034c2e2bb70ae42d818/$wheel"
  echo "49eb92a95347e7da58c3123e4d5b297dbb6fe8ecc328e9db68df14c08e25e151  $tooldir/$wheel" \
    | sha256sum -c -
fi
# Online audits (advisory DB lookups, ref resolution) activate when GH_TOKEN
# is set in the caller's environment; without it zizmor runs its offline set.
uvx --from "$tooldir/$wheel" zizmor .github/workflows
