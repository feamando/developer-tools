#!/usr/bin/env python3
"""
PM-OS Developer Path Resolver

Simplified path resolution for the developer toolkit.
Supports three modes: developer, standalone, pm-os.

Usage:
    from core.path_resolver import get_developer_root, get_data_path

    root = get_developer_root()
    data = get_data_path()

Author: PM-OS Team
Version: 3.0.0-dev
"""

import os
import sys
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Optional YAML import
try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False


class PathResolutionError(Exception):
    """Raised when paths cannot be resolved."""
    pass


@dataclass
class ResolvedPaths:
    """Container for resolved paths."""
    root: Path
    data: Path
    sessions: Path
    ralph: Path
    reasoning: Path
    mode: str

    def __repr__(self) -> str:
        return (
            f"ResolvedPaths(\n"
            f"  root={self.root}\n"
            f"  data={self.data}\n"
            f"  mode='{self.mode}'\n"
            f")"
        )


class PathResolver:
    """
    Developer toolkit path resolver.

    Supports three modes:
    - developer: Running from /pm-os/developer/
    - standalone: Extracted to another project
    - pm-os: Running within full PM-OS structure
    """

    DEVELOPER_MARKER = ".pm-os-developer"
    STANDALONE_MARKER = ".pm-os-standalone"
    PMOS_ROOT_MARKER = ".pm-os-root"

    ENV_MODE = "PM_OS_MODE"
    ENV_DEVELOPER_ROOT = "PM_OS_DEVELOPER_ROOT"
    ENV_DATA_DIR = "PM_OS_DATA_DIR"

    def __init__(self, start_path: Optional[Path] = None):
        self.start_path = Path(start_path) if start_path else Path.cwd()
        self._resolved: Optional[ResolvedPaths] = None
        self._resolve()

    def _resolve(self) -> None:
        """Resolve paths based on environment."""
        mode = self._detect_mode()
        root = self._find_root(mode)
        data = self._get_data_path(root, mode)

        self._resolved = ResolvedPaths(
            root=root,
            data=data,
            sessions=data / "sessions",
            ralph=data / "ralph",
            reasoning=data / "reasoning",
            mode=mode
        )

    def _detect_mode(self) -> str:
        """Detect which mode we're running in."""
        # Check explicit environment variable
        mode = os.getenv(self.ENV_MODE, "").lower()
        if mode in ["developer", "standalone", "pm-os"]:
            return mode

        # Check for developer marker
        if self._find_marker(self.DEVELOPER_MARKER):
            return "developer"

        # Check for standalone marker
        if self._find_marker(self.STANDALONE_MARKER):
            return "standalone"

        # Check for PM-OS root marker
        if self._find_marker(self.PMOS_ROOT_MARKER):
            return "pm-os"

        # Default to developer
        return "developer"

    def _find_marker(self, marker_name: str) -> Optional[Path]:
        """Walk up directory tree looking for marker file."""
        current = self.start_path.resolve()

        # First check if we're inside tools/
        if current.name == "tools" or "tools" in str(current):
            # Walk up to find developer root
            test_path = current
            while test_path != test_path.parent:
                if (test_path / marker_name).exists():
                    return test_path
                test_path = test_path.parent

        # Standard walk-up
        while current != current.parent:
            marker = current / marker_name
            if marker.exists():
                return current
            current = current.parent

        return None

    def _find_root(self, mode: str) -> Path:
        """Find root directory based on mode."""
        # Check environment variable first
        if os.getenv(self.ENV_DEVELOPER_ROOT):
            return Path(os.getenv(self.ENV_DEVELOPER_ROOT))

        # Mode-specific resolution
        if mode == "developer":
            marker_path = self._find_marker(self.DEVELOPER_MARKER)
            if marker_path:
                return marker_path
            # Fallback: assume script is in tools/core/
            return Path(__file__).parent.parent.parent

        elif mode == "standalone":
            marker_path = self._find_marker(self.STANDALONE_MARKER)
            if marker_path:
                return marker_path
            return Path.cwd()

        elif mode == "pm-os":
            marker_path = self._find_marker(self.PMOS_ROOT_MARKER)
            if marker_path:
                return marker_path / "developer"
            return Path.cwd()

        return Path.cwd()

    def _get_data_path(self, root: Path, mode: str) -> Path:
        """Get data directory path."""
        # Check environment variable
        if os.getenv(self.ENV_DATA_DIR):
            return Path(os.getenv(self.ENV_DATA_DIR))

        # Default: data/ under root
        return root / "data"

    @property
    def root(self) -> Path:
        return self._resolved.root

    @property
    def data(self) -> Path:
        return self._resolved.data

    @property
    def sessions(self) -> Path:
        return self._resolved.sessions

    @property
    def ralph(self) -> Path:
        return self._resolved.ralph

    @property
    def reasoning(self) -> Path:
        return self._resolved.reasoning

    @property
    def mode(self) -> str:
        return self._resolved.mode

    @property
    def tools(self) -> Path:
        return self.root / "tools"

    @property
    def config_path(self) -> Path:
        return self.root / "config.yaml"

    @property
    def env_path(self) -> Path:
        return self.root / ".env"


# Singleton instance
_resolver: Optional[PathResolver] = None


def get_paths(start_path: Optional[Path] = None, force_reload: bool = False) -> PathResolver:
    """Get the path resolver singleton."""
    global _resolver
    if _resolver is None or force_reload:
        _resolver = PathResolver(start_path)
    return _resolver


def reset_paths() -> None:
    """Reset the path resolver singleton."""
    global _resolver
    _resolver = None


# Convenience functions
def get_developer_root() -> Path:
    """Get developer toolkit root path."""
    return get_paths().root


def get_data_path() -> Path:
    """Get data directory path."""
    return get_paths().data


def get_sessions_path() -> Path:
    """Get sessions directory path."""
    return get_paths().sessions


def get_ralph_path() -> Path:
    """Get Ralph data directory path."""
    return get_paths().ralph


def get_reasoning_path() -> Path:
    """Get reasoning/FPF directory path."""
    return get_paths().reasoning


def detect_environment() -> str:
    """Detect which environment mode we're in."""
    return get_paths().mode


# CLI interface
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="PM-OS Developer Path Resolver")
    parser.add_argument("--root", action="store_true", help="Print root path")
    parser.add_argument("--data", action="store_true", help="Print data path")
    parser.add_argument("--mode", action="store_true", help="Print detected mode")
    parser.add_argument("--info", action="store_true", help="Print full path info")

    args = parser.parse_args()

    try:
        paths = get_paths()

        if args.root:
            print(paths.root)
        elif args.data:
            print(paths.data)
        elif args.mode:
            print(paths.mode)
        elif args.info:
            print(f"Root:      {paths.root}")
            print(f"Data:      {paths.data}")
            print(f"Sessions:  {paths.sessions}")
            print(f"Ralph:     {paths.ralph}")
            print(f"Reasoning: {paths.reasoning}")
            print(f"Mode:      {paths.mode}")
        else:
            print(paths)

    except PathResolutionError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
