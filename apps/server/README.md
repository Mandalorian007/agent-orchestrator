# Server Backend

FastAPI backend providing REST API and MCP server for observability data and workflow execution.

## Purpose

Expose observability data and workflow orchestration through HTTP interfaces:
- **REST API** at `/api/*` for programmatic access
- **MCP Server** at `/mcp` for AI agent integration

## Status

✅ **Phase 1 - Complete**
- REST API endpoints for observability data
- Auto-generated MCP server from REST API
- Workflow endpoints (Phase 3 - planned)

## Architecture

**Port**: 7778
**Tech**: FastAPI + FastMCP

```
apps/server/app.py
├── FastAPI application
│   ├── /api/projects (GET)
│   ├── /api/projects/{name}/sessions (GET)
│   ├── /api/sessions/{id} (GET)
│   ├── /api/workflows/execute (POST) [Phase 3]
│   ├── /api/workflows/{run_id} (GET) [Phase 3]
│   └── /health (GET)
│
└── MCP Server (mounted at /mcp)
    ├── list_projects()
    ├── get_project_sessions(name)
    ├── get_session_details(id)
    ├── execute_workflow(...) [Phase 3]
    └── get_workflow_status(run_id) [Phase 3]
```

## REST API Endpoints

### Phase 1: Observability (Current)

```bash
# List all projects
GET /api/projects
Response: [{"project_name": "...", "total_sessions": 12, ...}]

# Get sessions for a project
GET /api/projects/{name}/sessions
Response: [{"session_id": "...", "summary": "...", ...}]

# Get session details
GET /api/sessions/{id}
Response: {"session_id": "...", "files_modified": [...], ...}

# Health check
GET /health
Response: {"status": "ok"}
```

### Phase 3: Workflows (Future)

```bash
# Execute workflow
POST /api/workflows/execute
Body: {"workflow_name": "develop-feature", "input_text": "...", ...}
Response: {"run_id": "wfr_abc123", "status": "running"}

# Get workflow status
GET /api/workflows/{run_id}
Response: {"run_id": "...", "status": "running", "steps": [...]}
```

## MCP Tools

### Phase 1: Observability (✅ Complete)

**Auto-Generated from REST API**: The MCP server uses `FastMCP.from_fastapi()` to automatically create MCP tools from our REST API endpoints. This means:
- Zero code duplication
- REST API and MCP tools always stay in sync
- Tool documentation comes from endpoint docstrings

Available MCP tools (auto-generated):
- `get_health_check()` - Health status
- `get_get_projects()` - List all projects
- `get_get_project_sessions()` - Get sessions for a project
- `get_get_session_details()` - Get session details

### Phase 3: Workflows (Future)

```python
@mcp.tool()
def execute_workflow(workflow_name: str, input_text: str, project_path: str) -> dict:
    """Execute a workflow"""
    # Implementation in Phase 3

@mcp.tool()
def get_workflow_status(run_id: str) -> dict:
    """Get workflow execution status"""
    # Implementation in Phase 3
```

## Usage

### Development

```bash
# Run server directly
uvicorn apps.server.app:app --port 7778 --reload
```

### Production (via Service Manager)

```bash
# Start all services (watcher + server + dashboard)
uv run apps/run.py
```

### Test REST API

```bash
# List projects
curl http://localhost:7778/api/projects

# Get project sessions
curl http://localhost:7778/api/projects/my-app/sessions

# Get session details
curl http://localhost:7778/api/sessions/ses_abc123

# Health check
curl http://localhost:7778/health
```

### Test MCP Server

```bash
# MCP available at:
http://localhost:7778/mcp

# Configure MCP clients to connect to this URL
```

## Used By

- **apps/dashboard/** - Web UI calls REST API for data
- **External tools** - Scripts and integrations via REST API
- **AI agents** - Voice assistants and AI tools via MCP

## Uses

- **apps/observability/** - Query session and project data
- **apps/workflow/** - Execute workflows (Phase 3)
- **apps/common/** - Shared utilities

## Design Principles

1. **Single responsibility** - Backend API only (no UI)
2. **Two interfaces** - REST API and MCP (both HTTP-based)
3. **Stateless** - All data in SQLite database
4. **Fast** - Minimal processing, delegate to observability layer
5. **Standard protocols** - HTTP REST + MCP over HTTP
