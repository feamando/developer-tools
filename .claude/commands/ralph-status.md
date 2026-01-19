# Ralph Status

Check status of a Ralph feature.

## Instructions

### Step 1: Get Status

If feature name provided:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/ralph/ralph_manager.py" status FEATURE_NAME
```

### Step 2: Or List All Features

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/ralph/ralph_manager.py" list
```

### Step 3: Display Status

Report:
- Feature title
- Status (in_progress / complete)
- Progress (X/Y criteria, percentage)
- Current iteration number
- Next unchecked criterion (if in progress)

## Arguments

- `feature`: Feature name (optional)
- If omitted, lists all features

## Example Output

```
Feature: Add Dark Mode Support
Status: in_progress
Progress: 2/5 (40%)
Iteration: 3

Next criterion: [ ] Add theme toggle to settings
```
