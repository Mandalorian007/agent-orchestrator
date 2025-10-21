#!/usr/bin/env python3
"""
FastAPI Backend + MCP Server
Provides REST API and auto-generated MCP interface for observability data
"""
import sys
from pathlib import Path
from typing import List, Optional, Dict

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastmcp import FastMCP

from apps.observability.database import ObservabilityDB, Project, SessionRecord
from apps.workflow import discover_workflow, list_workflows, load_workflow
from apps.common.models import (
    ProjectResponse,
    SessionResponse,
    ProjectListItem,
    SessionListItem,
    WorkflowExecuteRequest,
    WorkflowRunResponse,
    WorkflowStepResponse,
    WorkflowInfoResponse,
)


# Helper function to convert database models to response models
def to_project_response(project_dict) -> ProjectResponse:
    """Convert database dict to ProjectResponse"""
    return ProjectResponse.model_validate(project_dict)


def to_session_response(session_dict) -> SessionResponse:
    """Convert database dict to SessionResponse"""
    return SessionResponse.model_validate(session_dict)


# Initialize FastAPI app with detailed OpenAPI metadata
app = FastAPI(
    title="Agent Orchestrator API",
    description="REST API and MCP server for Claude Code observability and workflow orchestration",
    version="0.1.0"
)

# Enable CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:7779", "http://localhost:3000"],  # Dashboard + dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# REST API Endpoints (with AI-friendly docstrings)
# ============================================================================

@app.get("/health")
def health_check() -> Dict[str, str]:
    """
    Check if the API server is running and healthy.

    Returns:
        Status object with 'status' and 'service' fields
    """
    return {"status": "ok", "service": "agent-orchestrator"}


@app.get("/api/projects", response_model=List[ProjectResponse])
def get_projects(include_excluded: bool = False) -> List[ProjectResponse]:
    """
    List all projects with their session counts and metadata.

    Returns project information including:
    - project_name: Name of the project
    - project_path: Absolute path to the project directory
    - total_sessions: Number of Claude Code sessions in this project
    - last_session: Timestamp of the most recent session
    - is_excluded: Whether the project is excluded from observation

    Args:
        include_excluded: If True, include projects marked as excluded (default: False)

    Returns:
        List of project dictionaries ordered by most recent activity
    """
    db = ObservabilityDB()
    projects = db.list_projects(include_excluded=include_excluded)
    return [to_project_response(p) for p in projects]


@app.get("/api/projects/{project_name}/sessions", response_model=List[SessionResponse])
def get_project_sessions(
    project_name: str,
    limit: int = 50
) -> List[SessionResponse]:
    """
    Get all sessions for a specific project.

    Returns session details including:
    - session_id: Unique identifier for the session
    - summary: AI-generated summary of what was accomplished
    - files_modified: List of files that were created or modified
    - tool_calls: Dictionary mapping tool names to usage counts
    - duration_seconds: How long the session took
    - started_at: When the session started
    - tokens_input/output/cache_read: Token usage statistics

    Args:
        project_name: Name of the project to query
        limit: Maximum number of sessions to return (default: 50, max: 100)

    Returns:
        List of sessions ordered by most recent first

    Raises:
        404: If the project doesn't exist
    """
    db = ObservabilityDB()
    sessions = db.list_sessions(project_name=project_name, limit=limit)

    if not sessions:
        # Check if project exists
        projects = db.list_projects(include_excluded=True)
        project_exists = any(p['project_name'] == project_name for p in projects)

        if not project_exists:
            raise HTTPException(status_code=404, detail=f"Project '{project_name}' not found")

    return [to_session_response(s) for s in sessions]


@app.get("/api/sessions/{session_id}", response_model=SessionResponse)
def get_session_details(session_id: str) -> SessionResponse:
    """
    Get detailed information about a specific Claude Code session.

    Returns complete session data including:
    - session_id: Unique identifier
    - project_name: Which project this session belongs to
    - summary: AI-generated summary of work completed
    - files_modified: All files created or modified
    - tool_calls: All tools used with usage counts
    - duration_seconds: Session duration
    - transcript_path: Path to the full session transcript
    - status: Session status (pending/processing/completed/failed)
    - tokens_input/output/cache_read: Token usage
    - started_at/ended_at: Session timestamps

    Args:
        session_id: Unique session identifier

    Returns:
        Complete session details dictionary

    Raises:
        404: If the session doesn't exist
    """
    db = ObservabilityDB()
    session = db.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    return to_session_response(session)


# ============================================================================
# Workflow Endpoints
# ============================================================================

@app.get("/api/workflows", response_model=List[WorkflowInfoResponse])
def list_available_workflows(project_path: str) -> List[WorkflowInfoResponse]:
    """
    List all available workflows for a project (project + global workflows).

    Follows project → global precedence:
    - Project workflows (from .claude/workflows/) take precedence
    - Global workflows (from ~/.claude/workflows/) used as fallback

    Supports namespaced workflows:
    - Flat: .claude/workflows/my-workflow.yml → "my-workflow"
    - Namespaced: .claude/workflows/agent-orc/develop-feature.yml → "agent-orc:develop-feature"

    Returns workflow information including:
    - name: Workflow name (without namespace)
    - namespace: Namespace if present (e.g., "agent-orc")
    - full_name: Full reference (e.g., "agent-orc:develop-feature")
    - description: What the workflow does
    - level: "project" or "global"
    - path: Full path to workflow YAML file
    - steps: List of step IDs in the workflow

    Args:
        project_path: Absolute path to the project directory

    Returns:
        List of available workflows ordered by full_name
    """
    import uuid

    workflows = list_workflows(project_path)

    result = []
    for wf_info in workflows:
        # Load workflow to get step IDs
        try:
            definition = load_workflow(wf_info.path)
            step_ids = [step.id for step in definition.steps]
        except Exception:
            step_ids = []

        result.append(WorkflowInfoResponse(
            name=wf_info.name,
            namespace=wf_info.namespace,
            full_name=wf_info.full_name,
            description=wf_info.description,
            level=wf_info.level,
            path=wf_info.path,
            steps=step_ids
        ))

    return result


@app.post("/api/workflows/execute", response_model=WorkflowRunResponse, status_code=201)
def execute_workflow(request: WorkflowExecuteRequest) -> WorkflowRunResponse:
    """
    Execute a workflow asynchronously.

    This endpoint creates a workflow run and returns immediately. The workflow
    executes in the background via the Workflow Executor service.

    The workflow is executed as follows:
    1. Workflow is discovered (project → global precedence)
    2. Workflow run is created in 'pending' status
    3. Workflow steps are created
    4. Executor picks up the pending workflow within 2 seconds
    5. Each step executes sequentially, updating status
    6. Results are captured from observability data

    To check status, poll GET /api/workflows/{run_id}

    Args:
        request: Workflow execution request with:
            - workflow_name: Name of workflow to execute
            - input_text: User input (available as {input} in steps)
            - project_path: Project directory path

    Returns:
        Workflow run details with run_id and 'pending' status

    Raises:
        404: If workflow not found
        500: If workflow execution fails to start
    """
    import uuid
    from pathlib import Path

    db = ObservabilityDB()

    # Discover the workflow
    try:
        wf_info = discover_workflow(request.workflow_name, request.project_path)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

    # Load workflow definition to get steps
    try:
        definition = load_workflow(wf_info.path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load workflow: {e}")

    # Create workflow run
    run_id = f"wfr_{uuid.uuid4().hex[:12]}"
    project_name = Path(request.project_path).name

    try:
        run_data = db.create_workflow_run(
            run_id=run_id,
            project_name=project_name,
            project_path=request.project_path,
            workflow_name=request.workflow_name,
            workflow_path=wf_info.path,
            workflow_level=wf_info.level,
            input_text=request.input_text
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create workflow run: {e}")

    # Create workflow steps
    try:
        for i, step in enumerate(definition.steps):
            db.create_workflow_step(
                run_id=run_id,
                step_id=step.id,
                step_index=i
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create workflow steps: {e}")

    # Return workflow run (executor will pick it up)
    steps = db.get_workflow_steps(run_id)

    return WorkflowRunResponse(
        **run_data,
        steps=[WorkflowStepResponse(**s) for s in steps]
    )


@app.get("/api/workflows/runs", response_model=List[WorkflowRunResponse])
def list_workflow_runs(project_name: Optional[str] = None, limit: int = 50) -> List[WorkflowRunResponse]:
    """
    List workflow runs with optional project filter.

    Returns workflow run history including:
    - run_id: Unique workflow run identifier
    - workflow_name: Name of the workflow that was executed
    - status: Current status (pending/running/completed/failed/cancelled)
    - created_at: When the workflow run was created
    - completed_at: When the workflow run finished (if completed)
    - input_text: The user input that started the workflow
    - All steps with their statuses and results

    Use this to display workflow history in the UI.

    Args:
        project_name: Filter by project name (optional)
        limit: Maximum number of runs to return (default: 50, max: 100)

    Returns:
        List of workflow runs ordered by most recent first
    """
    db = ObservabilityDB()

    # Enforce max limit
    if limit > 100:
        limit = 100

    # Get workflow runs
    runs = db.list_workflow_runs(project_name=project_name, limit=limit)

    # Fetch steps for each run
    result = []
    for run in runs:
        steps = db.get_workflow_steps(run['run_id'])
        result.append(WorkflowRunResponse(
            **run,
            steps=[WorkflowStepResponse(**s) for s in steps]
        ))

    return result


@app.get("/api/workflows/{run_id}", response_model=WorkflowRunResponse)
def get_workflow_status(run_id: str) -> WorkflowRunResponse:
    """
    Get the current status and details of a workflow run.

    Returns complete workflow execution details including:
    - Overall workflow status (pending/running/completed/failed/cancelled)
    - Current step being executed
    - All steps with their individual statuses
    - Results from completed steps (files, summaries, session IDs)
    - Error messages if any step failed
    - Full workflow state dictionary

    Use this endpoint to poll for workflow progress. Typical polling:
    - Every 5 seconds while status is 'pending' or 'running'
    - Stop polling when status is 'completed', 'failed', or 'cancelled'

    Args:
        run_id: Unique workflow run identifier (e.g., 'wfr_abc123')

    Returns:
        Complete workflow run details with all steps

    Raises:
        404: If workflow run not found
    """
    db = ObservabilityDB()

    # Get workflow run
    run = db.get_workflow_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Workflow run '{run_id}' not found")

    # Get workflow steps
    steps = db.get_workflow_steps(run_id)

    return WorkflowRunResponse(
        **run,
        steps=[WorkflowStepResponse(**s) for s in steps]
    )


@app.post("/api/workflows/{run_id}/cancel")
def cancel_workflow(run_id: str) -> Dict[str, str]:
    """
    Cancel a running or pending workflow.

    Sets the workflow status to 'cancelled'. Note:
    - If workflow is 'pending': Will not be picked up by executor
    - If workflow is 'running': Current step completes, then workflow stops
    - If workflow is 'completed' or 'failed': No effect (already finished)

    Args:
        run_id: Unique workflow run identifier

    Returns:
        Success message confirming cancellation

    Raises:
        404: If workflow run not found
    """
    db = ObservabilityDB()

    # Check if workflow exists
    run = db.get_workflow_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Workflow run '{run_id}' not found")

    # Update status to cancelled
    db.update_workflow_run_status(
        run_id=run_id,
        status='cancelled',
        error_message='Cancelled by user'
    )

    return {"message": f"Workflow '{run_id}' cancelled"}


# ============================================================================
# Generate MCP Server from REST API and Combine Routes
# ============================================================================

# Auto-generate MCP tools from our REST API endpoints
mcp = FastMCP.from_fastapi(
    app=app,
    name="Agent Orchestrator",
)

# Get the MCP app with streamable HTTP transport (modern, not legacy SSE)
mcp_app = mcp.streamable_http_app()

# Create a new FastAPI app that combines both REST API and MCP routes
combined_app = FastAPI(
    title=app.title,
    description=app.description,
    version=app.version,
    routes=[
        *mcp_app.routes,  # MCP routes (includes /mcp endpoint)
        *app.routes,      # Original REST API routes
    ],
    lifespan=mcp_app.lifespan,  # Required for MCP session management
    middleware=app.user_middleware,  # Preserve CORS middleware
)

# Replace app with combined app
app = combined_app


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    print("=" * 60)
    print("Agent Orchestrator - API Server")
    print("=" * 60)
    print()
    print("🌐 REST API:    http://localhost:7778/api")
    print("🤖 MCP Server:  http://localhost:7778/mcp")
    print("   (Streamable HTTP transport)")
    print("❤️  Health:      http://localhost:7778/health")
    print("📚 API Docs:    http://localhost:7778/docs")
    print()
    print("Press Ctrl+C to stop")
    print("=" * 60)
    print()

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=7778,
        log_level="info"
    )
