#!/usr/bin/env python3
"""Remove global hooks - Uninstall agent-orchestrator hooks from ~/.claude/settings.json"""
import json
import sys
from pathlib import Path

SETTINGS_FILE = Path.home() / ".claude" / "settings.json"


def load_json(path):
    """Load JSON file or return None."""
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


def save_json(path, data):
    """Save JSON file with pretty formatting."""
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)
        f.write('\n')


def remove_managed_hooks(settings):
    """Remove all managed hooks. Return count removed."""
    if "hooks" not in settings:
        return 0

    count = 0
    for event_hooks in settings["hooks"].values():
        for matcher_entry in event_hooks:
            if "hooks" in matcher_entry:
                original = len(matcher_entry["hooks"])
                matcher_entry["hooks"] = [
                    h for h in matcher_entry["hooks"]
                    if not h.get("_agent_orchestrator_managed")
                ]
                count += original - len(matcher_entry["hooks"])
    return count


def main():
    settings = load_json(SETTINGS_FILE)
    if not settings:
        print("ℹ️  No settings file found")
        sys.exit(0)

    removed = remove_managed_hooks(settings)
    if removed == 0:
        print("ℹ️  No managed hooks found")
        sys.exit(0)

    save_json(SETTINGS_FILE, settings)
    print(f"✅ Removed {removed} managed hooks from {SETTINGS_FILE}")
    print("\n💡 Restart Claude Code for changes to take effect")


if __name__ == "__main__":
    main()
