#!/usr/bin/env python3
"""
Roadmap Inbox Manager for PM-OS.

Core manager for roadmap inbox operations:
- Capture items from Slack mentions to temp inbox
- Parse and enrich items with LLM
- Manage inbox item lifecycle (NEW -> TODO -> INPROGRESS -> DONE)
- Integration with Beads issue tracking

Usage:
    from roadmap.roadmap_inbox_manager import RoadmapInboxManager

    manager = RoadmapInboxManager()
    manager.capture_from_slack(mention_data)
    manager.get_temp_items(status="NEW")

CLI Usage:
    python3 roadmap_inbox_manager.py --capture
    python3 roadmap_inbox_manager.py --list
    python3 roadmap_inbox_manager.py --status

Author: PM-OS Team
Version: 1.0.0
"""

import os
import sys
import json
import hashlib
import argparse
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from roadmap.roadmap_config import (
    get_roadmap_config,
    get_data_dir,
    get_temp_inbox_path,
    get_project_inbox_path,
    get_state_path,
)


# ============================================================================
# DATA MODELS
# ============================================================================

@dataclass
class TempInboxItem:
    """Represents a temporary inbox item before parsing."""
    tmp_id: str
    raw_text: str
    source_channel: str
    source_thread_ts: str
    source_user: str
    classification: str  # pmos_feature, pmos_bug
    status: str  # NEW, PARSED, DELETED
    created_at: str
    thread_link: str
    mention_id: Optional[str] = None  # Original mention ID from slack_mention_handler

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TempInboxItem":
        return cls(**data)


@dataclass
class ParsedInboxItem:
    """Represents a parsed and enriched inbox item."""
    ri_id: str
    tmp_id: str
    title: str
    description: str
    acceptance_criteria: List[str]
    priority: str  # P0, P1, P2, P3
    category: str  # feature, bug
    status: str  # NEW, TODO, INPROGRESS, DONE
    source_thread_link: str
    created_at: str
    parsed_at: str
    updated_at: str
    beads_id: Optional[str] = None
    merged_from: List[str] = field(default_factory=list)
    source_channel: Optional[str] = None
    source_thread_ts: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ParsedInboxItem":
        # Handle missing fields with defaults
        data.setdefault("merged_from", [])
        data.setdefault("beads_id", None)
        data.setdefault("source_channel", None)
        data.setdefault("source_thread_ts", None)
        return cls(**data)


# ============================================================================
# ROADMAP INBOX MANAGER
# ============================================================================

class RoadmapInboxManager:
    """Core manager for Roadmap Inbox operations."""

    # Status constants
    TEMP_STATUS_NEW = "NEW"
    TEMP_STATUS_PARSED = "PARSED"
    TEMP_STATUS_DELETED = "DELETED"

    INBOX_STATUS_NEW = "NEW"
    INBOX_STATUS_TODO = "TODO"
    INBOX_STATUS_INPROGRESS = "INPROGRESS"
    INBOX_STATUS_DONE = "DONE"

    def __init__(self, project: str = "pm-os"):
        """
        Initialize RoadmapInboxManager.

        Args:
            project: Project name (e.g., "pm-os")
        """
        self.project = project
        self.config = get_roadmap_config(project)
        self.data_dir = get_data_dir()
        self.temp_inbox_path = get_temp_inbox_path()
        self.project_inbox_path = get_project_inbox_path(project)
        self.state_path = get_state_path()
        self._state = None

    # ========================================================================
    # ID GENERATION
    # ========================================================================

    def generate_temp_id(self, seed: Optional[str] = None) -> str:
        """
        Generate hash-based ID like tmp-a1b2.

        Args:
            seed: Optional seed for deterministic ID

        Returns:
            ID string in format tmp-XXXX
        """
        if seed is None:
            seed = f"{datetime.now().isoformat()}-{os.urandom(8).hex()}"
        hash_val = hashlib.sha256(seed.encode()).hexdigest()[:4]
        return f"tmp-{hash_val}"

    def generate_inbox_id(self, seed: Optional[str] = None) -> str:
        """
        Generate hash-based ID like ri-a1b2.

        Args:
            seed: Optional seed for deterministic ID

        Returns:
            ID string in format ri-XXXX
        """
        if seed is None:
            seed = f"{datetime.now().isoformat()}-{os.urandom(8).hex()}"
        hash_val = hashlib.sha256(seed.encode()).hexdigest()[:4]
        return f"ri-{hash_val}"

    # ========================================================================
    # STATE MANAGEMENT
    # ========================================================================

    def load_state(self) -> Dict[str, Any]:
        """Load roadmap state from JSON."""
        if self._state is not None:
            return self._state

        if self.state_path.exists():
            try:
                with open(self.state_path, 'r') as f:
                    self._state = json.load(f)
                    return self._state
            except (json.JSONDecodeError, IOError):
                pass

        # Initialize default state
        self._state = {
            "version": "1.0",
            "project": self.project,
            "last_capture": None,
            "temp_items": {},
            "parsed_items": {},
            "beads_links": {},
            "statistics": {
                "total_captured": 0,
                "total_parsed": 0,
                "total_done": 0,
            }
        }
        return self._state

    def save_state(self) -> None:
        """Save roadmap state to JSON."""
        state = self.load_state()
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.state_path, 'w') as f:
            json.dump(state, f, indent=2)

    # ========================================================================
    # TEMP INBOX OPERATIONS
    # ========================================================================

    def capture_from_slack(
        self,
        mention_data: Dict[str, Any],
        post_reply: bool = True
    ) -> Optional[str]:
        """
        Capture a Slack mention to temp inbox.

        Args:
            mention_data: Mention data from slack_mention_handler
            post_reply: Whether to post Slack thread reply

        Returns:
            tmp_id if captured, None if skipped/error
        """
        state = self.load_state()

        # Check if already captured (by mention_id)
        mention_id = mention_data.get("id") or mention_data.get("mention_id")
        if mention_id:
            for tmp_id, item in state["temp_items"].items():
                if item.get("mention_id") == mention_id:
                    return None  # Already captured

        # Generate tmp_id
        seed = f"{mention_id or ''}-{datetime.now().isoformat()}"
        tmp_id = self.generate_temp_id(seed)

        # Ensure unique
        while tmp_id in state["temp_items"]:
            tmp_id = self.generate_temp_id()

        # Create temp item
        raw_text = (
            mention_data.get("raw_text") or
            mention_data.get("extracted_task") or
            mention_data.get("description") or
            mention_data.get("title", "")
        )

        item = TempInboxItem(
            tmp_id=tmp_id,
            raw_text=raw_text,
            source_channel=mention_data.get("source_channel", ""),
            source_thread_ts=mention_data.get("source_ts", ""),
            source_user=mention_data.get("requester_name", mention_data.get("requester", "")),
            classification=mention_data.get("classification", "pmos_feature"),
            status=self.TEMP_STATUS_NEW,
            created_at=datetime.now().isoformat(),
            thread_link=mention_data.get("thread_link", ""),
            mention_id=mention_id,
        )

        # Add to state
        state["temp_items"][tmp_id] = item.to_dict()
        state["statistics"]["total_captured"] += 1
        state["last_capture"] = datetime.now().isoformat()
        self.save_state()

        # Write to markdown
        self._write_temp_inbox_markdown()

        # Post Slack reply if enabled
        if post_reply and self.config["slack"]["auto_reply"]:
            self._post_capture_reply(item)

        return tmp_id

    def get_temp_items(self, status: Optional[str] = None) -> List[TempInboxItem]:
        """
        Get temp items, optionally filtered by status.

        Args:
            status: Filter by status (NEW, PARSED, DELETED)

        Returns:
            List of TempInboxItem
        """
        state = self.load_state()
        items = []
        for item_data in state["temp_items"].values():
            if status is None or item_data.get("status") == status:
                items.append(TempInboxItem.from_dict(item_data))
        return items

    def update_temp_status(self, tmp_id: str, status: str) -> bool:
        """
        Update temp item status.

        Args:
            tmp_id: Temp item ID
            status: New status (NEW, PARSED, DELETED)

        Returns:
            True if updated
        """
        state = self.load_state()
        if tmp_id in state["temp_items"]:
            state["temp_items"][tmp_id]["status"] = status
            self.save_state()
            self._write_temp_inbox_markdown()
            return True
        return False

    def delete_temp_item(self, tmp_id: str) -> bool:
        """
        Mark temp item as deleted.

        Args:
            tmp_id: Temp item ID

        Returns:
            True if deleted
        """
        return self.update_temp_status(tmp_id, self.TEMP_STATUS_DELETED)

    # ========================================================================
    # PARSED INBOX OPERATIONS
    # ========================================================================

    def add_parsed_item(self, item: ParsedInboxItem) -> str:
        """
        Add parsed item to project inbox.

        Args:
            item: ParsedInboxItem to add

        Returns:
            ri_id
        """
        state = self.load_state()

        # Ensure unique ID
        while item.ri_id in state["parsed_items"]:
            item.ri_id = self.generate_inbox_id()

        # Add to state
        state["parsed_items"][item.ri_id] = item.to_dict()
        state["statistics"]["total_parsed"] += 1

        # Update temp item status
        if item.tmp_id and item.tmp_id in state["temp_items"]:
            state["temp_items"][item.tmp_id]["status"] = self.TEMP_STATUS_PARSED

        self.save_state()

        # Write to markdown
        self._write_project_inbox_markdown()
        self._write_temp_inbox_markdown()

        return item.ri_id

    def get_inbox_items(self, status: Optional[str] = None) -> List[ParsedInboxItem]:
        """
        Get parsed inbox items, optionally filtered.

        Args:
            status: Filter by status (NEW, TODO, INPROGRESS, DONE)

        Returns:
            List of ParsedInboxItem
        """
        state = self.load_state()
        items = []
        for item_data in state["parsed_items"].values():
            if status is None or item_data.get("status") == status:
                items.append(ParsedInboxItem.from_dict(item_data))
        return items

    def get_inbox_item(self, ri_id: str) -> Optional[ParsedInboxItem]:
        """Get a specific inbox item by ID."""
        state = self.load_state()
        if ri_id in state["parsed_items"]:
            return ParsedInboxItem.from_dict(state["parsed_items"][ri_id])
        return None

    def update_inbox_status(
        self,
        ri_id: str,
        status: str,
        beads_id: Optional[str] = None
    ) -> bool:
        """
        Update inbox item status.

        Args:
            ri_id: Inbox item ID
            status: New status (NEW, TODO, INPROGRESS, DONE)
            beads_id: Optional Beads ID to link

        Returns:
            True if updated
        """
        state = self.load_state()
        if ri_id not in state["parsed_items"]:
            return False

        item = state["parsed_items"][ri_id]
        item["status"] = status
        item["updated_at"] = datetime.now().isoformat()

        if beads_id:
            item["beads_id"] = beads_id
            state["beads_links"][beads_id] = ri_id

        if status == self.INBOX_STATUS_DONE:
            state["statistics"]["total_done"] += 1

        self.save_state()
        self._write_project_inbox_markdown()

        return True

    def get_inbox_by_beads_id(self, beads_id: str) -> Optional[ParsedInboxItem]:
        """Get inbox item linked to a Beads ID."""
        state = self.load_state()
        ri_id = state["beads_links"].get(beads_id)
        if ri_id and ri_id in state["parsed_items"]:
            return ParsedInboxItem.from_dict(state["parsed_items"][ri_id])
        return None

    def delete_inbox_item(self, ri_id: str) -> Optional[str]:
        """
        Delete inbox item and return associated beads_id if any.

        Args:
            ri_id: Inbox item ID

        Returns:
            beads_id if item had one, None otherwise
        """
        state = self.load_state()
        if ri_id not in state["parsed_items"]:
            return None

        item = state["parsed_items"][ri_id]
        beads_id = item.get("beads_id")

        # Remove from beads_links
        if beads_id and beads_id in state["beads_links"]:
            del state["beads_links"][beads_id]

        # Remove item
        del state["parsed_items"][ri_id]

        self.save_state()
        self._write_project_inbox_markdown()

        return beads_id

    # ========================================================================
    # MARKDOWN GENERATION
    # ========================================================================

    def _write_temp_inbox_markdown(self) -> None:
        """Write temp inbox to markdown file."""
        state = self.load_state()
        lines = [
            "# Temp Roadmap Inbox",
            "",
            f"Last updated: {datetime.now().isoformat()}",
            "",
        ]

        # Group by status
        new_items = []
        parsed_items = []
        deleted_items = []

        for tmp_id, item_data in state["temp_items"].items():
            status = item_data.get("status", "NEW")
            if status == self.TEMP_STATUS_NEW:
                new_items.append((tmp_id, item_data))
            elif status == self.TEMP_STATUS_PARSED:
                parsed_items.append((tmp_id, item_data))
            elif status == self.TEMP_STATUS_DELETED:
                deleted_items.append((tmp_id, item_data))

        # NEW section
        lines.append("## NEW Items")
        lines.append("")
        if new_items:
            for tmp_id, item in new_items:
                lines.extend(self._format_temp_item_md(tmp_id, item))
        else:
            lines.append("*No new items*")
            lines.append("")

        # PARSED section
        lines.append("## PARSED Items")
        lines.append("")
        if parsed_items:
            for tmp_id, item in parsed_items:
                lines.extend(self._format_temp_item_md(tmp_id, item))
        else:
            lines.append("*No parsed items*")
            lines.append("")

        # DELETED section (abbreviated)
        if deleted_items:
            lines.append("## DELETED Items")
            lines.append("")
            for tmp_id, item in deleted_items:
                lines.append(f"- ~~{tmp_id}~~ (deleted)")
            lines.append("")

        self.temp_inbox_path.parent.mkdir(parents=True, exist_ok=True)
        self.temp_inbox_path.write_text("\n".join(lines))

    def _format_temp_item_md(self, tmp_id: str, item: Dict) -> List[str]:
        """Format a temp item as markdown."""
        lines = [
            f"### {tmp_id}",
            f"- **Status:** {item.get('status', 'NEW')}",
            f"- **Created:** {item.get('created_at', 'Unknown')}",
            f"- **Source:** {item.get('source_user', 'Unknown')}",
            f"- **Classification:** {item.get('classification', 'pmos_feature')}",
        ]
        if item.get("thread_link"):
            lines.append(f"- **Thread:** [Link]({item['thread_link']})")
        lines.append("")
        lines.append("**Raw Text:**")
        raw_text = item.get("raw_text", "")
        # Escape raw text for markdown blockquote
        escaped = raw_text.replace("\n", "\n> ")
        lines.append(f"> {escaped}")
        lines.append("")
        lines.append("---")
        lines.append("")
        return lines

    def _write_project_inbox_markdown(self) -> None:
        """Write project inbox to markdown file."""
        state = self.load_state()
        lines = [
            f"# {self.project.upper()} Roadmap Inbox",
            "",
            f"Last updated: {datetime.now().isoformat()}",
            "",
        ]

        # Group by status
        by_status = {
            self.INBOX_STATUS_NEW: [],
            self.INBOX_STATUS_TODO: [],
            self.INBOX_STATUS_INPROGRESS: [],
            self.INBOX_STATUS_DONE: [],
        }

        for ri_id, item_data in state["parsed_items"].items():
            status = item_data.get("status", self.INBOX_STATUS_NEW)
            if status in by_status:
                by_status[status].append((ri_id, item_data))

        # Section headers
        section_titles = {
            self.INBOX_STATUS_NEW: "NEW (Unprioritized)",
            self.INBOX_STATUS_TODO: "TODO (Linked to Beads)",
            self.INBOX_STATUS_INPROGRESS: "INPROGRESS",
            self.INBOX_STATUS_DONE: "DONE",
        }

        for status in [self.INBOX_STATUS_NEW, self.INBOX_STATUS_TODO,
                       self.INBOX_STATUS_INPROGRESS, self.INBOX_STATUS_DONE]:
            items = by_status[status]
            lines.append(f"## {section_titles[status]}")
            lines.append("")

            if items:
                for ri_id, item in items:
                    lines.extend(self._format_inbox_item_md(ri_id, item))
            else:
                lines.append("*No items*")
                lines.append("")

        self.project_inbox_path.parent.mkdir(parents=True, exist_ok=True)
        self.project_inbox_path.write_text("\n".join(lines))

    def _format_inbox_item_md(self, ri_id: str, item: Dict) -> List[str]:
        """Format a parsed inbox item as markdown."""
        title = item.get("title", "Untitled")
        lines = [
            f"### {ri_id} - {title}",
            f"- **Priority:** {item.get('priority', 'P2')}",
            f"- **Category:** {item.get('category', 'feature')}",
            f"- **Status:** {item.get('status', 'NEW')}",
            f"- **Source:** {item.get('tmp_id', 'Unknown')}",
        ]

        if item.get("beads_id"):
            lines.append(f"- **Beads ID:** {item['beads_id']}")

        lines.append("")
        lines.append("**Description:**")
        lines.append(item.get("description", "*No description*"))
        lines.append("")

        # Acceptance criteria
        ac = item.get("acceptance_criteria", [])
        if ac:
            lines.append("**Acceptance Criteria:**")
            for criterion in ac:
                lines.append(f"- [ ] {criterion}")
            lines.append("")

        if item.get("source_thread_link"):
            lines.append(f"[View Slack Thread]({item['source_thread_link']})")
            lines.append("")

        lines.append("---")
        lines.append("")
        return lines

    # ========================================================================
    # SLACK INTEGRATION
    # ========================================================================

    def _post_capture_reply(self, item: TempInboxItem) -> bool:
        """Post capture reply to Slack thread."""
        try:
            from roadmap.roadmap_slack_integration import RoadmapSlackIntegration
            slack = RoadmapSlackIntegration()
            return slack.post_capture_reply(
                channel=item.source_channel,
                thread_ts=item.source_thread_ts,
                tmp_id=item.tmp_id
            )
        except ImportError:
            return False
        except Exception:
            return False

    # ========================================================================
    # STATISTICS
    # ========================================================================

    def get_statistics(self) -> Dict[str, Any]:
        """Get inbox statistics."""
        state = self.load_state()
        stats = state["statistics"].copy()

        # Add current counts
        temp_items = state["temp_items"]
        parsed_items = state["parsed_items"]

        stats["temp_new"] = sum(1 for i in temp_items.values() if i.get("status") == self.TEMP_STATUS_NEW)
        stats["temp_parsed"] = sum(1 for i in temp_items.values() if i.get("status") == self.TEMP_STATUS_PARSED)
        stats["inbox_new"] = sum(1 for i in parsed_items.values() if i.get("status") == self.INBOX_STATUS_NEW)
        stats["inbox_todo"] = sum(1 for i in parsed_items.values() if i.get("status") == self.INBOX_STATUS_TODO)
        stats["inbox_inprogress"] = sum(1 for i in parsed_items.values() if i.get("status") == self.INBOX_STATUS_INPROGRESS)
        stats["inbox_done"] = sum(1 for i in parsed_items.values() if i.get("status") == self.INBOX_STATUS_DONE)

        return stats


# ============================================================================
# CLI
# ============================================================================

def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="PM-OS Roadmap Inbox Manager"
    )
    parser.add_argument("--capture", action="store_true",
                        help="Capture new items from recent mentions")
    parser.add_argument("--list", action="store_true",
                        help="List inbox items")
    parser.add_argument("--temp", action="store_true",
                        help="List temp inbox items")
    parser.add_argument("--status", action="store_true",
                        help="Show inbox statistics")
    parser.add_argument("--project", default="pm-os",
                        help="Project name (default: pm-os)")
    parser.add_argument("--json", action="store_true",
                        help="Output as JSON")

    args = parser.parse_args()
    manager = RoadmapInboxManager(project=args.project)

    if args.status:
        stats = manager.get_statistics()
        if args.json:
            print(json.dumps(stats, indent=2))
        else:
            print("Roadmap Inbox Statistics")
            print("=" * 40)
            print(f"Temp Items (NEW):      {stats.get('temp_new', 0)}")
            print(f"Temp Items (PARSED):   {stats.get('temp_parsed', 0)}")
            print(f"Inbox Items (NEW):     {stats.get('inbox_new', 0)}")
            print(f"Inbox Items (TODO):    {stats.get('inbox_todo', 0)}")
            print(f"Inbox Items (INPROG):  {stats.get('inbox_inprogress', 0)}")
            print(f"Inbox Items (DONE):    {stats.get('inbox_done', 0)}")
            print("=" * 40)
            print(f"Total Captured:        {stats.get('total_captured', 0)}")
            print(f"Total Parsed:          {stats.get('total_parsed', 0)}")
            print(f"Total Done:            {stats.get('total_done', 0)}")
        return

    if args.temp:
        items = manager.get_temp_items()
        if args.json:
            print(json.dumps([i.to_dict() for i in items], indent=2))
        else:
            print(f"Temp Inbox Items ({len(items)})")
            print("-" * 40)
            for item in items:
                print(f"  {item.tmp_id} [{item.status}] - {item.raw_text[:50]}...")
        return

    if args.list:
        items = manager.get_inbox_items()
        if args.json:
            print(json.dumps([i.to_dict() for i in items], indent=2))
        else:
            print(f"Inbox Items ({len(items)})")
            print("-" * 40)
            for item in items:
                beads = f" (bd: {item.beads_id})" if item.beads_id else ""
                print(f"  {item.ri_id} [{item.status}]{beads} - {item.title}")
        return

    if args.capture:
        # Capture from recent mentions - requires integration with slack_mention_handler
        print("Capture mode: Looking for recent PM-OS mentions...")
        try:
            # Try to load from mentions_state.json
            from pathlib import Path
            mentions_path = Path(os.environ.get("PM_OS_USER", "")) / "brain" / "Inbox" / "Slack" / "Mentions" / "mentions_state.json"
            if not mentions_path.exists():
                # Try alternate path
                common_root = Path(__file__).parent.parent.parent.parent / "user" / "brain" / "Inbox" / "Slack" / "Mentions" / "mentions_state.json"
                if common_root.exists():
                    mentions_path = common_root

            if mentions_path.exists():
                with open(mentions_path, 'r') as f:
                    mentions_state = json.load(f)

                # Get PM-OS backlog items
                backlog = mentions_state.get("pm_os_backlog", {})
                features = backlog.get("features", [])
                bugs = backlog.get("bugs", [])

                captured = 0
                for item in features + bugs:
                    tmp_id = manager.capture_from_slack(item, post_reply=False)
                    if tmp_id:
                        captured += 1
                        print(f"  Captured: {tmp_id}")

                print(f"\nCaptured {captured} new items")
            else:
                print("No mentions_state.json found")
        except Exception as e:
            print(f"Error during capture: {e}")
        return

    # Default: show help
    parser.print_help()


if __name__ == "__main__":
    main()
