#!/usr/bin/env bash
#
# deploy.sh — Deploy the AstroWind site to a remote server running Caddy.
#
# What it does:
#   1. (Optional) Validates the site builds locally with `npm run build`
#   2. Streams the project source to REMOTE_DIR on the remote host over SSH
#      (node_modules/, dist/, .git etc. are excluded — the site is built
#      inside Docker on the server, so nothing heavy is uploaded)
#   3. Runs `docker compose up -d --build` on the remote host
#
# Configuration — set any of these in your shell, or create a file named
# .env.deploy next to this script (it is gitignored):
#
#   REMOTE_USER   SSH username on the remote host          (required)
#   REMOTE_HOST   Remote hostname or IP                     (required)
#   SSH_PORT      SSH port                                  (default: 22)
#   SSH_KEY       Path to a private key, e.g. ~/.ssh/id_ed25519 (optional)
#   REMOTE_DIR    Destination directory                     (default: /opt/stl-pothole-advocacy)
#
# Example .env.deploy:
#   REMOTE_USER=deploy
#   REMOTE_HOST=203.0.113.10
#   SSH_KEY=~/.ssh/id_ed25519
#
# Flags:
#   SKIP_LOCAL_BUILD=1 ./deploy.sh   # skip the local `npm run build` check
#
# Remote prerequisites:
#   - Docker with the compose plugin (`docker compose version`)
#   - The remote SSH user in the `docker` group (or adjust the compose
#     command to use sudo)
#   - Passwordless sudo for the initial mkdir/chown of /opt (or pre-create
#     REMOTE_DIR owned by the SSH user)
#   - The external `proxy-tier` docker network must exist
#     (`docker network create proxy-tier`) so the site container can be
#     reached by your Caddy reverse proxy
#
set -euo pipefail

cd "$(dirname "$0")"

# --- Load config -----------------------------------------------------------
if [[ -f .env.deploy ]]; then
  # shellcheck disable=SC1091
  source .env.deploy
fi

REMOTE_USER="${REMOTE_USER:-}"
REMOTE_HOST="${REMOTE_HOST:-}"
SSH_PORT="${SSH_PORT:-22}"
SSH_KEY="${SSH_KEY:-}"
REMOTE_DIR="${REMOTE_DIR:-/opt/stl-pothole-advocacy}"
SKIP_LOCAL_BUILD="${SKIP_LOCAL_BUILD:-}"

# --- Helpers ---------------------------------------------------------------
die() { echo "ERROR: $*" >&2; exit 1; }
info() { echo "==> $*"; }

# --- Preflight checks ------------------------------------------------------
[[ -n "$REMOTE_USER" && -n "$REMOTE_HOST" ]] || die "Set REMOTE_USER and REMOTE_HOST (env vars or .env.deploy). See header comments."
[[ -f Dockerfile ]] || die "Dockerfile not found — required by docker-compose 'build: .'"
[[ -f docker-compose.yml ]] || die "docker-compose.yml not found."
[[ -f package-lock.json ]] || die "package-lock.json not found — 'npm ci' in the Dockerfile requires it."

SSH_OPTS=(-p "$SSH_PORT")
[[ -n "$SSH_KEY" ]] && SSH_OPTS+=(-i "$SSH_KEY")
REMOTE="${REMOTE_USER}@${REMOTE_HOST}"

# --- 1. Local build check --------------------------------------------------
if [[ -z "$SKIP_LOCAL_BUILD" ]]; then
  if command -v npm >/dev/null 2>&1; then
    info "Local build check (npm run build)..."
    npm run build >/dev/null
    info "Local build OK"
  else
    echo "WARNING: npm not found locally — skipping local build check" >&2
  fi
else
  info "Skipping local build check (SKIP_LOCAL_BUILD=1)"
fi

# --- 2. Prepare remote directory -------------------------------------------
info "Preparing ${REMOTE_DIR} on ${REMOTE_HOST}..."
ssh "${SSH_OPTS[@]}" "$REMOTE" bash -s "$REMOTE_DIR" "$REMOTE_USER" <<'EOF'
  set -euo pipefail
  DIR="$1"; OWNER="$2"
  mkdir -p "$DIR" 2>/dev/null || sudo -n mkdir -p "$DIR" || sudo mkdir -p "$DIR"
  if [[ ! -w "$DIR" ]]; then
    sudo -n chown "$OWNER:$OWNER" "$DIR" 2>/dev/null || sudo chown "$OWNER:$OWNER" "$DIR"
  fi
EOF

# --- 3. Stream source to remote --------------------------------------------
info "Syncing project files to ${REMOTE}:${REMOTE_DIR} ..."
# Clear the target first so stale files don't linger after local deletions.
ssh "${SSH_OPTS[@]}" "$REMOTE" bash -s "$REMOTE_DIR" <<'EOF'
  set -euo pipefail
  DIR="$1"
  [[ -n "$DIR" && "$DIR" != "/" ]] || { echo "Refusing to wipe '$DIR'" >&2; exit 1; }
  find "$DIR" -mindepth 1 -delete
EOF

tar \
  --exclude='./.git' \
  --exclude='./node_modules' \
  --exclude='./dist' \
  --exclude='./.astro' \
  --exclude='./.env' \
  --exclude='./.env.deploy' \
  --exclude='./.env.*' \
  -czf - . | ssh "${SSH_OPTS[@]}" "$REMOTE" "tar -xzf - -C '${REMOTE_DIR}'"

# --- 4. Rebuild and (re)start the container --------------------------------
info "Building and starting container on remote (docker compose up -d --build)..."
ssh "${SSH_OPTS[@]}" "$REMOTE" bash -s "$REMOTE_DIR" <<'EOF'
  set -euo pipefail
  cd "$1"
  if ! docker network inspect proxy-tier >/dev/null 2>&1; then
    echo "WARNING: docker network 'proxy-tier' does not exist on this host." >&2
    echo "         Create it with: docker network create proxy-tier" >&2
    exit 1
  fi
  docker compose up -d --build
  docker compose ps
EOF

info "Done. Site container 'stl-pothole-site' is up on the proxy-tier network."
info "Point your external Caddy vhost at it with:  reverse_proxy stl-pothole-site:80"
