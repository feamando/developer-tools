#!/usr/bin/env python3
"""
Roadmap Parser - LLM-based parsing of raw inbox items.

Parses raw Slack mentions into structured roadmap inbox items using
configurable LLM (Gemini by default, Claude for interactive).

Features:
- Extract title, description, acceptance criteria
- Assign priority (P0-P3)
- Detect duplicates/similar items
- Auto-merge similar items

Usage:
    from roadmap.roadmap_parser import RoadmapParser

    parser = RoadmapParser(model="gemini")
    parsed = parser.parse_item(raw_text, context)
    parsed_list = parser.parse_batch(items)

Author: PM-OS Team
Version: 1.0.0
"""

import os
import sys
import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass

# Add paths for imports
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "common" / "tools"))

from roadmap.roadmap_inbox_manager import (
    RoadmapInboxManager,
    TempInboxItem,
    ParsedInboxItem,
)
from roadmap.roadmap_slack_integration import RoadmapSlackIntegration
from roadmap.roadmap_config import get_roadmap_config


# ============================================================================
# PARSING PROMPTS
# ============================================================================

PARSE_PROMPT_TEMPLATE = """You are a technical product manager assistant. Parse the following feature request or bug report into a structured format.

## Raw Input
{raw_text}

## Source Context
- Requester: {requester}
- Classification: {classification}
- Channel: {channel}

## Output Format
Respond with ONLY a JSON object (no markdown, no explanation):
{{
    "title": "Clear, concise title (max 80 chars)",
    "description": "Full description of the feature/bug",
    "acceptance_criteria": ["AC 1", "AC 2", "AC 3"],
    "priority": "P0|P1|P2|P3",
    "category": "feature|bug"
}}

## Priority Guidelines
- P0: Critical/blocking issues, security vulnerabilities
- P1: High-priority features, important bugs
- P2: Normal priority work items
- P3: Nice-to-have, low priority

## Instructions
1. Extract a clear, actionable title
2. Write a comprehensive description
3. Generate 2-5 measurable acceptance criteria
4. Assign priority based on the context
5. Categorize as feature or bug
"""

DUPLICATE_CHECK_PROMPT = """Compare these roadmap inbox items and identify potential duplicates.

## Existing Items
{existing_items}

## New Item
{new_item}

## Output Format
Respond with ONLY a JSON object:
{{
    "is_duplicate": true|false,
    "similar_to": "ri-XXXX" or null,
    "similarity_reason": "explanation" or null,
    "merge_recommendation": "keep_new|keep_existing|merge" or null
}}

Only mark as duplicate if items are clearly about the same thing.
"""


# ============================================================================
# ROADMAP PARSER
# ============================================================================

class RoadmapParser:
    """LLM-based parser for roadmap inbox items."""

    def __init__(self, model: str = "gemini"):
        """
        Initialize parser.

        Args:
            model: LLM to use ("gemini" or "claude")
        """
        self.model = model
        self.config = get_roadmap_config()

    def parse_item(
        self,
        raw_text: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Parse a single raw item through LLM.

        Args:
            raw_text: Raw text from Slack mention
            context: Optional context (requester, classification, etc.)

        Returns:
            Dict with parsed fields (title, description, ac, priority, category)
        """
        context = context or {}

        # Build prompt
        prompt = PARSE_PROMPT_TEMPLATE.format(
            raw_text=raw_text,
            requester=context.get("requester", "Unknown"),
            classification=context.get("classification", "pmos_feature"),
            channel=context.get("channel", "Unknown"),
        )

        # Invoke LLM
        response = self._invoke_llm(prompt)

        if "error" in response:
            # Fallback to simple extraction
            return self._fallback_parse(raw_text, context)

        # Parse JSON response
        try:
            # Clean response - extract JSON if wrapped
            response_text = response.get("response", "")
            json_match = re.search(r'\{[^{}]+\}', response_text, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
            else:
                parsed = json.loads(response_text)

            # Validate and fill defaults
            return {
                "title": parsed.get("title", self._extract_title(raw_text)),
                "description": parsed.get("description", raw_text),
                "acceptance_criteria": parsed.get("acceptance_criteria", []),
                "priority": self._validate_priority(parsed.get("priority", "P2")),
                "category": parsed.get("category", "feature"),
                "model_used": self.model,
                "parsed_at": datetime.now().isoformat(),
            }

        except (json.JSONDecodeError, KeyError):
            return self._fallback_parse(raw_text, context)

    def parse_batch(
        self,
        items: List[TempInboxItem],
        check_duplicates: bool = True
    ) -> List[ParsedInboxItem]:
        """
        Parse multiple items in batch.

        Args:
            items: List of TempInboxItem to parse
            check_duplicates: Whether to check for duplicates

        Returns:
            List of ParsedInboxItem
        """
        manager = RoadmapInboxManager()
        slack = RoadmapSlackIntegration()
        parsed_items = []

        # Get existing items for duplicate checking
        existing_items = manager.get_inbox_items() if check_duplicates else []

        for temp_item in items:
            # Skip non-NEW items
            if temp_item.status != manager.TEMP_STATUS_NEW:
                continue

            # Parse the item
            context = {
                "requester": temp_item.source_user,
                "classification": temp_item.classification,
                "channel": temp_item.source_channel,
            }

            parsed_data = self.parse_item(temp_item.raw_text, context)

            # Check for duplicates
            duplicate_of = None
            if check_duplicates and existing_items:
                duplicate_of = self._check_duplicate(parsed_data, existing_items)

            if duplicate_of:
                # Mark as duplicate - link to existing
                print(f"  Found duplicate: {temp_item.tmp_id} -> {duplicate_of}")
                manager.update_temp_status(temp_item.tmp_id, manager.TEMP_STATUS_PARSED)
                continue

            # Create ParsedInboxItem
            ri_id = manager.generate_inbox_id(f"{temp_item.tmp_id}-{datetime.now().isoformat()}")

            parsed_item = ParsedInboxItem(
                ri_id=ri_id,
                tmp_id=temp_item.tmp_id,
                title=parsed_data["title"],
                description=parsed_data["description"],
                acceptance_criteria=parsed_data["acceptance_criteria"],
                priority=parsed_data["priority"],
                category=parsed_data["category"],
                status=manager.INBOX_STATUS_NEW,
                source_thread_link=temp_item.thread_link,
                created_at=temp_item.created_at,
                parsed_at=datetime.now().isoformat(),
                updated_at=datetime.now().isoformat(),
                source_channel=temp_item.source_channel,
                source_thread_ts=temp_item.source_thread_ts,
            )

            # Add to inbox
            manager.add_parsed_item(parsed_item)
            parsed_items.append(parsed_item)

            # Post Slack notification
            if temp_item.source_channel and temp_item.source_thread_ts:
                slack.post_parsed_reply(
                    channel=temp_item.source_channel,
                    thread_ts=temp_item.source_thread_ts,
                    ri_id=ri_id,
                    title=parsed_item.title
                )

            # Add to existing for subsequent duplicate checks
            existing_items.append(parsed_item)

        return parsed_items

    def detect_duplicates(
        self,
        items: List[ParsedInboxItem]
    ) -> List[Tuple[str, str]]:
        """
        Detect duplicate/similar item pairs.

        Args:
            items: List of ParsedInboxItem to check

        Returns:
            List of (ri_id_1, ri_id_2) tuples that are duplicates
        """
        duplicates = []

        for i, item1 in enumerate(items):
            for item2 in items[i+1:]:
                # Quick similarity check
                if self._are_similar(item1, item2):
                    duplicates.append((item1.ri_id, item2.ri_id))

        return duplicates

    # ========================================================================
    # LLM INVOCATION
    # ========================================================================

    def _invoke_llm(self, prompt: str) -> Dict[str, Any]:
        """Invoke the configured LLM."""
        try:
            sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "common" / "tools" / "util"))
            from model_bridge import invoke_gemini, invoke_claude

            if self.model == "gemini":
                return invoke_gemini(prompt, max_tokens=2000, temperature=0.2)
            else:
                return invoke_claude(prompt, max_tokens=2000, temperature=0.2)

        except ImportError:
            return {"error": "model_bridge not available"}
        except Exception as e:
            return {"error": str(e)}

    # ========================================================================
    # HELPER METHODS
    # ========================================================================

    def _fallback_parse(
        self,
        raw_text: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Fallback parsing when LLM is unavailable."""
        classification = context.get("classification", "pmos_feature")

        return {
            "title": self._extract_title(raw_text),
            "description": raw_text,
            "acceptance_criteria": [],
            "priority": "P2",
            "category": "bug" if "bug" in classification.lower() else "feature",
            "model_used": "fallback",
            "parsed_at": datetime.now().isoformat(),
        }

    def _extract_title(self, raw_text: str) -> str:
        """Extract a title from raw text."""
        # Take first line or first sentence
        lines = raw_text.strip().split('\n')
        first_line = lines[0].strip()

        # Remove common prefixes
        prefixes = [
            "@ngo-slack-connect",
            "PM-OS feature request:",
            "PM-OS bug:",
            "feature:",
            "bug:",
        ]
        for prefix in prefixes:
            if first_line.lower().startswith(prefix.lower()):
                first_line = first_line[len(prefix):].strip()

        # Truncate if too long
        if len(first_line) > 80:
            first_line = first_line[:77] + "..."

        return first_line or "Untitled item"

    def _validate_priority(self, priority: str) -> str:
        """Validate and normalize priority."""
        priority = priority.upper().strip()
        if priority in ["P0", "P1", "P2", "P3"]:
            return priority
        # Try to extract P number
        match = re.search(r'P([0-3])', priority)
        if match:
            return f"P{match.group(1)}"
        return "P2"  # Default

    def _check_duplicate(
        self,
        parsed_data: Dict[str, Any],
        existing_items: List[ParsedInboxItem]
    ) -> Optional[str]:
        """Check if parsed item is duplicate of existing."""
        new_title = parsed_data.get("title", "").lower()

        for existing in existing_items:
            existing_title = existing.title.lower()

            # Simple title similarity check
            if self._string_similarity(new_title, existing_title) > 0.8:
                return existing.ri_id

        return None

    def _are_similar(
        self,
        item1: ParsedInboxItem,
        item2: ParsedInboxItem
    ) -> bool:
        """Check if two items are similar."""
        # Title similarity
        title_sim = self._string_similarity(item1.title.lower(), item2.title.lower())
        if title_sim > 0.7:
            return True

        # Description similarity (if both have substantial descriptions)
        if len(item1.description) > 50 and len(item2.description) > 50:
            desc_sim = self._string_similarity(
                item1.description.lower()[:200],
                item2.description.lower()[:200]
            )
            if desc_sim > 0.6:
                return True

        return False

    def _string_similarity(self, s1: str, s2: str) -> float:
        """Calculate simple string similarity (Jaccard on words)."""
        if not s1 or not s2:
            return 0.0

        words1 = set(s1.split())
        words2 = set(s2.split())

        if not words1 or not words2:
            return 0.0

        intersection = len(words1 & words2)
        union = len(words1 | words2)

        return intersection / union if union > 0 else 0.0


# ============================================================================
# CLI
# ============================================================================

def main():
    """CLI entry point."""
    import argparse

    parser_arg = argparse.ArgumentParser(description="Roadmap Parser - LLM-based parsing")
    parser_arg.add_argument("--parse", action="store_true", help="Parse NEW temp items")
    parser_arg.add_argument("--model", default="gemini", choices=["gemini", "claude"],
                           help="LLM to use (default: gemini)")
    parser_arg.add_argument("--no-duplicates", action="store_true",
                           help="Skip duplicate checking")
    parser_arg.add_argument("--dry-run", action="store_true",
                           help="Show what would be parsed without saving")
    parser_arg.add_argument("--json", action="store_true",
                           help="Output as JSON")

    args = parser_arg.parse_args()

    if args.parse:
        manager = RoadmapInboxManager()
        parser = RoadmapParser(model=args.model)

        # Get NEW temp items
        temp_items = manager.get_temp_items(status=manager.TEMP_STATUS_NEW)

        if not temp_items:
            print("No NEW items to parse")
            return 0

        print(f"Found {len(temp_items)} NEW items to parse")
        print(f"Using model: {args.model}")
        print("-" * 40)

        if args.dry_run:
            for item in temp_items:
                print(f"Would parse: {item.tmp_id}")
                print(f"  Raw: {item.raw_text[:50]}...")
            return 0

        # Parse items
        parsed = parser.parse_batch(
            temp_items,
            check_duplicates=not args.no_duplicates
        )

        if args.json:
            print(json.dumps([p.to_dict() for p in parsed], indent=2))
        else:
            print(f"\nParsed {len(parsed)} items:")
            for item in parsed:
                print(f"  {item.ri_id}: {item.title}")
                print(f"    Priority: {item.priority}, Category: {item.category}")

        return 0

    parser_arg.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
