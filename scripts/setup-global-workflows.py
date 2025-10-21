#!/usr/bin/env python3
"""
Setup Global Workflows

Copies workflow YAML files from agent-orchestrator/workflows/ to ~/.claude/workflows/
Adds marker comments to identify agent-orchestrator managed workflows for clean removal.
"""
import sys
from pathlib import Path
import shutil


# Marker to identify agent-orchestrator managed workflows
MARKER = "# Agent Orchestrator Managed Workflow"


def setup_workflows():
    """Copy workflows to global location (supports namespaced workflows)"""
    # Source: workflows/ in this repo
    project_root = Path(__file__).parent.parent
    workflows_source = project_root / "workflows"

    # Target: ~/.claude/workflows/
    workflows_target = Path.home() / ".claude" / "workflows"

    if not workflows_source.exists():
        print("❌ Error: workflows/ directory not found in project")
        sys.exit(1)

    # Create target directory if it doesn't exist
    workflows_target.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("Agent Orchestrator - Setup Global Workflows")
    print("=" * 60)
    print()
    print(f"Source: {workflows_source}")
    print(f"Target: {workflows_target}")
    print()

    installed = []
    updated = []
    skipped = []

    # Copy root level workflows
    for workflow_file in workflows_source.glob("*.yml"):
        workflow_name = workflow_file.name
        target_file = workflows_target / workflow_name

        # Read source content
        with open(workflow_file, 'r') as f:
            content = f.read()

        # Check if workflow already exists
        if target_file.exists():
            # Read existing file
            with open(target_file, 'r') as f:
                existing = f.read()

            # Check if it's managed by us
            if MARKER in existing:
                # Update it
                with open(target_file, 'w') as f:
                    f.write(content)
                updated.append(workflow_name)
            else:
                # User-created workflow, don't overwrite
                skipped.append(workflow_name)
        else:
            # Install new workflow
            with open(target_file, 'w') as f:
                f.write(content)
            installed.append(workflow_name)

    # Copy namespaced workflows (1 level deep)
    for subdir in workflows_source.iterdir():
        if subdir.is_dir() and not subdir.name.startswith("."):
            namespace = subdir.name
            target_namespace_dir = workflows_target / namespace
            target_namespace_dir.mkdir(parents=True, exist_ok=True)

            for workflow_file in subdir.glob("*.yml"):
                workflow_name = workflow_file.name
                full_name = f"{namespace}:{workflow_file.stem}"
                target_file = target_namespace_dir / workflow_name

                # Read source content
                with open(workflow_file, 'r') as f:
                    content = f.read()

                # Check if workflow already exists
                if target_file.exists():
                    # Read existing file
                    with open(target_file, 'r') as f:
                        existing = f.read()

                    # Check if it's managed by us
                    if MARKER in existing:
                        # Update it
                        with open(target_file, 'w') as f:
                            f.write(content)
                        updated.append(full_name)
                    else:
                        # User-created workflow, don't overwrite
                        skipped.append(full_name)
                else:
                    # Install new workflow
                    with open(target_file, 'w') as f:
                        f.write(content)
                    installed.append(full_name)

    # Report results
    if installed:
        print("✅ Installed workflows:")
        for name in installed:
            print(f"   + {name}")
        print()

    if updated:
        print("🔄 Updated workflows:")
        for name in updated:
            print(f"   ↻ {name}")
        print()

    if skipped:
        print("⏭️  Skipped (user-created):")
        for name in skipped:
            print(f"   - {name}")
        print()

    total = len(installed) + len(updated)
    if total > 0:
        print(f"✅ Setup complete! {total} workflow(s) ready")
    else:
        print("✅ No changes needed")

    print()
    print("Workflows are available globally in all projects.")
    print("Override per-project by creating .claude/workflows/ or .claude/workflows/<namespace>/")
    print()


if __name__ == "__main__":
    try:
        setup_workflows()
    except KeyboardInterrupt:
        print("\n\n❌ Setup cancelled")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
