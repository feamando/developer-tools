# Ralph Init

Initialize a new Ralph feature for multi-iteration development.

## Instructions

### Step 1: Initialize Feature

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/ralph/ralph_manager.py" init FEATURE_NAME --title "Feature Title"
```

Replace FEATURE_NAME with a kebab-case identifier (e.g., "add-auth-flow").

### Step 2: Add Acceptance Criteria

If criteria provided, add them:

```bash
python3 "$PM_OS_DEVELOPER_ROOT/tools/ralph/ralph_manager.py" init FEATURE_NAME --title "Title" --criteria "Criterion 1" "Criterion 2" "Criterion 3"
```

### Step 3: Display Created Files

Report:
- Feature path
- PLAN.md location
- PROMPT.md location
- Next steps

## Arguments

- `feature`: Feature name (required)
- `--title`: Human-readable title
- `--criteria`: Acceptance criteria (multiple)

## Ralph Workflow

1. **Init**: Create feature with criteria
2. **Loop**: Work on ONE criterion per iteration
3. **Iteration**: Record what was done
4. **Repeat**: Until all criteria complete

## Example

```bash
/ralph-init add-dark-mode --title "Add Dark Mode Support"
```
