#!/bin/bash
# PM-OS Developer First-Time Setup
# Usage: ./scripts/setup.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEVELOPER_ROOT="$(dirname "$SCRIPT_DIR")"

echo "PM-OS Developer Setup"
echo "====================="

# Create config from example
if [ ! -f "$DEVELOPER_ROOT/config.yaml" ]; then
    cp "$DEVELOPER_ROOT/config.yaml.example" "$DEVELOPER_ROOT/config.yaml"
    echo "Created config.yaml"
fi

if [ ! -f "$DEVELOPER_ROOT/.env" ]; then
    cp "$DEVELOPER_ROOT/.env.example" "$DEVELOPER_ROOT/.env"
    echo "Created .env"
fi

# Create data directories
mkdir -p "$DEVELOPER_ROOT/data/sessions/active"
mkdir -p "$DEVELOPER_ROOT/data/sessions/archive"
mkdir -p "$DEVELOPER_ROOT/data/ralph"
mkdir -p "$DEVELOPER_ROOT/data/reasoning/evidence"
mkdir -p "$DEVELOPER_ROOT/data/confucius"
echo "Created data directories"

# Create marker file
touch "$DEVELOPER_ROOT/.pm-os-developer"
echo "Created marker file"

# Install Python dependencies
echo ""
echo "Installing Python dependencies..."
pip3 install -r "$DEVELOPER_ROOT/requirements.txt" --quiet

# Check for bd CLI (Beads issue tracker)
echo ""
if command -v bd &> /dev/null; then
    echo "Beads CLI found: $(bd --version 2>/dev/null || echo 'installed')"
else
    echo "Note: Beads CLI (bd) not installed"
    echo "  To install: ./scripts/beads/bd-install.sh"
    echo "  Or: npm install -g beads-cli"
fi

echo ""
echo "Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Edit config.yaml with your settings"
echo "  2. Add API keys to .env (optional)"
echo "  3. Install Beads: ./scripts/beads/bd-install.sh (optional)"
echo "  4. Run: source scripts/boot.sh"
echo ""
