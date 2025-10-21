# Observability Platform Spec

## Overview

A local, project-level observability platform for tracking Claude Code sessions within specific projects. Provides automated session summaries, tool usage analytics, and file modification tracking using JSONL transcript analysis.

## Project-Level Observability

**Core Concept**: Observability is scoped to individual projects (identified by the project directory name). This enables:

- **Project isolation**: Each project has its own session history
- **Contextual summaries**: "What did Claude do in project X?"
- **Self-exclusion**: The `agent-orchestrator` project itself should NOT be observed to avoid infinite loops (observing the observer)

**The Self-Observation Problem**:
When running the summary analyzer in this project, it spawns a new Claude session (via `claude -p`), which would trigger another observation cycle, creating nested chains. Solution: Explicitly exclude `agent-orchestrator` from observation.

## Goals

- Provide project-scoped visibility into Claude Code activity
- Store all data locally on the computer (no cloud/external state)
- Generate AI-powered summaries of session work
- Enable querying by project → session → summary hierarchy
- Avoid observing the observability system itself

## Architecture

### Current Implementation

**Component Overview**:
- **Stop & SubagentStop Hooks** (`hooks/stop.py`, `hooks/subagent-stop.py`): Fast, non-blocking hooks that create pending session records (both hooks fire for same session_id, handled via idempotent database operations)
- **Transcript Watcher** (`apps/observability/watcher.py`): Background service that polls for and processes transcripts
- **SQLite Database** (`~/.claude/observability.db`): Persistent storage with SQLModel ORM
- **JSONL Analyzer** (`apps/observability/analyzer.py`): Extracts session metadata and generates smart summaries from transcript files

### Database Schema

#### Projects Table
```python
class Project(SQLModel, table=True):
    project_name: str = Field(primary_key=True)
    project_path: str
    last_session: Optional[datetime] = None
    total_sessions: int = Field(default=0)
    is_excluded: bool = Field(default=False)
```

#### Sessions Table
```python
class SessionRecord(SQLModel, table=True):
    session_id: str = Field(primary_key=True)
    project_name: str = Field(index=True)
    transcript_path: str

    # Status tracking
    status: str = Field(default="pending", index=True)
    # Values: 'pending', 'processing', 'completed', 'failed'

    # File state tracking
    transcript_mtime: Optional[float] = None  # Last mtime processed
    last_check_at: Optional[datetime] = None  # Last file check time

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: datetime
    ended_at: Optional[datetime] = None

    # Session data (populated after processing)
    duration_seconds: Optional[int] = None
    summary: Optional[str] = None
    files_modified: Optional[str] = None  # JSON array
    tool_calls: Optional[str] = None      # JSON object
    tokens_input: int = Field(default=0)
    tokens_output: int = Field(default=0)
    tokens_cache_read: int = Field(default=0)

    # Error tracking
    error_message: Optional[str] = None
    retry_count: int = Field(default=0)
```

**Key Fields**:
- `status`: Tracks session lifecycle (pending → processing → completed/failed)
- `transcript_mtime`: File modification time when last processed (enables reprocessing on updates)
- `last_check_at`: Last time watcher checked this session (for retry logic)

## Data Flow

### Hook → Database → Watcher Architecture

**The Challenge**: SubagentStop hook fires immediately when a session ends, but Claude Code doesn't flush the transcript to disk until several seconds later (can be 9+ seconds for short sessions, longer for complex ones).

**The Solution**: Asynchronous processing with file modification time (mtime) tracking.

### Flow Diagram

```
1. Both Hooks Fire (SubagentStop + Stop)
   ↓
   Check if observable → Create pending record in DB (idempotent) → Exit immediately (no blocking!)
   Note: Both hooks fire for same session_id (~10 seconds apart), second hook skips silently

2. Background Watcher (polls every 2 seconds)
   ↓
   Query DB for sessions needing check → Check each transcript file

3. For Each Session:
   ↓
   File exists? → Yes → Check mtime
   ↓                     ↓
   No → Retry later      mtime changed since last process?
                         ↓                    ↓
                         Yes → Reprocess      No → Skip (already processed)

4. Processing:
   ↓
   Check file stable (mtime unchanged for 3+ seconds)
   ↓
   Analyze transcript → Update DB with data + new mtime → Mark completed
```

### Detailed Steps

#### 1. Hook Execution (Fast!)
```python
# hooks/subagent-stop.py
def main():
    hook_data = json.load(sys.stdin)

    # Quick validation
    if not is_session_observable(cwd):
        sys.exit(0)

    # Create pending record - NO WAITING
    db = ObservabilityDB()
    db.create_pending_session(
        session_id=session_id,
        project_name=project_name,
        transcript_path=transcript_path
    )

    sys.exit(0)  # Exit in <100ms
```

#### 2. Watcher Service (Runs Continuously)
```python
# apps/observability/watcher.py
def run(self):
    # Backfill on startup (fast: 288ms per 6.9MB file)
    self.startup_backfill()

    # Poll loop
    while True:
        sessions = self.db.get_sessions_to_check()
        for session in sessions:
            self.check_and_process_session(session)
        time.sleep(2.0)
```

#### 3. Session Processing
```python
def check_and_process_session(self, session):
    transcript_path = Path(session['transcript_path'])

    # File exists?
    if not transcript_path.exists():
        return  # Check again later

    # Get current mtime
    current_mtime = transcript_path.stat().st_mtime
    stored_mtime = session.get('transcript_mtime')

    # Already processed and unchanged?
    if stored_mtime == current_mtime:
        return  # Nothing to do

    # File stable? (unchanged for 3 seconds)
    if not self.is_file_stable(transcript_path):
        return  # Still being written

    # Process it!
    data = analyze_transcript(str(transcript_path))
    self.db.update_session_data(
        session_id=session['session_id'],
        transcript_mtime=current_mtime,  # Store mtime
        summary=data['summary'],
        files_modified=data['files_modified'],
        # ... other data
    )
```

### Query Interface

```bash
# List projects
uv run apps/observability/cli.py list-projects

# Show project sessions
uv run apps/observability/cli.py show-project <project-name>

# Show session details
uv run apps/observability/cli.py show-session <session-id>

# Show statistics
uv run apps/observability/cli.py stats
```

## Running the Watcher

### Recommended: Service Manager

Use the service manager to run all background services:

```bash
# Start all services (watcher + future server/UI)
uv run apps/run.py

# Output:
# ============================================================
# Agent Orchestrator - Service Manager
# ============================================================
# 🚀 Starting Observability Watcher...
# ✓ Observability Watcher started (PID: 12345)
#
# ✓ All services running
# Press Ctrl+C to stop
```

**Benefits**:
- Single entry point for all services
- Graceful shutdown with Ctrl+C
- Process monitoring and crash detection
- Easy to add server/UI in Phase 4

### Standalone Mode (for testing)

```bash
# Run watcher as a foreground process
uv run apps/observability/watcher.py

# Output:
# 🔄 Starting backfill of pending sessions...
#    Found 127 pending sessions
#    [1/127] Processing d3d90b98...
#    ...
# ✅ Backfill complete
# 👀 Starting watch loop...
```

### Performance Characteristics

- **Backfill speed**: ~288ms per 6.9MB transcript (96M tokens)
- **Poll interval**: 2 seconds
- **File stability window**: 3 seconds (waits for mtime to stabilize)
- **Max retries**: 30 attempts before marking failed
- **Memory usage**: Minimal (processes one session at a time)

## Implementation Status

### ✅ Phase 2: Watcher-Based Architecture (Complete)
- SQLite database with SQLModel ORM
- Non-blocking Stop & SubagentStop hooks with idempotent session creation
- Background transcript watcher with mtime tracking
- Automatic reprocessing on file updates
- Fast startup backfill (no time limit needed)
- Project-level session tracking with exclusion
- Smart AI-powered summaries (prioritizes conversation content)
- CLI query interface

### ✅ Phase 2: Server Integration (Complete)
- FastAPI backend with REST API (Phase 1)
- Streamlit web dashboard (Phase 2)
- MCP server for AI agent access (Phase 1)
- Watcher runs as background service
- Session status available via API

### 📋 Phase 3: Workflow Integration (Next)
- Workflow execution engine
- Workflow state management
- Workflow views in dashboard

### 📋 Phase 4: Advanced Features (Future)
- Subagent parent tracking via JSONL parsing
- Git commit correlation
- Retention policies and cleanup
- Workflow integration (sessions → workflow steps)
- Custom summary templates

## Key Design Decisions

### Self-Observation Prevention
The observability system must NOT observe itself:
- Exclude `agent-orchestrator` project from automated analysis
- When `cwd` ends with `/agent-orchestrator`, skip observation hooks
- Prevents infinite loop: summary → new session → summary → new session...

### Project-Scoped Isolation
Each project gets its own session history:
- Enables "What did Claude do in Project X?"
- Avoids cross-project pollution
- Simplifies querying and reporting

### Smart AI Summary Generation

**Summary Priority Logic:**
1. **Single assistant response** (≤2000 chars) → Use directly
2. **Single assistant response** (>2000 chars) → Ask Claude to summarize (via `claude -p`)
3. **Multiple assistant responses** → Always generate AI summary (via `claude -p`)
4. **No assistant responses** (pure tool usage) → Basic tool/file summary

**AI Summary Characteristics:**
- Leverages existing Claude CLI (no external APIs)
- 2000 character target (with 2500 fallback truncation)
- Prioritizes conversation content over tool counts
- Tool usage stored separately in database
- Fast local execution

## Key Implementation Details

### Duplicate Hook Firing (Expected Behavior)
Both `Stop` and `SubagentStop` hooks fire for the same session:
- **SubagentStop** fires first when Task tools complete (~immediate)
- **Stop** fires second when Claude finishes responding (~10 seconds later)
- Both receive the **same session_id** (subagents share parent session_id)
- **Solution**: `create_pending_session()` is idempotent - checks for existing session before inserting
- **Result**: All activity (parent + subagents) logged under single unified session

### Subagent Tracking
- `session_id` is same for parent and subagent sessions
- No explicit `parent_session_id` in hook parameters
- JSONL contains `isSidechain` flag and `parentUuid` fields
- Future: Parse JSONL to extract Task tool calls for parent→child relationships
