#!/usr/bin/env python3
"""
Observability Database
SQLite database for tracking Claude Code sessions and projects using SQLModel
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from sqlmodel import SQLModel, Field, Session, create_engine, select, Index


class Project(SQLModel, table=True):
    """Project model - tracks projects with Claude Code sessions"""

    __tablename__ = "projects"

    project_name: str = Field(primary_key=True)
    project_path: str
    last_session: Optional[datetime] = None
    total_sessions: int = Field(default=0)
    is_excluded: bool = Field(default=False)


class SessionRecord(SQLModel, table=True):
    """Session model - tracks individual Claude Code sessions"""

    __tablename__ = "sessions"

    session_id: str = Field(primary_key=True)
    project_name: str = Field(index=True)
    transcript_path: str

    # Status tracking
    status: str = Field(default="pending", index=True)
    # Values: 'pending', 'processing', 'completed', 'failed'

    # File state tracking
    transcript_mtime: Optional[float] = None  # Last mtime we processed
    last_check_at: Optional[datetime] = None  # When we last checked the file

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: datetime = Field(index=True)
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

    # Workflow linkage (NEW)
    workflow_run_id: Optional[str] = Field(default=None, index=True)
    workflow_step_id: Optional[str] = None


class WorkflowRun(SQLModel, table=True):
    """Workflow run model - tracks workflow executions"""

    __tablename__ = "workflow_runs"

    run_id: str = Field(primary_key=True)
    project_name: str = Field(index=True)
    project_path: str

    # Workflow metadata
    workflow_name: str = Field(index=True)
    workflow_path: str
    workflow_level: str  # "project" or "global"

    # Execution state
    status: str = Field(default="pending", index=True)
    # Values: 'pending', 'running', 'completed', 'failed', 'cancelled'
    current_step_id: Optional[str] = None

    # User input
    input_text: str

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Results
    error_message: Optional[str] = None
    state: Optional[str] = None  # JSON: full state dict


class WorkflowStep(SQLModel, table=True):
    """Workflow step model - tracks individual workflow steps"""

    __tablename__ = "workflow_steps"

    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: str = Field(index=True)

    # Step identity
    step_id: str
    step_index: int

    # Execution
    status: str = Field(default="pending")
    # Values: 'pending', 'running', 'completed', 'failed', 'skipped'
    session_id: Optional[str] = None

    # Timestamps
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Results (from observability)
    files_modified: Optional[str] = None  # JSON array
    summary: Optional[str] = None
    duration_seconds: Optional[int] = None
    error_message: Optional[str] = None


class ObservabilityDB:
    """SQLModel-based database client for observability data"""

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize database connection

        Args:
            db_path: Path to SQLite database file. Defaults to ~/.claude/observability.db
        """
        if db_path is None:
            db_path = Path.home() / ".claude" / "observability.db"

        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Create engine
        self.engine = create_engine(f"sqlite:///{self.db_path}")

        # Create tables
        SQLModel.metadata.create_all(self.engine)

    def is_project_excluded(self, project_name: str) -> bool:
        """
        Check if a project is excluded from observation

        Args:
            project_name: Name of the project

        Returns:
            True if project is excluded, False otherwise
        """
        with Session(self.engine) as session:
            project = session.get(Project, project_name)
            return project.is_excluded if project else False

    def add_or_update_project(
        self,
        project_name: str,
        project_path: str,
        is_excluded: bool = False
    ):
        """
        Add or update a project

        Args:
            project_name: Name of the project
            project_path: Absolute path to the project
            is_excluded: Whether to exclude from observation
        """
        with Session(self.engine) as session:
            project = session.get(Project, project_name)

            if project:
                # Update existing
                project.project_path = project_path
                project.is_excluded = is_excluded
            else:
                # Create new
                project = Project(
                    project_name=project_name,
                    project_path=project_path,
                    is_excluded=is_excluded
                )
                session.add(project)

            session.commit()

    def start_session(
        self,
        session_id: str,
        project_name: str,
        transcript_path: str
    ):
        """
        Record the start of a session

        Args:
            session_id: Unique session identifier
            project_name: Name of the project
            transcript_path: Path to the transcript JSONL file
        """
        with Session(self.engine) as session:
            # Check if session already exists
            existing = session.get(SessionRecord, session_id)

            if existing:
                # Update start time
                existing.started_at = datetime.utcnow()
            else:
                # Create new session
                new_session = SessionRecord(
                    session_id=session_id,
                    project_name=project_name,
                    transcript_path=transcript_path,
                    started_at=datetime.utcnow()
                )
                session.add(new_session)

            session.commit()

    def end_session(
        self,
        session_id: str,
        summary: Optional[str] = None,
        files_modified: Optional[List[str]] = None,
        tool_calls: Optional[Dict[str, int]] = None,
        duration_seconds: Optional[int] = None,
        tokens_input: int = 0,
        tokens_output: int = 0,
        tokens_cache_read: int = 0
    ):
        """
        Record the end of a session with observability data

        Args:
            session_id: Unique session identifier
            summary: AI-generated summary of what was accomplished
            files_modified: List of file paths that were modified
            tool_calls: Dictionary of tool names to call counts
            duration_seconds: Duration of the session in seconds
            tokens_input: Number of input tokens
            tokens_output: Number of output tokens
            tokens_cache_read: Number of cache read tokens
        """
        with Session(self.engine) as session:
            # Get session record
            session_record = session.get(SessionRecord, session_id)

            if not session_record:
                return

            # Update session data
            session_record.ended_at = datetime.utcnow()
            session_record.summary = summary
            session_record.files_modified = json.dumps(files_modified) if files_modified else None
            session_record.tool_calls = json.dumps(tool_calls) if tool_calls else None
            session_record.duration_seconds = duration_seconds
            session_record.tokens_input = tokens_input
            session_record.tokens_output = tokens_output
            session_record.tokens_cache_read = tokens_cache_read

            # Update project stats
            project = session.get(Project, session_record.project_name)
            if project:
                project.last_session = datetime.utcnow()
                project.total_sessions += 1

            session.commit()

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Get session details

        Args:
            session_id: Unique session identifier

        Returns:
            Session data as dictionary, or None if not found
        """
        with Session(self.engine) as session:
            session_record = session.get(SessionRecord, session_id)

            if not session_record:
                return None

            # Convert to dict with proper JSON serialization
            # Keep JSON fields as strings for API compatibility
            data = session_record.model_dump(mode='json')

            return data

    def list_projects(self, include_excluded: bool = False) -> List[Dict[str, Any]]:
        """
        List all projects

        Args:
            include_excluded: Whether to include excluded projects

        Returns:
            List of project dictionaries
        """
        with Session(self.engine) as session:
            statement = select(Project).order_by(Project.last_session.desc())

            if not include_excluded:
                statement = statement.where(Project.is_excluded == False)

            projects = session.exec(statement).all()
            return [project.model_dump(mode='json') for project in projects]

    def list_sessions(
        self,
        project_name: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        List sessions with optional filters

        Args:
            project_name: Filter by project name
            limit: Maximum number of sessions to return

        Returns:
            List of session dictionaries
        """
        with Session(self.engine) as session:
            statement = select(SessionRecord).order_by(SessionRecord.started_at.desc()).limit(limit)

            if project_name:
                statement = statement.where(SessionRecord.project_name == project_name)

            sessions = session.exec(statement).all()

            # Convert to dicts with proper JSON serialization
            # Keep JSON fields as strings for API compatibility
            results = []
            for sess in sessions:
                data = sess.model_dump(mode='json')
                results.append(data)

            return results

    # Watcher-specific methods

    def create_pending_session(
        self,
        session_id: str,
        project_name: str,
        transcript_path: str
    ):
        """
        Create a new session in pending state (called by hooks)
        Idempotent - safe to call multiple times for same session_id

        Args:
            session_id: Unique session identifier
            project_name: Name of the project
            transcript_path: Path to the transcript JSONL file
        """
        with Session(self.engine) as session:
            # Check if session already exists
            existing = session.get(SessionRecord, session_id)

            if existing:
                # Session already created (e.g., by SubagentStop), just return
                # Don't update anything - watcher will handle updates
                return

            # Create new session
            new_session = SessionRecord(
                session_id=session_id,
                project_name=project_name,
                transcript_path=transcript_path,
                started_at=datetime.utcnow(),
                status='pending'
            )
            session.add(new_session)
            session.commit()

    def get_sessions_to_check(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get sessions that need checking by the watcher

        Returns sessions with status:
        - 'pending' or 'processing' (always check)
        - 'completed' but not checked in last 5 minutes (recheck for updates)

        Args:
            limit: Maximum number of sessions to return

        Returns:
            List of session dictionaries
        """
        from datetime import timedelta

        with Session(self.engine) as session:
            # Pending/processing always check
            stmt1 = (
                select(SessionRecord)
                .where(SessionRecord.status.in_(['pending', 'processing']))
                .order_by(SessionRecord.created_at)
            )

            # Completed but haven't checked recently
            five_min_ago = datetime.utcnow() - timedelta(minutes=5)
            stmt2 = (
                select(SessionRecord)
                .where(SessionRecord.status == 'completed')
                .where(
                    (SessionRecord.last_check_at.is_(None)) |
                    (SessionRecord.last_check_at < five_min_ago)
                )
                .order_by(SessionRecord.updated_at.desc())
            )

            results = list(session.exec(stmt1).all()) + list(session.exec(stmt2).all())
            return [s.model_dump(mode='json') for s in results[:limit]]

    def get_all_pending_sessions(self) -> List[Dict[str, Any]]:
        """
        Get ALL pending sessions (for startup backfill)

        Returns:
            List of all pending session dictionaries
        """
        with Session(self.engine) as session:
            statement = (
                select(SessionRecord)
                .where(SessionRecord.status == 'pending')
                .order_by(SessionRecord.created_at)
            )
            sessions = session.exec(statement).all()
            return [s.model_dump(mode='json') for s in sessions]

    def update_session_status(self, session_id: str, status: str):
        """
        Update session status

        Args:
            session_id: Unique session identifier
            status: New status ('pending', 'processing', 'completed', 'failed')
        """
        with Session(self.engine) as session:
            record = session.get(SessionRecord, session_id)
            if record:
                record.status = status
                record.updated_at = datetime.utcnow()
                session.commit()

    def update_session_data(
        self,
        session_id: str,
        transcript_mtime: float,
        summary: Optional[str],
        files_modified: Optional[List[str]],
        tool_calls: Optional[Dict[str, int]],
        duration_seconds: Optional[int],
        tokens_input: int,
        tokens_output: int,
        tokens_cache_read: int,
        status: str = 'completed'
    ):
        """
        Update session with processed data and mark as completed

        Args:
            session_id: Unique session identifier
            transcript_mtime: File modification time when processed
            summary: Session summary
            files_modified: List of modified file paths
            tool_calls: Dictionary of tool call counts
            duration_seconds: Session duration
            tokens_input: Input tokens
            tokens_output: Output tokens
            tokens_cache_read: Cache read tokens
            status: Final status (default 'completed')
        """
        with Session(self.engine) as session:
            record = session.get(SessionRecord, session_id)
            if record:
                record.transcript_mtime = transcript_mtime
                record.summary = summary
                record.files_modified = json.dumps(files_modified) if files_modified else None
                record.tool_calls = json.dumps(tool_calls) if tool_calls else None
                record.duration_seconds = duration_seconds
                record.tokens_input = tokens_input
                record.tokens_output = tokens_output
                record.tokens_cache_read = tokens_cache_read
                record.status = status
                record.updated_at = datetime.utcnow()
                record.last_check_at = datetime.utcnow()
                record.ended_at = datetime.utcnow()

                # Update project stats
                project = session.get(Project, record.project_name)
                if project:
                    project.last_session = datetime.utcnow()
                    project.total_sessions += 1

                session.commit()

    def update_last_check(self, session_id: str):
        """
        Update last check time (file still being written or doesn't exist yet)

        Args:
            session_id: Unique session identifier
        """
        with Session(self.engine) as session:
            record = session.get(SessionRecord, session_id)
            if record:
                record.last_check_at = datetime.utcnow()
                session.commit()

    def increment_retry(self, session_id: str):
        """
        Increment retry count for a session

        Args:
            session_id: Unique session identifier
        """
        with Session(self.engine) as session:
            record = session.get(SessionRecord, session_id)
            if record:
                record.retry_count += 1
                record.last_check_at = datetime.utcnow()
                session.commit()

    def mark_session_failed(self, session_id: str, error_message: str):
        """
        Mark session as failed with error message

        Args:
            session_id: Unique session identifier
            error_message: Error description
        """
        with Session(self.engine) as session:
            record = session.get(SessionRecord, session_id)
            if record:
                record.status = 'failed'
                record.error_message = error_message
                record.updated_at = datetime.utcnow()
                session.commit()

    # Workflow-specific methods

    def create_workflow_run(
        self,
        run_id: str,
        project_name: str,
        project_path: str,
        workflow_name: str,
        workflow_path: str,
        workflow_level: str,
        input_text: str
    ) -> Dict[str, Any]:
        """
        Create a new workflow run

        Args:
            run_id: Unique workflow run identifier
            project_name: Name of the project
            project_path: Absolute path to the project
            workflow_name: Name of the workflow
            workflow_path: Path to workflow YAML file
            workflow_level: "project" or "global"
            input_text: User's input text

        Returns:
            Workflow run data as dictionary
        """
        with Session(self.engine) as session:
            workflow_run = WorkflowRun(
                run_id=run_id,
                project_name=project_name,
                project_path=project_path,
                workflow_name=workflow_name,
                workflow_path=workflow_path,
                workflow_level=workflow_level,
                input_text=input_text,
                status='pending'
            )
            session.add(workflow_run)
            session.commit()
            session.refresh(workflow_run)
            return workflow_run.model_dump(mode='json')

    def create_workflow_step(
        self,
        run_id: str,
        step_id: str,
        step_index: int
    ):
        """
        Create a new workflow step

        Args:
            run_id: Workflow run ID
            step_id: Step identifier (e.g., "plan", "build")
            step_index: Order in workflow (0, 1, 2...)
        """
        with Session(self.engine) as session:
            step = WorkflowStep(
                run_id=run_id,
                step_id=step_id,
                step_index=step_index,
                status='pending'
            )
            session.add(step)
            session.commit()

    def get_workflow_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        """
        Get workflow run details

        Args:
            run_id: Workflow run identifier

        Returns:
            Workflow run data as dictionary, or None if not found
        """
        with Session(self.engine) as session:
            workflow_run = session.get(WorkflowRun, run_id)
            if not workflow_run:
                return None
            return workflow_run.model_dump(mode='json')

    def get_workflow_steps(self, run_id: str) -> List[Dict[str, Any]]:
        """
        Get all steps for a workflow run

        Args:
            run_id: Workflow run identifier

        Returns:
            List of workflow step dictionaries ordered by step_index
        """
        with Session(self.engine) as session:
            statement = (
                select(WorkflowStep)
                .where(WorkflowStep.run_id == run_id)
                .order_by(WorkflowStep.step_index)
            )
            steps = session.exec(statement).all()
            return [step.model_dump(mode='json') for step in steps]

    def update_workflow_run_status(
        self,
        run_id: str,
        status: str,
        current_step_id: Optional[str] = None,
        error_message: Optional[str] = None,
        state: Optional[str] = None
    ):
        """
        Update workflow run status

        Args:
            run_id: Workflow run identifier
            status: New status
            current_step_id: Currently executing step ID
            error_message: Error message if failed
            state: Workflow state as JSON string
        """
        with Session(self.engine) as session:
            workflow_run = session.get(WorkflowRun, run_id)
            if workflow_run:
                workflow_run.status = status

                if current_step_id is not None:
                    workflow_run.current_step_id = current_step_id

                if error_message is not None:
                    workflow_run.error_message = error_message

                if state is not None:
                    workflow_run.state = state

                # Update timestamps based on status
                if status == 'running' and not workflow_run.started_at:
                    workflow_run.started_at = datetime.utcnow()
                elif status in ['completed', 'failed', 'cancelled']:
                    workflow_run.completed_at = datetime.utcnow()

                session.commit()

    def update_workflow_step(
        self,
        run_id: str,
        step_id: str,
        status: str,
        session_id: Optional[str] = None,
        files_modified: Optional[List[str]] = None,
        summary: Optional[str] = None,
        duration_seconds: Optional[int] = None,
        error_message: Optional[str] = None
    ):
        """
        Update workflow step with execution results

        Args:
            run_id: Workflow run identifier
            step_id: Step identifier
            status: New status
            session_id: Claude Code session ID for this step
            files_modified: List of modified files
            summary: AI summary of step
            duration_seconds: Step duration
            error_message: Error message if failed
        """
        with Session(self.engine) as session:
            statement = (
                select(WorkflowStep)
                .where(WorkflowStep.run_id == run_id)
                .where(WorkflowStep.step_id == step_id)
            )
            step = session.exec(statement).first()

            if step:
                step.status = status

                if session_id is not None:
                    step.session_id = session_id

                if files_modified is not None:
                    step.files_modified = json.dumps(files_modified)

                if summary is not None:
                    step.summary = summary

                if duration_seconds is not None:
                    step.duration_seconds = duration_seconds

                if error_message is not None:
                    step.error_message = error_message

                # Update timestamps
                if status == 'running' and not step.started_at:
                    step.started_at = datetime.utcnow()
                elif status in ['completed', 'failed', 'skipped']:
                    step.completed_at = datetime.utcnow()

                session.commit()

    def get_pending_workflow_runs(self) -> List[Dict[str, Any]]:
        """
        Get all pending workflow runs (for executor polling)

        Returns:
            List of pending workflow run dictionaries
        """
        with Session(self.engine) as session:
            statement = (
                select(WorkflowRun)
                .where(WorkflowRun.status == 'pending')
                .order_by(WorkflowRun.created_at)
            )
            runs = session.exec(statement).all()
            return [run.model_dump(mode='json') for run in runs]

    def link_session_to_workflow(
        self,
        session_id: str,
        workflow_run_id: str,
        workflow_step_id: str
    ):
        """
        Link a session to a workflow run and step

        Args:
            session_id: Session identifier
            workflow_run_id: Workflow run identifier
            workflow_step_id: Workflow step identifier
        """
        with Session(self.engine) as session:
            session_record = session.get(SessionRecord, session_id)
            if session_record:
                session_record.workflow_run_id = workflow_run_id
                session_record.workflow_step_id = workflow_step_id
                session.commit()

    def list_workflow_runs(
        self,
        project_name: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        List workflow runs with optional filters

        Args:
            project_name: Filter by project name
            limit: Maximum number of workflow runs to return

        Returns:
            List of workflow run dictionaries ordered by most recent first
        """
        with Session(self.engine) as session:
            statement = select(WorkflowRun).order_by(WorkflowRun.created_at.desc()).limit(limit)

            if project_name:
                statement = statement.where(WorkflowRun.project_name == project_name)

            runs = session.exec(statement).all()
            return [run.model_dump(mode='json') for run in runs]
