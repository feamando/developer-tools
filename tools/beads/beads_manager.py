#!/usr/bin/env python3
"""
Beads Manager - Native PM-OS issue tracking implementation.

This is the core engine that manages Beads issues directly via data files.
No external CLI required.

Storage:
- Engine: /developer/tools/beads/ (this file)
- Data: /common/data/beads/
  - issues.json - All issues
  - state.json - Statistics and metadata

Author: PM-OS Team
Version: 1.0.0
"""

import os
import sys
import json
import hashlib
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any, List


@dataclass
class BeadsIssue:
    """Represents a Beads issue."""
    id: str                          # bd-XXXX
    title: str
    description: str = ""
    issue_type: str = "task"         # epic, task, subtask
    priority: int = 2                # 1-4 (1=highest)
    status: str = "open"             # open, in_progress, closed
    parent_id: Optional[str] = None  # For subtasks
    children: List[str] = field(default_factory=list)
    labels: List[str] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""
    closed_at: Optional[str] = None
    rationale: Optional[str] = None  # Close rationale
    roadmap_id: Optional[str] = None # Link to roadmap inbox item
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BeadsIssue":
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class BeadsManager:
    """
    Native Beads issue tracking manager.

    Stores data in /common/data/beads/ for portability.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        """
        Initialize BeadsManager.

        Args:
            data_dir: Custom data directory. Defaults to /common/data/beads/
        """
        if data_dir:
            self.data_dir = Path(data_dir)
        else:
            self.data_dir = self._get_default_data_dir()

        self.issues_path = self.data_dir / "issues.json"
        self.state_path = self.data_dir / "state.json"
        self.markdown_path = self.data_dir / "beads-board.md"

        # Ensure data directory exists
        self.data_dir.mkdir(parents=True, exist_ok=True)

        # Load or initialize data
        self._load_data()

    def _get_default_data_dir(self) -> Path:
        """Get default data directory from environment or detection."""
        # Try environment variable
        common_root = os.environ.get("PM_OS_COMMON")
        if common_root:
            return Path(common_root) / "data" / "beads"

        # Try to detect from current file location
        # /developer/tools/beads/beads_manager.py -> /common/data/beads/
        current = Path(__file__).resolve()
        if "developer" in current.parts:
            idx = current.parts.index("developer")
            root = Path(*current.parts[:idx])
            return root / "common" / "data" / "beads"

        # Fallback to cwd
        return Path.cwd() / ".beads"

    def _load_data(self) -> None:
        """Load issues and state from files."""
        # Load issues
        if self.issues_path.exists():
            try:
                with open(self.issues_path, 'r') as f:
                    data = json.load(f)
                    self.issues = {
                        k: BeadsIssue.from_dict(v)
                        for k, v in data.get("issues", {}).items()
                    }
            except (json.JSONDecodeError, KeyError):
                self.issues = {}
        else:
            self.issues = {}

        # Load state
        if self.state_path.exists():
            try:
                with open(self.state_path, 'r') as f:
                    self.state = json.load(f)
            except json.JSONDecodeError:
                self.state = self._default_state()
        else:
            self.state = self._default_state()

    def _default_state(self) -> Dict[str, Any]:
        """Return default state structure."""
        return {
            "version": "1.0",
            "created_at": datetime.now().isoformat(),
            "last_updated": datetime.now().isoformat(),
            "statistics": {
                "total_created": 0,
                "total_closed": 0,
                "by_type": {"epic": 0, "task": 0, "subtask": 0},
                "by_status": {"open": 0, "in_progress": 0, "closed": 0}
            }
        }

    def _save_data(self) -> None:
        """Save issues and state to files."""
        # Save issues
        issues_data = {
            "version": "1.0",
            "last_updated": datetime.now().isoformat(),
            "issues": {k: v.to_dict() for k, v in self.issues.items()}
        }
        with open(self.issues_path, 'w') as f:
            json.dump(issues_data, f, indent=2)

        # Update and save state
        self.state["last_updated"] = datetime.now().isoformat()
        self._update_statistics()
        with open(self.state_path, 'w') as f:
            json.dump(self.state, f, indent=2)

        # Update markdown board
        self._update_markdown_board()

    def _update_statistics(self) -> None:
        """Recalculate statistics from issues."""
        stats = {
            "total_created": len(self.issues),
            "total_closed": sum(1 for i in self.issues.values() if i.status == "closed"),
            "by_type": {"epic": 0, "task": 0, "subtask": 0},
            "by_status": {"open": 0, "in_progress": 0, "closed": 0}
        }

        for issue in self.issues.values():
            if issue.issue_type in stats["by_type"]:
                stats["by_type"][issue.issue_type] += 1
            if issue.status in stats["by_status"]:
                stats["by_status"][issue.status] += 1

        self.state["statistics"] = stats

    def _generate_id(self, title: str) -> str:
        """Generate unique bd-XXXX ID."""
        # Create hash from title + timestamp
        content = f"{title}{datetime.now().isoformat()}"
        hash_val = hashlib.sha256(content.encode()).hexdigest()[:4]

        # Ensure uniqueness
        base_id = f"bd-{hash_val}"
        if base_id not in self.issues:
            return base_id

        # Add suffix if collision
        for i in range(1, 100):
            new_id = f"bd-{hash_val}{i:02d}"
            if new_id not in self.issues:
                return new_id

        # Fallback to longer hash
        return f"bd-{hashlib.sha256(content.encode()).hexdigest()[:8]}"

    def create(
        self,
        title: str,
        description: str = "",
        issue_type: str = "task",
        priority: int = 2,
        parent_id: Optional[str] = None,
        labels: Optional[List[str]] = None,
        roadmap_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Create a new Beads issue.

        Args:
            title: Issue title
            description: Detailed description
            issue_type: epic, task, or subtask
            priority: 1-4 (1=highest)
            parent_id: Parent issue ID (for subtasks)
            labels: List of labels
            roadmap_id: Link to roadmap inbox item
            metadata: Additional metadata

        Returns:
            Dict with success status and issue data
        """
        # Validate type
        if issue_type not in ("epic", "task", "subtask"):
            return {"success": False, "error": f"Invalid type: {issue_type}"}

        # Validate parent for subtasks
        if issue_type == "subtask" and parent_id:
            if parent_id not in self.issues:
                return {"success": False, "error": f"Parent not found: {parent_id}"}

        # Generate ID
        issue_id = self._generate_id(title)
        now = datetime.now().isoformat()

        # Create issue
        issue = BeadsIssue(
            id=issue_id,
            title=title,
            description=description,
            issue_type=issue_type,
            priority=priority,
            status="open",
            parent_id=parent_id,
            labels=labels or [],
            created_at=now,
            updated_at=now,
            roadmap_id=roadmap_id,
            metadata=metadata or {}
        )

        # Store issue
        self.issues[issue_id] = issue

        # Update parent's children list
        if parent_id and parent_id in self.issues:
            self.issues[parent_id].children.append(issue_id)
            self.issues[parent_id].updated_at = now

        # Save
        self._save_data()

        return {
            "success": True,
            "id": issue_id,
            "issue": issue.to_dict()
        }

    def get(self, issue_id: str) -> Optional[BeadsIssue]:
        """Get issue by ID."""
        return self.issues.get(issue_id)

    def show(self, issue_id: str) -> Dict[str, Any]:
        """
        Get issue details.

        Returns:
            Dict with issue data or error
        """
        issue = self.get(issue_id)
        if not issue:
            return {"success": False, "error": f"Issue not found: {issue_id}"}

        return {
            "success": True,
            "issue": issue.to_dict()
        }

    def list_issues(
        self,
        status: Optional[str] = None,
        issue_type: Optional[str] = None,
        parent_id: Optional[str] = None
    ) -> List[BeadsIssue]:
        """
        List issues with optional filters.

        Args:
            status: Filter by status (open, in_progress, closed)
            issue_type: Filter by type (epic, task, subtask)
            parent_id: Filter by parent ID

        Returns:
            List of matching issues
        """
        result = list(self.issues.values())

        if status:
            result = [i for i in result if i.status == status]
        if issue_type:
            result = [i for i in result if i.issue_type == issue_type]
        if parent_id:
            result = [i for i in result if i.parent_id == parent_id]

        # Sort by priority, then created_at
        result.sort(key=lambda x: (x.priority, x.created_at))

        return result

    def ready(self) -> List[BeadsIssue]:
        """Get open issues ready to work on (status=open, priority sorted)."""
        return self.list_issues(status="open")

    def update(
        self,
        issue_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        priority: Optional[int] = None,
        status: Optional[str] = None,
        labels: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Update an existing issue.

        Returns:
            Dict with success status
        """
        issue = self.get(issue_id)
        if not issue:
            return {"success": False, "error": f"Issue not found: {issue_id}"}

        # Update fields
        if title is not None:
            issue.title = title
        if description is not None:
            issue.description = description
        if priority is not None:
            issue.priority = priority
        if status is not None:
            if status not in ("open", "in_progress", "closed"):
                return {"success": False, "error": f"Invalid status: {status}"}
            issue.status = status
            if status == "closed":
                issue.closed_at = datetime.now().isoformat()
        if labels is not None:
            issue.labels = labels
        if metadata is not None:
            issue.metadata.update(metadata)

        issue.updated_at = datetime.now().isoformat()

        # Save
        self._save_data()

        return {
            "success": True,
            "id": issue_id,
            "issue": issue.to_dict()
        }

    def start(self, issue_id: str) -> Dict[str, Any]:
        """Mark issue as in_progress."""
        return self.update(issue_id, status="in_progress")

    def close(self, issue_id: str, rationale: Optional[str] = None) -> Dict[str, Any]:
        """
        Close an issue.

        Args:
            issue_id: Issue to close
            rationale: Why it was closed

        Returns:
            Dict with success status
        """
        issue = self.get(issue_id)
        if not issue:
            return {"success": False, "error": f"Issue not found: {issue_id}"}

        issue.status = "closed"
        issue.closed_at = datetime.now().isoformat()
        issue.updated_at = datetime.now().isoformat()
        if rationale:
            issue.rationale = rationale

        # Save
        self._save_data()

        return {
            "success": True,
            "id": issue_id,
            "issue": issue.to_dict()
        }

    def delete(self, issue_id: str) -> Dict[str, Any]:
        """
        Delete an issue.

        Returns:
            Dict with success status
        """
        if issue_id not in self.issues:
            return {"success": False, "error": f"Issue not found: {issue_id}"}

        issue = self.issues[issue_id]

        # Remove from parent's children
        if issue.parent_id and issue.parent_id in self.issues:
            parent = self.issues[issue.parent_id]
            if issue_id in parent.children:
                parent.children.remove(issue_id)

        # Delete children (for epics/tasks with subtasks)
        for child_id in issue.children:
            if child_id in self.issues:
                del self.issues[child_id]

        # Delete issue
        del self.issues[issue_id]

        # Save
        self._save_data()

        return {"success": True, "id": issue_id}

    def stats(self) -> Dict[str, Any]:
        """Get statistics."""
        return {
            "success": True,
            "statistics": self.state["statistics"],
            "last_updated": self.state["last_updated"]
        }

    def find_by_roadmap_id(self, roadmap_id: str) -> Optional[BeadsIssue]:
        """Find issue linked to a roadmap item."""
        for issue in self.issues.values():
            if issue.roadmap_id == roadmap_id:
                return issue
        return None

    def _update_markdown_board(self) -> None:
        """Update markdown board file."""
        lines = [
            "# Beads Board",
            "",
            f"*Last updated: {datetime.now().isoformat()}*",
            "",
        ]

        # Open issues
        open_issues = self.list_issues(status="open")
        lines.append("## Open")
        lines.append("")
        if open_issues:
            for issue in open_issues:
                prefix = {"epic": "E", "task": "T", "subtask": "S"}.get(issue.issue_type, "?")
                lines.append(f"- [{prefix}] **{issue.id}** - {issue.title} (P{issue.priority})")
        else:
            lines.append("*No open issues*")
        lines.append("")

        # In Progress
        in_progress = self.list_issues(status="in_progress")
        lines.append("## In Progress")
        lines.append("")
        if in_progress:
            for issue in in_progress:
                prefix = {"epic": "E", "task": "T", "subtask": "S"}.get(issue.issue_type, "?")
                lines.append(f"- [{prefix}] **{issue.id}** - {issue.title} (P{issue.priority})")
        else:
            lines.append("*No issues in progress*")
        lines.append("")

        # Recently Closed (last 10)
        closed = [i for i in self.issues.values() if i.status == "closed"]
        closed.sort(key=lambda x: x.closed_at or "", reverse=True)
        closed = closed[:10]

        lines.append("## Recently Closed")
        lines.append("")
        if closed:
            for issue in closed:
                prefix = {"epic": "E", "task": "T", "subtask": "S"}.get(issue.issue_type, "?")
                lines.append(f"- [{prefix}] ~~{issue.id}~~ - {issue.title}")
        else:
            lines.append("*No closed issues*")
        lines.append("")

        # Write file
        self.markdown_path.write_text("\n".join(lines))


def get_beads_manager(data_dir: Optional[Path] = None) -> BeadsManager:
    """Get or create BeadsManager singleton."""
    return BeadsManager(data_dir)


# CLI interface
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="PM-OS Beads Manager")
    subparsers = parser.add_subparsers(dest="command", help="Command")

    # Create command
    create_parser = subparsers.add_parser("create", help="Create issue")
    create_parser.add_argument("title", help="Issue title")
    create_parser.add_argument("--type", dest="issue_type", default="task",
                               choices=["epic", "task", "subtask"])
    create_parser.add_argument("-p", "--priority", type=int, default=2)
    create_parser.add_argument("-d", "--description", default="")
    create_parser.add_argument("--parent", help="Parent issue ID")
    create_parser.add_argument("--roadmap-id", help="Link to roadmap item")

    # List command
    list_parser = subparsers.add_parser("list", help="List issues")
    list_parser.add_argument("--status", choices=["open", "in_progress", "closed"])
    list_parser.add_argument("--type", dest="issue_type", choices=["epic", "task", "subtask"])

    # Ready command
    subparsers.add_parser("ready", help="List open issues")

    # Show command
    show_parser = subparsers.add_parser("show", help="Show issue details")
    show_parser.add_argument("issue_id", help="Issue ID")

    # Close command
    close_parser = subparsers.add_parser("close", help="Close issue")
    close_parser.add_argument("issue_id", help="Issue ID")
    close_parser.add_argument("--rationale", help="Close rationale")

    # Start command
    start_parser = subparsers.add_parser("start", help="Start working on issue")
    start_parser.add_argument("issue_id", help="Issue ID")

    # Stats command
    subparsers.add_parser("stats", help="Show statistics")

    args = parser.parse_args()
    manager = BeadsManager()

    if args.command == "create":
        result = manager.create(
            title=args.title,
            description=args.description,
            issue_type=args.issue_type,
            priority=args.priority,
            parent_id=args.parent,
            roadmap_id=args.roadmap_id
        )
        print(json.dumps(result, indent=2))

    elif args.command == "list":
        issues = manager.list_issues(
            status=args.status,
            issue_type=args.issue_type
        )
        for issue in issues:
            prefix = {"epic": "E", "task": "T", "subtask": "S"}.get(issue.issue_type, "?")
            status_marker = {"open": " ", "in_progress": ">", "closed": "x"}.get(issue.status, "?")
            print(f"[{status_marker}] [{prefix}] {issue.id} - {issue.title} (P{issue.priority})")

    elif args.command == "ready":
        issues = manager.ready()
        if issues:
            for issue in issues:
                prefix = {"epic": "E", "task": "T", "subtask": "S"}.get(issue.issue_type, "?")
                print(f"[{prefix}] {issue.id} - {issue.title} (P{issue.priority})")
        else:
            print("No open issues")

    elif args.command == "show":
        result = manager.show(args.issue_id)
        print(json.dumps(result, indent=2))

    elif args.command == "close":
        result = manager.close(args.issue_id, rationale=args.rationale)
        print(json.dumps(result, indent=2))

    elif args.command == "start":
        result = manager.start(args.issue_id)
        print(json.dumps(result, indent=2))

    elif args.command == "stats":
        result = manager.stats()
        print(json.dumps(result, indent=2))

    else:
        parser.print_help()
