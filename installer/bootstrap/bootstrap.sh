#!/bin/bash
# Downloads the latest The Den from GitHub and installs it. Started by "The Den Installer.app".
# Reads its choices from environment variables (see installer/mac/install.sh) and DEN_PREFIX (where to install).
#   DEN_REPO   GitHub "owner/name"    (default Tusshar420/The-Den)
#   DEN_REF    branch or tag          (default main)
#   DEN_PREFIX install folder         (default ~/Applications/TheDen)
#   DEN_STATUS_FILE  progress lines go here
set -u
# The wizard hands over the sign-in details in a private file (so they never show in a process list).
if [ -n "${DEN_ANSWERS:-}" ] && [ -f "$DEN_ANSWERS" ]; then . "$DEN_ANSWERS"; rm -f "$DEN_ANSWERS"; fi
REPO="${DEN_REPO:-Tusshar420/The-Den}"
REF="${DEN_REF:-main}"
PREFIX="${DEN_PREFIX:-$HOME/Applications/TheDen}"
export DEN_INSTALL_YES=1
report() { [ -n "${DEN_STATUS_FILE:-}" ] && echo "$1" >> "$DEN_STATUS_FILE"; return 0; }
die() { echo "  The install stopped: $1"; report "ERROR: $1"; exit 1; }

WORK="$(mktemp -d "${TMPDIR:-/tmp}/theden.XXXXXX")" || die "I couldn't make a temporary folder."
trap 'rm -rf "$WORK"' EXIT

report "STEP 0/7: Downloading the latest The Den from GitHub"
echo "Downloading the latest The Den from GitHub ($REPO, $REF)..."
case "$REF" in v[0-9]*) URL="https://github.com/$REPO/archive/refs/tags/$REF.zip" ;; *) URL="https://github.com/$REPO/archive/refs/heads/$REF.zip" ;; esac
curl -fsSL --retry 3 --connect-timeout 20 -o "$WORK/den.zip" "$URL" \
    || die "I couldn't download The Den from GitHub. Please check your internet connection and try again."
unzip -q "$WORK/den.zip" -d "$WORK/src" || die "The download was damaged. Please try again."
SRC="$(find "$WORK/src" -mindepth 1 -maxdepth 1 -type d | head -1)"
[ -f "$SRC/main.py" ] || die "The download doesn't look like The Den."

# remove what a colleague doesn't need
if [ -f "$SRC/installer/bootstrap/prune.txt" ]; then
    while IFS= read -r line; do
        case "$line" in ''|\#*) continue ;; esac
        case "$line" in /*|*..*) continue ;; esac            # never leave the download folder
        rm -rf "${SRC:?}/${line%/}"
    done < "$SRC/installer/bootstrap/prune.txt"
fi
[ -f "$SRC/installer/mac/install.sh" ] || die "This download has no installer inside."
echo "Got version $(cat "$SRC/VERSION" 2>/dev/null)."
EXTRA=""; [ "${DEN_DRY_RUN:-}" = 1 ] && EXTRA="--dry-run"      # for testing: installs nothing outside the prefix
/bin/bash "$SRC/installer/mac/install.sh" --prefix "$PREFIX" --no-open $EXTRA
