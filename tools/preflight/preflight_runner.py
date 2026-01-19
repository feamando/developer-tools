#!/usr/bin/env python3
"""
PM-OS Developer Pre-Flight Check Runner

Verifies all developer tools are working before use.

Usage:
    python3 preflight_runner.py              # Run all checks
    python3 preflight_runner.py --quick      # Import tests only
    python3 preflight_runner.py --list       # List all tools
    python3 preflight_runner.py --category core  # Check specific category

Author: PM-OS Team
Version: 3.0.0-dev
"""

import sys
import os
import json
import argparse
import importlib
import time
from pathlib import Path
from typing import Tuple, List, Optional, Dict, Any
from datetime import datetime

# Add tools directory to path
TOOLS_DIR = Path(__file__).parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from preflight.result import PreflightResult, CategoryResult, ToolResult
from preflight.registry import (
    TOOL_REGISTRY,
    get_categories,
    get_tools_by_category,
    get_tool_count,
)


class PreflightRunner:
    """Runs pre-flight verification checks."""

    def __init__(self, verbose: bool = False, quick: bool = False,
                 categories: Optional[List[str]] = None):
        self.verbose = verbose
        self.quick = quick
        self.categories = categories or get_categories()

    def run(self) -> PreflightResult:
        """Run all pre-flight checks."""
        result = PreflightResult(
            start_time=datetime.now(),
            mode="quick" if self.quick else "full",
        )

        for category in self.categories:
            if category not in TOOL_REGISTRY:
                continue

            cat_result = self._check_category(category)
            result.categories.append(cat_result)

            if not cat_result.success:
                result.success = False

        result.end_time = datetime.now()
        return result

    def _check_category(self, category: str) -> CategoryResult:
        """Check all tools in a category."""
        cat_result = CategoryResult(category=category)
        tools = get_tools_by_category(category)

        for tool_name, tool_meta in tools.items():
            tool_result = self._check_tool(category, tool_name, tool_meta)
            cat_result.tools.append(tool_result)

            if self.verbose:
                status = "PASS" if tool_result.success else "FAIL"
                print(f"  [{status}] {tool_name}")

        return cat_result

    def _check_tool(self, category: str, tool_name: str,
                    tool_meta: Dict[str, Any]) -> ToolResult:
        """Check a single tool."""
        start = time.time()
        result = ToolResult(
            tool_name=tool_name,
            category=category,
            success=True,
        )

        # Check 1: Import test
        passed, msg = self._check_import(tool_meta)
        result.checks_total += 1
        if passed:
            result.checks_passed += 1
        else:
            result.errors.append(msg)
            result.success = False
            result.duration_ms = (time.time() - start) * 1000
            return result

        # Quick mode stops here
        if self.quick:
            result.duration_ms = (time.time() - start) * 1000
            return result

        # Check 2: Classes exist
        if tool_meta.get("classes"):
            passed, msg = self._check_classes(tool_meta)
            result.checks_total += 1
            if passed:
                result.checks_passed += 1
            else:
                result.errors.append(msg)
                result.success = False

        # Check 3: Functions exist
        if tool_meta.get("functions"):
            passed, msg = self._check_functions(tool_meta)
            result.checks_total += 1
            if passed:
                result.checks_passed += 1
            else:
                result.errors.append(msg)
                result.success = False

        result.duration_ms = (time.time() - start) * 1000
        return result

    def _check_import(self, tool_meta: Dict[str, Any]) -> Tuple[bool, str]:
        """Check if module can be imported."""
        module_path = tool_meta.get("module", "")
        if not module_path:
            return True, "No module to import"

        try:
            importlib.import_module(module_path)
            return True, "Import OK"
        except ImportError as e:
            return False, f"Import failed: {e}"
        except Exception as e:
            return False, f"Import error: {e}"

    def _check_classes(self, tool_meta: Dict[str, Any]) -> Tuple[bool, str]:
        """Check if expected classes exist."""
        module_path = tool_meta.get("module", "")
        expected_classes = tool_meta.get("classes", [])

        try:
            module = importlib.import_module(module_path)
            missing = [c for c in expected_classes if not hasattr(module, c)]
            if missing:
                return False, f"Missing classes: {', '.join(missing)}"
            return True, f"Classes OK ({len(expected_classes)})"
        except Exception as e:
            return False, f"Class check failed: {e}"

    def _check_functions(self, tool_meta: Dict[str, Any]) -> Tuple[bool, str]:
        """Check if expected functions exist."""
        module_path = tool_meta.get("module", "")
        expected_functions = tool_meta.get("functions", [])

        try:
            module = importlib.import_module(module_path)
            missing = [f for f in expected_functions if not hasattr(module, f)]
            if missing:
                return False, f"Missing functions: {', '.join(missing)}"
            return True, f"Functions OK ({len(expected_functions)})"
        except Exception as e:
            return False, f"Function check failed: {e}"


def print_report(result: PreflightResult) -> None:
    """Print formatted pre-flight report."""
    print()
    print("=" * 50)
    print("PM-OS Developer Pre-Flight Check")
    print("=" * 50)
    print()

    for cat in result.categories:
        print(f"{cat.category.upper()} ({cat.passed_count}/{cat.total_count})")

        for tool in cat.tools:
            icon = "+" if tool.success else "X"
            msg = f"  {icon} {tool.tool_name}"
            if tool.checks_total > 0:
                msg += f" ({tool.checks_passed}/{tool.checks_total} checks)"
            if tool.errors:
                msg += f" - {tool.errors[0]}"
            print(msg)

        print()

    print("-" * 50)
    print(f"Tools: {result.tools_passed}/{result.tools_total} passed")
    print(f"Duration: {result.duration_ms:.0f}ms")
    print()

    if result.all_errors:
        print("ERRORS:")
        for err in result.all_errors[:5]:
            print(f"  - {err}")
        print()

    print("=" * 50)
    if result.success:
        print("STATUS: READY")
    else:
        print("STATUS: FAILED")
    print("=" * 50)
    print()


def print_tool_list() -> None:
    """Print compact tool inventory."""
    print(f"# PM-OS Developer Tool Inventory")
    print(f"# {get_tool_count()} tools across {len(get_categories())} categories")
    print()

    for category in get_categories():
        tools = get_tools_by_category(category)
        if not tools:
            continue
        print(f"## {category.upper()}")
        for tool_name, meta in tools.items():
            path = meta.get("path", "")
            desc = meta.get("description", "No description")
            print(f"  {path} - {desc}")
        print()


def main():
    parser = argparse.ArgumentParser(description="PM-OS Developer Pre-Flight Check")
    parser.add_argument("--category", "-c", help="Run only specific category")
    parser.add_argument("--json", "-j", action="store_true", help="Output as JSON")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--quick", "-q", action="store_true", help="Quick mode (imports only)")
    parser.add_argument("--list", "-l", action="store_true", help="List all tools")

    args = parser.parse_args()

    if args.list:
        print_tool_list()
        sys.exit(0)

    categories = None
    if args.category:
        if args.category not in TOOL_REGISTRY:
            print(f"Unknown category: {args.category}")
            print(f"Available: {', '.join(get_categories())}")
            sys.exit(1)
        categories = [args.category]

    runner = PreflightRunner(
        verbose=args.verbose,
        quick=args.quick,
        categories=categories,
    )

    result = runner.run()

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print_report(result)

    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
