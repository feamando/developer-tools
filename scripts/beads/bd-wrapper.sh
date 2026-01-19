#!/bin/bash
# bd-wrapper.sh - PM-OS Beads wrapper
#
# Ensures correct working directory and Python environment for
# the PM-OS beads integration layer.
#
# Usage:
#   bd-wrapper.sh create "Title" --type epic
#   bd-wrapper.sh ready
#   bd-wrapper.sh close bd-a1b2 --rationale "Done"
#
# This script:
#   1. Finds the project root (.beads or .git)
#   2. Sets up Python path for PM-OS tools
#   3. Invokes the Python wrapper with full integrations
#
# Author: PM-OS Team
# Version: 1.0.0

set -e

# Find project root by walking up to .beads or .git
find_project_root() {
    local dir="$PWD"
    while [[ "$dir" != "/" ]]; do
        if [[ -d "$dir/.beads" ]]; then
            echo "$dir"
            return 0
        fi
        if [[ -d "$dir/.git" ]]; then
            echo "$dir"
            return 0
        fi
        dir="$(dirname "$dir")"
    done
    echo "$PWD"
}

# Find PM-OS tools directory
find_tools_dir() {
    # Check environment variables first
    if [[ -n "$PM_OS_DEVELOPER_ROOT" ]]; then
        echo "$PM_OS_DEVELOPER_ROOT/tools"
        return 0
    fi

    if [[ -n "$PM_OS_COMMON" ]]; then
        echo "$PM_OS_COMMON/tools"
        return 0
    fi

    # Try relative to this script
    local script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    local tools_dir="$(dirname "$script_dir")/tools"

    if [[ -d "$tools_dir/beads" ]]; then
        echo "$tools_dir"
        return 0
    fi

    # Try common PM-OS locations
    local pm_os_locations=(
        "$HOME/pm-os/developer/tools"
        "$HOME/pm-os/common/tools"
        "/opt/pm-os/developer/tools"
        "/opt/pm-os/common/tools"
    )

    for loc in "${pm_os_locations[@]}"; do
        if [[ -d "$loc/beads" ]]; then
            echo "$loc"
            return 0
        fi
    done

    # Fallback to script location
    echo "$tools_dir"
}

# Main
PROJECT_ROOT=$(find_project_root)
TOOLS_DIR=$(find_tools_dir)

# Verify beads wrapper exists
WRAPPER_SCRIPT="$TOOLS_DIR/beads/beads_wrapper.py"
if [[ ! -f "$WRAPPER_SCRIPT" ]]; then
    echo "Error: Beads wrapper not found at $WRAPPER_SCRIPT"
    echo ""
    echo "Please ensure PM-OS is properly installed."
    echo "Expected location: $TOOLS_DIR/beads/"
    exit 1
fi

# Set PYTHONPATH
export PYTHONPATH="$TOOLS_DIR:$PYTHONPATH"

# Change to project root and run wrapper
cd "$PROJECT_ROOT"
exec python3 "$WRAPPER_SCRIPT" "$@"
