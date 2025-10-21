# Server Architecture - System Design

## One-Sentence Summary

A single Python server that orchestrates Claude Code workflows and provides observability through a web UI (Streamlit), REST API, and MCP interface - all running locally on SQLite.

---

## The Big Picture

```
┌──────────────────────────────────────────────────────┐
│                  USER ACCESS                          │
│                                                       │
│  localhost:7779 (Dashboard)    localhost:7778/api    │
│  localhost:7778/mcp                                  │
│         │                              │              │
│         │                              │              │
│    ┌────▼──────────┐          ┌───────▼────────┐    │
│    │   PORT 7779   │          │   PORT 7778    │    │
│    │               │          │                │    │
│    │ Streamlit UI  │◄─────────│  FastAPI       │    │
│    │  (Frontend)   │  calls   │  • /api/*      │    │
│    │  • Dashboard  │          │  • /mcp        │    │
│    │  • Single-Page│          │  + MCP Server  │    │
│    └───────────────┘          │  + Business    │    │
│                               │    Logic       │    │
│                               └────────┬───────┘    │
│                                        │            │
│                               ┌────────▼───────┐    │
│                               │  LOCAL DATA    │    │
│                               │  orchestrator  │    │
│                               │  .db + jsonl   │    │
│                               └────────────────┘    │
└──────────────────────────────────────────────────────┘

         SINGLE PROCESS
         server/app.py
```

**Two ports. Clean separation. One process.**

**Port Layout:**
- **7778** → Backend (API + MCP on FastAPI)
- **7779** → Dashboard (Streamlit frontend)

**Why these ports?**
- Avoids common dev ports (3000, 8000, 8080, 5000)
- Avoids gaming servers (7777 used by Unreal Engine, ARK, Terraria)
- Sequential and easy to remember (7778, 7779)
- Both completely unassigned by IANA - zero conflicts

---

## Data Model (Simple Hierarchy)

```
Project
  └── Workflow Run
        └── Step (plan, build, test, review, pr)
              └── Session (1:1 - one Claude Code execution per step)
                    └── summary, files_modified, tool_calls
```

### SQLite Schema (3 Tables)

```sql
-- Projects
CREATE TABLE projects (
    name TEXT PRIMARY KEY,
    path TEXT,
    last_activity TEXT,
    session_count INTEGER
);

-- Workflow Runs
CREATE TABLE workflow_runs (
    run_id TEXT PRIMARY KEY,
    project_name TEXT,
    workflow_name TEXT,
    input_text TEXT,
    status TEXT,        -- 'running', 'completed', 'failed'
    started_at TEXT,
    completed_at TEXT
);

-- Sessions (can be standalone OR part of a workflow)
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    project_name TEXT,
    workflow_run_id TEXT,   -- NULL = standalone, not NULL = part of workflow
    step_name TEXT,         -- 'plan', 'build', 'test', etc.
    started_at TEXT,
    ended_at TEXT,
    duration_seconds INTEGER,
    summary TEXT,
    files_modified TEXT,    -- JSON array
    tool_calls TEXT,        -- JSON object
    transcript_path TEXT,
    FOREIGN KEY (workflow_run_id) REFERENCES workflow_runs(run_id)
);
```

**Key Design**: Sessions are reusable. They track all Claude Code activity (with or without workflows).

---

## How Workflows Execute

```
User: "Execute develop-feature to add dark mode"
    ↓
Server creates workflow_run (run_id: wfr_abc123)
    ↓
Step 1: plan
    ├─ Run: claude code -p "/agent-orc:plan Add dark mode"
    ├─ Wait for transcript → analyze
    └─ Create session linked to workflow (ses_001)
    ↓
Step 2: build
    ├─ Query: "What files did plan create?"
    │   SELECT files_modified FROM sessions
    │   WHERE workflow_run_id='wfr_abc123' AND step_name='plan'
    ├─ Run: claude code -p "/agent-orc:build Review docs/plan.md"
    └─ Create session (ses_002)
    ↓
Step 3-5: test, review, pr
    ├─ Each step gets its own Claude session
    └─ Each session linked to workflow_run_id
    ↓
Complete: workflow_runs.status = "completed"
```

**No state duplication.** Workflow state = query sessions by workflow_run_id.

---

## The Three Interfaces

### 1. Web Dashboard (Streamlit)

**Port**: `7779`
**Access**: `http://localhost:7779`
**Tech**: Pure Python (no JavaScript)
**Features**:
- Project browser
- Session history viewer
- Session detail viewer
- Single-page app with query parameter routing
- Clean UI, responsive, minimal complexity

**Why Streamlit?**
- Simple and fast development
- Single-page app pattern (no complex routing)
- Pure Python with minimal boilerplate
- Excellent for data dashboards
- Hot reload built-in
- ~350 lines total (vs 750+ for Reflex)

### 2. REST API (FastAPI)

**Port**: `7778`
**Endpoints**:
```
GET  /api/projects                    → List projects
GET  /api/projects/{name}/sessions    → Project sessions
POST /api/workflows/execute           → Start workflow
GET  /api/workflows/{run_id}          → Workflow status with all steps
GET  /health                          → Health check
```

**Used by**: Web UI (calls from 7779 to 7778), external tools, future integrations

### 3. MCP Server (FastMCP)

**Port**: `7778`
**Path**: `/mcp`
**Full URL**: `http://localhost:7778/mcp`

**Tools**:
```python
execute_workflow(workflow_name, input_description, project_path)
get_workflow_status(run_id)
list_projects()
```

**Resources**:
```python
project://{name}/summary
workflow://{run_id}/status
```

**Used by**: OpenAI Realtime, Claude Code, AI agents, MCP clients

---

## File Structure

```
agent-orchestrator/
├── apps/
│   ├── server/         # FastAPI backend (port 7778)
│   │   ├── __init__.py
│   │   └── app.py      # FastAPI + MCP + Business Logic (~300 lines)
│   │
│   ├── dashboard/      # Streamlit UI (port 7779)
│   │   ├── __init__.py
│   │   └── app.py      # Streamlit web interface (~350 lines)
│   │
│   ├── observability/  # Existing (complete)
│   ├── workflow/       # Workflow orchestration (Phase 3)
│   └── common/         # Existing (complete)
│
├── hooks/              # Existing (complete)
├── commands/agent-orc/ # Existing (complete)
├── scripts/            # Existing (complete)
├── spec/               # This document
│
├── pyproject.toml
└── README.md
```

**Total code: ~650 lines**

### How It Works (Two Separate Apps, Two Ports)

**Backend (apps/server/app.py):**
```python
from fastapi import FastAPI
from fastmcp import FastMCP
from apps.observability import ObservabilityDB

# 1. Create FastAPI app
app = FastAPI()

# 2. Create MCP server
mcp = FastMCP("Agent Orchestrator")

@mcp.tool()
def list_projects():
    """List all projects"""
    db = ObservabilityDB()
    return db.list_projects()

# 3. Add REST endpoints
@app.get("/api/projects")
def get_projects():
    db = ObservabilityDB()
    return db.list_projects()

# 4. Mount MCP at /mcp
app.mount("/mcp", mcp.http_app())

# Run with: uvicorn apps.server.app:app --port 7778
```

**Dashboard (apps/dashboard/app.py):**
```python
import streamlit as st
import httpx

# API client
API_BASE = "http://localhost:7778/api"

def view_projects():
    """Show list of all projects"""
    st.title("🤖 Agent Orchestrator")

    # Fetch projects from API
    response = httpx.get(f"{API_BASE}/projects")
    projects = response.json()

    # Display in cards
    for project in projects:
        with st.container(border=True):
            st.markdown(f"### {project['project_name']}")
            st.markdown(f"Sessions: {project['total_sessions']}")
            if st.button("View Sessions", key=project['project_name']):
                st.query_params["view"] = "sessions"
                st.query_params["project_name"] = project['project_name']
                st.rerun()

def main():
    view = st.query_params.get("view", "projects")
    if view == "sessions":
        view_sessions(st.query_params["project_name"])
    else:
        view_projects()

if __name__ == "__main__":
    main()

# Run with: streamlit run app.py --server.port 7779
```

**Result**: Two separate processes, two ports, three interfaces.

---

## Running It

```bash
# Option 1: Service manager (recommended - starts all services)
uv run apps/run.py

# Option 2: Individual services (for development)
uv run apps/server/app.py      # Backend only (port 7778)
uv run apps/dashboard/app.py   # Dashboard only (port 7779)
```

**Service Manager Output:**
```
============================================================
Agent Orchestrator - Service Manager
============================================================
🚀 Starting Observability Watcher...
✓ Observability Watcher started (PID: 12345)
🚀 Starting API/MCP Server...
✓ API/MCP Server started (PID: 12346)
🚀 Starting Dashboard UI...
✓ Dashboard UI started (PID: 12347)

✓ All services running
Press Ctrl+C to stop
```

**Available Interfaces:**
- 🌐 **Dashboard**: `http://localhost:7779` (browse visually)
- 🔌 **REST API**: `http://localhost:7778/api/*` (programmatic access)
- 🤖 **MCP Server**: `http://localhost:7778/mcp` (AI agents)

---

## Example: Workflow Status Response

```json
{
  "run_id": "wfr_abc123",
  "status": "running",
  "workflow_name": "develop-feature",
  "input_text": "Add dark mode",
  "started_at": "2025-10-16T10:00:00",
  "steps": [
    {
      "step_name": "plan",
      "session_id": "ses_001",
      "status": "completed",
      "summary": "Created implementation plan in docs/plan.md",
      "files_modified": ["docs/plan.md"],
      "duration_seconds": 45
    },
    {
      "step_name": "build",
      "session_id": "ses_002",
      "status": "running",
      "summary": null,
      "files_modified": [],
      "duration_seconds": null
    }
  ]
}
```

**State is computed, not stored.** Query sessions table to rebuild workflow state on demand.

---

## Key Design Principles

### 1. Simplicity First
- One file for server logic
- One file for UI
- One database (SQLite)
- Three interfaces (Streamlit, REST, MCP)

### 2. No Duplication
- State is NOT stored as JSON blob
- Query sessions to build workflow state
- Single source of truth: sessions table

### 3. Natural Hierarchy
```
Project → Workflow → Steps → Sessions
```
Each level is a clear concept. Easy to query, easy to understand.

### 4. Local-First
- No Redis, no Docker, no cloud services
- SQLite for persistence
- JSONL transcripts (Claude Code's format)
- Works offline

### 5. AI-Native
- MCP for voice/AI agent integration
- Observability built-in (every session tracked)
- Workflows designed for AI consumption

---

## Dependencies

```toml
[project]
dependencies = [
    "fastapi",
    "fastmcp",
    "streamlit",
    "uvicorn",
    "httpx",
]
```

That's it. Five packages.

---

## MVP Implementation Phases

### Phase 1: Backend API + MCP (✅ Complete)
**Goal**: Expose existing database data via REST API and MCP

**Tasks:**
- [x] Update `pyproject.toml` with dependencies (`fastapi`, `fastmcp`, `uvicorn`)
- [x] Create `apps/server/app.py`:
  - FastAPI app on port 7778
  - REST endpoints: `/api/projects`, `/api/projects/{name}/sessions`, `/api/sessions/{id}`, `/health`
  - Auto-generated MCP tools from REST API using `FastMCP.from_fastapi()`
  - Combined app architecture with both REST and MCP routes
- [x] Update `apps/run.py` to launch server
- [x] Test with curl and MCP client

**Deliverable**: ✅ Backend exposing observability data via REST API and MCP

**Key Implementation Details:**
- Auto-generates MCP tools from FastAPI endpoints (zero duplication)
- Timezone handling for datetime serialization (MCP compatibility)
- CORS middleware for future frontend access
- Comprehensive API documentation via docstrings

---

### ✅ Phase 2: Dashboard UI (Complete)
**Goal**: Visual interface for browsing data

**Tasks:**
- [x] Add `streamlit` and `httpx` to dependencies
- [x] Create `apps/dashboard/app.py`:
  - Streamlit single-page app on port 7779
  - Views: Projects list, project sessions, session details
  - Query parameter routing (no sidebar)
  - Calls backend API on port 7778
- [x] Update `apps/run.py` to launch dashboard
- [x] Test UI navigation and data display

**Deliverable**: ✅ Streamlit web UI for browsing projects and sessions

---

### Phase 3: Workflows (Final MVP Feature)
**Goal**: Add workflow orchestration

**Tasks:**
- [ ] Add workflow database schema to `apps/observability/database.py`:
  - `workflow_runs` table
  - Update `sessions` table with `workflow_run_id` and `step_name` columns
- [ ] Create `apps/workflow/` module:
  - `engine.py` - Execute workflow steps
  - `definitions.py` - Load YAML workflows
  - `state.py` - State management
- [ ] Add workflow endpoints to `apps/server/app.py`:
  - `POST /api/workflows/execute`
  - `GET /api/workflows/{run_id}`
- [ ] Add workflow MCP tools:
  - `execute_workflow()`
  - `get_workflow_status()`
- [ ] Add workflow pages to dashboard:
  - `/workflows` (list)
  - `/workflow/{run_id}` (status with real-time updates)
  - `/execute-workflow` (form)
- [ ] Test end-to-end workflow execution

**Deliverable**: Full MVP with workflow orchestration

---

## What This Enables

### For Humans (Web UI)
```
1. Browse projects and their history
2. Execute workflows with a form
3. Watch real-time progress
4. Review summaries and files modified
5. Navigate session details
```

### For AI Agents (MCP over HTTP)
```
Voice: "Execute develop-feature workflow for dark mode"
    ↓
OpenAI Realtime → HTTP → localhost:7778/mcp
    ↓
MCP Server → execute_workflow()
    ↓
Voice: "What's the status?"
    ↓
OpenAI Realtime → HTTP → localhost:7778/mcp
    ↓
MCP Server → get_workflow_status()
    ↓
Voice: "The plan step completed and created docs/plan.md..."
```

Configure: Point MCP client to `http://localhost:7778/mcp`

### For Developers (REST API)
```bash
# Execute workflow
curl -X POST localhost:7778/api/workflows/execute \
  -H "Content-Type: application/json" \
  -d '{"workflow_name":"develop-feature","input_text":"Add dark mode",...}'

# Check workflow status
curl localhost:7778/api/workflows/wfr_abc123

# Health check
curl localhost:7778/health
```

---

## Success Metrics

✅ **Single command start**: `uv run apps/run.py`
✅ **Two ports, two processes**: Backend (7778), Dashboard (7779)
✅ **Zero infrastructure**: Just SQLite + JSONL files
✅ **Clean UI**: Streamlit provides simple, effective interface
✅ **Fast development**: Single-page app, minimal boilerplate
✅ **Three interfaces**: Web, REST, MCP - all work seamlessly
✅ **Pure HTTP**: Simple, standard web protocols
✅ **Clean separation**: Frontend vs Backend as separate apps
✅ **650 lines total**: ~300 backend + ~350 dashboard
✅ **Pure Python**: No JavaScript, CSS, or HTML required
✅ **Incremental delivery**: 3 phases, each delivering value

---

## Visual: The Dashboard (Conceptual)

```
┌─────────────────────────────────────────────────────────┐
│  🤖 Agent Orchestrator                      ◐ Dark Mode │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  📁 Projects    🔄 Workflows    ▶️  Execute             │
│                                                          │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────┐│
│  │ my-dashboard   │  │ backend-api    │  │ mobile-app ││
│  │ 12 sessions    │  │ 8 sessions     │  │ 5 sessions ││
│  │ 2 hours ago    │  │ 1 day ago      │  │ 3 days ago ││
│  └────────────────┘  └────────────────┘  └────────────┘│
│                                                          │
│  Recent Workflows                                        │
│  ┌──────────────────────────────────────────────────┐   │
│  │ wfr_abc123 • develop-feature • Running           │   │
│  │   ✓ plan    (45s) - Created implementation plan  │   │
│  │   ⟳ build   (running) - Implementing features    │   │
│  │   ○ test    (pending)                            │   │
│  │   ○ review  (pending)                            │   │
│  │   ○ pr      (pending)                            │   │
│  └──────────────────────────────────────────────────┘   │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

Real-time updates via WebSocket. No refresh needed.

---

## Conclusion

This is a **complete workflow orchestration and observability platform** in 650 lines of Python.

**Two ports. Two processes. Three interfaces. Pure HTTP.**

```
localhost:7779          → Streamlit UI (simple, effective dashboard)
localhost:7778/api      → REST API (for external tools)
localhost:7778/mcp      → MCP over HTTP (for AI agents)
```

**Architecture:**
- **Backend** (`apps/server/app.py`) - FastAPI + MCP on port 7778
- **Dashboard** (`apps/dashboard/app.py`) - Streamlit UI on port 7779
- **Manager** (`apps/run.py`) - Starts all services together

**Zero infrastructure** - just SQLite and JSONL files.
**Simple by design** - Streamlit single-page app, minimal complexity.
**AI-native** - MCP over HTTP for voice and AI agents.
**Clean separation** - frontend (7779) vs backend (7778).

The entire system is designed to be:
- ✨ **Simple**: Single-page Streamlit app, straightforward Python
- 🧠 **Understandable**: Clear hierarchy, no abstractions
- 🚀 **Shippable**: 3 phases, MVP complete after Phase 3
- 🔧 **Maintainable**: 650 lines, pure Python
- 🎯 **Complete**: Everything you need, nothing you don't
- 🧘 **Fast**: One command to start (`uv run apps/run.py`)

**Build incrementally:**
- Phase 1: Get data flowing (API + MCP)
- Phase 2: Make it visual (Dashboard)
- Phase 3: Add automation (Workflows)

**This is the foundation. Build on it as needed, not before.**
