#!/usr/bin/env python3
"""
Roadmap Beads Sync - Integration between Roadmap Inbox and Beads.

Synchronizes roadmap inbox items with Beads issue tracker:
- Create Beads items from roadmap items
- Sync status changes bidirectionally
- Track Beads ID links

Usage:
    from roadmap.roadmap_beads_sync import RoadmapBeadsSync

    sync = RoadmapBeadsSync()
    result = sync.create_beads_from_roadmap("ri-a1b2", "task")
    sync.sync_status_to_roadmap("bd-c3d4", "closed")

Author: PM-OS Team
Version: 1.0.0
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

# Add paths for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from roadmap.roadmap_inbox_manager import RoadmapInboxManager, ParsedInboxItem
from roadmap.roadmap_slack_integration import RoadmapSlackIntegration
from roadmap.roadmap_config import get_roadmap_config


class RoadmapBeadsSync:
    """Synchronization between Roadmap Inbox and Beads."""

    def __init__(self, project: str = "pm-os"):
        """
        Initialize sync manager.

        Args:
            project: Project name for configuration
        """
        self.project = project
        self.config = get_roadmap_config(project)
        self._beads = None
        self.inbox = RoadmapInboxManager(project)
        self.slack = RoadmapSlackIntegration(project)

    @property
    def beads(self):
        """Lazy-load BeadsWrapper."""
        if self._beads is None:
            try:
                sys.path.insert(0, str(Path(__file__).parent.parent))
                from beads.beads_wrapper import BeadsWrapper
                self._beads = BeadsWrapper()
            except ImportError:
                self._beads = None
        return self._beads

    def is_beads_available(self) -> bool:
        """Check if Beads integration is available."""
        return self.beads is not None

    # ========================================================================
    # CREATE BEADS FROM ROADMAP
    # ========================================================================

    def create_beads_from_roadmap(
        self,
        ri_id: str,
        issue_type: str = "task"
    ) -> Dict[str, Any]:
        """
        Create a Beads item from a roadmap inbox item.

        Args:
            ri_id: Roadmap inbox ID
            issue_type: Beads issue type (epic, task, story)

        Returns:
            Dict with bd_id, success, and details
        """
        # Get roadmap item
        item = self.inbox.get_inbox_item(ri_id)
        if not item:
            return {
                "success": False,
                "error": f"Roadmap item not found: {ri_id}",
            }

        # Check if already linked
        if item.beads_id:
            return {
                "success": False,
                "error": f"Item already linked to Beads: {item.beads_id}",
                "existing_bd_id": item.beads_id,
            }

        # Check Beads availability
        if not self.is_beads_available():
            return {
                "success": False,
                "error": "Beads not available. Check beads_wrapper import.",
            }

        # Build description with roadmap reference
        description = self._build_beads_description(item)

        # Map priority (P0-P3 to 0-3)
        priority = int(item.priority[1]) if item.priority.startswith("P") else 1

        # Create Beads item
        try:
            result = self.beads.create(
                title=item.title,
                issue_type=issue_type,
                priority=priority,
                description=description,
                roadmap_id=ri_id,
            )

            bd_id = result.get("id") or result.get("issue", {}).get("id")

            if bd_id:
                # Update roadmap item status and link
                self.inbox.update_inbox_status(
                    ri_id=ri_id,
                    status=self.inbox.INBOX_STATUS_TODO,
                    beads_id=bd_id
                )

                # Post Slack notification
                if item.source_channel and item.source_thread_ts:
                    self.slack.post_beads_reply(
                        channel=item.source_channel,
                        thread_ts=item.source_thread_ts,
                        ri_id=ri_id,
                        bd_id=bd_id
                    )

                return {
                    "success": True,
                    "bd_id": bd_id,
                    "ri_id": ri_id,
                    "issue_type": issue_type,
                    "title": item.title,
                }
            else:
                return {
                    "success": False,
                    "error": "Beads create returned no ID",
                    "result": result,
                }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }

    def _build_beads_description(self, item: ParsedInboxItem) -> str:
        """Build Beads description with roadmap reference."""
        lines = [
            item.description,
            "",
            "---",
            f"Roadmap ID: {item.ri_id}",
            f"Priority: {item.priority}",
            f"Category: {item.category}",
        ]

        if item.acceptance_criteria:
            lines.append("")
            lines.append("Acceptance Criteria:")
            for ac in item.acceptance_criteria:
                lines.append(f"- [ ] {ac}")

        if item.source_thread_link:
            lines.append("")
            lines.append(f"Source: {item.source_thread_link}")

        return "\n".join(lines)

    # ========================================================================
    # STATUS SYNCHRONIZATION
    # ========================================================================

    def sync_status_to_roadmap(
        self,
        bd_id: str,
        beads_status: str
    ) -> bool:
        """
        Sync Beads status change to roadmap item.

        Args:
            bd_id: Beads issue ID
            beads_status: New Beads status (open, closed, in_progress)

        Returns:
            True if synced
        """
        # Find linked roadmap item
        item = self.inbox.get_inbox_by_beads_id(bd_id)
        if not item:
            return False

        # Map Beads status to roadmap status
        status_map = {
            "open": self.inbox.INBOX_STATUS_TODO,
            "in_progress": self.inbox.INBOX_STATUS_INPROGRESS,
            "closed": self.inbox.INBOX_STATUS_DONE,
            "completed": self.inbox.INBOX_STATUS_DONE,
        }

        new_status = status_map.get(beads_status.lower())
        if not new_status:
            return False

        # Update roadmap status
        self.inbox.update_inbox_status(item.ri_id, new_status)

        # Post Slack notification for DONE
        if new_status == self.inbox.INBOX_STATUS_DONE:
            if item.source_channel and item.source_thread_ts:
                self.slack.post_done_reply(
                    channel=item.source_channel,
                    thread_ts=item.source_thread_ts,
                    ri_id=item.ri_id
                )

        return True

    def on_beads_closed(self, bd_id: str) -> bool:
        """
        Handle Beads item closure.

        Called from beads_roadmap_hook when a Beads item is closed.

        Args:
            bd_id: Beads issue ID

        Returns:
            True if roadmap item was updated
        """
        return self.sync_status_to_roadmap(bd_id, "closed")

    def on_beads_started(self, bd_id: str) -> bool:
        """
        Handle Beads item work started.

        Args:
            bd_id: Beads issue ID

        Returns:
            True if roadmap item was updated
        """
        return self.sync_status_to_roadmap(bd_id, "in_progress")

    # ========================================================================
    # CLOSE BEADS FROM ROADMAP
    # ========================================================================

    def close_beads_for_roadmap(self, ri_id: str) -> bool:
        """
        Close associated Beads item when roadmap item is deleted.

        Args:
            ri_id: Roadmap inbox ID

        Returns:
            True if Beads item was closed
        """
        item = self.inbox.get_inbox_item(ri_id)
        if not item or not item.beads_id:
            return False

        if not self.is_beads_available():
            return False

        try:
            self.beads.close(
                issue_id=item.beads_id,
                rationale=f"Roadmap item {ri_id} was deleted",
                resolution="wontfix"
            )
            return True
        except Exception:
            return False

    # ========================================================================
    # UTILITY METHODS
    # ========================================================================

    def get_linked_beads_id(self, ri_id: str) -> Optional[str]:
        """Get Beads ID linked to roadmap item."""
        item = self.inbox.get_inbox_item(ri_id)
        return item.beads_id if item else None

    def get_linked_roadmap_id(self, bd_id: str) -> Optional[str]:
        """Get roadmap ID linked to Beads item."""
        item = self.inbox.get_inbox_by_beads_id(bd_id)
        return item.ri_id if item else None

    def get_sync_status(self) -> Dict[str, Any]:
        """Get synchronization status."""
        state = self.inbox.load_state()
        beads_links = state.get("beads_links", {})

        return {
            "total_links": len(beads_links),
            "beads_available": self.is_beads_available(),
            "links": beads_links,
        }


# ============================================================================
# CLI
# ============================================================================

def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Roadmap Beads Sync")
    parser.add_argument("--create", metavar="RI_ID",
                        help="Create Beads item from roadmap ID")
    parser.add_argument("--type", default="task",
                        choices=["epic", "task", "story"],
                        help="Beads issue type (default: task)")
    parser.add_argument("--status", action="store_true",
                        help="Show sync status")
    parser.add_argument("--json", action="store_true",
                        help="Output as JSON")

    args = parser.parse_args()
    sync = RoadmapBeadsSync()

    if args.status:
        status = sync.get_sync_status()
        if args.json:
            print(json.dumps(status, indent=2))
        else:
            print(f"Beads Available: {status['beads_available']}")
            print(f"Total Links: {status['total_links']}")
            if status['links']:
                print("\nLinks:")
                for bd_id, ri_id in status['links'].items():
                    print(f"  {bd_id} -> {ri_id}")
        return 0

    if args.create:
        result = sync.create_beads_from_roadmap(args.create, args.type)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            if result["success"]:
                print(f"Created: {result['bd_id']}")
                print(f"  Type: {result['issue_type']}")
                print(f"  Title: {result['title']}")
            else:
                print(f"Error: {result['error']}")
        return 0 if result.get("success") else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
