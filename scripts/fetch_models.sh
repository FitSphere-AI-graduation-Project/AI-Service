#!/usr/bin/env bash
# fetch_models.sh — download the MediaPipe Pose Landmarker (lite) model and the
# wasm fileset into frontend/public/models/. They are git-ignored on purpose.
#
# Usage:  bash scripts/fetch_models.sh
# Idempotent: skips files that already exist with the right checksum.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/frontend/public/models"
MODEL_URL="https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
MODEL_SHA256="59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a"
WASM_SRC="$ROOT/frontend/node_modules/@mediapipe/tasks-vision/wasm"

mkdir -p "$DEST"

sha_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | awk '{print $1}'
  else shasum -a 256 "$1" | awk '{print $1}'; fi
}

# --- wasm fileset (copied from the npm package, no network) ---
if [ ! -f "$WASM_SRC/vision_wasm_internal.wasm" ]; then
  echo "error: @mediapipe/tasks-vision not installed. Run: (cd frontend && npm install)" >&2
  exit 1
fi
for f in vision_wasm_internal.js vision_wasm_internal.wasm \
         vision_wasm_nosimd_internal.js vision_wasm_nosimd_internal.wasm; do
  if [ ! -f "$DEST/$f" ] || [ "$(sha_of "$DEST/$f")" != "$(sha_of "$WASM_SRC/$f")" ]; then
    cp "$WASM_SRC/$f" "$DEST/$f"
    echo "wasm  $f"
  fi
done

# --- the .task model ---
MODEL="$DEST/pose_landmarker_lite.task"
if [ -f "$MODEL" ] && [ "$(sha_of "$MODEL")" = "$MODEL_SHA256" ]; then
  echo "model already present and valid"
else
  echo "downloading pose_landmarker_lite.task ..."
  curl -fsSL --retry 3 -o "$MODEL.part" "$MODEL_URL"
  got="$(sha_of "$MODEL.part")"
  if [ "$got" != "$MODEL_SHA256" ]; then
    rm -f "$MODEL.part"
    echo "error: checksum mismatch (got $got, want $MODEL_SHA256)" >&2
    exit 1
  fi
  mv "$MODEL.part" "$MODEL"
  echo "model ok ($MODEL_SHA256)"
fi

echo "done -> $DEST"
