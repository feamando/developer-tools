#!/usr/bin/env python3
"""
Roadmap Inbox Slack Integration for PM-OS.

Handles Slack thread replies for roadmap inbox status changes:
- Capture notifications (captured to temp inbox with tmp.id X)
- Parse notifications (parsed, inbox item id X)
- Beads creation notifications (item id X in TODO with bd.id)
- Completion notifications (item id X is DONE)

Usage:
    from roadmap.roadmap_slack_integration import RoadmapSlackIntegration

    slack = RoadmapSlackIntegration()
    slack.post_capture_reply(channel, thread_ts, tmp_id)
    slack.post_parsed_reply(channel, thread_ts, ri_id, title)

Author: PM-OS Team
Version: 1.0.0
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

# Add parent paths for imports
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "common" / "tools"))

# Try to import Slack SDK
try:
    from slack_sdk import WebClient
    from slack_sdk.errors import SlackApiError
    SLACK_AVAILABLE = True
except ImportError:
    SLACK_AVAILABLE = False
    WebClient = None
    SlackApiError = Exception

from roadmap.roadmap_config import get_roadmap_config


class RoadmapSlackIntegration:
    """Slack integration for Roadmap Inbox status notifications."""

    def __init__(self, project: str = "pm-os"):
        """
        Initialize Slack integration.

        Args:
            project: Project name for configuration
        """
        self.project = project
        self.config = get_roadmap_config(project)
        self.slack_config = self.config.get("slack", {})
        self.post_channel = self.slack_config.get("post_channel", "C0A6ZAS1MSQ")
        self._client = None

    @property
    def client(self) -> Optional[WebClient]:
        """Lazy-load Slack client."""
        if not SLACK_AVAILABLE:
            return None

        if self._client is None:
            token = self._get_slack_token()
            if token:
                self._client = WebClient(token=token)
        return self._client

    def _get_slack_token(self) -> Optional[str]:
        """Get Slack bot token from config or environment."""
        # Try environment first
        token = os.environ.get("SLACK_BOT_TOKEN")
        if token:
            return token

        # Try to load from config
        try:
            sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "common" / "tools"))
            import config_loader
            slack_config = config_loader.get_slack_config()
            return slack_config.get("bot_token")
        except Exception:
            pass

        return None

    def is_available(self) -> bool:
        """Check if Slack integration is available."""
        return SLACK_AVAILABLE and self.client is not None

    # ========================================================================
    # THREAD REPLY METHODS
    # ========================================================================

    def post_capture_reply(
        self,
        channel: str,
        thread_ts: str,
        tmp_id: str
    ) -> bool:
        """
        Post capture notification to Slack thread.

        Message: "captured to temp inbox with tmp.id X"

        Args:
            channel: Channel ID
            thread_ts: Thread timestamp for reply
            tmp_id: Temporary inbox ID

        Returns:
            True if posted successfully
        """
        if not self.is_available() or not channel or not thread_ts:
            return False

        message = f":inbox_tray: captured to temp inbox with tmp.id `{tmp_id}`"

        return self._post_thread_reply(channel, thread_ts, message)

    def post_parsed_reply(
        self,
        channel: str,
        thread_ts: str,
        ri_id: str,
        title: Optional[str] = None
    ) -> bool:
        """
        Post parsed notification to Slack thread.

        Message: "parsed, inbox item id X"

        Args:
            channel: Channel ID
            thread_ts: Thread timestamp for reply
            ri_id: Roadmap inbox ID
            title: Optional title for context

        Returns:
            True if posted successfully
        """
        if not self.is_available() or not channel or not thread_ts:
            return False

        message = f":white_check_mark: parsed, inbox item id `{ri_id}`"
        if title:
            message += f"\n> _{title}_"

        return self._post_thread_reply(channel, thread_ts, message)

    def post_beads_reply(
        self,
        channel: str,
        thread_ts: str,
        ri_id: str,
        bd_id: str
    ) -> bool:
        """
        Post Beads creation notification to Slack thread.

        Message: "item id X in TODO with bd.id Y"

        Args:
            channel: Channel ID
            thread_ts: Thread timestamp for reply
            ri_id: Roadmap inbox ID
            bd_id: Beads issue ID

        Returns:
            True if posted successfully
        """
        if not self.is_available() or not channel or not thread_ts:
            return False

        message = f":clipboard: item `{ri_id}` in TODO with bd.id `{bd_id}`"

        return self._post_thread_reply(channel, thread_ts, message)

    def post_done_reply(
        self,
        channel: str,
        thread_ts: str,
        ri_id: str
    ) -> bool:
        """
        Post completion notification to Slack thread.

        Message: "item id X is DONE"

        Args:
            channel: Channel ID
            thread_ts: Thread timestamp for reply
            ri_id: Roadmap inbox ID

        Returns:
            True if posted successfully
        """
        if not self.is_available() or not channel or not thread_ts:
            return False

        message = f":tada: item `{ri_id}` is DONE"

        return self._post_thread_reply(channel, thread_ts, message)

    def post_deleted_reply(
        self,
        channel: str,
        thread_ts: str,
        ri_id: str
    ) -> bool:
        """
        Post deletion notification to Slack thread.

        Message: "item id X has been deleted"

        Args:
            channel: Channel ID
            thread_ts: Thread timestamp for reply
            ri_id: Roadmap inbox ID

        Returns:
            True if posted successfully
        """
        if not self.is_available() or not channel or not thread_ts:
            return False

        message = f":wastebasket: item `{ri_id}` has been deleted"

        return self._post_thread_reply(channel, thread_ts, message)

    # ========================================================================
    # INBOX LIST POSTING
    # ========================================================================

    def post_inbox_list(
        self,
        items: List[Dict[str, Any]],
        channel: Optional[str] = None
    ) -> bool:
        """
        Post formatted inbox list to channel.

        Args:
            items: List of ParsedInboxItem dicts
            channel: Channel ID (defaults to configured post_channel)

        Returns:
            True if posted successfully
        """
        if not self.is_available():
            return False

        channel = channel or self.post_channel

        # Build blocks
        blocks = self._format_inbox_list_blocks(items)

        try:
            self.client.chat_postMessage(
                channel=channel,
                blocks=blocks,
                text=f"Roadmap Inbox - {len(items)} items"
            )
            return True
        except Exception as e:
            print(f"Error posting inbox list: {e}", file=sys.stderr)
            return False

    def _format_inbox_list_blocks(self, items: List[Dict[str, Any]]) -> List[Dict]:
        """Format inbox items as Slack blocks."""
        blocks = []

        # Header
        blocks.append({
            "type": "header",
            "text": {"type": "plain_text", "text": f":clipboard: {self.project.upper()} Roadmap Inbox", "emoji": True}
        })

        blocks.append({"type": "divider"})

        # Group by status
        by_status = {"NEW": [], "TODO": [], "INPROGRESS": [], "DONE": []}
        for item in items:
            status = item.get("status", "NEW")
            if status in by_status:
                by_status[status].append(item)

        status_emoji = {
            "NEW": ":new:",
            "TODO": ":clipboard:",
            "INPROGRESS": ":construction:",
            "DONE": ":white_check_mark:"
        }

        for status in ["NEW", "TODO", "INPROGRESS", "DONE"]:
            status_items = by_status[status]
            if not status_items:
                continue

            emoji = status_emoji.get(status, ":bullet:")
            text = f"*{emoji} {status}* ({len(status_items)})\n"

            for item in status_items[:10]:  # Limit to 10 per status
                ri_id = item.get("ri_id", "?")
                title = item.get("title", "Untitled")[:50]
                priority = item.get("priority", "P2")
                beads_id = item.get("beads_id")

                line = f"• `{ri_id}` [{priority}] {title}"
                if beads_id:
                    line += f" → `{beads_id}`"
                text += line + "\n"

            if len(status_items) > 10:
                text += f"_...and {len(status_items) - 10} more_\n"

            blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": text.strip()}
            })

        # Footer
        blocks.append({"type": "divider"})
        blocks.append({
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": f"Total: {len(items)} items | Posted {datetime.now().strftime('%Y-%m-%d %H:%M')}"}
            ]
        })

        return blocks

    # ========================================================================
    # HELPER METHODS
    # ========================================================================

    def _post_thread_reply(
        self,
        channel: str,
        thread_ts: str,
        message: str
    ) -> bool:
        """
        Post a reply to a Slack thread.

        Args:
            channel: Channel ID
            thread_ts: Thread timestamp
            message: Message text

        Returns:
            True if posted successfully
        """
        if not self.is_available():
            return False

        try:
            self.client.chat_postMessage(
                channel=channel,
                thread_ts=thread_ts,
                text=message
            )
            return True
        except SlackApiError as e:
            print(f"Slack API error: {e.response['error']}", file=sys.stderr)
            return False
        except Exception as e:
            print(f"Error posting to Slack: {e}", file=sys.stderr)
            return False

    def test_connection(self) -> Dict[str, Any]:
        """
        Test Slack connection.

        Returns:
            Dict with connection status
        """
        result = {
            "available": SLACK_AVAILABLE,
            "connected": False,
            "user": None,
            "team": None,
            "error": None
        }

        if not SLACK_AVAILABLE:
            result["error"] = "slack_sdk not installed"
            return result

        if not self.client:
            result["error"] = "No Slack token configured"
            return result

        try:
            auth = self.client.auth_test()
            result["connected"] = True
            result["user"] = auth.get("user")
            result["team"] = auth.get("team")
        except Exception as e:
            result["error"] = str(e)

        return result


# ============================================================================
# CLI
# ============================================================================

def main():
    """CLI entry point for testing."""
    import argparse

    parser = argparse.ArgumentParser(description="Roadmap Slack Integration")
    parser.add_argument("--test", action="store_true", help="Test Slack connection")
    parser.add_argument("--post-list", action="store_true", help="Post inbox list to Slack")
    parser.add_argument("--channel", default=None, help="Override channel")

    args = parser.parse_args()

    slack = RoadmapSlackIntegration()

    if args.test:
        result = slack.test_connection()
        print(json.dumps(result, indent=2))
        return 0 if result["connected"] else 1

    if args.post_list:
        from roadmap.roadmap_inbox_manager import RoadmapInboxManager
        manager = RoadmapInboxManager()
        items = manager.get_inbox_items()

        if slack.post_inbox_list([i.to_dict() for i in items], args.channel):
            print("Posted inbox list to Slack")
            return 0
        else:
            print("Failed to post inbox list")
            return 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
