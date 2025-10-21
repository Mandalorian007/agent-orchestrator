#!/usr/bin/env python3
"""SessionStart hook - fires on session start or resume"""
import json
import sys
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from apps.observability import ObservabilityDB
from apps.common import get_project_info, is_session_observable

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

        # Initialize database
        db = ObservabilityDB()

        # Add or update project
        db.add_or_update_project(project_name, project_path)

        # Record session start
        db.start_session(session_id, project_name, transcript_path)

    except Exception as e:
        # Log error but don't fail the hook
        import traceback
        error_log_file = Path(__file__).parent.parent / "session-start-error.log"
        with open(error_log_file, "a") as f:
            f.write(f"{datetime.now().isoformat()} | ERROR in session-start hook\n")
            f.write(f"Session ID: {session_id}\n")
            f.write(f"Error: {e}\n")
            f.write(f"Traceback:\n{traceback.format_exc()}\n")
            f.write("-" * 80 + "\n")

    sys.exit(0)

if __name__ == "__main__":
    main()
