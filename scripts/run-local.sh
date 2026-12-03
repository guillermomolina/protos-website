#!/bin/sh
# Run the Protos-native website locally (development only).
#
# Requires: `make prepare` (prepared data).
# PROTOS selects the Protos executable (default: `protos` on PATH).
# The application listens on the prepared loopback address; only the
# RootActor receives the granted authorities, and filesystem access is
# confined to the prepared data directory.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PROTOS=${PROTOS:-protos}
DATA_DIR=${DATA_DIR:-"$ROOT/.prepared/data"}

if [ ! -f "$DATA_DIR/inventory.json" ]; then
    echo "prepared data missing at $DATA_DIR: run make prepare" >&2
    exit 1
fi

cd "$ROOT"
exec "$PROTOS" run \
    --allow-network \
    --allow-resolver \
    --allow-timing \
    --allow-clock \
    --allow-filesystem="$DATA_DIR" \
    --service=service Main "$@"
