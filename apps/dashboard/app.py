#!/usr/bin/env python3
"""
Agent Orchestrator Dashboard - Single Page App
Enhanced design matching Next.js quality standards
"""
import streamlit as st
import httpx
from datetime import datetime
from pathlib import Path
import json
import time

# Page config
st.set_page_config(
    page_title="Agent Orchestrator",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# API configuration
API_BASE = "http://localhost:7778/api"

# ============================================================================
# Load Custom CSS
# ============================================================================
def load_css():
    """Load custom CSS from external file"""
    css_file = Path(__file__).parent / "style.css"
    if css_file.exists():
        with open(css_file) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

load_css()

# ============================================================================
# Helper Functions
# ============================================================================

def format_relative_time(timestamp: datetime | None) -> str:
    """Format timestamp as relative time"""
    if not timestamp:
        return "Never"

    now = datetime.now()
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

def format_duration(seconds: int | None) -> str:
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

def format_number(num: int) -> str:
    """Format number with commas"""
    return f"{num:,}"

def parse_datetime(dt_str):
    """Parse datetime string to datetime object"""
    if isinstance(dt_str, str):
        try:
            return datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
        except:
            return None
    return dt_str

def get_status_badge(status: str) -> str:
    """Get HTML for status badge"""
    status_map = {
        'completed': ('✅', 'status-completed'),
        'pending': ('⏳', 'status-pending'),
        'processing': ('🔄', 'status-processing'),
        'failed': ('❌', 'status-failed')
    }

    emoji, css_class = status_map.get(status, ('❓', 'status-pending'))
    return f'<span class="status-badge {css_class}">{emoji} {status}</span>'

def render_progress_bar(percentage: float, color: str = "#3B82F6") -> str:
    """Render a progress bar"""
    return f"""
    <div class="progress-bar">
        <div class="progress-fill" style="width: {percentage}%; background-color: {color};"></div>
    </div>
    """

def render_tool_bar(tool_name: str, count: int, total: int, percentage: float) -> str:
    """Render a tool usage bar"""
    # Create visual bar using Unicode blocks
    bar_length = 20
    filled = int(bar_length * percentage / 100)
    bar = "█" * filled + "░" * (bar_length - filled)

    return f"""
    <div class="tool-bar">
        <div class="tool-name">{tool_name}</div>
        <div class="tool-visual">{bar}</div>
        <div class="tool-count">{count} calls ({percentage:.0f}%)</div>
    </div>
    """

# ============================================================================
# View: Projects List
# ============================================================================

def view_projects():
    """Show list of all projects"""
    st.title("🤖 Agent Orchestrator")
    st.divider()

    st.subheader("Projects")

    # Fetch projects from API
    try:
        response = httpx.get(f"{API_BASE}/projects", timeout=10.0)
        response.raise_for_status()
        projects = response.json()
    except Exception as e:
        st.error(f"⚠️ Failed to connect to API server")
        st.info("Make sure the server is running:\n\n`uv run apps/run.py`")
        if st.button("Retry"):
            st.rerun()
        return

    if not projects:
        st.info("📂 No projects found yet. Claude Code sessions will appear here automatically when you start working in projects.")
        return

    # Display projects in cards
    cols = st.columns(4)

    for idx, project in enumerate(projects):
        with cols[idx % 4]:
            with st.container(border=True):
                st.markdown(f"**📁 {project['project_name']}**")
                st.caption(f"📊 {project['total_sessions']} · 🕐 {format_relative_time(parse_datetime(project.get('last_session')))}")

                # Two buttons: Sessions and Workflows
                btn_col1, btn_col2 = st.columns(2)
                with btn_col1:
                    if st.button("Sessions", key=f"view_{project['project_name']}", use_container_width=True):
                        st.query_params["view"] = "sessions"
                        st.query_params["project_name"] = project['project_name']
                        st.rerun()

                with btn_col2:
                    if st.button("Workflows", key=f"workflows_{project['project_name']}", use_container_width=True):
                        st.query_params["view"] = "workflows"
                        st.query_params["project_name"] = project['project_name']
                        st.query_params["project_path"] = project['project_path']
                        st.rerun()

# ============================================================================
# View: Project Sessions
# ============================================================================

def view_sessions(project_name: str):
    """Show all sessions for a specific project"""
    col1, col2 = st.columns([1, 6])
    with col1:
        if st.button("← Back"):
            st.query_params.clear()
            st.rerun()
    with col2:
        st.title(project_name)

    st.divider()

    # Fetch sessions for this project
    try:
        response = httpx.get(f"{API_BASE}/projects/{project_name}/sessions", timeout=10.0)
        response.raise_for_status()
        sessions = response.json()
    except Exception as e:
        st.error(f"Failed to load sessions: {e}")
        return

    if not sessions:
        st.info("📋 No sessions found for this project")
        return

    # Project stats
    total_sessions = len(sessions)
    completed_sessions = [s for s in sessions if s.get('status') == 'completed']
    total_time = sum(s.get('duration_seconds', 0) or 0 for s in completed_sessions)
    total_tokens = sum((s.get('tokens_input', 0) or 0) + (s.get('tokens_output', 0) or 0) for s in completed_sessions)

    with st.container(border=True):
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Sessions", total_sessions)
        with col2:
            st.metric("Time", format_duration(total_time))
        with col3:
            st.metric("Tokens", format_number(total_tokens))
        with col4:
            last_session = parse_datetime(sessions[0].get('started_at')) if sessions else None
            is_active = last_session and (datetime.now() - last_session).total_seconds() < 86400
            st.metric("Status", "Active" if is_active else "Idle")

    st.subheader("Sessions")

    # Display sessions in 2 columns
    session_cols = st.columns(2)

    for idx, session in enumerate(sessions):
        col = session_cols[idx % 2]

        with col:
            with st.container(border=True):
                # Header row - more compact
                status = session.get('status', 'unknown')
                status_badge = get_status_badge(status)
                session_id_short = session['session_id'][:8]
                started_at = parse_datetime(session.get('started_at'))
                time_ago = format_relative_time(started_at)

                st.markdown(f"{status_badge} `{session_id_short}` · {time_ago}", unsafe_allow_html=True)

                # Summary (show full, but smaller font via caption)
                summary = session.get('summary')
                if summary and status == 'completed':
                    st.caption(summary)

                # Compact metadata
                files = session.get('files_modified', [])
                tools = session.get('tool_calls', {})
                duration = format_duration(session.get('duration_seconds'))
                total_tokens = (session.get('tokens_input', 0) or 0) + (session.get('tokens_output', 0) or 0)

                parts = []
                if files and isinstance(files, list):
                    parts.append(f"📁{len(files)}")
                if duration != "N/A":
                    parts.append(f"⏱️{duration}")
                if total_tokens > 0:
                    parts.append(f"🎯{format_number(total_tokens)}")

                if parts:
                    st.caption(" · ".join(parts))

                if st.button("View", key=f"view_{session['session_id']}", use_container_width=True):
                    st.query_params["view"] = "session"
                    st.query_params["session_id"] = session['session_id']
                    st.query_params["project_name"] = project_name
                    st.rerun()

# ============================================================================
# View: Session Details
# ============================================================================

def view_session_details(session_id: str, project_name: str = None):
    """Show detailed information about a specific session"""
    col1, col2 = st.columns([1, 6])
    with col1:
        if project_name:
            if st.button("← Back"):
                st.query_params["view"] = "sessions"
                st.query_params["project_name"] = project_name
                if "session_id" in st.query_params:
                    del st.query_params["session_id"]
                st.rerun()
        else:
            if st.button("← Back"):
                st.query_params.clear()
                st.rerun()
    with col2:
        st.title("Session Details")

    st.divider()

    # Fetch session details
    try:
        response = httpx.get(f"{API_BASE}/sessions/{session_id}", timeout=10.0)
        response.raise_for_status()
        session = response.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            st.error("🔍 Session not found. This session may have been deleted or the ID is incorrect.")
        else:
            st.error(f"Failed to load session: {e}")
        return
    except Exception as e:
        st.error(f"Failed to load session: {e}")
        return

    # Status badge
    status = session.get('status', 'unknown')
    status_badge = get_status_badge(status)
    st.markdown(status_badge, unsafe_allow_html=True)

    # Session info
    with st.container(border=True):
        st.caption(f"`{session['session_id']}`")
        started_at = parse_datetime(session.get('started_at'))
        started_str = started_at.strftime("%b %d %I:%M %p") if started_at else "Unknown"
        duration = format_duration(session.get('duration_seconds'))
        st.caption(f"Started: {started_str} · Duration: {duration}")

    # Overview metrics
    st.subheader("📊 Overview")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        files = session.get('files_modified', [])
        file_count = len(files) if isinstance(files, list) else 0
        st.metric("Files", file_count)

    with col2:
        st.metric("Duration", format_duration(session.get('duration_seconds')))

    with col3:
        total_tokens = (session.get('tokens_input', 0) or 0) + (session.get('tokens_output', 0) or 0)
        st.metric("Tokens", format_number(total_tokens))

    with col4:
        tools = session.get('tool_calls', {})
        tool_count = sum(tools.values()) if tools else 0
        st.metric("Tools", tool_count)

    # Two column layout
    content_col1, content_col2 = st.columns([3, 2])

    with content_col1:
        # Summary
        st.subheader("📝 Summary")
        summary = session.get('summary')
        if summary:
            with st.container(border=True):
                st.write(summary)
        else:
            st.info("No summary available.")

        # Files modified
        st.subheader("📁 Files")
        files = session.get('files_modified', [])
        if files and isinstance(files, list):
            with st.container(border=True):
                for file in files:
                    st.code(file, language=None)
        else:
            st.info("No files modified.")

    with content_col2:
        # Tool usage
        st.subheader("🔧 Tools")
        tools = session.get('tool_calls', {})
        if tools:
            with st.container(border=True):
                sorted_tools = sorted(tools.items(), key=lambda x: x[1], reverse=True)
                total_calls = sum(tools.values())
                for tool, count in sorted_tools:
                    percentage = (count / total_calls * 100) if total_calls > 0 else 0
                    st.markdown(render_tool_bar(tool, count, total_calls, percentage), unsafe_allow_html=True)
        else:
            st.info("No tool usage data.")

        # Token breakdown
        st.subheader("🎯 Tokens")
        with st.container(border=True):
            input_tokens = session.get('tokens_input', 0) or 0
            output_tokens = session.get('tokens_output', 0) or 0
            cache_tokens = session.get('tokens_cache_read', 0) or 0
            st.caption(f"In: {format_number(input_tokens)}")
            st.caption(f"Out: {format_number(output_tokens)}")
            st.caption(f"Cache: {format_number(cache_tokens)}")

    # Error info (if any) - inline
    if session.get('error_message'):
        st.error(f"❌ {session['error_message']} (Retries: {session.get('retry_count', 0)})")

    # Workflow linkage (if session is part of a workflow)
    workflow_run_id = session.get('workflow_run_id')
    if workflow_run_id:
        st.divider()
        st.subheader("🔄 Workflow Context")
        with st.container(border=True):
            st.caption(f"This session is part of workflow: `{workflow_run_id}`")
            workflow_step_id = session.get('workflow_step_id')
            if workflow_step_id:
                st.caption(f"Step: **{workflow_step_id}**")

            if st.button("View Workflow", key="view_workflow_from_session"):
                st.query_params["view"] = "workflow_status"
                st.query_params["run_id"] = workflow_run_id
                st.rerun()

# ============================================================================
# View: Workflows List
# ============================================================================

def view_workflows(project_name: str, project_path: str):
    """Show available workflows for a project"""
    col1, col2 = st.columns([1, 6])
    with col1:
        if st.button("← Back"):
            st.query_params.clear()
            st.rerun()
    with col2:
        st.title(f"{project_name} - Workflows")

    st.divider()

    # Fetch available workflows
    try:
        response = httpx.get(
            f"{API_BASE}/workflows",
            params={"project_path": project_path},
            timeout=10.0
        )
        response.raise_for_status()
        workflows = response.json()
    except Exception as e:
        st.error(f"Failed to load workflows: {e}")
        return

    if not workflows:
        st.info("📋 No workflows found. Create workflows in `~/.claude/workflows/` or `./.claude/workflows/`")
        return

    # Group workflows by namespace
    namespaced = {}
    flat = []

    for wf in workflows:
        if wf.get('namespace'):
            namespace = wf['namespace']
            if namespace not in namespaced:
                namespaced[namespace] = []
            namespaced[namespace].append(wf)
        else:
            flat.append(wf)

    # Display namespaced workflows
    if namespaced:
        for namespace in sorted(namespaced.keys()):
            st.subheader(f"📦 {namespace}")
            for wf in namespaced[namespace]:
                with st.container(border=True):
                    col1, col2 = st.columns([3, 1])

                    with col1:
                        level_badge = "🏠 Project" if wf['level'] == 'project' else "🌍 Global"
                        st.markdown(f"### {wf['name']} {level_badge}")
                        st.caption(wf.get('description', 'No description'))
                        st.caption(f"**Steps:** {' → '.join(wf.get('steps', []))}")

                    with col2:
                        if st.button("Execute", key=f"exec_{wf['full_name']}", use_container_width=True):
                            st.query_params["view"] = "workflow_execute"
                            st.query_params["workflow_name"] = wf['full_name']
                            st.query_params["project_name"] = project_name
                            st.query_params["project_path"] = project_path
                            st.rerun()

    # Display flat workflows
    if flat:
        st.subheader("📋 Other")
        for wf in flat:
            with st.container(border=True):
                col1, col2 = st.columns([3, 1])

                with col1:
                    level_badge = "🏠 Project" if wf['level'] == 'project' else "🌍 Global"
                    st.markdown(f"### {wf['name']} {level_badge}")
                    st.caption(wf.get('description', 'No description'))
                    st.caption(f"**Steps:** {' → '.join(wf.get('steps', []))}")

                with col2:
                    if st.button("Execute", key=f"exec_{wf['full_name']}", use_container_width=True):
                        st.query_params["view"] = "workflow_execute"
                        st.query_params["workflow_name"] = wf['full_name']
                        st.query_params["project_name"] = project_name
                        st.query_params["project_path"] = project_path
                        st.rerun()

    # Workflow history
    st.divider()
    st.subheader("Recent Workflow Runs")

    # Fetch workflow runs for this project
    try:
        response = httpx.get(
            f"{API_BASE}/workflows/runs",
            params={"project_name": project_name, "limit": 10},
            timeout=10.0
        )
        response.raise_for_status()
        workflow_runs = response.json()
    except Exception as e:
        st.error(f"Failed to load workflow runs: {e}")
        workflow_runs = []

    if not workflow_runs:
        st.info("📊 No workflow runs yet. Execute a workflow above to get started.")
    else:
        # Display workflow runs in 2 columns
        run_cols = st.columns(2)

        for idx, run in enumerate(workflow_runs):
            col = run_cols[idx % 2]

            with col:
                with st.container(border=True):
                    # Header row
                    status = run.get('status', 'unknown')
                    status_badge = get_status_badge(status)
                    run_id_short = run['run_id'][:12]
                    created_at = parse_datetime(run.get('created_at'))
                    time_ago = format_relative_time(created_at)

                    st.markdown(f"{status_badge} `{run_id_short}` · {time_ago}", unsafe_allow_html=True)

                    # Workflow name
                    st.caption(f"**{run['workflow_name']}**")

                    # Input text (truncated)
                    input_text = run.get('input_text', '')
                    if input_text:
                        truncated = input_text[:60] + "..." if len(input_text) > 60 else input_text
                        st.caption(f"_{truncated}_")

                    # Step progress
                    steps = run.get('steps', [])
                    if steps:
                        total_steps = len(steps)
                        completed_steps = sum(1 for s in steps if s.get('status') == 'completed')
                        st.caption(f"Steps: {completed_steps}/{total_steps}")

                    if st.button("View", key=f"view_run_{run['run_id']}", use_container_width=True):
                        st.query_params["view"] = "workflow_status"
                        st.query_params["run_id"] = run['run_id']
                        st.rerun()

# ============================================================================
# View: Workflow Execution Form
# ============================================================================

def view_workflow_execute(workflow_name: str, project_name: str, project_path: str):
    """Form to execute a workflow"""
    col1, col2 = st.columns([1, 6])
    with col1:
        if st.button("← Back"):
            st.query_params["view"] = "workflows"
            del st.query_params["workflow_name"]
            del st.query_params["project_path"]
            st.rerun()
    with col2:
        st.title(f"Execute: {workflow_name}")

    st.divider()

    # Fetch workflow info
    try:
        response = httpx.get(
            f"{API_BASE}/workflows",
            params={"project_path": project_path},
            timeout=10.0
        )
        response.raise_for_status()
        workflows = response.json()
        workflow = next((w for w in workflows if w['full_name'] == workflow_name), None)
    except Exception as e:
        st.error(f"Failed to load workflow: {e}")
        return

    if not workflow:
        st.error(f"Workflow '{workflow_name}' not found")
        return

    # Display workflow info
    with st.container(border=True):
        st.subheader("Workflow Details")
        if workflow.get('namespace'):
            st.markdown(f"**Namespace:** {workflow['namespace']}")
        st.markdown(f"**Name:** {workflow['name']}")
        st.markdown(f"**Description:** {workflow.get('description', 'No description')}")
        st.markdown(f"**Level:** {'Project' if workflow['level'] == 'project' else 'Global'}")
        st.markdown(f"**Steps:** {' → '.join(workflow.get('steps', []))}")

    st.divider()

    # Execution form
    st.subheader("Execute Workflow")

    with st.form("execute_workflow_form"):
        input_text = st.text_area(
            "Input/Description",
            placeholder="Enter the task description or feature to implement...",
            help="This will be passed to the first step as {input}",
            height=100
        )

        submitted = st.form_submit_button("🚀 Execute Workflow", use_container_width=True)

        if submitted:
            if not input_text.strip():
                st.error("Please provide input text for the workflow")
            else:
                # Execute the workflow
                try:
                    response = httpx.post(
                        f"{API_BASE}/workflows/execute",
                        json={
                            "workflow_name": workflow_name,
                            "input_text": input_text.strip(),
                            "project_path": project_path
                        },
                        timeout=30.0
                    )
                    response.raise_for_status()
                    result = response.json()

                    st.success(f"✅ Workflow started! Run ID: `{result['run_id']}`")
                    st.info("The workflow executor will pick this up within 2 seconds...")

                    # Redirect to status view after brief delay
                    time.sleep(2)
                    st.query_params["view"] = "workflow_status"
                    st.query_params["run_id"] = result['run_id']
                    for key in ["workflow_name", "project_path"]:
                        if key in st.query_params:
                            del st.query_params[key]
                    st.rerun()

                except Exception as e:
                    st.error(f"Failed to execute workflow: {e}")

# ============================================================================
# View: Workflow Status (Real-time)
# ============================================================================

def view_workflow_status(run_id: str):
    """Show real-time workflow execution status"""
    col1, col2 = st.columns([1, 6])
    with col1:
        if st.button("← Back"):
            # Try to go back to workflows or projects
            if "project_name" in st.query_params:
                st.query_params["view"] = "workflows"
                del st.query_params["run_id"]
            else:
                st.query_params.clear()
            st.rerun()
    with col2:
        st.title("Workflow Status")

    st.divider()

    # Fetch workflow status
    try:
        response = httpx.get(f"{API_BASE}/workflows/{run_id}", timeout=10.0)
        response.raise_for_status()
        workflow = response.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            st.error("🔍 Workflow not found")
        else:
            st.error(f"Failed to load workflow: {e}")
        return
    except Exception as e:
        st.error(f"Failed to load workflow: {e}")
        return

    # Workflow header
    status = workflow.get('status', 'unknown')
    status_badge = get_status_badge(status)
    st.markdown(status_badge, unsafe_allow_html=True)

    # Workflow info
    with st.container(border=True):
        st.caption(f"**Run ID:** `{workflow['run_id']}`")
        st.caption(f"**Workflow:** {workflow['workflow_name']}")
        st.caption(f"**Input:** {workflow.get('input_text', 'N/A')}")

        created_at = parse_datetime(workflow.get('created_at'))
        started_at = parse_datetime(workflow.get('started_at'))

        if created_at:
            st.caption(f"**Created:** {created_at.strftime('%b %d %I:%M %p')}")
        if started_at:
            st.caption(f"**Started:** {started_at.strftime('%b %d %I:%M %p')}")

    # Progress overview
    steps = workflow.get('steps', [])
    if steps:
        total_steps = len(steps)
        completed_steps = sum(1 for s in steps if s.get('status') == 'completed')
        progress_pct = (completed_steps / total_steps * 100) if total_steps > 0 else 0

        st.subheader(f"Progress: {completed_steps}/{total_steps} steps")
        st.markdown(render_progress_bar(progress_pct), unsafe_allow_html=True)

    # Steps detail
    st.subheader("Steps")

    for step in steps:
        step_status = step.get('status', 'pending')
        step_emoji = {
            'pending': '⏳',
            'running': '🔄',
            'completed': '✅',
            'failed': '❌',
            'cancelled': '🚫',
            'skipped': '⏭️'
        }.get(step_status, '❓')

        with st.container(border=True):
            st.markdown(f"### {step_emoji} {step['step_id']} - {step_status}")

            # Step details
            if step.get('summary'):
                st.caption(step['summary'])

            # Files modified
            files = step.get('files_modified', [])
            if files and isinstance(files, list):
                st.caption(f"**Files modified ({len(files)}):** {', '.join(files[:3])}" +
                          (f" and {len(files) - 3} more" if len(files) > 3 else ""))

            # Duration
            if step.get('duration_seconds'):
                st.caption(f"**Duration:** {format_duration(step['duration_seconds'])}")

            # Session link
            if step.get('session_id'):
                if st.button(f"View Session", key=f"view_session_{step['step_id']}"):
                    st.query_params["view"] = "session"
                    st.query_params["session_id"] = step['session_id']
                    st.rerun()

            # Error
            if step.get('error_message'):
                st.error(f"❌ {step['error_message']}")

    # Auto-refresh if workflow is still running
    if status in ['pending', 'running']:
        st.info("🔄 Auto-refreshing in 5 seconds...")
        time.sleep(5)
        st.rerun()

    # Cancel button
    if status in ['pending', 'running']:
        st.divider()
        if st.button("🛑 Cancel Workflow", type="secondary"):
            try:
                response = httpx.post(f"{API_BASE}/workflows/{run_id}/cancel", timeout=10.0)
                response.raise_for_status()
                st.success("✅ Workflow cancelled")
                time.sleep(1)
                st.rerun()
            except Exception as e:
                st.error(f"Failed to cancel workflow: {e}")

# ============================================================================
# Main Router
# ============================================================================

def main():
    """Route to appropriate view based on query parameters"""

    # Get query parameters
    view = st.query_params.get("view", "projects")
    project_name = st.query_params.get("project_name")
    project_path = st.query_params.get("project_path")
    session_id = st.query_params.get("session_id")
    workflow_name = st.query_params.get("workflow_name")
    run_id = st.query_params.get("run_id")

    # Route to appropriate view
    if view == "workflow_status" and run_id:
        view_workflow_status(run_id)
    elif view == "workflow_execute" and workflow_name and project_name and project_path:
        view_workflow_execute(workflow_name, project_name, project_path)
    elif view == "workflows" and project_name and project_path:
        view_workflows(project_name, project_path)
    elif view == "session" and session_id:
        view_session_details(session_id, project_name)
    elif view == "sessions" and project_name:
        view_sessions(project_name)
    else:
        view_projects()

if __name__ == "__main__":
    main()
