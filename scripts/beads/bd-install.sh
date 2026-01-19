#!/bin/bash
# bd-install.sh - Install Beads CLI and configure PM-OS integration
#
# Usage:
#   ./bd-install.sh              # Auto-detect package manager
#   ./bd-install.sh npm          # Force npm
#   ./bd-install.sh brew         # Force Homebrew
#   ./bd-install.sh go           # Force Go
#
# Author: PM-OS Team
# Version: 1.0.0

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}PM-OS Beads Installation${NC}"
echo "========================"
echo ""

# Check if bd is already installed
check_bd_installed() {
    if command -v bd &> /dev/null; then
        local version=$(bd --version 2>/dev/null || echo "unknown")
        echo -e "${GREEN}bd already installed:${NC} $version"
        return 0
    fi
    return 1
}

# Install via npm
install_npm() {
    echo "Installing via npm..."
    if npm install -g beads-cli; then
        echo -e "${GREEN}Installed via npm${NC}"
        return 0
    fi
    return 1
}

# Install via Homebrew
install_brew() {
    echo "Installing via Homebrew..."
    # Note: This assumes the tap exists
    if brew tap steveyegge/beads 2>/dev/null && brew install bd; then
        echo -e "${GREEN}Installed via Homebrew${NC}"
        return 0
    elif brew install beads 2>/dev/null; then
        echo -e "${GREEN}Installed via Homebrew${NC}"
        return 0
    fi
    return 1
}

# Install via Go
install_go() {
    echo "Installing via Go..."
    if go install github.com/steveyegge/beads/cmd/bd@latest; then
        echo -e "${GREEN}Installed via Go${NC}"
        return 0
    fi
    return 1
}

# Auto-detect and install
auto_install() {
    # Try npm first (most common)
    if command -v npm &> /dev/null; then
        if install_npm; then return 0; fi
    fi

    # Try Homebrew (macOS)
    if command -v brew &> /dev/null; then
        if install_brew; then return 0; fi
    fi

    # Try Go
    if command -v go &> /dev/null; then
        if install_go; then return 0; fi
    fi

    return 1
}

# Verify installation
verify_installation() {
    if command -v bd &> /dev/null; then
        local version=$(bd --version 2>/dev/null || echo "unknown")
        echo ""
        echo -e "${GREEN}Installation successful!${NC}"
        echo "bd version: $version"
        echo ""
        return 0
    else
        echo ""
        echo -e "${RED}Installation verification failed${NC}"
        echo "bd command not found in PATH"
        echo ""
        echo "Try adding to your PATH or restarting your shell"
        return 1
    fi
}

# Print next steps
print_next_steps() {
    echo "Next steps:"
    echo "  1. Navigate to your project root"
    echo "  2. Run: bd init"
    echo "  3. (Optional) Run: bd setup claude"
    echo ""
    echo "Or use PM-OS wrappers:"
    echo "  /bd-create \"My first task\""
    echo "  /bd-ready"
    echo ""
}

# Main
main() {
    local method="${1:-auto}"

    # Already installed?
    if check_bd_installed; then
        print_next_steps
        exit 0
    fi

    # Install based on method
    case "$method" in
        npm)
            if ! command -v npm &> /dev/null; then
                echo -e "${RED}Error: npm not found${NC}"
                exit 1
            fi
            install_npm || exit 1
            ;;
        brew)
            if ! command -v brew &> /dev/null; then
                echo -e "${RED}Error: Homebrew not found${NC}"
                exit 1
            fi
            install_brew || exit 1
            ;;
        go)
            if ! command -v go &> /dev/null; then
                echo -e "${RED}Error: Go not found${NC}"
                exit 1
            fi
            install_go || exit 1
            ;;
        auto|*)
            if ! auto_install; then
                echo -e "${RED}Error: No supported package manager found${NC}"
                echo ""
                echo "Please install bd manually from:"
                echo "  https://github.com/steveyegge/beads"
                echo ""
                echo "Or install one of: npm, brew, go"
                exit 1
            fi
            ;;
    esac

    verify_installation || exit 1
    print_next_steps
}

main "$@"
