#!/usr/bin/env python3
"""
SubagentStop hook - fires when Task tools complete
Creates a pending session record for the watcher to process
"""
import json
import sys
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from apps.observability import ObservabilityDB
from apps.common import is_session_observable, get_project_info

def main():
    # Read hook input from stdin
    hook_data = json.load(sys.stdin)

    # Extract properties
    session_id = hook_data.get("session_id", "unknown")
    transcript_path = hook_data.get("transcript_path", "unknown")
    cwd = hook_data.get("cwd", "unknown")

    # Check if session should be observed
    if not is_session_observable(cwd):
        sys.exit(0)

    try:
        # Get project info
        project_name, project_path = get_project_info(cwd)

        # Create pending session - NO WAITING!
        db = ObservabilityDB()
        db.add_or_update_project(project_name, project_path)
        db.create_pending_session(
            session_id=session_id,
            project_name=project_name,
            transcript_path=transcript_path
        )

        # Exit immediately - watcher will process when ready
        sys.exit(0)

    except Exception as e:
        # Log error but don't fail the hook
        import traceback
        error_log_file = Path(__file__).parent.parent / "subagent-stop-error.log"
        with open(error_log_file, "a") as f:
            f.write(f"{datetime.now().isoformat()} | ERROR in subagent-stop hook\n")
            f.write(f"Session ID: {session_id}\n")
            f.write(f"Error: {e}\n")
            f.write(f"Traceback:\n{traceback.format_exc()}\n")
            f.write("-" * 80 + "\n")

        # Still exit cleanly - don't block Claude
        sys.exit(0)

if __name__ == "__main__":
    main()
