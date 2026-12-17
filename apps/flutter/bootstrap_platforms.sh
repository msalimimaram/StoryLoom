#!/usr/bin/env bash
set -euo pipefail

if ! command -v flutter >/dev/null 2>&1; then
  echo "Flutter SDK is required (3.24 or newer)." >&2
  exit 1
fi

cd "$(dirname "$0")"
flutter create . --platforms=android,ios,windows,macos,linux
flutter pub get
