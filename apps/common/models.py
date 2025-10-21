#!/usr/bin/env python3
"""
Shared Pydantic Models for API Responses
Type-safe data transfer objects for API and Dashboard
"""
from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, Field, field_validator, ConfigDict
import json


# ============================================================================
# API Response Models
# ============================================================================

class ProjectResponse(BaseModel):
    """Response model for project data"""
    model_config = ConfigDict(from_attributes=True)

    project_name: str = Field(..., description="Unique project identifier")
    project_path: str = Field(..., description="Absolute path to project directory")
    last_session: Optional[datetime] = Field(None, description="Timestamp of most recent session")
    total_sessions: int = Field(..., description="Total number of sessions in this project")
    is_excluded: bool = Field(False, description="Whether project is excluded from observation")


class SessionResponse(BaseModel):
    """Response model for session data"""
    model_config = ConfigDict(from_attributes=True)

    session_id: str = Field(..., description="Unique session identifier")
    project_name: str = Field(..., description="Project this session belongs to")
    transcript_path: str = Field(..., description="Path to JSONL transcript file")

    # Status
    status: str = Field(..., description="Session status: pending/processing/completed/failed")

    # Timestamps
    created_at: datetime = Field(..., description="When session record was created")
    updated_at: datetime = Field(..., description="When session was last updated")
    started_at: datetime = Field(..., description="When session started")
    ended_at: Optional[datetime] = Field(None, description="When session ended")

    # Session data
    duration_seconds: Optional[int] = Field(None, description="Session duration in seconds")
    summary: Optional[str] = Field(None, description="AI-generated summary of session")
    files_modified: List[str] = Field(default_factory=list, description="Files created or modified")
    tool_calls: Dict[str, int] = Field(default_factory=dict, description="Tool usage counts")

    # Token usage
    tokens_input: int = Field(0, description="Input tokens used")
    tokens_output: int = Field(0, description="Output tokens used")
    tokens_cache_read: int = Field(0, description="Cache read tokens")

    # Error tracking
    error_message: Optional[str] = Field(None, description="Error message if failed")
    retry_count: int = Field(0, description="Number of retry attempts")

    # File state (internal)
    transcript_mtime: Optional[float] = Field(None, description="Last processed file modification time")
    last_check_at: Optional[datetime] = Field(None, description="Last time watcher checked this session")

    @field_validator('files_modified', mode='before')
    @classmethod
    def parse_files_modified(cls, v):
        """Parse JSON string to list if needed"""
        if isinstance(v, str):
            try:
                return json.loads(v) if v else []
            except json.JSONDecodeError:
                return []
        return v or []

    @field_validator('tool_calls', mode='before')
    @classmethod
    def parse_tool_calls(cls, v):
        """Parse JSON string to dict if needed"""
        if isinstance(v, str):
            try:
                return json.loads(v) if v else {}
            except json.JSONDecodeError:
                return {}
        return v or {}


class SessionListItem(BaseModel):
    """Lightweight session model for list views"""
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    project_name: str
    started_at: datetime
    duration_seconds: Optional[int]
    summary: Optional[str]
    status: str

    @field_validator('summary', mode='before')
    @classmethod
    def truncate_summary(cls, v):
        """Truncate summary for list view"""
        if v and len(v) > 200:
            return v[:197] + "..."
        return v


class ProjectListItem(BaseModel):
    """Lightweight project model for list views"""
    model_config = ConfigDict(from_attributes=True)

    project_name: str
    total_sessions: int
    last_session: Optional[datetime]


# ============================================================================
# Computed/Formatted Response Models (for Dashboard)
# ============================================================================

class FormattedProjectResponse(ProjectResponse):
    """Project response with formatted fields for UI display"""
    last_session_formatted: str = Field(..., description="Human-readable relative time")

    @classmethod
    def from_project(cls, project: ProjectResponse, format_fn) -> "FormattedProjectResponse":
        """Create formatted response from base model"""
        return cls(
            **project.model_dump(),
            last_session_formatted=format_fn(project.last_session)
        )


class FormattedSessionResponse(SessionResponse):
    """Session response with formatted fields for UI display"""
    duration_formatted: str = Field(..., description="Human-readable duration")
    started_at_formatted: str = Field(..., description="Human-readable start time")

    @classmethod
    def from_session(cls, session: SessionResponse, format_duration_fn, format_time_fn) -> "FormattedSessionResponse":
        """Create formatted response from base model"""
        return cls(
            **session.model_dump(),
            duration_formatted=format_duration_fn(session.duration_seconds),
            started_at_formatted=format_time_fn(session.started_at)
        )


# ============================================================================
# Helper Functions
# ============================================================================

def format_relative_time(timestamp: Optional[datetime]) -> str:
    """Format timestamp as relative time (e.g., '2 hours ago')"""
    if not timestamp:
        return "Never"

    now = datetime.now(timestamp.tzinfo) if timestamp.tzinfo else datetime.utcnow()
    diff = now - timestamp
    seconds = diff.total_seconds()

    if seconds < 60:
        return "just now"
    elif seconds < 3600:
        mins = int(seconds / 60)
        return f"{mins} minute{'s' if mins != 1 else ''} ago"
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    else:
        days = int(seconds / 86400)
        return f"{days} day{'s' if days != 1 else ''} ago"


def format_duration(seconds: Optional[int]) -> str:
    """Format duration in seconds to human readable"""
    if seconds is None:
        return "N/A"

    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:
        mins = seconds // 60
        secs = seconds % 60
        return f"{mins}m {secs}s"
    else:
        hours = seconds // 3600
        mins = (seconds % 3600) // 60
        return f"{hours}h {mins}m"


# ============================================================================
# Workflow Request/Response Models
# ============================================================================

class WorkflowExecuteRequest(BaseModel):
    """Request model for executing a workflow"""
    workflow_name: str = Field(..., description="Name of the workflow to execute")
    input_text: str = Field(..., description="User input text for the workflow")
    project_path: str = Field(..., description="Absolute path to the project directory")


class WorkflowStepResponse(BaseModel):
    """Response model for workflow step data"""
    model_config = ConfigDict(from_attributes=True)

    step_id: str = Field(..., description="Step identifier (e.g., 'plan', 'build')")
    step_index: int = Field(..., description="Order in workflow (0, 1, 2...)")
    status: str = Field(..., description="Step status: pending/running/completed/failed/skipped")
    session_id: Optional[str] = Field(None, description="Claude Code session ID for this step")
    started_at: Optional[datetime] = Field(None, description="When step started")
    completed_at: Optional[datetime] = Field(None, description="When step completed")
    files_modified: List[str] = Field(default_factory=list, description="Files modified in this step")
    summary: Optional[str] = Field(None, description="AI summary of step")
    duration_seconds: Optional[int] = Field(None, description="Step duration")
    error_message: Optional[str] = Field(None, description="Error message if failed")

    @field_validator('files_modified', mode='before')
    @classmethod
    def parse_files_modified(cls, v):
        """Parse JSON string to list if needed"""
        if isinstance(v, str):
            try:
                return json.loads(v) if v else []
            except json.JSONDecodeError:
                return []
        return v or []


class WorkflowRunResponse(BaseModel):
    """Response model for workflow run data"""
    model_config = ConfigDict(from_attributes=True)

    run_id: str = Field(..., description="Unique workflow run identifier")
    project_name: str = Field(..., description="Project this workflow belongs to")
    project_path: str = Field(..., description="Absolute path to project")
    workflow_name: str = Field(..., description="Name of the workflow")
    workflow_path: str = Field(..., description="Path to workflow YAML file")
    workflow_level: str = Field(..., description="'project' or 'global'")
    status: str = Field(..., description="Workflow status: pending/running/completed/failed/cancelled")
    current_step_id: Optional[str] = Field(None, description="Currently executing step ID")
    input_text: str = Field(..., description="User's input text")
    created_at: datetime = Field(..., description="When workflow was queued")
    started_at: Optional[datetime] = Field(None, description="When workflow execution started")
    completed_at: Optional[datetime] = Field(None, description="When workflow completed")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    state: Optional[Dict] = Field(None, description="Workflow state dictionary")
    steps: List[WorkflowStepResponse] = Field(default_factory=list, description="Workflow steps")

    @field_validator('state', mode='before')
    @classmethod
    def parse_state(cls, v):
        """Parse JSON string to dict if needed"""
        if isinstance(v, str):
            try:
                return json.loads(v) if v else None
            except json.JSONDecodeError:
                return None
        return v


class WorkflowInfoResponse(BaseModel):
    """Response model for workflow information"""
    name: str = Field(..., description="Workflow name (without namespace)")
    namespace: Optional[str] = Field(None, description="Namespace if present (e.g., 'agent-orc')")
    full_name: str = Field(..., description="Full workflow reference (e.g., 'agent-orc:develop-feature' or 'my-workflow')")
    description: str = Field(..., description="Workflow description")
    level: str = Field(..., description="'project' or 'global'")
    path: str = Field(..., description="Path to workflow YAML file")
    steps: List[str] = Field(..., description="List of step IDs")
