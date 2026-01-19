#!/usr/bin/env python3
"""
PM-OS Developer Tool Registry

Defines developer tools with metadata for pre-flight verification.

Author: PM-OS Team
Version: 3.0.0-dev
"""

from typing import Dict, List, Any, Optional


TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {
    # ==========================================================================
    # CORE INFRASTRUCTURE
    # ==========================================================================
    "core": {
        "path_resolver": {
            "path": "core/path_resolver.py",
            "module": "core.path_resolver",
            "functions": ["get_developer_root", "get_data_path", "detect_environment"],
            "description": "Path resolution for developer environment",
        },
        "config_loader": {
            "path": "core/config_loader.py",
            "module": "core.config_loader",
            "functions": ["get_config", "get_user_name"],
            "description": "Configuration loading",
        },
    },
    # ==========================================================================
    # SESSION MANAGEMENT
    # ==========================================================================
    "session": {
        "session_manager": {
            "path": "session/session_manager.py",
            "module": "session.session_manager",
            "classes": ["SessionManager"],
            "functions": ["get_session_manager"],
            "description": "Persistent session context management",
        },
        "confucius_agent": {
            "path": "session/confucius_agent.py",
            "module": "session.confucius_agent",
            "classes": ["ConfuciusAgent"],
            "functions": ["get_confucius"],
            "description": "Lightweight note-taking agent",
        },
    },
    # ==========================================================================
    # RALPH WORKFLOW
    # ==========================================================================
    "ralph": {
        "ralph_manager": {
            "path": "ralph/ralph_manager.py",
            "module": "ralph.ralph_manager",
            "classes": ["RalphManager"],
            "functions": ["get_ralph_manager"],
            "description": "Multi-iteration feature development",
        },
    },
    # ==========================================================================
    # QUINT/FPF TOOLS
    # ==========================================================================
    "quint": {
        "evidence_decay_monitor": {
            "path": "quint/evidence_decay_monitor.py",
            "module": "quint.evidence_decay_monitor",
            "classes": ["EvidenceMonitor", "EvidenceItem"],
            "functions": ["get_evidence_monitor"],
            "description": "Evidence freshness tracking",
        },
    },
    # ==========================================================================
    # BEADS INTEGRATION
    # ==========================================================================
    "beads": {
        "beads_wrapper": {
            "path": "beads/beads_wrapper.py",
            "module": "beads.beads_wrapper",
            "classes": ["BeadsWrapper"],
            "functions": ["main"],
            "external_dependency": "bd",
            "description": "Beads issue tracker wrapper with PM-OS integration",
        },
        "beads_config": {
            "path": "beads/beads_config.py",
            "module": "beads.beads_config",
            "functions": ["get_beads_config", "init_beads_project", "is_bd_installed", "check_preflight"],
            "description": "Beads configuration management",
        },
    },
    # ==========================================================================
    # ROADMAP INBOX
    # ==========================================================================
    "roadmap": {
        "roadmap_inbox_manager": {
            "path": "roadmap/roadmap_inbox_manager.py",
            "module": "roadmap.roadmap_inbox_manager",
            "classes": ["RoadmapInboxManager", "TempInboxItem", "ParsedInboxItem"],
            "functions": ["main"],
            "description": "Roadmap inbox management with Slack integration",
        },
        "roadmap_config": {
            "path": "roadmap/roadmap_config.py",
            "module": "roadmap.roadmap_config",
            "functions": ["get_roadmap_config", "get_data_dir", "check_preflight"],
            "description": "Roadmap configuration and path resolution",
        },
        "roadmap_parser": {
            "path": "roadmap/roadmap_parser.py",
            "module": "roadmap.roadmap_parser",
            "classes": ["RoadmapParser"],
            "functions": ["main"],
            "description": "LLM-based parsing of roadmap items",
        },
        "roadmap_beads_sync": {
            "path": "roadmap/roadmap_beads_sync.py",
            "module": "roadmap.roadmap_beads_sync",
            "classes": ["RoadmapBeadsSync"],
            "functions": ["main"],
            "description": "Beads integration for roadmap items",
        },
    },
    # ==========================================================================
    # UTILITIES
    # ==========================================================================
    "util": {
        # Placeholder for utility tools
    },
}


CATEGORY_ORDER = ["core", "session", "ralph", "quint", "beads", "roadmap", "util"]


def get_tools_by_category(category: str) -> Dict[str, Any]:
    """Get all tools in a category."""
    return TOOL_REGISTRY.get(category, {})


def get_all_tools() -> Dict[str, Dict[str, Any]]:
    """Get all tools organized by category."""
    return TOOL_REGISTRY


def get_tool_count() -> int:
    """Get total count of tools."""
    count = 0
    for category, tools in TOOL_REGISTRY.items():
        count += len(tools)
    return count


def get_categories() -> List[str]:
    """Get list of categories in display order."""
    return [c for c in CATEGORY_ORDER if c in TOOL_REGISTRY]


def get_tool(category: str, tool_name: str) -> Optional[Dict[str, Any]]:
    """Get a specific tool's metadata."""
    return TOOL_REGISTRY.get(category, {}).get(tool_name)
