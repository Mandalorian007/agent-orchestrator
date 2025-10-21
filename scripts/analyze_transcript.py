#!/usr/bin/env python3
"""
Transcript Analysis CLI
Analyzes and displays Claude Code transcript files with formatted output
"""
import sys
import json
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from apps.observability import analyze_transcript


def format_duration(seconds):
    """Format duration in human-readable format"""
    if seconds is None:
        return "N/A"
    mins, secs = divmod(int(seconds), 60)
    if mins == 0:
        return f"{secs}s"
    return f"{mins}m {secs}s"


def format_timestamp(timestamp):
    """Format timestamp for display"""
    if not timestamp:
        return "N/A"
    # Just show date and time, not full ISO
    return timestamp.split('.')[0].replace('T', ' ')


def print_formatted_analysis(data, show_json=False):
    """Print formatted session analysis"""

    if show_json:
        # Just output JSON
        print(json.dumps(data, indent=2))
        return

    # Formatted output
    print("=" * 80)
    print("SESSION ANALYSIS")
    print("=" * 80)
    print(f"Session ID:     {data.get('session_id', 'N/A')}")
    print(f"Project:        {data.get('project_name', 'N/A')}")
    print(f"Project Path:   {data.get('project_path', 'N/A')}")
    print(f"Started:        {format_timestamp(data.get('started_at'))}")
    print(f"Ended:          {format_timestamp(data.get('ended_at'))}")
    print(f"Duration:       {format_duration(data.get('duration_seconds'))}")

    # Summary
    print("\n" + "-" * 80)
    print("SUMMARY")
    print("-" * 80)
    summary = data.get('summary')
    print(summary if summary else "(no summary)")

    # Tools
    print("\n" + "-" * 80)
    print("TOOLS USED")
    print("-" * 80)
    tools = data.get('tool_calls', {})
    if tools:
        for tool, count in sorted(tools.items(), key=lambda x: -x[1]):
            print(f"  {tool:20s} {count:4d} calls")
    else:
        print("  (no tools used)")

    # Files
    print("\n" + "-" * 80)
    files = data.get('files_modified', [])
    print(f"FILES MODIFIED ({len(files)} files)")
    print("-" * 80)
    if files:
        for file_path in files:
            print(f"  {file_path}")
    else:
        print("  (no files modified)")

    # Tokens
    print("\n" + "-" * 80)
    print("TOKEN USAGE")
    print("-" * 80)
    tokens = data.get('tokens', {})
    print(f"  Input tokens:        {tokens.get('input', 0):,}")
    print(f"  Output tokens:       {tokens.get('output', 0):,}")
    print(f"  Cache read tokens:   {tokens.get('cache_read', 0):,}")
    print(f"  Total tokens:        {tokens.get('total', 0):,}")

    print("\n" + "=" * 80)


def print_usage():
    """Print usage information"""
    print("""
Transcript Analysis CLI

Usage:
    uv run scripts/analyze_transcript.py <transcript.jsonl> [options]

Options:
    --json              Output raw JSON instead of formatted text
    --ai-summary        Generate AI summary (slow, requires Claude CLI)

Examples:
    # Basic analysis with formatted output
    uv run scripts/analyze_transcript.py ~/.claude/transcripts/session.jsonl

    # Get JSON output
    uv run scripts/analyze_transcript.py session.jsonl --json

    # Generate AI-powered summary
    uv run scripts/analyze_transcript.py session.jsonl --ai-summary
""")


def main():
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)

    transcript_path = sys.argv[1]

    # Check if file exists
    if not Path(transcript_path).exists():
        print(f"Error: File not found: {transcript_path}")
        sys.exit(1)

    # Parse options
    show_json = '--json' in sys.argv
    use_ai_summary = '--ai-summary' in sys.argv

    try:
        # Analyze transcript
        if not show_json:
            print(f"Analyzing: {transcript_path}")
            if use_ai_summary:
                print("(Generating AI summary - this may take a moment...)")
            print()

        data = analyze_transcript(transcript_path, include_ai_summary=use_ai_summary)

        # Display results
        print_formatted_analysis(data, show_json=show_json)

    except Exception as e:
        print(f"Error analyzing transcript: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
