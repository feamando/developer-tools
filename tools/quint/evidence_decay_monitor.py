#!/usr/bin/env python3
"""
Evidence Decay Monitor - Track evidence freshness for FPF reasoning.

Monitors evidence items and alerts when they become stale.

Usage:
    python3 evidence_decay_monitor.py --status
    python3 evidence_decay_monitor.py --report
    python3 evidence_decay_monitor.py --add "Evidence title" --expires 2026-03-01

Author: PM-OS Team
Version: 3.0.0-dev
"""

import os
import sys
import json
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from core.path_resolver import get_reasoning_path
except ImportError:
    def get_reasoning_path():
        return Path(__file__).parent.parent.parent / "data" / "reasoning"


def get_evidence_dir() -> Path:
    """Get evidence directory."""
    evidence_dir = get_reasoning_path() / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    return evidence_dir


def get_evidence_file() -> Path:
    """Get evidence registry file."""
    return get_evidence_dir() / "evidence_registry.json"


class EvidenceItem:
    """Represents a piece of evidence."""

    def __init__(self, id: str, title: str, source: str, created: str,
                 expires: str, category: str = "general", notes: str = ""):
        self.id = id
        self.title = title
        self.source = source
        self.created = datetime.fromisoformat(created)
        self.expires = datetime.fromisoformat(expires)
        self.category = category
        self.notes = notes

    @property
    def days_until_expiry(self) -> int:
        """Days until evidence expires."""
        return (self.expires - datetime.now()).days

    @property
    def status(self) -> str:
        """Get status: ok, warning, critical, expired."""
        days = self.days_until_expiry
        if days < 0:
            return "expired"
        elif days <= 7:
            return "critical"
        elif days <= 14:
            return "warning"
        return "ok"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "title": self.title,
            "source": self.source,
            "created": self.created.isoformat(),
            "expires": self.expires.isoformat(),
            "category": self.category,
            "notes": self.notes
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EvidenceItem':
        """Create from dictionary."""
        return cls(
            id=data["id"],
            title=data["title"],
            source=data["source"],
            created=data["created"],
            expires=data["expires"],
            category=data.get("category", "general"),
            notes=data.get("notes", "")
        )


class EvidenceMonitor:
    """Monitors evidence freshness."""

    def __init__(self):
        self.evidence_file = get_evidence_file()
        self.evidence: List[EvidenceItem] = []
        self._load()

    def _load(self):
        """Load evidence from file."""
        if self.evidence_file.exists():
            data = json.loads(self.evidence_file.read_text())
            self.evidence = [EvidenceItem.from_dict(e) for e in data.get("items", [])]

    def _save(self):
        """Save evidence to file."""
        data = {
            "last_updated": datetime.now().isoformat(),
            "items": [e.to_dict() for e in self.evidence]
        }
        self.evidence_file.write_text(json.dumps(data, indent=2))

    def add_evidence(self, title: str, source: str, expires: str,
                     category: str = "general", notes: str = "") -> EvidenceItem:
        """Add new evidence item."""
        # Generate ID
        idx = len(self.evidence) + 1
        id = f"E{idx:03d}"

        item = EvidenceItem(
            id=id,
            title=title,
            source=source,
            created=datetime.now().isoformat(),
            expires=expires,
            category=category,
            notes=notes
        )

        self.evidence.append(item)
        self._save()
        return item

    def get_all(self) -> List[EvidenceItem]:
        """Get all evidence items."""
        return self.evidence

    def get_expiring(self, days: int = 14) -> List[EvidenceItem]:
        """Get evidence expiring within N days."""
        return [e for e in self.evidence if e.days_until_expiry <= days]

    def get_expired(self) -> List[EvidenceItem]:
        """Get expired evidence."""
        return [e for e in self.evidence if e.status == "expired"]

    def get_status(self) -> Dict[str, Any]:
        """Get overall status."""
        expired = len(self.get_expired())
        critical = len([e for e in self.evidence if e.status == "critical"])
        warning = len([e for e in self.evidence if e.status == "warning"])
        ok = len([e for e in self.evidence if e.status == "ok"])

        return {
            "total": len(self.evidence),
            "expired": expired,
            "critical": critical,
            "warning": warning,
            "ok": ok,
            "overall_status": "expired" if expired > 0 else "critical" if critical > 0 else "warning" if warning > 0 else "ok"
        }

    def generate_report(self) -> str:
        """Generate markdown report."""
        status = self.get_status()
        lines = [
            "# Evidence Decay Report",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "",
            "## Summary",
            f"- Total: {status['total']}",
            f"- Expired: {status['expired']}",
            f"- Critical (<7 days): {status['critical']}",
            f"- Warning (<14 days): {status['warning']}",
            f"- OK: {status['ok']}",
            "",
        ]

        # Expired
        expired = self.get_expired()
        if expired:
            lines.append("## Expired Evidence")
            for e in expired:
                lines.append(f"- **[{e.id}]** {e.title}")
                lines.append(f"  - Source: {e.source}")
                lines.append(f"  - Expired: {e.expires.strftime('%Y-%m-%d')}")
            lines.append("")

        # Critical
        critical = [e for e in self.evidence if e.status == "critical"]
        if critical:
            lines.append("## Critical (Expiring <7 days)")
            for e in critical:
                lines.append(f"- **[{e.id}]** {e.title} (expires {e.expires.strftime('%Y-%m-%d')})")
            lines.append("")

        # Warning
        warning = [e for e in self.evidence if e.status == "warning"]
        if warning:
            lines.append("## Warning (Expiring <14 days)")
            for e in warning:
                lines.append(f"- **[{e.id}]** {e.title} (expires {e.expires.strftime('%Y-%m-%d')})")
            lines.append("")

        return "\n".join(lines)


# Singleton
_monitor: Optional[EvidenceMonitor] = None


def get_evidence_monitor() -> EvidenceMonitor:
    """Get evidence monitor singleton."""
    global _monitor
    if _monitor is None:
        _monitor = EvidenceMonitor()
    return _monitor


def main():
    parser = argparse.ArgumentParser(description="Evidence Decay Monitor")
    parser.add_argument('--status', action='store_true', help='Show status')
    parser.add_argument('--report', action='store_true', help='Generate report')
    parser.add_argument('--list', action='store_true', help='List all evidence')
    parser.add_argument('--add', type=str, help='Add evidence with title')
    parser.add_argument('--source', type=str, help='Evidence source')
    parser.add_argument('--expires', type=str, help='Expiration date (YYYY-MM-DD)')
    parser.add_argument('--category', type=str, default='general', help='Category')

    args = parser.parse_args()
    monitor = get_evidence_monitor()

    if args.status:
        status = monitor.get_status()
        icons = {"expired": "🔴", "critical": "🟠", "warning": "🟡", "ok": "🟢"}
        print(f"Evidence Status: {icons[status['overall_status']]} {status['overall_status'].upper()}")
        print(f"  Total: {status['total']}")
        print(f"  Expired: {status['expired']}")
        print(f"  Critical: {status['critical']}")
        print(f"  Warning: {status['warning']}")
        print(f"  OK: {status['ok']}")

    elif args.report:
        print(monitor.generate_report())

    elif args.list:
        evidence = monitor.get_all()
        if evidence:
            print("Evidence Items:\n")
            for e in evidence:
                status_icon = {"expired": "🔴", "critical": "🟠", "warning": "🟡", "ok": "🟢"}[e.status]
                print(f"  {status_icon} [{e.id}] {e.title}")
                print(f"     Expires: {e.expires.strftime('%Y-%m-%d')} ({e.days_until_expiry} days)")
                print(f"     Source: {e.source}\n")
        else:
            print("No evidence items.")

    elif args.add:
        if not args.source or not args.expires:
            print("Error: --source and --expires required with --add")
            sys.exit(1)
        item = monitor.add_evidence(args.add, args.source, args.expires, args.category)
        print(f"Added evidence [{item.id}]: {item.title}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
