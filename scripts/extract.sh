#!/bin/bash
# Extract PM-OS Developer tools to a standalone project
# Usage: ./scripts/extract.sh /path/to/target

set -e

TARGET_DIR="${1:-.}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEVELOPER_ROOT="$(dirname "$SCRIPT_DIR")"

if [ "$TARGET_DIR" = "." ]; then
    echo "Usage: ./scripts/extract.sh /path/to/target"
    exit 1
fi

echo "Extracting PM-OS Developer tools to: $TARGET_DIR"

# Create target structure
mkdir -p "$TARGET_DIR/pm-os-dev"
mkdir -p "$TARGET_DIR/pm-os-dev/data"
mkdir -p "$TARGET_DIR/pm-os-dev/scripts"

# Copy tools (excluding __pycache__)
rsync -av --exclude='__pycache__' --exclude='*.pyc' \
    "$DEVELOPER_ROOT/tools/" "$TARGET_DIR/pm-os-dev/tools/"

# Copy configs
cp "$DEVELOPER_ROOT/requirements.txt" "$TARGET_DIR/pm-os-dev/"
cp "$DEVELOPER_ROOT/config.yaml.example" "$TARGET_DIR/pm-os-dev/"
cp "$DEVELOPER_ROOT/.env.example" "$TARGET_DIR/pm-os-dev/"

# Copy scripts
cp "$DEVELOPER_ROOT/scripts/boot.sh" "$TARGET_DIR/pm-os-dev/scripts/"
cp "$DEVELOPER_ROOT/scripts/setup.sh" "$TARGET_DIR/pm-os-dev/scripts/"

# Copy beads scripts if they exist
if [ -d "$DEVELOPER_ROOT/scripts/beads" ]; then
    mkdir -p "$TARGET_DIR/pm-os-dev/scripts/beads"
    cp -r "$DEVELOPER_ROOT/scripts/beads/"* "$TARGET_DIR/pm-os-dev/scripts/beads/"
fi

# Copy Claude commands if they exist
if [ -d "$DEVELOPER_ROOT/.claude/commands" ]; then
    mkdir -p "$TARGET_DIR/pm-os-dev/.claude/commands"
    cp -r "$DEVELOPER_ROOT/.claude/commands/"* "$TARGET_DIR/pm-os-dev/.claude/commands/"
fi

# Copy docs if they exist
if [ -d "$DEVELOPER_ROOT/docs" ]; then
    cp -r "$DEVELOPER_ROOT/docs" "$TARGET_DIR/pm-os-dev/"
fi

# Copy README
if [ -f "$DEVELOPER_ROOT/README.md" ]; then
    cp "$DEVELOPER_ROOT/README.md" "$TARGET_DIR/pm-os-dev/"
fi

# Create standalone marker
touch "$TARGET_DIR/pm-os-dev/.pm-os-standalone"

echo ""
echo "Extraction complete!"
echo ""
echo "To use in your project:"
echo "  cd $TARGET_DIR/pm-os-dev"
echo "  ./scripts/setup.sh"
echo "  source scripts/boot.sh"
