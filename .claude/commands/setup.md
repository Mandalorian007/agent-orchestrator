Setup the agent orchestrator framework by completing the following steps in order:

## Step 1: Check Dependencies

Verify that required dependencies are installed:
- Python 3.8+
- `uv` (Python package runner)
- `git` (Version control)
- `gh` (GitHub CLI - for PR workflow)

Run the following commands to check:
```bash
python3 --version
uv --version
git --version
gh --version
```

If any tools are missing, inform the user which ones need to be installed:
- **uv**: Python package runner - https://github.com/astral-sh/uv
- **git**: Version control system - https://git-scm.com/
- **gh**: GitHub CLI - https://cli.github.com/

Note: `git` and `gh` are required for the PR workflow command (`/agent-orc:pr`) to function properly.

## Step 2: Setup Global Hooks

Install the global hooks to enable protection and observability:

```bash
uv run scripts/setup-global-hooks.py
```

This installs hooks to `~/.claude/settings.json` that provide:
- Safety protections (blocking dangerous commands)
- Observability (audit logging and session tracking)
- Session management

## Step 3: Setup Global Commands

Install the global workflow commands:

```bash
uv run scripts/setup-global-commands.py
```

This installs commands to `~/.claude/commands/agent-orc/` that provide:
- `/agent-orc:plan` - Create implementation plans
- `/agent-orc:build` - Build/implement features
- `/agent-orc:test` - Run tests
- `/agent-orc:review` - Review code
- `/agent-orc:pr` - Create pull requests

## Step 4: Setup Global Workflows

Install the global workflow definitions:

```bash
uv run scripts/setup-global-workflows.py
```

This installs workflows to `~/.claude/workflows/` that provide:
- `develop-feature` - Full feature development cycle (plan → build → test → review → PR)
- `quick-fix` - Quick bug fix workflow (plan → fix → test → PR)

You can override per-project by creating `.claude/workflows/*.yml`

## Step 5: Start Background Services

Start the observability watcher in a separate terminal:

```bash
uv run apps/run.py
```

This processes session transcripts asynchronously and tracks all Claude Code activity.

Leave it running in the background. Press Ctrl+C to stop when needed.

## Verification

Check that everything is working:

```bash
# Verify database exists
ls -la ~/.claude/observability.db

# Check session tracking
uv run apps/observability/cli.py stats
```
