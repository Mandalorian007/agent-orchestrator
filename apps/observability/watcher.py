#!/usr/bin/env python3
"""
Transcript Watcher
Background service that polls for pending sessions and processes transcripts
"""
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from apps.observability import ObservabilityDB, analyze_transcript


class TranscriptWatcher:
    """Background service for processing Claude Code transcripts"""

    def __init__(
        self,
        poll_interval: float = 2.0,
        stability_window: float = 3.0,
        max_retries: int = 30
    ):
        """
        Initialize the watcher

        Args:
            poll_interval: Seconds between polls (default 2.0)
            stability_window: Seconds file must be stable before processing (default 3.0)
            max_retries: Max retry attempts before marking failed (default 30)
        """
        self.db = ObservabilityDB()
        self.poll_interval = poll_interval
        self.stability_window = stability_window
        self.max_retries = max_retries

    def run(self):
        """Main loop - backfill on startup, then poll continuously"""
        print("🔄 Starting transcript watcher...")

        # Backfill on startup
        self.startup_backfill()

        # Start polling loop
        print("👀 Starting watch loop...")
        try:
            while True:
                sessions = self.db.get_sessions_to_check(limit=50)

                if sessions:
                    for session in sessions:
                        self.check_and_process_session(session)

                time.sleep(self.poll_interval)

        except KeyboardInterrupt:
            print("\n🛑 Watcher stopped by user")
        except Exception as e:
            print(f"❌ Watcher error: {e}")
            raise

    def startup_backfill(self):
        """Process all pending sessions on startup (no time limit)"""
        print("🔄 Starting backfill of pending sessions...")

        pending = self.db.get_all_pending_sessions()
        total = len(pending)

        if total == 0:
            print("   No pending sessions found")
            print("✅ Backfill complete")
            return

        print(f"   Found {total} pending session{'s' if total != 1 else ''}")

        for i, session in enumerate(pending, 1):
            session_id_short = session['session_id'][:8]
            print(f"   [{i}/{total}] Processing {session_id_short}...", end=" ")

            self.check_and_process_session(session)

            # Get status after processing
            updated = self.db.get_session(session['session_id'])
            if updated:
                status = updated.get('status', 'unknown')
                print(f"→ {status}")
            else:
                print("→ unknown")

        print("✅ Backfill complete")

    def check_and_process_session(self, session: dict):
        """
        Check if a session needs processing and process if ready

        Args:
            session: Session dictionary from database
        """
        transcript_path = Path(session['transcript_path'])
        session_id = session['session_id']

        # Check if file exists
        if not transcript_path.exists():
            # File doesn't exist yet
            if session['retry_count'] >= self.max_retries:
                self.db.mark_session_failed(
                    session_id,
                    f"Transcript never appeared after {self.max_retries} retries"
                )
            else:
                self.db.increment_retry(session_id)
                self.db.update_last_check(session_id)
            return

        # Get current file mtime
        try:
            current_mtime = transcript_path.stat().st_mtime
        except (OSError, IOError) as e:
            # File disappeared or can't be read
            self.db.update_last_check(session_id)
            return

        stored_mtime = session.get('transcript_mtime')

        # Check if file has been modified since we last processed it
        if stored_mtime is not None and current_mtime == stored_mtime:
            # File unchanged since last processing
            if session['status'] == 'processing':
                # Was processing, now mark as completed
                self.db.update_session_status(session_id, 'completed')
            return  # Nothing to do

        # File is new or has been modified - check if it's stable
        if not self.is_file_stable(transcript_path):
            self.db.update_last_check(session_id)
            return  # Still being written, check again later

        # File is stable - process it!
        self.process_transcript(session_id, transcript_path, current_mtime)

    def is_file_stable(self, path: Path) -> bool:
        """
        Check if file hasn't been modified recently (stable)

        Args:
            path: Path to transcript file

        Returns:
            True if file is stable, False if recently modified
        """
        if not path.exists():
            return False

        try:
            mtime = path.stat().st_mtime
            age = time.time() - mtime

            # File must be unmodified for stability_window seconds
            return age >= self.stability_window

        except (OSError, IOError):
            return False

    def process_transcript(self, session_id: str, path: Path, mtime: float):
        """
        Process or reprocess a transcript file

        Args:
            session_id: Session identifier
            path: Path to transcript file
            mtime: Current file modification time
        """
        try:
            # Mark as processing
            self.db.update_session_status(session_id, 'processing')

            # Analyze transcript (no AI summary for speed)
            data = analyze_transcript(str(path), include_ai_summary=False)

            # Update session with all data
            self.db.update_session_data(
                session_id=session_id,
                transcript_mtime=mtime,
                summary=data['summary'],
                files_modified=data['files_modified'],
                tool_calls=data['tool_calls'],
                duration_seconds=data['duration_seconds'],
                tokens_input=data['tokens']['input'],
                tokens_output=data['tokens']['output'],
                tokens_cache_read=data['tokens']['cache_read'],
                status='completed'
            )

        except Exception as e:
            # Mark as failed with error
            error_msg = f"{type(e).__name__}: {str(e)}"
            self.db.mark_session_failed(session_id, error_msg)
            print(f"   Error processing {session_id[:8]}: {error_msg}")


def main():
    """Entry point for standalone watcher"""
    watcher = TranscriptWatcher(
        poll_interval=2.0,
        stability_window=3.0,
        max_retries=30
    )
    watcher.run()


if __name__ == "__main__":
    main()
