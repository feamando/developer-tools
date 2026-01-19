"""
Roadmap Inbox Module for PM-OS.

Provides roadmap inbox management with:
- Temp inbox capture from Slack
- LLM parsing and enrichment
- Beads integration
- Status lifecycle management

Usage:
    from roadmap import RoadmapInboxManager
    from roadmap import get_roadmap_config

    manager = RoadmapInboxManager()
    manager.capture_from_slack(mention_data)
"""

from roadmap.roadmap_config import (
    get_roadmap_config,
    get_data_dir,
    get_temp_inbox_path,
    get_project_inbox_path,
    get_state_path,
    check_preflight,
)

from roadmap.roadmap_inbox_manager import (
    RoadmapInboxManager,
    TempInboxItem,
    ParsedInboxItem,
)

from roadmap.roadmap_slack_integration import (
    RoadmapSlackIntegration,
)

from roadmap.roadmap_parser import (
    RoadmapParser,
)

from roadmap.roadmap_beads_sync import (
    RoadmapBeadsSync,
)

__all__ = [
    "RoadmapInboxManager",
    "TempInboxItem",
    "ParsedInboxItem",
    "RoadmapSlackIntegration",
    "RoadmapParser",
    "RoadmapBeadsSync",
    "get_roadmap_config",
    "get_data_dir",
    "get_temp_inbox_path",
    "get_project_inbox_path",
    "get_state_path",
    "check_preflight",
]

__version__ = "1.0.0"
