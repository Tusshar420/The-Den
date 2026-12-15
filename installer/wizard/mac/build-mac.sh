#!/bin/bash
# Builds dist/The-Den-Installer-<version>.dmg: a disk image holding "The Den Installer.app" (the setup wizard).
# Run on a Mac:  bash installer/wizard/mac/build-mac.sh
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
VERSION="$(tr -d '[:space:]' < "$ROOT/VERSION")"
OUT="$ROOT/dist"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$OUT"

APP="$STAGE/The Den Installer.app"
osacompile -o "$APP" "$HERE/TheDenInstaller.applescript"
cp "$ROOT/installer/bootstrap/bootstrap.sh" "$APP/Contents/Resources/bootstrap.sh"
chmod +x "$APP/Contents/Resources/bootstrap.sh"
/usr/libexec/PlistBuddy -c "Add :CFBundleName string 'The Den Installer'" "$APP/Contents/Info.plist" 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$APP/Contents/Info.plist" 2>/dev/null \
    || /usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string $VERSION" "$APP/Contents/Info.plist"
cat > "$STAGE/Read me first.txt" <<TXT
The Den $VERSION

1. Double-click "The Den Installer".
2. If your Mac says it can't be opened because it is from an unidentified developer:
   right-click (or Control-click) the installer, choose Open, then Open again. You only do this once.
3. Follow the steps. You will need the licence key you were given.

The installer needs Python 3.10 or newer (https://www.python.org/downloads/macos/). If it is missing, setup tells you.
TXT

DMG="$OUT/The-Den-Installer-$VERSION.dmg"
rm -f "$DMG"
hdiutil create -quiet -volname "The Den" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
echo "Built $DMG"
