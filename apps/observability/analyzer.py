#!/usr/bin/env python3
"""
JSONL Session Analyzer
Pure data extraction from Claude Code transcript JSONL files
Returns structured data for use by other components
"""
import json
import subprocess
from collections import Counter
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any


class SessionAnalyzer:
    def __init__(self):
        self.session_id = None
        self.project_path = None
        self.tool_calls = Counter()
        self.files_modified = set()
        self.assistant_responses = []
        self.timestamps = []
        self.tokens = {'input': 0, 'output': 0, 'cache_read': 0}

    def process_line(self, line):
        """Process a single JSONL line"""
        try:
            data = json.loads(line.strip())

            # Extract basic session info
            if 'sessionId' in data:
                self.session_id = data['sessionId']
            if 'cwd' in data:
                self.project_path = data['cwd']
            if 'timestamp' in data:
                self.timestamps.append(data['timestamp'])

            # Process assistant messages
            if data.get('type') == 'assistant':
                self._process_assistant_message(data.get('message', {}))

        except json.JSONDecodeError:
            pass  # Skip malformed lines

    def _process_assistant_message(self, message):
        """Extract data from assistant messages"""
        # Track token usage
        if 'usage' in message:
            usage = message['usage']
            self.tokens['input'] += usage.get('input_tokens', 0)
            self.tokens['output'] += usage.get('output_tokens', 0)
            self.tokens['cache_read'] += usage.get('cache_read_input_tokens', 0)

        # Process message content
        content = message.get('content', [])
        if not isinstance(content, list):
            return

        for item in content:
            if not isinstance(item, dict):
                continue

            item_type = item.get('type')

            # Track tool calls and file modifications
            if item_type == 'tool_use':
                tool_name = item.get('name')
                if tool_name:
                    self.tool_calls[tool_name] += 1

                    # Track file modifications (Edit/Write only)
                    if tool_name in ['Edit', 'Write']:
                        file_path = item.get('input', {}).get('file_path')
                        if file_path:
                            self.files_modified.add(file_path)

            # Track assistant text responses
            elif item_type == 'text' and message.get('role') == 'assistant':
                text = item.get('text', '').strip()
                if text:
                    self.assistant_responses.append(text)

    def get_duration(self):
        """Calculate session duration in seconds"""
        if len(self.timestamps) < 2:
            return None
        start = datetime.fromisoformat(self.timestamps[0].replace('Z', '+00:00'))
        end = datetime.fromisoformat(self.timestamps[-1].replace('Z', '+00:00'))
        return (end - start).total_seconds()

    def get_project_name(self) -> Optional[str]:
        """Extract project name from path"""
        return Path(self.project_path).name if self.project_path else None

    def get_timestamps(self) -> Dict[str, Optional[str]]:
        """Get start and end timestamps"""
        if not self.timestamps:
            return {"started_at": None, "ended_at": None}
        return {
            "started_at": self.timestamps[0],
            "ended_at": self.timestamps[-1]
        }

    def generate_ai_summary(self) -> Optional[str]:
        """
        Generate AI summary of the session work using Claude CLI

        NOTE: This is optional and may be slow. Use sparingly.
        """
        if not self.assistant_responses:
            return None

        # Combine all assistant responses
        all_responses = "\n\n".join(self.assistant_responses)

        # Create the prompt with character limit instruction
        prompt = """Based on the following assistant responses from a coding session, provide a concise summary of what was accomplished.

IMPORTANT: Keep your entire response under 2000 characters. Be concise but informative.

Format your response as:
## Summary
[2-3 sentences describing the main work done]

## Key Changes
- [Bullet point 1]
- [Bullet point 2]
- [Bullet point 3]

Here are the assistant responses:

"""

        try:
            # Call claude with -p flag to pipe input
            result = subprocess.run(
                ['claude', '-p', prompt],
                input=all_responses,
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                summary = result.stdout.strip()
                # Fallback truncation only if Claude didn't follow instructions
                if len(summary) > 2500:
                    summary = summary[:2497] + "..."
                return summary
            else:
                return None

        except (subprocess.TimeoutExpired, FileNotFoundError, Exception):
            return None

    def _summarize_single_response(self, response: str) -> Optional[str]:
        """
        Summarize a single long response using Claude CLI

        Args:
            response: The assistant response text to summarize

        Returns:
            Concise summary under 2000 characters, or None if failed
        """
        prompt = """Provide a concise summary of the following assistant response.

IMPORTANT: Keep your summary under 2000 characters. Capture the key points and main ideas.

Assistant response to summarize:

"""
        try:
            result = subprocess.run(
                ['claude', '-p', prompt],
                input=response,
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                summary = result.stdout.strip()
                # Fallback truncation only if Claude didn't follow instructions
                if len(summary) > 2500:
                    summary = summary[:2497] + "..."
                return summary
            else:
                # Fallback: just truncate with ellipsis
                return response[:2497] + "..."

        except (subprocess.TimeoutExpired, FileNotFoundError, Exception):
            # Fallback: just truncate with ellipsis
            return response[:2497] + "..."

    def generate_basic_summary(self) -> Optional[str]:
        """
        Generate a basic summary from tool usage and file modifications

        This is fast and doesn't require AI.
        """
        if not self.tool_calls and not self.files_modified:
            return None

        parts = []

        if self.files_modified:
            file_count = len(self.files_modified)
            parts.append(f"Modified {file_count} file(s)")

        if self.tool_calls:
            top_tools = self.tool_calls.most_common(3)
            tool_summary = ", ".join([f"{tool} ({count})" for tool, count in top_tools])
            parts.append(f"Tools used: {tool_summary}")

        return ". ".join(parts) if parts else None

    def to_dict(self, include_ai_summary: bool = False) -> Dict[str, Any]:
        """
        Export all session data as a JSON-serializable dictionary

        Args:
            include_ai_summary: Whether to generate AI summary for multi-message sessions (slow)

        Returns:
            Dictionary with all session data
        """
        duration = self.get_duration()
        timestamps = self.get_timestamps()

        # Smart summary generation
        summary = None

        # Priority 1: Single assistant response - ask Claude to summarize if too long
        if len(self.assistant_responses) == 1:
            response = self.assistant_responses[0]

            # If short enough, use directly
            if len(response) <= 2000:
                summary = response
            else:
                # Ask Claude to create a concise summary
                summary = self._summarize_single_response(response)

        # Priority 2: Multiple responses - ALWAYS generate AI summary
        elif len(self.assistant_responses) > 1:
            summary = self.generate_ai_summary()
            # Fallback to basic text if AI summary fails
            if not summary and self.assistant_responses:
                summary = f"Multi-turn conversation ({len(self.assistant_responses)} messages)"

        # Priority 3: No assistant responses - use basic tool/file summary
        elif self.tool_calls or self.files_modified:
            summary = self.generate_basic_summary()

        return {
            "session_id": self.session_id,
            "project_name": self.get_project_name(),
            "project_path": self.project_path,
            "started_at": timestamps["started_at"],
            "ended_at": timestamps["ended_at"],
            "duration_seconds": int(duration) if duration else None,
            "summary": summary,
            "files_modified": sorted(list(self.files_modified)),
            "tool_calls": dict(self.tool_calls),
            "tokens": {
                "input": self.tokens['input'],
                "output": self.tokens['output'],
                "cache_read": self.tokens['cache_read'],
                "total": sum(self.tokens.values())
            }
        }


def analyze_transcript(transcript_path: str, include_ai_summary: bool = False) -> Dict[str, Any]:
    """
    Convenience function to analyze a transcript file and return structured data

    Args:
        transcript_path: Path to the JSONL transcript file
        include_ai_summary: Whether to generate AI summary (slow, optional)

    Returns:
        Dictionary with all session data
    """
    analyzer = SessionAnalyzer()

    with open(transcript_path, 'r') as f:
        for line in f:
            analyzer.process_line(line)

    return analyzer.to_dict(include_ai_summary=include_ai_summary)
