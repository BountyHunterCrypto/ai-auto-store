# SQLite Inspection, WAL & Query Triage Shell Snippets (.sh)

## Read-Only Safety Wrapper & Defaults

```bash
#!/usr/bin/env bash
# Save as: sqlite-triage.sh  |  Load with: source ./sqlite-triage.sh
# Requires: bash 4+, sqlite3 >= 3.16 (notes mark >= 3.27 / 3.33 / 3.42 / 3.46 features)
# Optional: python3 (binary WAL/SHM headers), lsof/fuser (locks), zstd/gzip (snapshots)

: "${SQ_TIMEOUT:=5000}"      # busy_timeout ms
: "${SQ_MODE:=ro}"           # ro | immutable (ONLY use immutable on frozen/read-only mounts!)
: "${SQ_ALLOW_WRITE:=0}"     # Must be 1 for checkpoint / ANALYZE / VACUUM mutating ops
: "${SQ_TMPDIR:=${TMPDIR:-/tmp}}"
: "${SQ_MAX_ROWS:=1000}"     # Default row cap for ad-hoc inspections

_sq_require() {
  command -
