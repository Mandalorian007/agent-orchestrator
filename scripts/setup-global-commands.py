#!/usr/bin/env python3
"""Setup global commands - Install agent-orchestrator commands to ~/.claude/commands/agent-orc/

Idempotent: Running multiple times always results in correct state.
Users can override commands at the project level in .claude/commands/agent-orc/
"""
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COMMANDS_SRC_DIR = PROJECT_ROOT / "commands" / "agent-orc"
GLOBAL_COMMANDS_DIR = Path.home() / ".claude" / "commands" / "agent-orc"

COMMANDS = [
    "plan.md",
    "build.md",
    "test.md",
    "review.md",
    "pr.md",
]


def main():
    # Verify source directory exists
    if not COMMANDS_SRC_DIR.exists():
        print(f"❌ Commands source directory not found: {COMMANDS_SRC_DIR}", file=sys.stderr)
        sys.exit(1)

    # Verify all command files exist
    missing = [f for f in COMMANDS if not (COMMANDS_SRC_DIR / f).exists()]
    if missing:
        print(f"❌ Missing command files: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)

    # Create global commands directory with agent-orc namespace
    GLOBAL_COMMANDS_DIR.mkdir(parents=True, exist_ok=True)

    # Copy each command file
    installed = []
    for command_file in COMMANDS:
        src = COMMANDS_SRC_DIR / command_file
        dst = GLOBAL_COMMANDS_DIR / command_file
        shutil.copy2(src, dst)
        installed.append(command_file)

    print("✅ Commands installed successfully")
    print(f"   {len(installed)} commands installed to {GLOBAL_COMMANDS_DIR}")
    print("\nInstalled commands:")
    for cmd in installed:
        cmd_name = cmd.replace(".md", "")
        print(f"   /agent-orc:{cmd_name}")
    print("\n💡 Users can override these commands by creating .claude/commands/agent-orc/ in their project")


if __name__ == "__main__":
    main()
