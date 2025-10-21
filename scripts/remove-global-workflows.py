#!/usr/bin/env python3
"""
Remove Global Workflows

Removes only agent-orchestrator managed workflows from ~/.claude/workflows/
Preserves user-created workflows.
"""
import sys
from pathlib import Path


# Marker to identify agent-orchestrator managed workflows
MARKER = "# Agent Orchestrator Managed Workflow"


def remove_workflows():
    """Remove agent-orchestrator managed workflows (supports namespaced workflows)"""
    workflows_dir = Path.home() / ".claude" / "workflows"

    if not workflows_dir.exists():
        print("✅ No workflows directory found - nothing to remove")
        return

    print("=" * 60)
    print("Agent Orchestrator - Remove Global Workflows")
    print("=" * 60)
    print()
    print(f"Scanning: {workflows_dir}")
    print()

    removed = []
    preserved = []

    # Remove root level managed workflows
    for workflow_file in workflows_dir.glob("*.yml"):
        # Read file
        with open(workflow_file, 'r') as f:
            content = f.read()

        # Check if managed by agent-orchestrator
        if MARKER in content:
            workflow_file.unlink()
            removed.append(workflow_file.name)
        else:
            preserved.append(workflow_file.name)

    # Remove namespaced managed workflows
    for subdir in workflows_dir.iterdir():
        if subdir.is_dir() and not subdir.name.startswith("."):
            namespace = subdir.name
            for workflow_file in subdir.glob("*.yml"):
                full_name = f"{namespace}:{workflow_file.stem}"

                # Read file
                with open(workflow_file, 'r') as f:
                    content = f.read()

                # Check if managed by agent-orchestrator
                if MARKER in content:
                    workflow_file.unlink()
                    removed.append(full_name)
                else:
                    preserved.append(full_name)

            # Remove namespace directory if empty
            if not list(subdir.iterdir()):
                subdir.rmdir()
                print(f"🗑️  Removed empty namespace directory: {namespace}/")

    # Report results
    if removed:
        print("🗑️  Removed workflows:")
        for name in removed:
            print(f"   - {name}")
        print()

    if preserved:
        print("✅ Preserved (user-created):")
        for name in preserved:
            print(f"   ✓ {name}")
        print()

    if removed:
        print(f"✅ Removed {len(removed)} agent-orchestrator workflow(s)")
    else:
        print("✅ No agent-orchestrator workflows found - nothing to remove")

    print()


if __name__ == "__main__":
    try:
        remove_workflows()
    except KeyboardInterrupt:
        print("\n\n❌ Removal cancelled")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
