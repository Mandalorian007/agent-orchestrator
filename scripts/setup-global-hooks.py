#!/usr/bin/env python3
"""Setup global hooks - Install agent-orchestrator hooks to ~/.claude/settings.json

Idempotent: Running multiple times always results in correct state.
Updates existing hooks if configuration changes.
"""
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = PROJECT_ROOT / "hooks"
SETTINGS_FILE = Path.home() / ".claude" / "settings.json"

HOOKS = [
    ("UserPromptSubmit", "", "user-prompt-submit.py"),
    ("PreToolUse", "", "pre-tool-use.py"),
    ("PostToolUse", "", "post-tool-use.py"),
    ("Notification", "", "notification.py"),
    ("Stop", "", "stop.py"),
    ("SubagentStop", "", "subagent-stop.py"),
    ("PreCompact", "", "pre-compact.py"),
    ("SessionStart", "", "session-start.py"),
]


def load_json(path):
    """Load JSON file or return empty dict."""
    if not path.exists():
        return {}
    with open(path) as f:
        return json.load(f)


def save_json(path, data):
    """Save JSON file with pretty formatting."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)
        f.write('\n')


def ensure_hook(settings, event, matcher, hook_script_path):
    """Ensure hook exists with correct config. Remove old versions if present."""
    # Initialize structure
    settings.setdefault("hooks", {}).setdefault(event, [])

    # Remove any old versions of our hook from this event (all matchers)
    for entry in settings["hooks"][event]:
        if "hooks" in entry:
            entry["hooks"] = [h for h in entry["hooks"]
                            if not h.get("_agent_orchestrator_managed")]

    # Find or create matcher entry
    matcher_entry = next((e for e in settings["hooks"][event]
                         if e.get("matcher") == matcher), None)
    if not matcher_entry:
        matcher_entry = {"matcher": matcher, "hooks": []}
        settings["hooks"][event].append(matcher_entry)

    # Build command: uv run --directory <project_root> <relative_hook_script>
    # The --directory flag is needed so uv can find pyproject.toml from any cwd
    # Use relative path since we're specifying the directory
    relative_path = Path(hook_script_path).relative_to(PROJECT_ROOT)
    command = f"uv run --directory {PROJECT_ROOT} {relative_path}"

    # Add our hook
    matcher_entry.setdefault("hooks", []).append({
        "type": "command",
        "command": command,
        "_agent_orchestrator_managed": True
    })


def main():
    # Verify all hook files exist
    missing = [f for _, _, f in HOOKS if not (HOOKS_DIR / f).exists()]
    if missing:
        print(f"❌ Missing hook files: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)

    # Load, update, save
    settings = load_json(SETTINGS_FILE)
    for event, matcher, hook_file in HOOKS:
        hook_path = HOOKS_DIR / hook_file
        ensure_hook(settings, event, matcher, str(hook_path))
    save_json(SETTINGS_FILE, settings)

    print("✅ Hooks installed successfully")
    print(f"   {len(HOOKS)} hooks configured in {SETTINGS_FILE}")
    print("\n💡 Restart Claude Code for changes to take effect")


if __name__ == "__main__":
    main()
