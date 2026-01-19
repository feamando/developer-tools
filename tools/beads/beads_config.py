#!/usr/bin/env python3
"""
Beads Configuration Management for PM-OS.

Handles:
- Project-level beads configuration
- Integration settings
- Path resolution

Author: PM-OS Team
Version: 1.0.0
"""

import os
import json
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional


def get_beads_config(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """
    Get beads configuration for a project.

    Args:
        project_root: Project root path. If None, auto-detected.

    Returns:
        Configuration dict with defaults applied
    """
    if project_root is None:
        project_root = _find_project_root()

    beads_dir = project_root / ".beads"
    config_path = beads_dir / "config.yaml"

    # Default configuration
    config = {
        "project_root": str(project_root),
        "beads_dir": str(beads_dir),
        "initialized": beads_dir.exists(),
        "integrations": {
            "confucius": True,
            "fpf": True,
            "ralph": True,
        },
        "defaults": {
            "priority": 1,
            "issue_type": "task",
        }
    }

    # Load project-specific config if exists
    if config_path.exists():
        try:
            import yaml
            with open(config_path, 'r') as f:
                project_config = yaml.safe_load(f) or {}
                config.update(project_config)
        except ImportError:
            # Try JSON fallback
            json_path = beads_dir / "config.json"
            if json_path.exists():
                with open(json_path, 'r') as f:
                    project_config = json.load(f)
                    config.update(project_config)

    return config


def init_beads_project(
    project_root: Optional[Path] = None,
    mode: str = "standard"
) -> Dict[str, Any]:
    """
    Initialize beads in a project.

    Args:
        project_root: Where to initialize. If None, uses current directory.
        mode: One of "standard", "contributor", "team"

    Returns:
        Result dict with success status
    """
    if project_root is None:
        project_root = Path.cwd()
    else:
        project_root = Path(project_root)

    # Check if bd CLI is available
    if not is_bd_installed():
        return {
            "success": False,
            "error": "bd CLI not installed. Run: npm install -g beads-cli"
        }

    # Run bd init
    args = ["bd", "init"]
    if mode == "contributor":
        args.append("--contributor")
    elif mode == "team":
        args.append("--team")

    try:
        result = subprocess.run(
            args,
            cwd=str(project_root),
            capture_output=True,
            text=True,
            timeout=30
        )

        success = result.returncode == 0

        # Create PM-OS integration config
        if success:
            _write_integration_config(project_root)

        return {
            "success": success,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "beads_dir": str(project_root / ".beads")
        }

    except subprocess.TimeoutExpired:
        return {"success": False, "error": "bd init timed out"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def is_bd_installed() -> bool:
    """Check if bd CLI is installed and accessible."""
    try:
        result = subprocess.run(
            ["bd", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except Exception:
        return False


def get_bd_version() -> Optional[str]:
    """Get bd CLI version string."""
    try:
        result = subprocess.run(
            ["bd", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return None


def _find_project_root() -> Path:
    """Find project root by looking for .beads or .git."""
    current = Path.cwd()
    while current != current.parent:
        if (current / ".beads").exists():
            return current
        if (current / ".git").exists():
            return current
        current = current.parent
    return Path.cwd()


def _write_integration_config(project_root: Path) -> None:
    """Write PM-OS integration config to .beads/."""
    config_path = project_root / ".beads" / "pm-os-config.json"
    config = {
        "version": "1.0.0",
        "integrations": {
            "confucius": {"enabled": True, "auto_log": True},
            "fpf": {"enabled": True, "auto_trigger_epics": True},
            "ralph": {"enabled": True, "sync_tasks": True},
        },
        "created_at": __import__("datetime").datetime.now().isoformat()
    }

    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(json.dumps(config, indent=2))
    except Exception:
        pass  # Non-critical


def check_preflight() -> Dict[str, Any]:
    """
    Run preflight checks for beads integration.

    Returns:
        Dict with check results
    """
    checks = {
        "bd_installed": is_bd_installed(),
        "bd_version": get_bd_version(),
        "project_initialized": False,
        "issues": []
    }

    # Check if current project has beads
    project_root = _find_project_root()
    beads_dir = project_root / ".beads"
    checks["project_initialized"] = beads_dir.exists()

    if not checks["bd_installed"]:
        checks["issues"].append("bd CLI not installed")
    if not checks["project_initialized"]:
        checks["issues"].append("Beads not initialized in project")

    checks["success"] = len(checks["issues"]) == 0
    return checks


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "check":
        result = check_preflight()
        print(json.dumps(result, indent=2))
    else:
        config = get_beads_config()
        print(json.dumps(config, indent=2))
