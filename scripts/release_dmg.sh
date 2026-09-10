#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${APPLE_SIGNING_IDENTITY:?Set the persistent certificate identity}"
[[ "$APPLE_SIGNING_IDENTITY" != '-' ]] || { echo 'A certificate is required'; exit 1; }
version=$(python3 scripts/release.py check)
mkdir -p dist
stage=$(mktemp -d "${TMPDIR:-/tmp}/dayflow-package.XXXXXX")
trap 'rm -rf "$stage"' EXIT
app="$stage/Dayflow.app"
ditto build/Build/Products/Release/Dayflow.app "$app"
[[ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$app/Contents/Info.plist")" == "${version#v}" ]] || {
  echo 'Compiled app version does not match release metadata' >&2
  exit 1
}
xattr -cr "$app"
# Sign nested Mach-O files before their containing bundles.
while IFS= read -r -d '' binary; do
  if file -b "$binary" | grep -q 'Mach-O'; then
    codesign --force --timestamp=none --sign "$APPLE_SIGNING_IDENTITY" "$binary"
  fi
done < <(find "$app/Contents" -type f -print0)
while IFS= read -r -d '' bundle; do
  codesign --force --timestamp=none --sign "$APPLE_SIGNING_IDENTITY" "$bundle"
done < <(find "$app/Contents" -depth -type d \( -name '*.framework' -o -name '*.xpc' -o -name '*.app' -o -name '*.bundle' \) -print0)
codesign --force --timestamp=none --entitlements Dayflow/Dayflow/Dayflow.entitlements --sign "$APPLE_SIGNING_IDENTITY" "$app"
codesign --verify --deep --strict --verbose=2 "$app"
lipo "$app/Contents/MacOS/Dayflow" -verify_arch arm64
lipo "$app/Contents/Helpers/dayflow" -verify_arch arm64
ln -s /Applications "$stage/Applications"
dmg="dist/Dayflow-${version}-arm64.dmg"
hdiutil create -volname "Dayflow $version" -srcfolder "$stage" -ov -format UDZO "$dmg"
codesign --timestamp=none --sign "$APPLE_SIGNING_IDENTITY" "$dmg"
codesign --verify --strict "$dmg"
codesign -d --extract-certificates="$stage/app-cert" "$app"
codesign -d --extract-certificates="$stage/dmg-cert" "$dmg"
cmp "$stage/app-cert0" "$stage/dmg-cert0"
(cd dist && shasum -a 256 "$(basename "$dmg")" > "$(basename "$dmg").sha256")
echo "Created $dmg (self-signed; not notarized)"
