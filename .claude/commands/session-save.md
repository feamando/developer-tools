# Save Session

Save current development session context.

## Instructions

### Step 1: Check Current Session

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --status
```

### Step 2: If No Active Session, Create One

If no session exists, create one with an appropriate title:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --create "Session Title"
```

### Step 3: Update Session

Add relevant metadata:

```bash
# Add tags
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --save --tags "tag1,tag2"

# Add work log entry
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --log "What was accomplished"

# Add decision
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --decision "Decision|Rationale|Alternatives"
```

### Step 4: Confirm Save

Report the updated session status.

## Arguments

- `--tags`: Comma-separated tags to add
- `--log`: Work log entry text
- `--decision`: Decision in format "decision|rationale|alternatives"
