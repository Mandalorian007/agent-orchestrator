# Observability App

Session tracking and analysis for Claude Code using **SQLModel** and asynchronous watcher pattern.

## Purpose

Track what Claude does in every session, analyze transcripts, and provide queryable session history with full type safety.

**Database:** `~/.claude/observability.db` (SQLite with SQLModel ORM)
**Tech Stack:** SQLModel (SQLAlchemy + Pydantic) for type-safe database operations

## How It Works

### Asynchronous Session Tracking

When hooks are installed globally (via `/setup`), sessions are automatically tracked using a non-blocking watcher pattern:

1. **Hook Execution** (`hooks/stop.py` and `hooks/subagent-stop.py`):
   - Fires when Claude finishes responding
   - Creates pending session record in database (< 100ms)
   - Exits immediately without waiting for transcript
   - **Does not analyze** - that happens later

2. **Background Watcher** (`apps/observability/watcher.py`):
   - Polls database for pending/processing sessions
   - Checks if transcript files exist and are stable
   - Analyzes transcripts when ready
   - Updates session records with extracted data
   - Handles reprocessing if transcript changes

3. **Self-Exclusion**:
   - The `agent-orchestrator` project is automatically excluded from observation
   - This prevents infinite loops when generating summaries

### Flow

```
Hook fires → Create pending record → Exit (fast!)
    ↓
Watcher polls → Check transcript exists → Wait for stable
    ↓
Analyze transcript → Extract data → Update DB → Mark completed
```

**Key Benefit:** Hooks don't block Claude, even if transcripts take 9+ seconds to flush to disk

## Components

### analyzer.py

Pure data extraction from JSONL transcripts.

```python
from apps.observability import analyze_transcript, SessionAnalyzer

# Analyze a transcript file
data = analyze_transcript("/path/to/transcript.jsonl", include_ai_summary=False)

# Returns structured data:
{
  "session_id": "...",
  "project_name": "...",
  "duration_seconds": 300,
  "summary": "Modified 2 files...",
  "files_modified": ["file1.py", "file2.py"],
  "tool_calls": {"Read": 5, "Write": 2},
  "tokens": {"input": 1000, "output": 500, "cache_read": 200, "total": 1700}
}
```

**Key Methods:**
- `analyze_transcript(path, include_ai_summary=False)` - Convenience function
- `SessionAnalyzer.to_dict(include_ai_summary=False)` - Export as JSON-serializable dict
- `SessionAnalyzer.generate_basic_summary()` - Fast summary from tool usage
- `SessionAnalyzer.generate_ai_summary()` - AI-powered summary (slow)

### database.py

**SQLModel-based** storage for sessions and projects with full type safety.

```python
from apps.observability import ObservabilityDB, Project, SessionRecord

db = ObservabilityDB()  # Uses ~/.claude/observability.db

# Create pending session (hook does this)
db.create_pending_session("session_id", "project_name", "transcript_path")

# Update session with analyzed data (watcher does this)
db.update_session_data(
    session_id="session_id",
    transcript_mtime=1234567890.0,
    summary="Added feature X",
    files_modified=["file1.py"],
    tool_calls={"Read": 5},
    duration_seconds=120,
    tokens_input=1000,
    tokens_output=500,
    tokens_cache_read=200
)

# Query sessions (returns dicts)
session = db.get_session("session_id")  # Dict[str, Any]
sessions = db.list_sessions(project_name="my-app", limit=10)
projects = db.list_projects()

# Direct model access (type-safe)
from datetime import datetime
new_session = SessionRecord(
    session_id="ses_123",
    project_name="my-app",
    transcript_path="/path/to/transcript.jsonl",
    started_at=datetime.utcnow()
)  # IDE autocomplete + validation!
```

**Type Safety Benefits:**
- IDE autocomplete for all fields
- Pydantic validation on model creation
- Type hints throughout
- Perfect for FastAPI integration (coming soon)

**Key Methods:**
- `create_pending_session()` - Create pending session record (hook uses this)
- `update_session_data()` - Update with analyzed data (watcher uses this)
- `get_sessions_to_check()` - Get sessions needing processing (watcher uses this)
- `get_session()` - Get session details
- `list_sessions()` - Query sessions with filters
- `list_projects()` - List all tracked projects
- `add_or_update_project()` - Upsert project record

### watcher.py

Background service that processes transcript files asynchronously.

```python
from apps.observability import TranscriptWatcher

watcher = TranscriptWatcher()
watcher.run()  # Polls every 2 seconds
```

**Running the Watcher:**

```bash
# Recommended: Start all services (includes watcher)
uv run apps/run.py

# Or standalone for testing
uv run apps/observability/watcher.py
```

**Features:**
- Startup backfill of pending sessions
- File stability detection (waits 3s for mtime to stabilize)
- Automatic reprocessing on transcript updates
- Retry logic with exponential backoff
- Performance: ~288ms per 6.9MB transcript

### cli.py

Command-line interface for querying session data.

```bash
# List all projects
uv run apps/observability/cli.py list-projects

# Show project details
uv run apps/observability/cli.py show-project my-app

# List recent sessions
uv run apps/observability/cli.py list-sessions

# Show session details
uv run apps/observability/cli.py show-session <session-id>

# Show statistics
uv run apps/observability/cli.py stats
```

## Used By

- **hooks/** - `stop.py` and `subagent-stop.py` create pending records
- **watcher.py** - Background service analyzes transcripts and updates DB
- **apps/workflow/** (future) - Workflow engine queries session data for state
- **apps/server/** (future) - Server exposes session data via API and runs watcher

## Database Schema

### projects
- `project_name` (PK)
- `project_path`
- `last_session`
- `total_sessions`
- `is_excluded`

### sessions
- `session_id` (PK)
- `project_name`
- `transcript_path`
- `status` - 'pending', 'processing', 'completed', 'failed'
- `transcript_mtime` - Last processed modification time
- `last_check_at` - Last watcher check timestamp
- `started_at`, `ended_at`, `duration_seconds`
- `summary`, `files_modified`, `tool_calls`
- `tokens_input`, `tokens_output`, `tokens_cache_read`
- `error_message`, `retry_count` - Error tracking

## Design Principles

1. **Non-blocking hooks** - Hooks exit in <100ms, never wait for file I/O
2. **Asynchronous processing** - Watcher handles slow transcript analysis
3. **File modification tracking** - mtime-based reprocessing on updates
4. **Type safety first** - SQLModel provides full type safety with Pydantic validation
5. **Pure data extraction** - analyzer.py returns JSON, no formatting
6. **Self-exclusion** - agent-orchestrator project not observed
7. **Clean interfaces** - Each component exports clear public API

## Troubleshooting

### Sessions Stuck in Pending

- **Watcher not running** - Start it: `uv run apps/observability/watcher.py`
- **Transcript doesn't exist yet** - Watcher will retry automatically
- **Check watcher output** - Shows processing status in real-time

### Database Not Populating

- Make sure hooks are installed: `/setup` command
- Check that you're not in the `agent-orchestrator` project (it's self-excluded)
- Look for errors in `*-error.log` files in project root

### Session Data Missing

- Check session status: `uv run apps/observability/cli.py show-session <id>`
- If status is 'failed', check `error_message` field
- Verify transcript exists: Check `transcript_path` field
- Look for hook errors in `stop-error.log` or `subagent-stop-error.log`

### CLI Not Working

```bash
# Check database exists
ls -la ~/.claude/observability.db

# Check database has data
uv run apps/observability/cli.py stats

# Check for pending sessions
sqlite3 ~/.claude/observability.db "SELECT status, COUNT(*) FROM sessionrecord GROUP BY status;"
```

## More Information

For detailed architecture and design decisions, see:
- **[spec/observability-platform.md](../../spec/observability-platform.md)** - Complete watcher architecture and data flow
