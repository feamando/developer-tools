# Load Session

Load a previous development session.

## Instructions

### Step 1: List Recent Sessions

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --list 10
```

### Step 2: Load Specific Session

If user provides a session ID:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --load SESSION_ID
```

If no ID provided, load most recent:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/session/session_manager.py" --load
```

### Step 3: Display Context

Read the loaded session content and summarize:
- Objectives (completed and pending)
- Key decisions made
- Files touched
- Open questions
- Context for continuation

## Arguments

- Session ID (optional): Specific session to load
- If omitted, loads most recent archived session
