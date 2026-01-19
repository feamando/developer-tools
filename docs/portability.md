# Portability Guide

How to extract and use the developer toolkit in other projects.

## Extraction Methods

### Method 1: Extract Script (Recommended)

```bash
cd /path/to/pm-os/developer
./scripts/extract.sh /path/to/target/project/.developer
```

The script:
1. Copies all tool files
2. Renames marker to `.pm-os-standalone`
3. Updates configuration for standalone mode
4. Creates empty data directories

### Method 2: Manual Copy

```bash
cp -r /path/to/pm-os/developer /your/project/.developer
cd /your/project/.developer

# Update marker file
mv .pm-os-developer .pm-os-standalone

# Run setup
./scripts/setup.sh
```

## Post-Extraction Setup

1. **Run setup script**
   ```bash
   cd /your/project/.developer
   ./scripts/setup.sh
   ```

2. **Configure for your project**
   ```bash
   # Edit config.yaml
   vim config.yaml
   ```

3. **Boot the environment**
   ```bash
   source scripts/boot.sh
   ```

## Standalone vs Developer Mode

| Feature | Developer Mode | Standalone Mode |
|---------|----------------|-----------------|
| Marker file | `.pm-os-developer` | `.pm-os-standalone` |
| Data location | `data/` | `data/` |
| PM-OS integration | Yes | No |
| Updates from PM-OS | Manual sync | N/A |

## Customization

### Custom Data Directory

Edit `config.yaml`:

```yaml
paths:
  data_dir: "/custom/path/data"
  sessions_dir: "/custom/path/sessions"
```

Or set environment variables:

```bash
export PM_OS_DATA_DIR="/custom/path/data"
```

### Removing Unused Tools

If you don't need all tools, you can remove them:

1. Delete the tool directory (e.g., `tools/quint/`)
2. Remove from `preflight/registry.py`
3. Delete corresponding `.claude/commands/` file

### Adding Project-Specific Tools

1. Create new module in `tools/`
2. Add to registry:
   ```python
   # In preflight/registry.py
   "custom": {
       "my_tool": {
           "path": "tools.custom.my_tool",
           "description": "My custom tool",
           "entry_point": "main"
       }
   }
   ```
3. Create agent command if needed

## Git Integration

### Recommended .gitignore

Add to your project's `.gitignore`:

```gitignore
# Developer toolkit data
.developer/data/
.developer/config.yaml
.developer/.env

# Keep structure but not content
!.developer/data/.gitkeep
```

### What to Commit

- All `tools/` source code
- All `.claude/commands/`
- All `scripts/`
- `requirements.txt`
- `config.yaml.example`
- `.env.example`
- Documentation

### What NOT to Commit

- `data/` contents (sessions, ralph features)
- `config.yaml` (may contain local paths)
- `.env` (may contain API keys)

## Syncing Updates from PM-OS

If PM-OS tools are updated and you want those changes:

```bash
# From your standalone installation
cd /your/project/.developer

# Backup your customizations
cp config.yaml config.yaml.backup

# Re-extract
/path/to/pm-os/developer/scripts/extract.sh .

# Restore customizations
cp config.yaml.backup config.yaml
```

## Troubleshooting

### Tools not found after extraction

Ensure `PYTHONPATH` includes the tools directory:

```bash
source scripts/boot.sh
echo $PYTHONPATH
```

### Mode detection wrong

Check marker file exists:

```bash
ls -la .pm-os-*
```

Should show `.pm-os-standalone` for extracted installations.

### Import errors

Run preflight to diagnose:

```bash
python3 tools/preflight/preflight_runner.py --verbose
```

## Use Cases

### Team Development Environment

Extract to a shared location:

```bash
./scripts/extract.sh /shared/team/.developer
```

Each team member boots from the shared location.

### Project Template

Include in your project template:

```
my-project-template/
├── src/
├── tests/
├── .developer/     # Extracted toolkit
└── README.md
```

### CI/CD Integration

In your pipeline:

```yaml
steps:
  - name: Setup developer tools
    run: |
      source .developer/scripts/boot.sh
      python3 $PM_OS_DEVELOPER_ROOT/tools/preflight/preflight_runner.py --quick
```
