#!/usr/bin/env python3
"""
Session Manager - Persistent context management for development sessions.

Captures detailed session context to preserve:
- Objectives and progress
- Decisions made with rationale
- Files touched and explored
- Open questions and next steps

Usage:
    python3 session_manager.py --create "Feature Development"
    python3 session_manager.py --status
    python3 session_manager.py --archive

Author: PM-OS Team
Version: 3.0.0-dev
"""

import os
import sys
import re
import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False

try:
    from core.path_resolver import get_sessions_path
except ImportError:
    def get_sessions_path():
        return Path(__file__).parent.parent.parent / "data" / "sessions"


def get_sessions_dir() -> Path:
    """Get sessions directory, creating if needed."""
    sessions_dir = get_sessions_path()
    sessions_dir.mkdir(parents=True, exist_ok=True)
    return sessions_dir


def get_active_dir() -> Path:
    """Get active sessions directory."""
    active_dir = get_sessions_dir() / "active"
    active_dir.mkdir(parents=True, exist_ok=True)
    return active_dir


def get_archive_dir() -> Path:
    """Get archive directory."""
    archive_dir = get_sessions_dir() / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    return archive_dir


def generate_session_id() -> str:
    """Generate a unique session ID."""
    date_str = datetime.now().strftime("%Y-%m-%d")
    active_dir = get_active_dir()
    archive_dir = get_archive_dir()

    existing = list(archive_dir.glob(f"{date_str}-*.md"))
    existing += list(active_dir.glob(f"{date_str}-*.md"))

    seq = 1
    for f in existing:
        match = re.search(r'-(\d+)\.md$', f.name)
        if match:
            seq = max(seq, int(match.group(1)) + 1)

    return f"{date_str}-{seq:03d}"


def parse_frontmatter(content: str) -> tuple:
    """Parse YAML frontmatter from markdown content."""
    if not YAML_AVAILABLE:
        return {}, content

    if content.startswith('---'):
        parts = content.split('---', 2)
        if len(parts) >= 3:
            try:
                frontmatter = yaml.safe_load(parts[1])
                body = parts[2].strip()
                return frontmatter or {}, body
            except yaml.YAMLError:
                pass
    return {}, content


def create_frontmatter(data: Dict[str, Any]) -> str:
    """Create YAML frontmatter string."""
    if not YAML_AVAILABLE:
        return ""
    return f"---\n{yaml.dump(data, default_flow_style=False)}---\n"


class SessionManager:
    """Manages session context persistence."""

    def __init__(self):
        self.current_session_path = get_active_dir() / "current.md"

    def get_current_session(self) -> Optional[Dict[str, Any]]:
        """Load current active session if exists."""
        if self.current_session_path.exists():
            content = self.current_session_path.read_text()
            frontmatter, body = parse_frontmatter(content)
            return {
                'frontmatter': frontmatter,
                'body': body,
                'path': self.current_session_path
            }
        return None

    def create_session(self, title: str, objectives: List[str] = None,
                       tags: List[str] = None) -> str:
        """Create a new session."""
        session_id = generate_session_id()
        now = datetime.now().isoformat()

        frontmatter = {
            'session_id': session_id,
            'title': title,
            'started': now,
            'last_updated': now,
            'status': 'active',
            'tags': tags or [],
            'files_created': [],
            'files_modified': [],
            'files_explored': [],
            'decisions': []
        }

        objectives_md = "\n".join([f"- [ ] {obj}" for obj in (objectives or ["Define objectives"])])

        body = f"""
# Session: {title}

## Objectives
{objectives_md}

## Work Log
<!-- Add timestamped entries as work progresses -->

## Decisions Made
| Decision | Rationale | Alternatives Rejected |
|----------|-----------|----------------------|

## Files Touched
### Created
<!-- Files created during this session -->

### Modified
<!-- Files modified during this session -->

## Open Questions
<!-- Questions that need resolution -->

## Context for Next Session
<!-- Key information for session resumption -->
"""

        content = create_frontmatter(frontmatter) + body
        self.current_session_path.write_text(content)

        print(f"Created session: {session_id}")
        print(f"Title: {title}")
        return session_id

    def update_session(self, updates: Dict[str, Any]) -> bool:
        """Update current session with new information."""
        session = self.get_current_session()
        if not session:
            print("No active session. Create one with --create")
            return False

        frontmatter = session['frontmatter']
        body = session['body']

        frontmatter['last_updated'] = datetime.now().isoformat()

        # Merge list fields
        for field in ['tags', 'files_created', 'files_modified', 'files_explored', 'decisions']:
            if field in updates:
                existing = frontmatter.get(field, [])
                new_items = updates[field]
                if isinstance(new_items, list):
                    frontmatter[field] = list(set(existing + new_items))
                else:
                    frontmatter[field] = existing + [new_items]

        # Update scalar fields
        for field in ['title', 'status']:
            if field in updates:
                frontmatter[field] = updates[field]

        content = create_frontmatter(frontmatter) + body
        self.current_session_path.write_text(content)

        print(f"Updated session: {frontmatter.get('session_id')}")
        return True

    def add_work_log_entry(self, entry: str, timestamp: str = None) -> bool:
        """Add an entry to the work log section."""
        session = self.get_current_session()
        if not session:
            print("No active session.")
            return False

        frontmatter = session['frontmatter']
        body = session['body']

        if not timestamp:
            timestamp = datetime.now().strftime("%H:%M")

        work_log_marker = "## Work Log"
        if work_log_marker in body:
            parts = body.split(work_log_marker, 1)
            next_section = re.search(r'\n## ', parts[1])
            if next_section:
                insert_pos = next_section.start()
                new_entry = f"\n### {timestamp}\n{entry}\n"
                parts[1] = parts[1][:insert_pos] + new_entry + parts[1][insert_pos:]
            else:
                parts[1] += f"\n### {timestamp}\n{entry}\n"
            body = work_log_marker.join(parts)

        frontmatter['last_updated'] = datetime.now().isoformat()
        content = create_frontmatter(frontmatter) + body
        self.current_session_path.write_text(content)

        print(f"Added work log entry at {timestamp}")
        return True

    def add_decision(self, decision: str, rationale: str, alternatives: str = "") -> bool:
        """Add a decision to the session."""
        session = self.get_current_session()
        if not session:
            print("No active session.")
            return False

        frontmatter = session['frontmatter']
        body = session['body']

        decision_record = {
            'decision': decision,
            'rationale': rationale,
            'alternatives': alternatives,
            'timestamp': datetime.now().isoformat()
        }
        frontmatter.setdefault('decisions', []).append(decision_record)

        table_row = f"| {decision} | {rationale} | {alternatives} |"
        decisions_marker = "## Decisions Made"
        if decisions_marker in body:
            table_end = body.find("\n\n", body.find(decisions_marker) + len(decisions_marker))
            if table_end > 0:
                body = body[:table_end] + f"\n{table_row}" + body[table_end:]

        frontmatter['last_updated'] = datetime.now().isoformat()
        content = create_frontmatter(frontmatter) + body
        self.current_session_path.write_text(content)

        print(f"Added decision: {decision[:50]}...")
        return True

    def archive_session(self, summary: str = None) -> Optional[str]:
        """Archive the current session."""
        session = self.get_current_session()
        if not session:
            print("No active session to archive.")
            return None

        frontmatter = session['frontmatter']
        body = session['body']

        frontmatter['status'] = 'archived'
        frontmatter['archived_at'] = datetime.now().isoformat()
        if summary:
            frontmatter['summary'] = summary

        started = datetime.fromisoformat(frontmatter.get('started', datetime.now().isoformat()))
        duration = datetime.now() - started
        frontmatter['duration_minutes'] = int(duration.total_seconds() / 60)

        if summary:
            body = f"\n## Session Summary\n{summary}\n" + body

        content = create_frontmatter(frontmatter) + body

        session_id = frontmatter.get('session_id', generate_session_id())
        archive_path = get_archive_dir() / f"{session_id}.md"
        archive_path.write_text(content)

        self.current_session_path.unlink()

        print(f"Archived session: {session_id}")
        print(f"Duration: {frontmatter['duration_minutes']} minutes")

        return session_id

    def load_session(self, session_id: str = None) -> Optional[Dict[str, Any]]:
        """Load a session by ID or load the most recent."""
        archive_dir = get_archive_dir()

        if session_id:
            archive_path = archive_dir / f"{session_id}.md"
            if archive_path.exists():
                content = archive_path.read_text()
                frontmatter, body = parse_frontmatter(content)
                return {'frontmatter': frontmatter, 'body': body, 'path': archive_path}

            matches = list(archive_dir.glob(f"*{session_id}*.md"))
            if matches:
                content = matches[0].read_text()
                frontmatter, body = parse_frontmatter(content)
                return {'frontmatter': frontmatter, 'body': body, 'path': matches[0]}
        else:
            sessions = sorted(archive_dir.glob("*.md"), reverse=True)
            if sessions:
                content = sessions[0].read_text()
                frontmatter, body = parse_frontmatter(content)
                return {'frontmatter': frontmatter, 'body': body, 'path': sessions[0]}

        return None

    def list_sessions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """List recent sessions."""
        sessions = []
        archive_dir = get_archive_dir()

        if self.current_session_path.exists():
            content = self.current_session_path.read_text()
            frontmatter, _ = parse_frontmatter(content)
            sessions.append({
                'session_id': frontmatter.get('session_id', 'current'),
                'title': frontmatter.get('title', 'Active Session'),
                'date': frontmatter.get('started', '')[:10],
                'status': 'active',
                'tags': frontmatter.get('tags', [])
            })

        for session_file in sorted(archive_dir.glob("*.md"), reverse=True)[:limit]:
            content = session_file.read_text()
            frontmatter, _ = parse_frontmatter(content)
            sessions.append({
                'session_id': frontmatter.get('session_id'),
                'title': frontmatter.get('title', 'Untitled'),
                'date': frontmatter.get('started', '')[:10],
                'status': 'archived',
                'tags': frontmatter.get('tags', []),
                'duration': frontmatter.get('duration_minutes', 0)
            })

        return sessions[:limit]

    def get_status(self) -> Dict[str, Any]:
        """Get current session status."""
        session = self.get_current_session()
        if not session:
            return {'status': 'no_active_session'}

        fm = session['frontmatter']
        started = datetime.fromisoformat(fm.get('started', datetime.now().isoformat()))
        duration = datetime.now() - started

        return {
            'status': 'active',
            'session_id': fm.get('session_id'),
            'title': fm.get('title'),
            'started': fm.get('started'),
            'duration_minutes': int(duration.total_seconds() / 60),
            'tags': fm.get('tags', []),
            'files_created': len(fm.get('files_created', [])),
            'files_modified': len(fm.get('files_modified', [])),
            'decisions': len(fm.get('decisions', []))
        }


# Singleton
_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """Get session manager singleton."""
    global _manager
    if _manager is None:
        _manager = SessionManager()
    return _manager


def main():
    parser = argparse.ArgumentParser(description="Session Manager for Development")
    parser.add_argument('--create', '-c', type=str, help='Create new session with title')
    parser.add_argument('--status', action='store_true', help='Show session status')
    parser.add_argument('--archive', '-a', action='store_true', help='Archive current session')
    parser.add_argument('--list', '-n', type=int, nargs='?', const=10, help='List recent sessions')
    parser.add_argument('--load', '-l', type=str, nargs='?', const='', help='Load session by ID')
    parser.add_argument('--log', type=str, help='Add work log entry')
    parser.add_argument('--decision', type=str, help='Add decision (format: decision|rationale|alternatives)')
    parser.add_argument('--tags', type=str, help='Tags (comma-separated)')
    parser.add_argument('--objectives', type=str, help='Objectives (comma-separated)')

    args = parser.parse_args()
    manager = get_session_manager()

    if args.create:
        objectives = args.objectives.split(',') if args.objectives else None
        tags = args.tags.split(',') if args.tags else None
        manager.create_session(args.create, objectives, tags)

    elif args.status:
        status = manager.get_status()
        if status['status'] == 'active':
            print(f"Active Session: {status['session_id']}")
            print(f"Title: {status['title']}")
            print(f"Duration: {status['duration_minutes']} minutes")
            print(f"Files: {status['files_created']} created, {status['files_modified']} modified")
            print(f"Decisions: {status['decisions']}")
        else:
            print("No active session.")

    elif args.archive:
        manager.archive_session()

    elif args.list is not None:
        sessions = manager.list_sessions(args.list)
        if sessions:
            print("Recent Sessions:\n")
            for s in sessions:
                icon = "●" if s['status'] == 'active' else "○"
                dur = f" ({s.get('duration', '?')}m)" if 'duration' in s else ""
                print(f"  {icon} [{s['session_id']}] {s['title']}{dur}")
                print(f"    {s['date']} | {', '.join(s['tags']) if s['tags'] else 'no tags'}\n")
        else:
            print("No sessions found.")

    elif args.load is not None:
        session = manager.load_session(args.load if args.load else None)
        if session:
            print(f"Session: {session['frontmatter'].get('session_id')}")
            print(f"Title: {session['frontmatter'].get('title')}")
            print(f"\n--- Content ---\n{session['body'][:1000]}")
        else:
            print("Session not found.")

    elif args.log:
        manager.add_work_log_entry(args.log)

    elif args.decision:
        parts = args.decision.split('|')
        manager.add_decision(parts[0], parts[1] if len(parts) > 1 else '', parts[2] if len(parts) > 2 else '')

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
