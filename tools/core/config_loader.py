#!/usr/bin/env python3
"""
PM-OS Developer Configuration Loader

Simplified configuration loading for the developer toolkit.

Usage:
    from core.config_loader import get_config

    config = get_config()
    name = config.get("user.name")

Author: PM-OS Team
Version: 3.0.0-dev
"""

import os
import sys
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Optional imports with graceful degradation
try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False
    logger.warning("PyYAML not installed. Install with: pip install pyyaml")

try:
    from dotenv import load_dotenv
    DOTENV_AVAILABLE = True
except ImportError:
    DOTENV_AVAILABLE = False
    logger.warning("python-dotenv not installed. Install with: pip install python-dotenv")


class ConfigError(Exception):
    """Base exception for configuration errors."""
    pass


class ConfigMissingError(ConfigError):
    """Raised when a required configuration value is missing."""
    pass


@dataclass
class ConfigMetadata:
    """Metadata about the loaded configuration."""
    config_path: Optional[Path]
    env_path: Optional[Path]
    version: str
    mode: str
    loaded_at: datetime


class ConfigLoader:
    """
    Developer toolkit configuration loader.

    Loads config.yaml and .env from the developer root directory.
    """

    REQUIRED_FIELDS = ["version", "user.name"]

    OPTIONAL_DEFAULTS = {
        "features.fpf_enabled": True,
        "features.confucius_enabled": True,
        "features.ralph_enabled": True,
        "sessions.auto_save_interval": 30,
        "sessions.max_sessions": 50,
    }

    def __init__(self, root_path: Optional[Path] = None, auto_load: bool = True):
        self.root_path = root_path
        self.config: Dict[str, Any] = {}
        self.metadata: Optional[ConfigMetadata] = None
        self._env_loaded = False

        if auto_load:
            self._discover_and_load()

    def _discover_and_load(self) -> None:
        """Discover root path and load configuration."""
        if self.root_path is None:
            self.root_path = self._find_root()

        if self.root_path is None:
            logger.warning("Could not find developer root. Using defaults.")
            self.config = self._get_default_config()
            return

        self._load()

    def _find_root(self) -> Optional[Path]:
        """Find developer root directory."""
        # Check environment variable
        if os.getenv("PM_OS_DEVELOPER_ROOT"):
            return Path(os.getenv("PM_OS_DEVELOPER_ROOT"))

        # Walk up looking for marker
        current = Path.cwd()
        while current != current.parent:
            if (current / ".pm-os-developer").exists():
                return current
            if (current / ".pm-os-standalone").exists():
                return current
            current = current.parent

        # Check if script directory has marker
        script_dir = Path(__file__).parent.parent.parent
        if (script_dir / ".pm-os-developer").exists():
            return script_dir

        # Check cwd for config.yaml
        if (Path.cwd() / "config.yaml").exists():
            return Path.cwd()

        return None

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "version": "3.0.0-dev",
            "mode": "developer",
            "user": {"name": "Developer", "email": "dev@example.com"},
            "features": {
                "fpf_enabled": True,
                "confucius_enabled": True,
                "ralph_enabled": True,
            },
            "paths": {
                "data": "./data",
                "sessions": "./data/sessions",
                "ralph": "./data/ralph",
                "reasoning": "./data/reasoning",
            },
        }

    def _load(self) -> None:
        """Load configuration from files."""
        if not YAML_AVAILABLE:
            logger.warning("PyYAML not available, using defaults")
            self.config = self._get_default_config()
            return

        config_path = self.root_path / "config.yaml"
        env_path = self.root_path / ".env"

        # Load .env first
        if DOTENV_AVAILABLE and env_path.exists():
            load_dotenv(env_path)
            self._env_loaded = True

        # Load config.yaml
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    self.config = yaml.safe_load(f) or {}
            except yaml.YAMLError as e:
                logger.error(f"Invalid YAML: {e}")
                self.config = self._get_default_config()
        else:
            self.config = self._get_default_config()

        # Store metadata
        self.metadata = ConfigMetadata(
            config_path=config_path if config_path.exists() else None,
            env_path=env_path if env_path.exists() else None,
            version=self.config.get("version", "unknown"),
            mode=self.config.get("mode", "developer"),
            loaded_at=datetime.now()
        )

    def _get_nested(self, key: str) -> Any:
        """Get nested value using dot notation."""
        keys = key.split('.')
        value = self.config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return None

        return value

    def _set_nested(self, key: str, value: Any) -> None:
        """Set nested value using dot notation."""
        keys = key.split('.')
        target = self.config

        for k in keys[:-1]:
            if k not in target:
                target[k] = {}
            target = target[k]

        target[keys[-1]] = value

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        value = self._get_nested(key)
        if value is None:
            if key in self.OPTIONAL_DEFAULTS:
                return self.OPTIONAL_DEFAULTS[key]
            return default
        return value

    def get_bool(self, key: str, default: bool = False) -> bool:
        """Get configuration value as boolean."""
        value = self.get(key, default)
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ('true', 'yes', '1', 'on')
        return bool(value)

    def get_secret(self, key: str) -> Optional[str]:
        """Get secret from environment variable."""
        return os.getenv(key)

    def require(self, key: str, prompt_message: Optional[str] = None) -> Any:
        """Get required configuration value."""
        value = self._get_nested(key)
        if value is None:
            if prompt_message:
                try:
                    value = input(f"{prompt_message}: ").strip()
                    if value:
                        self._set_nested(key, value)
                        return value
                except EOFError:
                    pass
            raise ConfigMissingError(f"Required config missing: {key}")
        return value

    def require_secret(self, key: str, prompt_message: Optional[str] = None) -> str:
        """Get required secret from environment."""
        value = self.get_secret(key)
        if not value:
            if prompt_message:
                try:
                    import getpass
                    value = getpass.getpass(f"{prompt_message}: ")
                    if value:
                        os.environ[key] = value
                        return value
                except (EOFError, ImportError):
                    pass
            raise ConfigMissingError(f"Required secret missing: {key}")
        return value

    def __repr__(self) -> str:
        return f"ConfigLoader(root={self.root_path}, version={self.get('version', 'unknown')})"


# Singleton instance
_config: Optional[ConfigLoader] = None


def get_config(root_path: Optional[Path] = None, force_reload: bool = False) -> ConfigLoader:
    """Get the configuration singleton."""
    global _config
    if _config is None or force_reload:
        _config = ConfigLoader(root_path)
    return _config


def reset_config() -> None:
    """Reset the configuration singleton."""
    global _config
    _config = None


# Convenience functions
def get_user_name() -> str:
    """Get user's name from config."""
    return get_config().get("user.name", "Developer")


def get_user_email() -> str:
    """Get user's email from config."""
    return get_config().get("user.email", "dev@example.com")


def is_feature_enabled(feature: str) -> bool:
    """Check if a feature is enabled."""
    return get_config().get_bool(f"features.{feature}_enabled", True)


# CLI interface
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="PM-OS Developer Config Loader")
    parser.add_argument("--get", metavar="KEY", help="Get config value")
    parser.add_argument("--info", action="store_true", help="Show config info")
    parser.add_argument("--secret", metavar="KEY", help="Check if secret is set")

    args = parser.parse_args()

    try:
        config = get_config()

        if args.get:
            value = config.get(args.get)
            if value is not None:
                print(value)
            else:
                print(f"Key not found: {args.get}", file=sys.stderr)
                sys.exit(1)

        elif args.secret:
            value = config.get_secret(args.secret)
            if value:
                print(f"{args.secret} is set")
            else:
                print(f"{args.secret} is not set", file=sys.stderr)
                sys.exit(1)

        elif args.info:
            print(f"Config: {config}")
            if config.metadata:
                print(f"Config path: {config.metadata.config_path}")
                print(f"Env path: {config.metadata.env_path}")
                print(f"Version: {config.metadata.version}")
                print(f"Mode: {config.metadata.mode}")

        else:
            parser.print_help()

    except ConfigError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
