#!/usr/bin/env bash
set -Eeuo pipefail

project_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
docker build --tag portfolio-quarto-renderer:1.0 "$project_dir/docker/quarto-renderer"
