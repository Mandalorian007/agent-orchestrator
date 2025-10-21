# Agent Orchestrator Architecture

## Directory Structure

```
agent-orchestrator/
├── apps/               # Application logic (organized by domain)
│   ├── observability/  # Session tracking and analysis (✅ Complete)
│   │   ├── __init__.py
│   │   ├── analyzer.py     # JSONL transcript analyzer
│   │   ├── database.py     # SQLite database client
│   │   ├── watcher.py      # Background transcript processor
│   │   ├── cli.py          # CLI for querying sessions
│   │   └── README.md
│   │
│   ├── server/         # FastAPI backend (Phase 1)
│   │   ├── __init__.py
│   │   ├── app.py          # FastAPI + MCP server (port 7778)
│   │   └── README.md
│   │
│   ├── dashboard/      # Streamlit web UI (Phase 2)
│   │   ├── __init__.py
│   │   ├── app.py          # Streamlit dashboard (port 7779)
│   │   └── README.md
│   │
│   ├── workflow/       # Workflow orchestration (Phase 3)
│   │   ├── __init__.py
│   │   ├── engine.py       # Workflow executor
│   │   ├── definitions.py  # Workflow definition loader
│   │   ├── state.py        # State management
│   │   └── README.md
│   │
│   ├── common/         # Shared utilities (✅ Complete)
│   │   ├── __init__.py
│   │   └── utils.py        # Project info, exclusion logic
│   │
│   └── run.py          # Service manager (starts all apps)
│
├── hooks/              # Claude Code lifecycle hooks (✅ Complete)
│   ├── session-start.py
│   ├── stop.py
│   ├── subagent-stop.py
│   ├── pre-tool-use.py
│   └── ...
│
├── commands/           # Claude Code slash commands (✅ Complete)
│   └── agent-orc/
│       ├── plan.md
│       ├── build.md
│       ├── test.md
│       ├── review.md
│       └── pr.md
│
├── workflows/          # Workflow templates (✅ Complete)
│   ├── develop-feature.yml  # Full feature development cycle
│   └── quick-fix.yml        # Quick bug fix workflow
│
└── scripts/            # Setup and utility scripts (✅ Complete)
    ├── setup-global-hooks.py
    ├── setup-global-commands.py
    ├── setup-global-workflows.py
    ├── remove-global-hooks.py
    ├── remove-global-commands.py
    ├── remove-global-workflows.py
    └── analyze_transcript.py
```

## Design Principles

### 1. Clear Separation of Concerns

- **apps/** - Business logic organized by domain
- **hooks/** - Integration layer with Claude Code
- **commands/** - User-facing slash commands
- **scripts/** - Infrastructure and maintenance

### 2. Domain-Driven Design

Each app is a self-contained domain:

- **observability** - Tracking and analyzing sessions
- **workflow** - Orchestrating multi-step processes
- **server** - User interfaces (web, API, MCP)

### 3. Dependency Flow

```
┌──────────────────────────────────────┐
│          User Interfaces             │
│  (hooks, commands, server UI/API)    │
└────────────────┬─────────────────────┘
                 │
                 ▼
┌──────────────────────────────────────┐
│         Application Logic            │
│  (apps/observability, workflow, etc.)│
└────────────────┬─────────────────────┘
                 │
                 ▼
┌──────────────────────────────────────┐
│         Shared Utilities             │
│          (apps/common/)              │
└──────────────────────────────────────┘
```

**Rules:**
- Hooks → Apps (allowed)
- Apps → apps/common (allowed)
- Apps → Apps (allowed, with clear interfaces)
- apps/common → Apps (NOT allowed)
- Apps → Hooks (NOT allowed)

### 4. Each App is Independent

Apps should expose clean interfaces:

```python
# apps/observability/
from .analyzer import analyze_transcript
from .database import ObservabilityDB
from .cli import run_cli

# apps/workflow/
from .engine import WorkflowEngine
from .definitions import load_workflow

# apps/server/
from .api import create_api_app
from .ui import create_ui_app
from .mcp import create_mcp_server
```

## App Responsibilities

### apps/observability/

**Purpose:** Track and analyze Claude Code sessions

**Components:**
- `analyzer.py` - Extract data from JSONL transcripts
- `database.py` - SQLite storage for sessions/projects
- `cli.py` - Query interface for session data

**Interface:**
```python
# Analyze a transcript
data = analyze_transcript(path, include_ai_summary=False)

# Database operations
db = ObservabilityDB()
db.start_session(...)
db.end_session(...)
db.get_session(session_id)
db.list_sessions(project_name=...)
```

**Used by:** hooks, workflow engine, server

### apps/workflow/

**Purpose:** Execute multi-step workflows with observability-driven state

**Components:**
- `engine.py` - Execute workflow steps sequentially
- `definitions.py` - Load and validate workflow YAML
- `state.py` - Manage workflow state and variable expansion

**Interface:**
```python
# Load a workflow
workflow = load_workflow("develop-feature.yml")

# Execute it
engine = WorkflowEngine(observability_db)
run = engine.execute(workflow, user_input="Add dark mode")

# Check status
status = engine.get_status(run.run_id)
```

**Used by:** server, commands (future)

### apps/server/

**Purpose:** FastAPI backend providing REST API and MCP server (port 7778)

**Status:** ✅ Phase 1 Complete

**Components:**
- `app.py` - FastAPI + auto-generated MCP server

**Key Features:**
- Auto-generates MCP tools from REST API using `FastMCP.from_fastapi()`
- Timezone handling for datetime serialization
- CORS middleware for frontend access
- Comprehensive endpoint documentation

**Interface:**
```python
from apps.server.app import app
from apps.observability import ObservabilityDB

# FastAPI app with:
# - REST endpoints at /api/*
# - Auto-generated MCP tools at /mcp
# - Health check at /health
# - API docs at /docs

# Run with: uvicorn apps.server.app:app --port 7778
# Or via service manager: uv run apps/run.py
```

**Used by:** Dashboard UI, external tools, AI agents via MCP

### apps/dashboard/

**Purpose:** Streamlit web UI for visual browsing (port 7779)

**Status:** ✅ Phase 2 Complete

**Components:**
- `app.py` - Streamlit single-page dashboard application (~350 lines)

**Interface:**
```python
from apps.dashboard.app import main

# Streamlit single-page app with query parameter routing:
# - / or ?view=projects (projects list)
# - ?view=sessions&project_name={name} (project sessions)
# - ?view=session&session_id={id} (session details)
# - Workflows views (Phase 3)

# Calls backend API at http://localhost:7778/api

# Run with: streamlit run app.py --server.port 7779
```

**Used by:** End users via web browser

## Implementation Status

### ✅ Complete
- `apps/observability/` - Database, analyzer, watcher, CLI
- `apps/common/` - Shared utilities
- `apps/server/` - FastAPI + MCP backend (Phase 1)
- `apps/dashboard/` - Streamlit web UI (Phase 2)
- `apps/workflow/` - Workflow orchestration engine (Phase 3)
- `apps/run.py` - Service manager (runs watcher + executor + server + dashboard)
- `hooks/` - All 8 lifecycle hooks
- `commands/agent-orc/` - 5 workflow commands
- `workflows/` - 2 workflow templates
- `scripts/` - Setup and removal scripts (hooks, commands, workflows)

### 📋 MVP Phases (In Progress)
- **Phase 3**: `apps/workflow/` - Workflow engine

## Import Conventions

### In Hooks

```python
# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from apps.observability import analyze_transcript, ObservabilityDB
from apps.common import is_session_observable
```

### In Server App

```python
# Server imports from observability and workflow
from apps.observability import ObservabilityDB
from apps.workflow import WorkflowEngine
from apps.common import get_project_info
```

### In Dashboard App

```python
# Dashboard calls server API via HTTP
import httpx

API_BASE = "http://localhost:7778/api"
response = httpx.get(f"{API_BASE}/projects")
```

### In Scripts

```python
# Scripts are standalone utilities
# Import from apps if needed
sys.path.insert(0, str(Path(__file__).parent.parent))
from apps.observability import ObservabilityDB
```

## Benefits

1. **Clear boundaries** - Each domain has its own directory
2. **Easy to navigate** - Know exactly where code lives
3. **Independent evolution** - Apps can change independently
4. **Testable** - Each app can be tested in isolation
5. **Reusable** - Apps expose clean interfaces
6. **Scalable** - Easy to add new apps (e.g., `apps/reporting/`)

## Future Apps

Potential additions:

- `apps/security/` - Safety rules, sensitive file detection
- `apps/reporting/` - Session analytics, dashboards
- `apps/export/` - Export to different formats
- `apps/integrations/` - Third-party tool integrations
