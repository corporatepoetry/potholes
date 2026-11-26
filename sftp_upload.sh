#!/usr/bin/env bash
# Uploads ./src to lenovo:/opt/stl-pothole-advocacy/src via SFTP.
#
# Re-running overwrites changed files in place; files deleted locally are NOT
# removed on the remote (SFTP has no sync/delete mode).
set -euo pipefail
cd "$(dirname "$0")"

REMOTE_HOST="${REMOTE_HOST:-lenovo}"
REMOTE_DIR="${REMOTE_DIR:-/opt/stl-pothole-advocacy}"

[[ -d src ]] || { echo "error: ./src not found" >&2; exit 1; }

# `put -r src` with no remote path uploads to <cwd>/src, creating it if needed
# and reusing it (not nesting src/src) if it already exists.
sftp -b - "$REMOTE_HOST" <<EOF
-mkdir $REMOTE_DIR
cd $REMOTE_DIR
put -r src
ls -l $REMOTE_DIR/src
EOF

echo "Uploaded src/ -> $REMOTE_HOST:$REMOTE_DIR/src"
