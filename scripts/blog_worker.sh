#!/usr/bin/env bash
set -Eeuo pipefail

project_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_dir"

python_bin="${BLOG_PYTHON_BIN:-$project_dir/.venv/bin/python}"
if [[ ! -x "$python_bin" ]]; then
  python_bin="python3"
fi

"$python_bin" blogctl.py ingest
"$python_bin" blogctl.py publish-due
"$python_bin" blogctl.py quarto-publish-due
