#!/bin/bash
# PM-OS Developer Bootstrap
# Usage: source scripts/boot.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEVELOPER_ROOT="$(dirname "$SCRIPT_DIR")"

echo "PM-OS Developer Boot"
echo "===================="

# Create data directories if needed
mkdir -p "$DEVELOPER_ROOT/data/sessions/active"
mkdir -p "$DEVELOPER_ROOT/data/sessions/archive"
mkdir -p "$DEVELOPER_ROOT/data/ralph"
mkdir -p "$DEVELOPER_ROOT/data/reasoning/evidence"
mkdir -p "$DEVELOPER_ROOT/data/confucius"

# Set environment
export PM_OS_MODE=developer
export PM_OS_DEVELOPER_ROOT="$DEVELOPER_ROOT"

# Add tools to PYTHONPATH
export PYTHONPATH="$DEVELOPER_ROOT/tools:$PYTHONPATH"

# Load .env if exists
if [ -f "$DEVELOPER_ROOT/.env" ]; then
    set -a
    source "$DEVELOPER_ROOT/.env"
    set +a
    echo "Loaded .env"
fi

# Check for config
if [ ! -f "$DEVELOPER_ROOT/config.yaml" ]; then
    if [ -f "$DEVELOPER_ROOT/config.yaml.example" ]; then
        cp "$DEVELOPER_ROOT/config.yaml.example" "$DEVELOPER_ROOT/config.yaml"
        echo "Created config.yaml from example"
    fi
fi

# Run preflight (quick mode)
echo ""
echo "Running preflight checks..."
python3 "$DEVELOPER_ROOT/tools/preflight/preflight_runner.py" --quick 2>/dev/null || echo "Preflight check completed with warnings"

echo ""
echo "Developer environment ready"
echo "  Root: $DEVELOPER_ROOT"
echo "  Mode: $PM_OS_MODE"
echo ""
echo "Available tools:"
echo "  - Session Manager: python3 tools/session/session_manager.py --help"
echo "  - Confucius: python3 tools/session/confucius_agent.py --help"
echo "  - Ralph: python3 tools/ralph/ralph_manager.py --help"
echo "  - Preflight: python3 tools/preflight/preflight_runner.py --list"
