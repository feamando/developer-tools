# Getting Started with PM-OS Developer Toolkit

This guide walks you through setting up and using the developer toolkit.

## Prerequisites

- Python 3.8 or higher
- pip (Python package manager)
- Claude Code CLI (for agent commands)

## Installation

### Step 1: Run Setup Script

```bash
cd developer
./scripts/setup.sh
```

This will:
- Create `config.yaml` from the example template
- Create `.env` from the example template
- Create data directories (`data/sessions/`, `data/ralph/`, `data/reasoning/`)
- Install Python dependencies

### Step 2: Configure (Optional)

Edit `config.yaml` to customize:

```yaml
mode: developer
user:
  name: "Your Name"

features:
  session_management: true
  ralph_tracking: true
  evidence_decay: true

paths:
  data_dir: "./data"
  sessions_dir: "./data/sessions"
  ralph_dir: "./data/ralph"
```

### Step 3: Boot the Environment

```bash
source scripts/boot.sh
```

This sets up environment variables and validates tools.

## First Session

### 1. Initialize a Session

In Claude Code, run:

```
/session-save
```

Or via command line:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --create "My First Session"
```

### 2. Work on a Feature with Ralph

Start a new feature:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/ralph/ralph_manager.py" init my-feature \
  --title "My New Feature" \
  --criteria "Add login form" "Validate credentials" "Show error messages"
```

Check progress:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/ralph/ralph_manager.py" status my-feature
```

### 3. Save Your Session

Before ending:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --save \
  --tags "feature,authentication" \
  --log "Completed login form implementation"
```

## Tool Discovery

List all available tools:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/preflight/preflight_runner.py" --list
```

Run validation:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/preflight/preflight_runner.py" --quick
```

## Using in Claude Code

The `/boot-dev` command initializes everything automatically. After booting:

1. **Session persistence** - Your context is saved between sessions
2. **Ralph tracking** - Multi-iteration features stay organized
3. **Confucius notes** - Decisions and blockers are recorded
4. **Evidence decay** - Reasoning stays fresh

## Extracting to Another Project

To use the toolkit in a different project:

```bash
./scripts/extract.sh /path/to/project/.developer
```

Then in the target project:

```bash
cd /path/to/project/.developer
./scripts/setup.sh
source scripts/boot.sh
```

## Troubleshooting

### "Module not found" errors

Ensure you've run `source scripts/boot.sh` to set PYTHONPATH.

### Tools not validating

Run full preflight check:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/preflight/preflight_runner.py" --verbose
```

### Environment not detected

Check that the `.pm-os-developer` marker file exists in the developer directory.

## Next Steps

- Read [Architecture](docs/architecture.md) to understand how tools work
- See [Tool Reference](docs/tool-reference.md) for API details
- Check [Portability](docs/portability.md) for extraction options
