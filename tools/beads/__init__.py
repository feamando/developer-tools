"""
Beads Integration Module for PM-OS Developer Toolkit.

Provides wrapper scripts for the bd CLI with automatic integration
to Confucius logging, FPF triggering, and Ralph loops.

Usage:
    from beads import BeadsWrapper

    wrapper = BeadsWrapper()
    wrapper.create("My task", issue_type="task")
    wrapper.close("bd-a1b2", rationale="Completed")
"""

from .beads_wrapper import BeadsWrapper
from .beads_config import get_beads_config, init_beads_project

__all__ = [
    "BeadsWrapper",
    "get_beads_config",
    "init_beads_project",
]

__version__ = "1.0.0"
