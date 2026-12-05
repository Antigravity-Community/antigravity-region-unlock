#!/usr/bin/env bash
# Convenience launcher: ./agu <cmd>  (auto-detects python3)
set -euo pipefail
cd "$(dirname "$0")"
exec python3 -m agu "$@"
