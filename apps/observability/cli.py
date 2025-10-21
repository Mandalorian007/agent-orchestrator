#!/usr/bin/env python3
"""
Claude Observability CLI
Query and analyze Claude Code session data
"""
import sys
import json
from pathlib import Path
from typing import Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from apps.observability import ObservabilityDB


def print_usage():
    """Print usage information"""
    print("""
Claude Observability CLI

Usage:
    uv run apps/observability/cli.py list-projects          List all projects
    uv run apps/observability/cli.py show-project <name>    Show project details
    uv run apps/observability/cli.py list-sessions [name]   List recent sessions (optionally filter by project)
    uv run apps/observability/cli.py show-session <id>      Show session details
    uv run apps/observability/cli.py stats                  Show overall statistics
""")


def format_duration(seconds: Optional[int]) -> str:
    """Format duration in human-readable format"""
    if seconds is None:
        return "N/A"
    mins, secs = divmod(seconds, 60)
    if mins == 0:
        return f"{secs}s"
    return f"{mins}m {secs}s"


def format_timestamp(timestamp) -> str:
    """Format timestamp for display"""
    if not timestamp:
        return "N/A"

    # Handle both datetime objects and ISO strings
    from datetime import datetime
    if isinstance(timestamp, datetime):
        return timestamp.strftime('%Y-%m-%d %H:%M:%S')

    # Handle ISO string
    return timestamp.split('.')[0].replace('T', ' ')


def cmd_list_projects(db: ObservabilityDB):
    """List all projects"""
    projects = db.list_projects()

    if not projects:
        print("No projects found.")
        return

    print("=" * 80)
    print("PROJECTS")
    print("=" * 80)
    print(f"{'Project Name':<30} {'Sessions':<10} {'Last Session':<20}")
    print("-" * 80)

    for project in projects:
        name = project['project_name']
        sessions = project['total_sessions'] or 0
        last = format_timestamp(project['last_session'])
        print(f"{name:<30} {sessions:<10} {last:<20}")

    print()


def cmd_show_project(db: ObservabilityDB, project_name: str):
    """Show project details"""
    # Get recent sessions for this project
    sessions = db.list_sessions(project_name=project_name, limit=10)

    if not sessions:
        print(f"No sessions found for project: {project_name}")
        return

    print("=" * 80)
    print(f"PROJECT: {project_name}")
    print("=" * 80)
    print(f"Total sessions shown: {len(sessions)}")
    print()
    print("Recent Sessions:")
    print("-" * 80)
    print(f"{'Session ID':<20} {'Duration':<10} {'Files':<8} {'Summary':<40}")
    print("-" * 80)

    for session in sessions:
        session_id = session['session_id'][:18] + ".."
        duration = format_duration(session['duration_seconds'])
        file_count = len(session['files_modified']) if session['files_modified'] else 0
        summary = session['summary'] or "(no summary)"
        summary = summary[:38] + ".." if len(summary) > 40 else summary

        print(f"{session_id:<20} {duration:<10} {file_count:<8} {summary:<40}")

    print()


def cmd_list_sessions(db: ObservabilityDB, project_name: Optional[str] = None):
    """List recent sessions"""
    sessions = db.list_sessions(project_name=project_name, limit=20)

    if not sessions:
        print("No sessions found.")
        return

    print("=" * 80)
    print("RECENT SESSIONS")
    print("=" * 80)
    print(f"{'Session ID':<20} {'Project':<20} {'Duration':<10} {'Files':<8}")
    print("-" * 80)

    for session in sessions:
        session_id = session['session_id'][:18] + ".."
        project = session['project_name'][:18] + ".." if len(session['project_name']) > 20 else session['project_name']
        duration = format_duration(session['duration_seconds'])
        file_count = len(session['files_modified']) if session['files_modified'] else 0

        print(f"{session_id:<20} {project:<20} {duration:<10} {file_count:<8}")

    print()


def cmd_show_session(db: ObservabilityDB, session_id: str):
    """Show session details"""
    session = db.get_session(session_id)

    if not session:
        print(f"Session not found: {session_id}")
        return

    print("=" * 80)
    print("SESSION DETAILS")
    print("=" * 80)
    print(f"Session ID:     {session['session_id']}")
    print(f"Project:        {session['project_name']}")
    print(f"Started:        {format_timestamp(session['started_at'])}")
    print(f"Ended:          {format_timestamp(session['ended_at'])}")
    print(f"Duration:       {format_duration(session['duration_seconds'])}")
    print()
    print("-" * 80)
    print("SUMMARY")
    print("-" * 80)
    print(session['summary'] or "(no summary)")

    print()
    print("-" * 80)
    print(f"FILES MODIFIED ({len(session['files_modified']) if session['files_modified'] else 0} files)")
    print("-" * 80)
    if session['files_modified']:
        for file_path in session['files_modified']:
            print(f"  {file_path}")
    else:
        print("  (no files modified)")

    print()
    print("-" * 80)
    print("TOOLS USED")
    print("-" * 80)
    if session['tool_calls']:
        for tool, count in sorted(session['tool_calls'].items(), key=lambda x: -x[1]):
            print(f"  {tool:20s} {count:4d} calls")
    else:
        print("  (no tools used)")

    print()
    print("-" * 80)
    print("TOKEN USAGE")
    print("-" * 80)
    print(f"  Input tokens:        {session['tokens_input']:,}")
    print(f"  Output tokens:       {session['tokens_output']:,}")
    print(f"  Cache read tokens:   {session['tokens_cache_read']:,}")
    total = (session['tokens_input'] or 0) + (session['tokens_output'] or 0) + (session['tokens_cache_read'] or 0)
    print(f"  Total tokens:        {total:,}")

    print()
    print("-" * 80)
    print(f"Transcript: {session['transcript_path']}")
    print("=" * 80)
    print()


def cmd_stats(db: ObservabilityDB):
    """Show overall statistics"""
    projects = db.list_projects()
    sessions = db.list_sessions(limit=1000)  # Get many sessions for stats

    if not projects:
        print("No data found.")
        return

    total_sessions = sum(p['total_sessions'] or 0 for p in projects)
    total_duration = sum(s['duration_seconds'] or 0 for s in sessions)

    print("=" * 80)
    print("OVERALL STATISTICS")
    print("=" * 80)
    print(f"Total projects:       {len(projects)}")
    print(f"Total sessions:       {total_sessions}")
    print(f"Total session time:   {format_duration(total_duration)}")

    if sessions:
        avg_duration = total_duration // len(sessions)
        print(f"Avg session time:     {format_duration(avg_duration)}")

    print()


def main():
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)

    command = sys.argv[1]
    db = ObservabilityDB()

    if command == "list-projects":
        cmd_list_projects(db)

    elif command == "show-project":
        if len(sys.argv) < 3:
            print("Error: project name required")
            print("Usage: claude_obs.py show-project <project-name>")
            sys.exit(1)
        cmd_show_project(db, sys.argv[2])

    elif command == "list-sessions":
        project_name = sys.argv[2] if len(sys.argv) > 2 else None
        cmd_list_sessions(db, project_name)

    elif command == "show-session":
        if len(sys.argv) < 3:
            print("Error: session ID required")
            print("Usage: claude_obs.py show-session <session-id>")
            sys.exit(1)
        cmd_show_session(db, sys.argv[2])

    elif command == "stats":
        cmd_stats(db)

    else:
        print(f"Unknown command: {command}")
        print_usage()
        sys.exit(1)


if __name__ == "__main__":
    main()
