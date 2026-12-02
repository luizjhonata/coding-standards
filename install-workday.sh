#!/bin/sh
# install-workday.sh — Install the `eod` / `sod` Claude workday commands.
#
# Installs:
#   ~/.local/bin/workday.py            the snapshot/restore script
#   ~/.local/bin/eod, ~/.local/bin/sod symlinks to workday.py
#   ~/.local/bin/claude-sessions.py    only when missing (shared with `cs`)
#
# Usage:
#   ./install-workday.sh [--force]
#   curl -fsSL <raw>/install-workday.sh | sh
#   curl -fsSL <raw>/install-workday.sh | sh -s -- --force
#
# Requires: WSL with Windows Terminal (wt.exe), python3 (3.8+) and the `claude` CLI in PATH.

set -e

REPO="luizjhonata/coding-standards"
BRANCH="main"
BASE_URL="https://raw.githubusercontent.com/${REPO}/${BRANCH}"

BIN_DIR="$HOME/.local/bin"
SCRIPT_DEST="$BIN_DIR/workday.py"
PICKER_DEST="$BIN_DIR/claude-sessions.py"

FORCE=""
if [ "${1:-}" = "--force" ]; then
  FORCE="yes"
fi

echo "Installing the eod/sod Claude workday commands..."
echo ""

# 1. Check prerequisites.
if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required but was not found in PATH." >&2
  exit 1
fi
echo "  python3 found: $(python3 -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])')"

if ! command -v claude >/dev/null 2>&1; then
  echo "  Warning: 'claude' CLI not found in PATH — sod needs it to resume sessions." >&2
fi
if [ -z "${WSL_DISTRO_NAME:-}" ] || ! command -v wt.exe >/dev/null 2>&1; then
  echo "  Warning: WSL with Windows Terminal (wt.exe) not detected — sod only opens tabs there." >&2
fi

mkdir -p "$BIN_DIR"

# 2. Install claude-sessions.py when missing; it is shared with `cs`, so never overwrite it.
if [ -f "$PICKER_DEST" ]; then
  echo "  Kept existing: $PICKER_DEST"
elif curl -fsSL -o "$PICKER_DEST" "${BASE_URL}/cli/cs/claude-sessions.py"; then
  chmod +x "$PICKER_DEST"
  echo "  Installed: $PICKER_DEST"
else
  echo "Error: failed to download claude-sessions.py" >&2
  exit 1
fi

# 3. Install workday.py.
install_script="yes"
if [ -f "$SCRIPT_DEST" ] && [ "$FORCE" != "yes" ]; then
  printf "  %s already exists. Overwrite? [y/N] " "$SCRIPT_DEST"
  read -r answer </dev/tty
  case "$answer" in
    y|Y) ;;
    *)   install_script="no" ;;
  esac
fi
if [ "$install_script" = "yes" ]; then
  if curl -fsSL -o "$SCRIPT_DEST" "${BASE_URL}/cli/workday/workday.py"; then
    chmod +x "$SCRIPT_DEST"
    echo "  Installed: $SCRIPT_DEST"
  else
    echo "Error: failed to download workday.py" >&2
    exit 1
  fi
else
  echo "  Skipped: $SCRIPT_DEST"
fi

# 4. Create the eod and sod symlinks (workday.py picks its mode from the name it is run as).
for command_name in eod sod; do
  ln -sfn workday.py "$BIN_DIR/$command_name"
  echo "  Linked: $BIN_DIR/$command_name -> workday.py"
done

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "  Warning: $BIN_DIR is not in PATH — add it to your shell rc file." >&2 ;;
esac

echo ""
echo "Done. Run \`eod\` at the end of the day and \`sod\` to reopen your sessions."
