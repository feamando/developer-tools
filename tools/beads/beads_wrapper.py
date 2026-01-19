#!/usr/bin/env python3
"""
Beads Wrapper - PM-OS integration layer for issue tracking.

Provides:
- Native BeadsManager backend (primary, no external dependencies)
- Automatic Confucius logging
- FPF triggering for epics
- Roadmap hook integration

Usage:
    from beads.beads_wrapper import BeadsWrapper

    wrapper = BeadsWrapper()
    wrapper.create("My task", issue_type="task")
    wrapper.ready()
    wrapper.close("bd-a1b2", rationale="Completed")

CLI Usage:
    python3 beads_wrapper.py create "Title" --type epic
    python3 beads_wrapper.py ready
    python3 beads_wrapper.py close bd-a1b2 --rationale "Done"

Author: PM-OS Team
Version: 2.0.0
"""

import os
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))

# Import native BeadsManager
from beads_manager import BeadsManager, get_beads_manager

# Try to import Confucius for logging
try:
    from session.confucius_agent import ConfuciusAgent
    CONFUCIUS_AVAILABLE = True
except ImportError:
    CONFUCIUS_AVAILABLE = False
    ConfuciusAgent = None

# Try to import roadmap hook
try:
    common_root = os.environ.get("PM_OS_COMMON")
    if common_root:
        sys.path.insert(0, str(Path(common_root) / "tools" / "beads"))
    from beads_roadmap_hook import get_roadmap_hook
    ROADMAP_HOOK_AVAILABLE = True
except ImportError:
    ROADMAP_HOOK_AVAILABLE = False
    get_roadmap_hook = None


class BeadsWrapper:
    """PM-OS wrapper for Beads with automatic integrations."""

    def __init__(self, project_root: Optional[Path] = None, confucius_enabled: bool = True):
        """
        Initialize BeadsWrapper.

        Args:
            project_root: Explicit project root path. If None, auto-detected.
            confucius_enabled: Whether to log events to Confucius.
        """
        self.project_root = project_root or self._find_project_root()
        self.beads_dir = self.project_root / ".beads"
        self.confucius_enabled = confucius_enabled and CONFUCIUS_AVAILABLE
        self._confucius = None
        self._manager = None
        self._roadmap_hook = None

    @property
    def manager(self) -> BeadsManager:
        """Get the native BeadsManager."""
        if self._manager is None:
            self._manager = get_beads_manager()
        return self._manager

    @property
    def confucius(self) -> Optional[ConfuciusAgent]:
        """Lazy-load Confucius agent."""
        if self.confucius_enabled and self._confucius is None:
            self._confucius = ConfuciusAgent()
        return self._confucius

    @property
    def roadmap_hook(self):
        """Lazy-load roadmap hook."""
        if ROADMAP_HOOK_AVAILABLE and self._roadmap_hook is None:
            self._roadmap_hook = get_roadmap_hook()
        return self._roadmap_hook

    def _find_project_root(self) -> Path:
        """Find project root by looking for .beads or .git."""
        current = Path.cwd()
        while current != current.parent:
            if (current / ".beads").exists():
                return current
            if (current / ".git").exists():
                return current
            current = current.parent
        return Path.cwd()

    def is_initialized(self) -> bool:
        """Check if beads is initialized."""
        # Native manager is always available
        return True

    def init(self, mode: str = "standard") -> Dict[str, Any]:
        """
        Initialize beads in the project.

        Args:
            mode: One of "standard", "contributor", "team"

        Note: Native manager is always initialized, this is for compatibility.
        """
        # Create .beads directory for compatibility markers
        self.beads_dir.mkdir(parents=True, exist_ok=True)

        if self.confucius:
            self.confucius.capture_observation(
                text=f"Initialized Beads in {self.project_root}",
                category="beads"
            )

        return {
            "success": True,
            "message": f"Beads initialized in {self.project_root}",
            "mode": mode
        }

    def create(
        self,
        title: str,
        issue_type: str = "task",
        priority: int = 1,
        parent: Optional[str] = None,
        description: str = "",
        roadmap_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a new issue.

        Args:
            title: Issue title
            issue_type: One of "epic", "task", "subtask"
            priority: Priority 1-4 (1 = highest)
            parent: Parent issue ID for hierarchy
            description: Issue description
            roadmap_id: Link to roadmap inbox item

        Returns:
            Created issue data with "id" field
        """
        # Use native BeadsManager
        result = self.manager.create(
            title=title,
            description=description,
            issue_type=issue_type,
            priority=priority,
            parent_id=parent,
            roadmap_id=roadmap_id
        )

        issue_id = result.get("id")

        if issue_id and result.get("success"):
            # Log to Confucius
            if self.confucius:
                self.confucius.capture_action(
                    text=f"Created {issue_type}: {title} ({issue_id})",
                    owner="beads"
                )

            # Trigger FPF for epics
            if issue_type == "epic":
                self._trigger_fpf_init(issue_id, title)

        return result

    def close(self, issue_id: str, rationale: str = "", resolution: str = "completed") -> Dict[str, Any]:
        """
        Close an issue.

        Args:
            issue_id: Issue ID (e.g., "bd-a1b2")
            rationale: Reason for closing
            resolution: One of "completed", "wontfix", "duplicate"

        Returns:
            Closure result
        """
        result = self.manager.close(issue_id, rationale=rationale)

        if result.get("success"):
            # Log as decision to Confucius
            if self.confucius:
                self.confucius.capture_decision(
                    title=f"Closed issue {issue_id}",
                    choice=resolution,
                    rationale=rationale or "Work completed"
                )

            # Notify roadmap hook
            if self.roadmap_hook:
                self.roadmap_hook.on_beads_closed(issue_id)

        return result

    def start(self, issue_id: str) -> Dict[str, Any]:
        """
        Mark issue as in_progress.

        Args:
            issue_id: Issue ID

        Returns:
            Update result
        """
        result = self.manager.start(issue_id)

        if result.get("success"):
            if self.confucius:
                self.confucius.capture_observation(
                    text=f"Started work on {issue_id}",
                    category="beads"
                )

            # Notify roadmap hook
            if self.roadmap_hook:
                self.roadmap_hook.on_beads_started(issue_id)

        return result

    def ready(self) -> List[Dict[str, Any]]:
        """
        Get list of ready issues (open, sorted by priority).

        Returns:
            List of issue dicts
        """
        issues = self.manager.ready()
        return [i.to_dict() for i in issues]

    def list_issues(self, status: Optional[str] = None, parent: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        List all issues.

        Args:
            status: Filter by status ("open", "in_progress", "closed")
            parent: Filter by parent issue ID

        Returns:
            List of issue dicts
        """
        issues = self.manager.list_issues(status=status, parent_id=parent)
        return [i.to_dict() for i in issues]

    def show(self, issue_id: str) -> Dict[str, Any]:
        """
        Show issue details.

        Args:
            issue_id: Issue ID (e.g., "bd-a1b2")

        Returns:
            Issue details dict
        """
        return self.manager.show(issue_id)

    def update(self, issue_id: str, **kwargs) -> Dict[str, Any]:
        """
        Update an issue.

        Args:
            issue_id: Issue ID
            **kwargs: Fields to update (title, priority, status, description)

        Returns:
            Update result
        """
        result = self.manager.update(issue_id, **kwargs)

        if result.get("success"):
            # Log as observation to Confucius
            if self.confucius:
                changes = ", ".join(f"{k}={v}" for k, v in kwargs.items() if v is not None)
                self.confucius.capture_observation(
                    text=f"Updated {issue_id}: {changes}",
                    category="beads"
                )

        return result

    def prime(self, issue_id: Optional[str] = None) -> str:
        """
        Get context injection for LLM.

        Args:
            issue_id: Optional specific issue to focus on

        Returns:
            Context string for LLM consumption
        """
        lines = ["# Beads Issues", ""]

        if issue_id:
            result = self.manager.show(issue_id)
            if result.get("success"):
                issue = result["issue"]
                lines.append(f"## {issue['id']} - {issue['title']}")
                lines.append(f"Type: {issue['issue_type']} | Priority: P{issue['priority']} | Status: {issue['status']}")
                if issue.get("description"):
                    lines.append(f"\n{issue['description']}")
        else:
            # Show all open issues
            issues = self.manager.ready()
            if issues:
                lines.append("## Open Issues")
                for issue in issues[:10]:  # Limit to 10
                    lines.append(f"- [{issue.issue_type[0].upper()}] {issue.id}: {issue.title} (P{issue.priority})")
            else:
                lines.append("No open issues")

        return "\n".join(lines)

    def stats(self) -> Dict[str, Any]:
        """Get issue statistics."""
        return self.manager.stats()

    def _trigger_fpf_init(self, issue_id: str, title: str) -> None:
        """
        Trigger FPF initialization for epic creation.

        Writes a trigger file that slash commands can detect.
        """
        fpf_context = {
            "trigger": "beads_epic_created",
            "issue_id": issue_id,
            "title": title,
            "timestamp": datetime.now().isoformat(),
            "suggested_question": f"What is the best approach for: {title}?"
        }

        fpf_trigger_path = self.beads_dir / ".fpf_trigger.json"
        try:
            fpf_trigger_path.parent.mkdir(parents=True, exist_ok=True)
            fpf_trigger_path.write_text(json.dumps(fpf_context, indent=2))
        except Exception:
            pass  # Non-critical if this fails

    def check_fpf_trigger(self) -> Optional[Dict[str, Any]]:
        """
        Check for pending FPF trigger.

        Returns:
            Trigger context if present, None otherwise
        """
        fpf_trigger_path = self.beads_dir / ".fpf_trigger.json"
        if fpf_trigger_path.exists():
            try:
                return json.loads(fpf_trigger_path.read_text())
            except Exception:
                return None
        return None

    def clear_fpf_trigger(self) -> None:
        """Clear the FPF trigger file."""
        fpf_trigger_path = self.beads_dir / ".fpf_trigger.json"
        if fpf_trigger_path.exists():
            fpf_trigger_path.unlink()


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="PM-OS Beads Wrapper - Issue tracking with integrations"
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Create command
    create_parser = subparsers.add_parser("create", help="Create a new issue")
    create_parser.add_argument("title", help="Issue title")
    create_parser.add_argument("--type", dest="issue_type", default="task",
                               choices=["epic", "task", "subtask"])
    create_parser.add_argument("-p", "--priority", type=int, default=1)
    create_parser.add_argument("--parent", help="Parent issue ID")
    create_parser.add_argument("--description", "-d", default="")
    create_parser.add_argument("--roadmap-id", help="Link to roadmap item")

    # Close command
    close_parser = subparsers.add_parser("close", help="Close an issue")
    close_parser.add_argument("issue_id", help="Issue ID (e.g., bd-a1b2)")
    close_parser.add_argument("--rationale", "-r", default="")
    close_parser.add_argument("--resolution", default="completed",
                              choices=["completed", "wontfix", "duplicate"])

    # Start command
    start_parser = subparsers.add_parser("start", help="Start working on an issue")
    start_parser.add_argument("issue_id", help="Issue ID (e.g., bd-a1b2)")

    # Ready command
    subparsers.add_parser("ready", help="List ready issues")

    # List command
    list_parser = subparsers.add_parser("list", help="List all issues")
    list_parser.add_argument("--status", choices=["open", "in_progress", "closed"])
    list_parser.add_argument("--parent", help="Filter by parent ID")

    # Show command
    show_parser = subparsers.add_parser("show", help="Show issue details")
    show_parser.add_argument("issue_id", help="Issue ID")

    # Update command
    update_parser = subparsers.add_parser("update", help="Update an issue")
    update_parser.add_argument("issue_id", help="Issue ID")
    update_parser.add_argument("--title", help="New title")
    update_parser.add_argument("--priority", type=int, help="New priority")
    update_parser.add_argument("--status", help="New status")

    # Prime command
    prime_parser = subparsers.add_parser("prime", help="Get LLM context")
    prime_parser.add_argument("issue_id", nargs="?", help="Optional issue to focus on")

    # Init command
    init_parser = subparsers.add_parser("init", help="Initialize beads")
    init_parser.add_argument("--mode", default="standard",
                             choices=["standard", "contributor", "team"])

    # Stats command
    subparsers.add_parser("stats", help="Show statistics")

    # Check FPF trigger
    subparsers.add_parser("check-fpf", help="Check for pending FPF trigger")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    wrapper = BeadsWrapper()

    if args.command == "create":
        result = wrapper.create(
            title=args.title,
            issue_type=args.issue_type,
            priority=args.priority,
            parent=args.parent,
            description=args.description,
            roadmap_id=getattr(args, 'roadmap_id', None)
        )
        print(json.dumps(result, indent=2))

    elif args.command == "close":
        result = wrapper.close(
            issue_id=args.issue_id,
            rationale=args.rationale,
            resolution=args.resolution
        )
        print(json.dumps(result, indent=2))

    elif args.command == "start":
        result = wrapper.start(args.issue_id)
        print(json.dumps(result, indent=2))

    elif args.command == "ready":
        issues = wrapper.ready()
        print(json.dumps({"issues": issues}, indent=2))

    elif args.command == "list":
        issues = wrapper.list_issues(status=args.status, parent=args.parent)
        print(json.dumps({"issues": issues}, indent=2))

    elif args.command == "show":
        result = wrapper.show(args.issue_id)
        print(json.dumps(result, indent=2))

    elif args.command == "update":
        kwargs = {}
        if args.title:
            kwargs["title"] = args.title
        if args.priority is not None:
            kwargs["priority"] = args.priority
        if args.status:
            kwargs["status"] = args.status
        result = wrapper.update(args.issue_id, **kwargs)
        print(json.dumps(result, indent=2))

    elif args.command == "prime":
        context = wrapper.prime(args.issue_id)
        print(context)

    elif args.command == "init":
        result = wrapper.init(mode=args.mode)
        print(json.dumps(result, indent=2) if isinstance(result, dict) else result.get("stdout", ""))

    elif args.command == "stats":
        result = wrapper.stats()
        print(json.dumps(result, indent=2))

    elif args.command == "check-fpf":
        trigger = wrapper.check_fpf_trigger()
        if trigger:
            print(json.dumps(trigger, indent=2))
        else:
            print("No pending FPF trigger")


if __name__ == "__main__":
    main()
