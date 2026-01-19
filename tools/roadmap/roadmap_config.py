#!/usr/bin/env python3
"""
Roadmap Inbox Configuration for PM-OS.

Handles:
- Project-level roadmap configuration
- Path resolution
- Default settings

Author: PM-OS Team
Version: 1.0.0
"""

import os
import json
from pathlib import Path
from typing import Dict, Any, Optional


def get_roadmap_config(project: str = "pm-os") -> Dict[str, Any]:
    """
    Get roadmap configuration for a project.

    Args:
        project: Project name (e.g., "pm-os")

    Returns:
        Configuration dict with defaults applied
    """
    # Resolve paths
    developer_root = _find_developer_root()
    common_root = _find_common_root()
    data_dir = common_root / "data" / "roadmap"

    # Default configuration
    config = {
        "project": project,
        "developer_root": str(developer_root),
        "common_root": str(common_root),
        "data_dir": str(data_dir),
        "temp_inbox_file": str(data_dir / "tmp-roadmap-inbox.md"),
        "project_inbox_file": str(data_dir / f"{project}-roadmap-inbox.md"),
        "state_file": str(data_dir / "roadmap_state.json"),
        "enabled": True,
        "default_llm": "gemini",  # or "claude"
        "slack": {
            "post_channel": "C0A6ZAS1MSQ",  # #ngo-slack-private
            "monitored_channels": [
                "C0A6ZAS1MSQ",  # #ngo-slack-private
                "C0A7FGYKZPX",
            ],
            "auto_reply": True,
        },
        "integrations": {
            "beads": True,
            "confucius": True,
        },
        "auto_capture_on_boot": True,
    }

    # Try to load project-specific config from config.yaml
    try:
        config_path = common_root / "config.yaml"
        if config_path.exists():
            import yaml
            with open(config_path, 'r') as f:
                yaml_config = yaml.safe_load(f) or {}
                if "roadmap" in yaml_config:
                    _deep_update(config, yaml_config["roadmap"])
    except ImportError:
        pass  # yaml not available
    except Exception:
        pass

    return config


def get_data_dir() -> Path:
    """Get the roadmap data directory."""
    common_root = _find_common_root()
    data_dir = common_root / "data" / "roadmap"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_temp_inbox_path() -> Path:
    """Get path to temp inbox file."""
    return get_data_dir() / "tmp-roadmap-inbox.md"


def get_project_inbox_path(project: str = "pm-os") -> Path:
    """Get path to project inbox file."""
    return get_data_dir() / f"{project}-roadmap-inbox.md"


def get_state_path() -> Path:
    """Get path to state JSON file."""
    return get_data_dir() / "roadmap_state.json"


def _find_developer_root() -> Path:
    """Find developer root directory."""
    # Check environment variable first
    if "PM_OS_DEVELOPER_ROOT" in os.environ:
        return Path(os.environ["PM_OS_DEVELOPER_ROOT"])

    # Look for marker files
    current = Path(__file__).parent
    while current != current.parent:
        if (current / ".pm-os-developer").exists():
            return current
        if (current / "tools" / "beads").exists():
            return current
        current = current.parent

    # Fallback: relative to this file
    return Path(__file__).parent.parent.parent


def _find_common_root() -> Path:
    """Find common root directory."""
    # Check environment variable first
    if "PM_OS_COMMON" in os.environ:
        return Path(os.environ["PM_OS_COMMON"])

    # Try to find relative to developer
    developer_root = _find_developer_root()
    common_path = developer_root.parent / "common"
    if common_path.exists():
        return common_path

    # Fallback to sibling of developer
    return developer_root.parent / "common"


def _deep_update(base: Dict, updates: Dict) -> Dict:
    """Deep merge updates into base dict."""
    for key, value in updates.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_update(base[key], value)
        else:
            base[key] = value
    return base


def check_preflight() -> Dict[str, Any]:
    """
    Run preflight checks for roadmap inbox.

    Returns:
        Dict with check results
    """
    config = get_roadmap_config()
    data_dir = Path(config["data_dir"])

    checks = {
        "data_dir_exists": data_dir.exists(),
        "temp_inbox_exists": Path(config["temp_inbox_file"]).exists(),
        "state_file_exists": Path(config["state_file"]).exists(),
        "developer_root": config["developer_root"],
        "common_root": config["common_root"],
        "issues": []
    }

    if not checks["data_dir_exists"]:
        checks["issues"].append("Data directory not found")

    checks["success"] = len(checks["issues"]) == 0 or checks["data_dir_exists"]
    return checks


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "check":
        result = check_preflight()
        print(json.dumps(result, indent=2))
    else:
        config = get_roadmap_config()
        print(json.dumps(config, indent=2))
