# Developer Toolkit Architecture

This document explains how the developer tools work together.

## Design Principles

1. **Self-contained** - All tools work without external PM-OS dependencies
2. **Portable** - Can be extracted to any project
3. **Mode-aware** - Automatically detects operating context
4. **Minimal dependencies** - Only 5 Python packages required

## Operating Modes

The toolkit operates in three modes:

| Mode | Detection | Use Case |
|------|-----------|----------|
| `developer` | `.pm-os-developer` marker | Developing PM-OS itself |
| `standalone` | `.pm-os-standalone` marker | Extracted to other projects |
| `pm-os` | Full PM-OS environment | Legacy compatibility |

Mode is detected by `path_resolver.py` in this order:
1. `PM_OS_MODE` environment variable
2. Marker file presence
3. Default to `standalone`

## Tool Categories

### Core (`tools/core/`)

**path_resolver.py**
- Finds toolkit root via marker files
- Provides consistent paths across modes
- Handles environment variable overrides

**config_loader.py**
- Loads `config.yaml` with smart defaults
- Merges environment variables
- Mode-specific configuration paths

### Session Management (`tools/session/`)

**session_manager.py**
- Creates, loads, saves session files
- YAML frontmatter + markdown body format
- Stores in `data/sessions/`

**confucius_agent.py**
- Lightweight note-taking
- Tracks decisions, assumptions, blockers, actions
- Appends to session or standalone file

Session file format:
```yaml
---
id: abc123
title: Feature Development
created: 2026-01-16T10:00:00Z
tags: [feature, auth]
status: active
---

## Objectives
- [ ] Implement login flow
- [x] Design database schema

## Decisions
- Using JWT for authentication

## Work Log
- 10:00 - Started session
```

### Ralph (`tools/ralph/`)

**ralph_manager.py**
- Multi-iteration feature development
- One acceptance criterion per iteration
- Creates `PLAN.md` and iteration logs

Ralph workflow:
```
init → loop(work → record iteration) → complete
```

Directory structure:
```
data/ralph/my-feature/
├── PLAN.md           # Feature plan with criteria
├── PROMPT.md         # Continuation prompt
├── iteration_001.md  # First iteration log
├── iteration_002.md  # Second iteration log
└── status.yaml       # Progress tracking
```

### Quint/FPF (`tools/quint/`)

**evidence_decay_monitor.py**
- Tracks evidence freshness
- Four status levels: ok, warning, critical, expired
- Configurable decay thresholds

Evidence lifecycle:
```
Created → ok (0-24h) → warning (24-72h) → critical (72-168h) → expired (168h+)
```

### Preflight (`tools/preflight/`)

**registry.py**
- Tool definitions and metadata
- Import paths and descriptions
- Trimmed to developer tools only

**preflight_runner.py**
- Validates tool imports
- Runs optional health checks
- Reports pass/fail status

**result.py**
- Standard result format
- Success, warning, error states
- Timing and metadata

## Data Flow

```
┌─────────────────────────────────────────────────────┐
│                   Claude Code CLI                     │
└───────────────────────┬─────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────┐
│              Agent Commands (.claude/)               │
│  boot-dev, session-save, ralph-init, preflight      │
└───────────────────────┬─────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────┐
│                 Python Tools (tools/)                │
│  path_resolver → config_loader → specific tools     │
└───────────────────────┬─────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────┐
│                  Data Storage (data/)                │
│  sessions/, ralph/, reasoning/                       │
└─────────────────────────────────────────────────────┘
```

## Configuration Hierarchy

1. Environment variables (highest priority)
2. `config.yaml` in toolkit root
3. Tool-specific defaults (lowest priority)

## Error Handling

Tools follow these patterns:
- Return structured results (not exceptions for expected errors)
- Log to stderr, output to stdout
- Exit codes: 0 = success, 1 = error, 2 = warning

## Extension Points

To add a new tool:
1. Create module in appropriate `tools/` subdirectory
2. Add entry to `preflight/registry.py`
3. Create agent command in `.claude/commands/`
4. Update documentation
