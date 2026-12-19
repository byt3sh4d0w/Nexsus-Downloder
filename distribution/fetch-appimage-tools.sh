#!/usr/bin/env bash
set -euo pipefail
dest=${1:?output directory required}
mkdir -p "$dest"
curl --fail --silent --show-error --location --retry 3 \
  https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage \
  --output "$dest/appimagetool"
curl --fail --silent --show-error --location --retry 3 \
  https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64 \
  --output "$dest/runtime-x86_64"
(
  cd "$dest"
  sha256sum --check <<'SHA256'
ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0  appimagetool
2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d  runtime-x86_64
SHA256
)
chmod 755 "$dest/appimagetool"
