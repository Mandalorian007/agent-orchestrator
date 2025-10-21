#!/usr/bin/env python3
"""Remove global commands - Uninstall agent-orchestrator commands from ~/.claude/commands/agent-orc/"""
import shutil
import sys
from pathlib import Path

GLOBAL_AO_DIR = Path.home() / ".claude" / "commands" / "agent-orc"


def main():
    if not GLOBAL_AO_DIR.exists():
        print("✅ No agent-orchestrator commands directory found")
        return

    # Remove the entire agent-orc directory
    shutil.rmtree(GLOBAL_AO_DIR)

    print("✅ Commands removed successfully")
    print(f"   Removed directory: {GLOBAL_AO_DIR}")
    print("\nRemoved commands:")
    print("   /agent-orc:plan")
    print("   /agent-orc:build")
    print("   /agent-orc:test")
    print("   /agent-orc:review")
    print("   /agent-orc:pr")


if __name__ == "__main__":
    main()
