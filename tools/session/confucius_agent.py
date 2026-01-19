#!/usr/bin/env python3
"""
Confucius Note-Taker - Lightweight context capture during development.

Captures decisions, assumptions, blockers, and actions without overhead.

Usage:
    python3 confucius_agent.py --start "Feature Development"
    python3 confucius_agent.py --status
    python3 confucius_agent.py --capture decision "Use Redis" --rationale "Better performance"
    python3 confucius_agent.py --export

Author: PM-OS Team
Version: 3.0.0-dev
"""

import os
import sys
import json
import argparse
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from core.path_resolver import get_data_path
except ImportError:
    def get_data_path():
        return Path(__file__).parent.parent.parent / "data"


def get_confucius_dir() -> Path:
    """Get confucius data directory."""
    confucius_dir = get_data_path() / "confucius"
    confucius_dir.mkdir(parents=True, exist_ok=True)
    return confucius_dir


def get_state_file() -> Path:
    """Get state file path."""
    return get_confucius_dir() / ".confucius_state.json"


NOTE_TYPES = {
    "decision": "D",
    "assumption": "A",
    "observation": "O",
    "blocker": "B",
    "action": "T",
}


class ConfuciusAgent:
    """Lightweight note-taking agent."""

    def __init__(self):
        self.state_file = get_state_file()
        self.state = self._load_state()

    def _load_state(self) -> Optional[Dict[str, Any]]:
        """Load current state."""
        if self.state_file.exists():
            with open(self.state_file, 'r', encoding='utf-8') as f:
                state = json.load(f)
                if state.get("status") == "active":
                    return state
        return None

    def _save_state(self, state: Dict[str, Any]) -> None:
        """Save state to disk."""
        state["last_updated"] = datetime.now().isoformat()
        with open(self.state_file, 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=2)

    def start_session(self, topic: str) -> Dict[str, Any]:
        """Start a new note-taking session."""
        date_str = datetime.now().strftime("%Y-%m-%d")
        short_id = str(uuid.uuid4())[:8]
        session_id = f"{date_str}-{short_id}"

        self.state = {
            "session_id": session_id,
            "topic": topic,
            "status": "active",
            "created_at": datetime.now().isoformat(),
            "last_updated": datetime.now().isoformat(),
            "notes": {
                "decisions": [],
                "assumptions": [],
                "observations": [],
                "blockers": [],
                "actions": [],
            },
            "counters": {"D": 0, "A": 0, "O": 0, "B": 0, "T": 0},
        }

        self._save_state(self.state)
        return self.state

    def capture_decision(self, title: str, choice: str = "", rationale: str = "",
                         alternatives: List[str] = None) -> Dict[str, Any]:
        """Capture a decision."""
        if not self.state:
            self.start_session("Auto-started")

        self.state["counters"]["D"] += 1
        note_id = f"D{self.state['counters']['D']}"

        decision = {
            "id": note_id,
            "title": title,
            "choice": choice,
            "rationale": rationale,
            "alternatives": alternatives or [],
            "timestamp": datetime.now().isoformat(),
        }

        self.state["notes"]["decisions"].append(decision)
        self._save_state(self.state)
        return decision

    def capture_assumption(self, text: str, source: str = "") -> Dict[str, Any]:
        """Capture an assumption."""
        if not self.state:
            self.start_session("Auto-started")

        self.state["counters"]["A"] += 1
        note_id = f"A{self.state['counters']['A']}"

        assumption = {
            "id": note_id,
            "text": text,
            "source": source,
            "status": "unverified",
            "timestamp": datetime.now().isoformat(),
        }

        self.state["notes"]["assumptions"].append(assumption)
        self._save_state(self.state)
        return assumption

    def capture_blocker(self, text: str, owner: str = "", impact: str = "medium") -> Dict[str, Any]:
        """Capture a blocker."""
        if not self.state:
            self.start_session("Auto-started")

        self.state["counters"]["B"] += 1
        note_id = f"B{self.state['counters']['B']}"

        blocker = {
            "id": note_id,
            "text": text,
            "owner": owner,
            "impact": impact,
            "status": "open",
            "timestamp": datetime.now().isoformat(),
        }

        self.state["notes"]["blockers"].append(blocker)
        self._save_state(self.state)
        return blocker

    def capture_action(self, text: str, owner: str = "", due: str = "") -> Dict[str, Any]:
        """Capture an action item."""
        if not self.state:
            self.start_session("Auto-started")

        self.state["counters"]["T"] += 1
        note_id = f"T{self.state['counters']['T']}"

        action = {
            "id": note_id,
            "text": text,
            "owner": owner,
            "due": due,
            "status": "pending",
            "timestamp": datetime.now().isoformat(),
        }

        self.state["notes"]["actions"].append(action)
        self._save_state(self.state)
        return action

    def capture_observation(self, text: str, category: str = "") -> Dict[str, Any]:
        """Capture an observation."""
        if not self.state:
            self.start_session("Auto-started")

        self.state["counters"]["O"] += 1
        note_id = f"O{self.state['counters']['O']}"

        observation = {
            "id": note_id,
            "text": text,
            "category": category,
            "timestamp": datetime.now().isoformat(),
        }

        self.state["notes"]["observations"].append(observation)
        self._save_state(self.state)
        return observation

    def get_status(self) -> Dict[str, Any]:
        """Get current session status."""
        if not self.state:
            return {"status": "no_active_session"}

        return {
            "status": "active",
            "session_id": self.state["session_id"],
            "topic": self.state["topic"],
            "created_at": self.state["created_at"],
            "decisions": len(self.state["notes"]["decisions"]),
            "assumptions": len(self.state["notes"]["assumptions"]),
            "blockers": len(self.state["notes"]["blockers"]),
            "actions": len(self.state["notes"]["actions"]),
            "observations": len(self.state["notes"]["observations"]),
        }

    def export_markdown(self) -> str:
        """Export notes to markdown."""
        if not self.state:
            return "No active session."

        lines = [
            f"# Confucius Notes: {self.state['topic']}",
            f"Session: {self.state['session_id']}",
            f"Started: {self.state['created_at']}",
            "",
        ]

        # Decisions
        if self.state["notes"]["decisions"]:
            lines.append("## Decisions")
            for d in self.state["notes"]["decisions"]:
                lines.append(f"### [{d['id']}] {d['title']}")
                if d.get('choice'):
                    lines.append(f"**Choice:** {d['choice']}")
                if d.get('rationale'):
                    lines.append(f"**Rationale:** {d['rationale']}")
                lines.append("")

        # Assumptions
        if self.state["notes"]["assumptions"]:
            lines.append("## Assumptions")
            for a in self.state["notes"]["assumptions"]:
                lines.append(f"- [{a['id']}] {a['text']} ({a['status']})")
            lines.append("")

        # Blockers
        if self.state["notes"]["blockers"]:
            lines.append("## Blockers")
            for b in self.state["notes"]["blockers"]:
                owner = f" @{b['owner']}" if b.get('owner') else ""
                lines.append(f"- [{b['id']}] {b['text']}{owner} ({b['status']})")
            lines.append("")

        # Actions
        if self.state["notes"]["actions"]:
            lines.append("## Actions")
            for a in self.state["notes"]["actions"]:
                owner = f" @{a['owner']}" if a.get('owner') else ""
                due = f" due:{a['due']}" if a.get('due') else ""
                lines.append(f"- [{a['id']}] {a['text']}{owner}{due} ({a['status']})")
            lines.append("")

        # Observations
        if self.state["notes"]["observations"]:
            lines.append("## Observations")
            for o in self.state["notes"]["observations"]:
                lines.append(f"- [{o['id']}] {o['text']}")
            lines.append("")

        return "\n".join(lines)

    def end_session(self) -> Optional[Path]:
        """End session and save to markdown."""
        if not self.state:
            return None

        self.state["status"] = "closed"
        self.state["closed_at"] = datetime.now().isoformat()

        md_content = self.export_markdown()
        md_path = get_confucius_dir() / f"{self.state['session_id']}.md"
        md_path.write_text(md_content)

        self._save_state(self.state)
        self.state = None

        return md_path


# Singleton
_agent: Optional[ConfuciusAgent] = None


def get_confucius() -> ConfuciusAgent:
    """Get confucius agent singleton."""
    global _agent
    if _agent is None:
        _agent = ConfuciusAgent()
    return _agent


def main():
    parser = argparse.ArgumentParser(description="Confucius Note-Taker")
    parser.add_argument('--start', type=str, help='Start session with topic')
    parser.add_argument('--status', action='store_true', help='Show status')
    parser.add_argument('--export', action='store_true', help='Export to markdown')
    parser.add_argument('--end', action='store_true', help='End session')
    parser.add_argument('--capture', type=str, choices=['decision', 'assumption', 'blocker', 'action', 'observation'],
                        help='Capture note type')
    parser.add_argument('text', nargs='?', help='Note text')
    parser.add_argument('--rationale', type=str, help='Decision rationale')
    parser.add_argument('--choice', type=str, help='Decision choice')
    parser.add_argument('--owner', type=str, help='Owner')

    args = parser.parse_args()
    agent = get_confucius()

    if args.start:
        state = agent.start_session(args.start)
        print(f"Started session: {state['session_id']}")
        print(f"Topic: {args.start}")

    elif args.status:
        status = agent.get_status()
        if status['status'] == 'active':
            print(f"Session: {status['session_id']}")
            print(f"Topic: {status['topic']}")
            print(f"Notes: {status['decisions']}D {status['assumptions']}A {status['blockers']}B {status['actions']}T {status['observations']}O")
        else:
            print("No active session.")

    elif args.export:
        print(agent.export_markdown())

    elif args.end:
        path = agent.end_session()
        if path:
            print(f"Session saved: {path}")
        else:
            print("No active session.")

    elif args.capture and args.text:
        if args.capture == 'decision':
            note = agent.capture_decision(args.text, args.choice or "", args.rationale or "")
        elif args.capture == 'assumption':
            note = agent.capture_assumption(args.text)
        elif args.capture == 'blocker':
            note = agent.capture_blocker(args.text, args.owner or "")
        elif args.capture == 'action':
            note = agent.capture_action(args.text, args.owner or "")
        elif args.capture == 'observation':
            note = agent.capture_observation(args.text)
        else:
            parser.print_help()
            return

        print(f"Captured [{note['id']}]: {args.text[:50]}...")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
