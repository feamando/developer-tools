# Tool Reference

API documentation for all developer toolkit tools.

## Core Tools

### path_resolver.py

Provides consistent path resolution across operating modes.

```python
from tools.core.path_resolver import PathResolver

resolver = PathResolver()

# Get toolkit root
root = resolver.get_developer_root()

# Get specific paths
data_dir = resolver.get_data_dir()
sessions_dir = resolver.get_sessions_dir()

# Check mode
mode = resolver.get_mode()  # "developer" | "standalone" | "pm-os"
```

**Environment Variables:**
- `PM_OS_DEVELOPER_ROOT` - Override toolkit root
- `PM_OS_MODE` - Force specific mode

### config_loader.py

Loads and merges configuration from multiple sources.

```python
from tools.core.config_loader import ConfigLoader

loader = ConfigLoader()
config = loader.load()

# Access settings
user_name = config.get("user", {}).get("name")
data_dir = config.get("paths", {}).get("data_dir")
```

**Configuration Sources (priority order):**
1. Environment variables
2. `config.yaml`
3. Built-in defaults

---

## Session Tools

### session_manager.py

CLI for managing development sessions.

**Commands:**

```bash
# Check status
python3 session_manager.py --status

# Create new session
python3 session_manager.py --create "Session Title"

# Save current session
python3 session_manager.py --save --tags "tag1,tag2"

# Load session
python3 session_manager.py --load [SESSION_ID]

# List recent sessions
python3 session_manager.py --list [COUNT]

# Add work log
python3 session_manager.py --log "Completed feature X"

# Record decision
python3 session_manager.py --decision "Decision|Rationale|Alternatives"
```

**Session File Format:**

```yaml
---
id: uuid-string
title: Session Title
created: ISO-8601-timestamp
updated: ISO-8601-timestamp
tags: [tag1, tag2]
status: active|archived
---

## Objectives
- [ ] Pending item
- [x] Completed item

## Decisions
- Decision text

## Work Log
- HH:MM - Log entry
```

### confucius_agent.py

Lightweight note-taking for decisions and context.

```bash
# Add decision
python3 confucius_agent.py --decision "Chose REST over GraphQL"

# Add assumption
python3 confucius_agent.py --assumption "API rate limit is 1000/min"

# Add blocker
python3 confucius_agent.py --blocker "Waiting for API access"

# Add action item
python3 confucius_agent.py --action "Review PR #123"

# List all notes
python3 confucius_agent.py --list
```

---

## Ralph Tools

### ralph_manager.py

Multi-iteration feature development tracking.

**Commands:**

```bash
# Initialize feature
python3 ralph_manager.py init FEATURE_NAME \
  --title "Feature Title" \
  --criteria "Criterion 1" "Criterion 2"

# Check status
python3 ralph_manager.py status FEATURE_NAME

# List all features
python3 ralph_manager.py list

# Record iteration
python3 ralph_manager.py iterate FEATURE_NAME \
  --completed "What was done" \
  --criterion 1

# Complete feature
python3 ralph_manager.py complete FEATURE_NAME
```

**Feature Structure:**

```
data/ralph/feature-name/
├── PLAN.md           # Feature plan
├── PROMPT.md         # Continuation prompt
├── iteration_001.md  # Iteration logs
├── iteration_002.md
└── status.yaml       # Machine-readable status
```

**status.yaml Format:**

```yaml
feature: feature-name
title: Feature Title
status: in_progress|complete
iteration: 3
criteria:
  - text: "Criterion 1"
    completed: true
  - text: "Criterion 2"
    completed: false
```

---

## Quint Tools

### evidence_decay_monitor.py

Tracks evidence freshness for reasoning.

```bash
# Add evidence
python3 evidence_decay_monitor.py add \
  --id "evidence-1" \
  --content "User research shows X"

# Check status
python3 evidence_decay_monitor.py status [EVIDENCE_ID]

# List all evidence
python3 evidence_decay_monitor.py list

# Refresh evidence
python3 evidence_decay_monitor.py refresh EVIDENCE_ID

# Remove expired
python3 evidence_decay_monitor.py prune
```

**Status Levels:**

| Status | Age | Description |
|--------|-----|-------------|
| `ok` | 0-24h | Fresh evidence |
| `warning` | 24-72h | Consider refreshing |
| `critical` | 72-168h | Needs verification |
| `expired` | 168h+ | Should not be used |

**Evidence Format:**

```yaml
id: evidence-1
content: "Evidence content"
created: ISO-8601
updated: ISO-8601
status: ok|warning|critical|expired
source: optional-source
tags: [tag1, tag2]
```

---

## Preflight Tools

### preflight_runner.py

Validates tool installation and health.

```bash
# Quick check (imports only)
python3 preflight_runner.py --quick

# Full check
python3 preflight_runner.py

# List all tools
python3 preflight_runner.py --list

# Check specific category
python3 preflight_runner.py --category session

# Verbose output
python3 preflight_runner.py --verbose
```

**Exit Codes:**
- `0` - All tools passed
- `1` - One or more tools failed
- `2` - Warning (non-critical issues)

### registry.py

Tool definitions for preflight validation.

```python
from tools.preflight.registry import TOOL_REGISTRY

# Get all tools
for category, tools in TOOL_REGISTRY.items():
    for name, info in tools.items():
        print(f"{category}.{name}: {info['description']}")
```

**Registry Format:**

```python
TOOL_REGISTRY = {
    "category": {
        "tool_name": {
            "path": "tools.category.tool_name",
            "description": "What the tool does",
            "entry_point": "main",  # Optional
            "health_check": "check_health"  # Optional
        }
    }
}
```

### result.py

Standard result format for tool operations.

```python
from tools.preflight.result import PreflightResult, ResultStatus

# Create result
result = PreflightResult(
    tool_name="my_tool",
    status=ResultStatus.SUCCESS,
    message="Tool loaded successfully",
    duration_ms=45.2
)

# Check status
if result.is_success():
    print("Passed")
```

**ResultStatus Values:**
- `SUCCESS` - Tool passed all checks
- `WARNING` - Non-critical issue
- `ERROR` - Tool failed
- `SKIPPED` - Tool not checked

---

## Common Patterns

### Error Handling

All tools return structured results:

```python
{
    "success": True|False,
    "message": "Human-readable message",
    "data": { ... },  # Optional payload
    "error": "Error details"  # If success=False
}
```

### CLI Output

Tools output JSON for machine parsing:

```bash
python3 tool.py --json  # JSON output
python3 tool.py         # Human-readable output
```

### Logging

Tools use standard Python logging:

```python
import logging
logging.basicConfig(level=logging.INFO)
```

Set `--verbose` for debug output.
