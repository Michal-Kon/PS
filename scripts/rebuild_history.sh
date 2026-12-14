#!/usr/bin/env bash
# Odtwarza data/history.json i data/changes/ od zera z archiwalnych plików CSV.
# Użycie: scripts/rebuild_history.sh HINTS.json DATA1=plik1.csv DATA2=plik2.csv ...
# HINTS.json – obecny data/points.json (gminy przypisane na dokładnych granicach PRG).
set -euo pipefail
cd "$(dirname "$0")/.."
hints="$1"; shift
rm -rf data/changes data/history.json
echo '{"points":[]}' > data/points.json
for arg in "$@"; do
  python3 scripts/update_data.py --date "${arg%%=*}" --csv "${arg#*=}" --kod-hints "$hints"
done
