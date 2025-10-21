# Workflow Orchestration

> **Status**: Phase 3 of MVP (Final phase after Backend API and Dashboard UI)

## Core Concept

A workflow is a sequence of steps where **observability data bridges between steps**.

Three concepts:

1. **Steps**: Each step has an `id` and a `run` command
2. **State**: Built from observability data after each step completes
3. **Variables**: Reference state using `{input}`, `{step_id.files}`, `{step_id.summary}`

## Native Claude Code Integration

Workflows mirror Claude Code's existing conventions to feel like a native feature.

### Dual-Level Discovery Pattern

Just like commands and hooks, workflows follow the **project → global precedence** pattern:

```
Project Level (Highest Priority)
  ./.claude/workflows/*.yml
      ↓ (if not found)
Global Level (Fallback)
  ~/.claude/workflows/*.yml
```

**Discovery Flow:**
1. User requests workflow: `develop-feature`
2. System checks: `./.claude/workflows/develop-feature.yml` (project-specific)
3. If not found, checks: `~/.claude/workflows/develop-feature.yml` (global)
4. If not found, raises `WorkflowNotFoundError`

**Why This Matters:**
- **Consistency**: Same pattern as commands (`.claude/commands/`) and hooks
- **Composability**: Project workflows compose project commands; global workflows compose global commands
- **Customization**: Override global workflows per-project without conflicts
- **Native Feel**: Discoverable via filesystem, no complex registry

### Directory Structure

```
# Source templates (version controlled in agent-orchestrator repo)
agent-orchestrator/
  workflows/
    agent-orc/                   # Namespaced workflows
      develop-feature.yml        # Template for full feature development
      quick-fix.yml              # Template for quick bug fixes

# Global workflows (installed via setup script)
~/.claude/
  workflows/
    agent-orc/                   # Managed namespace
      develop-feature.yml        # agent-orc:develop-feature
      quick-fix.yml              # agent-orc:quick-fix

    custom/                      # User namespace
      deploy.yml                 # custom:deploy

    my-workflow.yml              # Flat workflow (no namespace)

# Project workflows (project-specific overrides)
my-project/
  .claude/
    workflows/
      agent-orc/                 # Override managed namespace
        develop-feature.yml      # Overrides global agent-orc:develop-feature

      my-workflow.yml            # Flat override
```

### Namespace Support

Workflows support optional 1-level namespacing for organization:

**Syntax**: `namespace:workflow-name` (e.g., `agent-orc:develop-feature`)

**Structure**:
- **Flat**: `.claude/workflows/my-workflow.yml` → `my-workflow`
- **Namespaced**: `.claude/workflows/agent-orc/develop-feature.yml` → `agent-orc:develop-feature`

**Benefits**:
- Clean separation of managed vs user workflows
- Avoid name collisions
- Consistent with command namespacing (`/agent-orc:plan`)
- Project overrides work for both flat and namespaced

**Discovery**:
```python
# Flat workflow
discover_workflow("my-workflow", project_path)
  → Checks ./.claude/workflows/my-workflow.yml
  → Checks ~/.claude/workflows/my-workflow.yml

# Namespaced workflow
discover_workflow("agent-orc:develop-feature", project_path)
  → Checks ./.claude/workflows/agent-orc/develop-feature.yml
  → Checks ~/.claude/workflows/agent-orc/develop-feature.yml
```

**Validation**:
- Only 1 level of nesting allowed (`namespace:name`)
- Reserved namespaces blocked: `.`, `..`, `~`, `workflows`
- No path separators allowed in namespace

**Installation:**
```bash
# Install global workflow templates
uv run scripts/setup-global-workflows.py

# Remove agent-orchestrator managed workflows
uv run scripts/remove-global-workflows.py
```

### Workflow Definition

```yaml
# Example: ~/.claude/workflows/develop-feature.yml
name: develop-feature
description: Plan, implement, test, and create PR for a feature

steps:
  - id: plan
    run: /agent-orc:plan "{input}"

  - id: build
    run: /agent-orc:build "Review the plan from {plan.files[0]}"

  - id: test
    run: /agent-orc:test

  - id: review
    run: /agent-orc:review

  - id: pr
    run: /agent-orc:pr
```

```yaml
# Example: ./.claude/workflows/develop-feature.yml (project override)
name: develop-feature
description: Custom workflow for this project

steps:
  - id: plan
    run: /plan "{input}"  # Project-level command

  - id: build
    run: /build "Review {plan.files[0]}"  # Different steps

  - id: lint
    run: /lint  # Extra step

  - id: test
    run: /test

  - id: pr
    run: /pr
```

## Async Architecture: Long-Running Execution

**Critical Constraint**: Each workflow step executes `claude -p "..." --output-format json`, which **blocks the thread** until Claude completes (5-15 minutes per step). A 5-step workflow could run 30-60 minutes.

### The Problem

```bash
# This command BLOCKS for 5-15 minutes
$ claude -p "/plan Add dark mode" --output-format json
# ... waits ...
# ... waits ...
# ... waits ...
{"session_id": "ses_xyz", "status": "completed"}
```

If this runs in the API request thread:
- ❌ HTTP request times out
- ❌ API server becomes unresponsive
- ❌ No way to track progress mid-execution

### The Solution: Background Executor Pattern

```
┌─────────────────────────────────────────────────────────────┐
│                    ASYNC WORKFLOW PATTERN                    │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Client                API Server         Workflow Executor  │
│    │                      │                      │           │
│    │ POST /execute        │                      │           │
│    ├─────────────────────>│                      │           │
│    │                      │                      │           │
│    │                      │ Create run (pending) │           │
│    │                      │                      │           │
│    │   201 + run_id       │                      │           │
│    │<─────────────────────┤                      │           │
│    │                      │                      │           │
│    │                      │           ┌──────────▼────────┐  │
│    │                      │           │ Poll for pending  │  │
│    │                      │           │ workflows (2s)    │  │
│    │                      │           └──────────┬────────┘  │
│    │                      │                      │           │
│    │                      │           Pick up run (running)  │
│    │                      │                      │           │
│    │                      │           Execute step 1         │
│    │                      │           (BLOCKS 5-15 min)      │
│    │                      │                      │           │
│    │ GET /status          │                      │           │
│    ├─────────────────────>│                      │           │
│    │   {status: running}  │                      │           │
│    │<─────────────────────┤                      │           │
│    │                      │                      │           │
│    │                      │           Update DB (step done)  │
│    │                      │                      │           │
│    │                      │           Execute step 2         │
│    │                      │           (BLOCKS 5-15 min)      │
│    │                      │                      │           │
│    │ GET /status          │                      │                      │
│    ├─────────────────────>│                      │           │
│    │   {status: running}  │                      │           │
│    │<─────────────────────┤                      │           │
│    │                      │                      │           │
│    │                      │           All steps done         │
│    │                      │           (status=completed)     │
│    │                      │                      │           │
│    │ GET /status          │                      │           │
│    ├─────────────────────>│                      │           │
│    │   {status: completed}│                      │           │
│    │<─────────────────────┤                      │           │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### Architecture Components

#### 1. API Server (Non-Blocking)
**Purpose**: Accept requests, return immediately

**Responsibilities**:
- Create workflow run record (status: `pending`)
- Return `201 Created` with `run_id`
- Serve status queries (`GET /workflows/{run_id}`)
- Never blocks on Claude execution

#### 2. Workflow Executor (Background Service)
**Purpose**: Execute long-running workflows concurrently using thread pool

**Responsibilities**:
- Maintain thread pool (5 concurrent workers)
- Poll database for `pending` workflow runs (every 2 seconds)
- Submit workflows to thread pool
- Each thread executes entire workflow from start to finish
- Update database after each step
- Mark workflow as `completed` or `failed`

**Key Insight**: Uses ThreadPoolExecutor with 5 workers. Each thread picks up a workflow and **owns it until completion** - no abandonment. `subprocess.run()` releases GIL, so blocking is fine and doesn't affect other threads.

#### 3. Database (State Coordination)
**Purpose**: Coordinate between API and Executor

**Responsibilities**:
- Store workflow runs with status tracking
- Store step execution details
- Link sessions to workflow steps
- Enable status polling

## Data Models

### WorkflowRun Table

```python
WorkflowRun:
  run_id: str              # "wfr_abc123" (primary key)
  project_name: str        # Project context
  project_path: str        # Execution directory

  # Workflow metadata
  workflow_name: str       # "develop-feature"
  workflow_path: str       # "/path/to/develop-feature.yml"
  workflow_level: str      # "project" or "global"

  # Execution state
  status: str              # "pending" | "running" | "completed" | "failed" | "cancelled"
  current_step_id: str     # Which step is currently executing

  # User input
  input_text: str          # User's initial prompt

  # Timestamps
  created_at: datetime     # When queued
  started_at: datetime     # When executor picked it up
  completed_at: datetime   # When finished

  # Results
  error_message: str       # If failed
  state: str               # JSON: full state dict
```

### WorkflowStep Table

```python
WorkflowStep:
  id: int                  # Auto-increment primary key
  run_id: str              # Foreign key to WorkflowRun

  # Step identity
  step_id: str             # "plan", "build", etc.
  step_index: int          # Order in workflow (0, 1, 2...)

  # Execution
  status: str              # "pending" | "running" | "completed" | "failed" | "skipped"
  session_id: str          # Links to SessionRecord

  # Timestamps
  started_at: datetime     # When step began
  completed_at: datetime   # When step finished

  # Results (from observability)
  files_modified: str      # JSON array
  summary: str             # AI summary
  duration_seconds: int    # Execution time
  error_message: str       # If failed
```

### SessionRecord Table (Enhanced)

```python
SessionRecord:
  # ... existing fields ...

  # Workflow linkage (NEW)
  workflow_run_id: str     # Links to WorkflowRun (nullable)
  workflow_step_id: str    # "plan", "build", etc. (nullable)
```

**Key Relationship**: When a workflow step executes, the resulting Claude session is linked back to the workflow run and step. This enables:
- Viewing all sessions for a workflow
- Viewing workflow context for any session
- Full audit trail from workflow → steps → sessions

## Code Flow

### 1. Workflow Discovery

**Module**: `apps/workflow/discovery.py`

**Flow**:
```
discover_workflow(name, project_path)
  ↓
Parse namespace from name (if ":" present)
  ↓
If namespaced (e.g., "agent-orc:develop-feature"):
  Check: {project_path}/.claude/workflows/agent-orc/develop-feature.yml
  ↓ (if not found)
  Check: ~/.claude/workflows/agent-orc/develop-feature.yml
Else flat (e.g., "my-workflow"):
  Check: {project_path}/.claude/workflows/my-workflow.yml
  ↓ (if not found)
  Check: ~/.claude/workflows/my-workflow.yml
  ↓ (if not found)
Raise: WorkflowNotFoundError
  ↓ (if found)
Return: WorkflowInfo(name, namespace, full_name, path, level)
```

**List All Workflows**:
```
list_workflows(project_path)
  ↓
Scan: ~/.claude/workflows/*.yml (flat global workflows)
  ↓
Scan: ~/.claude/workflows/*/*.yml (namespaced global workflows, 1 level deep)
  ↓
Scan: {project_path}/.claude/workflows/*.yml (flat project workflows)
  ↓
Scan: {project_path}/.claude/workflows/*/*.yml (namespaced project workflows)
  ↓
Merge: Project workflows override global by full_name
  ↓
Return: List of WorkflowInfo(name, namespace, full_name, path, level, description)
```

### 2. Workflow Execution Request

**Endpoint**: `POST /api/workflows/execute`

**Flow**:
```
Request: {workflow_name, input_text, project_path}
  ↓
Discover workflow (project → global)
  ↓
Create WorkflowRun record:
  - status: "pending"
  - workflow_name, workflow_path, workflow_level
  - input_text, project_path
  ↓
Create WorkflowStep records (one per step):
  - status: "pending"
  - step_id, step_index
  ↓
Return: 201 Created
  {
    "run_id": "wfr_abc123",
    "status": "pending",
    "message": "Workflow queued. Poll GET /workflows/{run_id}"
  }
```

**Time**: < 50ms (just database inserts)

### 3. Background Execution Loop

**Service**: `apps/workflow/executor.py` (separate process with thread pool)

**Main Thread (Polling Loop)**:
```
ThreadPoolExecutor (5 workers) running
  ↓
while running:
  ↓
Query DB: SELECT * FROM workflow_runs WHERE status = 'pending'
  ↓
For each pending run:
  ↓
Submit to thread pool: executor.submit(_execute_workflow, run)
  ↓ (returns immediately - future object)
Sleep 2 seconds
Loop
```

**Worker Thread (Workflow Execution)**:
```
Thread picks up workflow from queue
  ↓
Mark as "running" (started_at = now)
  ↓
Load workflow YAML
  ↓
Initialize state: {"input": user_input}
  ↓
For each step in workflow:
    ↓
  Update step: status = "running"
  Update run: current_step_id = step.id
    ↓
  Expand variables: {input}, {plan.files}, etc.
    ↓
  Build command: claude -p "{expanded}" --output-format json
    ↓
  Execute command: subprocess.run(...) [BLOCKS 5-15 MIN IN THIS THREAD]
    ↓
  Parse JSON output → session_id
    ↓
  Wait for observability to process session (poll DB)
    ↓
  Extract observability data (files, summary, duration)
    ↓
  Update step: status = "completed", session_id, results
  Update state: state[step.id] = {session_id, files, summary, ...}
    ↓
  Continue to next step...
  ↓
Mark workflow: status = "completed" (or "failed" on error)
Store final state as JSON
  ↓
Thread returns to pool for next workflow
```

**Key Points**:
- **5 concurrent workflows**: Thread pool handles parallel execution
- **Workflow affinity**: Each thread owns its workflow until completion
- **No abandonment**: Thread doesn't pick up new work until current workflow done
- **Sequential steps**: Within a workflow, steps execute sequentially
- **GIL release**: `subprocess.run()` releases GIL, other threads continue
- **Database coordination**: All threads share same SQLite connection pool
- **Fault tolerance**: Errors captured per-step and workflow-level

**Preventing Double-Pickup**:
The main thread polls and submits, but we must prevent the same workflow being submitted twice:

```python
# Track submitted workflows in memory
submitted = set()

while running:
    pending = db.get_pending_workflow_runs()

    for run in pending:
        if run['run_id'] not in submitted:
            future = executor.submit(_execute_workflow, run)
            submitted.add(run['run_id'])

            # Clean up completed
            future.add_done_callback(
                lambda f, rid=run['run_id']: submitted.discard(rid)
            )

    time.sleep(2)
```

This ensures:
- Each workflow submitted exactly once
- If 10 workflows pending + 5 threads busy → 5 workflows queued, 5 waiting for next poll
- Threads finish current workflow before picking next from queue
- No workflow left behind

**Concurrency Example**:
```
Time T0:
- Submit workflows A, B, C, D, E, F, G, H, I, J (10 total)

Time T1:
- Thread 1 → Workflow A (all steps)
- Thread 2 → Workflow B (all steps)
- Thread 3 → Workflow C (all steps)
- Thread 4 → Workflow D (all steps)
- Thread 5 → Workflow E (all steps)
- Workflows F, G, H, I, J → In executor queue

Time T2: (Thread 3 finishes Workflow C first)
- Thread 1 → Still on Workflow A
- Thread 2 → Still on Workflow B
- Thread 3 → Workflow F (picks next from queue)
- Thread 4 → Still on Workflow D
- Thread 5 → Still on Workflow E

Result: 5 workflows running concurrently at all times until queue is empty
```

### 4. Status Polling

**Endpoint**: `GET /api/workflows/{run_id}`

**Flow**:
```
Query DB: SELECT * FROM workflow_runs WHERE run_id = ?
  ↓
Query DB: SELECT * FROM workflow_steps WHERE run_id = ? ORDER BY step_index
  ↓
Return:
  {
    "run_id": "wfr_abc123",
    "workflow_name": "develop-feature",
    "status": "running",
    "current_step_id": "build",
    "created_at": "...",
    "started_at": "...",
    "steps": [
      {
        "step_id": "plan",
        "status": "completed",
        "session_id": "ses_xyz",
        "summary": "...",
        "files_modified": [...],
        "duration_seconds": 45
      },
      {
        "step_id": "build",
        "status": "running",
        "session_id": null,
        "summary": null,
        ...
      },
      ...
    ]
  }
```

**Time**: < 10ms (just database reads)

**Client Pattern**: Poll this endpoint every 5 seconds to show real-time progress

## Managing Blocking Terminal Calls

### The Core Challenge

```bash
# This is what happens under the hood for each step:
claude -p "/plan Add dark mode" --output-format json
```

This command:
- Spawns a new Claude Code session
- Waits for AI to respond (30 seconds - 15 minutes)
- Waits for transcript to be written
- Returns JSON: `{"session_id": "ses_xyz", "status": "completed"}`

**Total blocking time per step**: 5-15 minutes
**Total blocking time for 5-step workflow**: 30-60 minutes

### Thread Pool Execution Strategy

```
┌─────────────────────────────────────────────────────────┐
│                    PROCESS LAYOUT                        │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  Process 1: API Server (uvicorn)                        │
│    - Accepts HTTP requests                              │
│    - Returns immediately (< 50ms)                       │
│    - Never blocks on Claude                             │
│    - Port: 7778                                         │
│                                                          │
│  Process 2: Workflow Executor (Python + ThreadPool)     │
│    - Main thread: Polls for pending workflows           │
│    - ThreadPoolExecutor: 5 worker threads               │
│    - Each worker: Executes one workflow start-to-finish │
│    - Blocking subprocess.run() is OK (releases GIL)     │
│    - Runs 24/7 in background                            │
│                                                          │
│  Process 3: Dashboard (Streamlit)                       │
│    - Polls API for status                               │
│    - Shows real-time progress                           │
│    - Port: 7779                                         │
│                                                          │
│  Process 4: Observability Watcher (Python)              │
│    - Processes transcripts                              │
│    - Provides data to workflow steps                    │
│                                                          │
└─────────────────────────────────────────────────────────┘

All coordinated via shared SQLite database
```

### ThreadPoolExecutor Pattern

**Module**: `apps/workflow/executor.py`

**Architecture**:
```python
from concurrent.futures import ThreadPoolExecutor

class WorkflowExecutor:
    def __init__(self, max_workers=5):
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.db = ObservabilityDB()

    def run(self):
        """Main polling loop"""
        while True:
            pending = self.db.get_pending_workflow_runs()

            for run in pending:
                # Submit to thread pool (non-blocking)
                # Each thread will execute the ENTIRE workflow
                future = self.executor.submit(self._execute_workflow, run)

            time.sleep(2)

    def _execute_workflow(self, run):
        """Execute single workflow (runs in worker thread)"""
        # This entire function runs in one thread
        # Thread owns this workflow until completion

        for step in workflow.steps:
            # Blocking subprocess.run() - releases GIL
            session_id = self._run_claude_command(...)
            # Update DB with step completion

        # Mark workflow complete

def _run_claude_command(self, command: str, cwd: str):
    """Execute Claude and BLOCK until completion"""

    full_cmd = f'claude -p "{command}" --output-format json'

    # BLOCKS for 5-15 minutes in this thread
    # Releases GIL so other threads continue
    result = subprocess.run(
        full_cmd,
        shell=True,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=1800  # 30 min timeout
    )

    output = json.loads(result.stdout)
    return output['session_id']
```

**Why This Works**:
- 5 threads = 5 concurrent workflows
- Each thread owns one workflow until completion (no abandonment)
- `subprocess.run()` releases GIL during system calls
- Blocking in one thread doesn't affect others
- Shared memory = easy SQLite access
- Lower overhead than multiprocessing

### Observability Integration

After each Claude command completes:

```
Claude command finishes → session_id returned
  ↓
Wait for observability to process (poll database)
  ↓
Check: SELECT * FROM sessions WHERE session_id = ? AND status = 'completed'
  ↓
If not ready: sleep 2 seconds, retry (max 5 minutes)
  ↓
If ready: extract data (files, summary, duration)
  ↓
Store in workflow step record
  ↓
Add to state dict for next step
```

**Key**: Observability watcher runs independently, processing transcripts asynchronously. Workflow executor waits for it to finish before proceeding.

## State Management

### State Dictionary Evolution

**Initial State**:
```python
state = {
    "input": "Add dark mode toggle"
}
```

**After Step 1 (plan) Completes**:
```python
state = {
    "input": "Add dark mode toggle",

    "plan": {
        "session_id": "ses_xyz789",
        "files": ["docs/dark-mode-spec.md"],
        "summary": "Created implementation plan for dark mode toggle...",
        "duration": 45,
        "tools_used": {"Write": 1, "Read": 2}
    }
}
```

**After Step 2 (build) Completes**:
```python
state = {
    "input": "Add dark mode toggle",

    "plan": { ... },

    "build": {
        "session_id": "ses_abc456",
        "files": [
            "src/theme.ts",
            "src/ThemeToggle.tsx",
            "src/App.tsx"
        ],
        "summary": "Implemented dark mode toggle using CSS variables...",
        "duration": 180,
        "tools_used": {"Read": 3, "Edit": 5, "Bash": 2}
    }
}
```

**Storage**: State is stored as JSON in `workflow_runs.state` column after workflow completes.

### Variable Expansion

Before each step executes, variables are expanded:

```yaml
# Original step definition
run: /agent-orc:build "Review the plan from {plan.files[0]}"
```

**Expansion Process**:
```python
template = '/agent-orc:build "Review the plan from {plan.files[0]}"'
state = {
    "input": "Add dark mode",
    "plan": {
        "files": ["docs/dark-mode-spec.md"],
        ...
    }
}

# Simple string replacement
expanded = template
  .replace("{plan.files[0]}", "docs/dark-mode-spec.md")

# Result:
'/agent-orc:build "Review the plan from docs/dark-mode-spec.md"'
```

**Supported Variables**:
- `{input}` - User's initial prompt
- `{step_id.field}` - Any field from previous step
- `{step_id.files}` - Array of files
- `{step_id.files[0]}` - First file
- `{step_id.summary}` - AI summary
- `{step_id.session_id}` - Session ID

## Access Interfaces

### 1. REST API

**Execute Workflow**:
```bash
POST /api/workflows/execute
Content-Type: application/json

{
  "workflow_name": "agent-orc:develop-feature",  # Namespaced workflow
  "input_text": "Add dark mode toggle",
  "project_path": "/Users/user/my-project"
}

Response: 201 Created
{
  "run_id": "wfr_abc123",
  "status": "pending",
  "message": "Workflow queued. Poll GET /workflows/wfr_abc123"
}
```

**Poll Status**:
```bash
GET /api/workflows/wfr_abc123

Response: 200 OK
{
  "run_id": "wfr_abc123",
  "workflow_name": "develop-feature",
  "status": "running",
  "current_step_id": "build",
  "steps": [
    {
      "step_id": "plan",
      "status": "completed",
      "duration_seconds": 45,
      ...
    },
    {
      "step_id": "build",
      "status": "running",
      ...
    }
  ]
}
```

**Cancel Workflow**:
```bash
POST /api/workflows/wfr_abc123/cancel

Response: 200 OK
{
  "message": "Workflow cancelled"
}
```

**List Available Workflows**:
```bash
GET /api/workflows?project_path=/Users/user/my-project

Response: 200 OK
[
  {
    "name": "develop-feature",
    "namespace": "agent-orc",
    "full_name": "agent-orc:develop-feature",
    "description": "Plan, implement, test, and create PR",
    "level": "global",
    "path": "/Users/user/.claude/workflows/agent-orc/develop-feature.yml",
    "steps": ["plan", "build", "test", "review", "pr"]
  },
  {
    "name": "quick-fix",
    "namespace": "agent-orc",
    "full_name": "agent-orc:quick-fix",
    "description": "Quick bug fix workflow",
    "level": "global",
    "path": "/Users/user/.claude/workflows/agent-orc/quick-fix.yml",
    "steps": ["plan", "build", "test", "pr"]
  },
  {
    "name": "my-workflow",
    "namespace": null,
    "full_name": "my-workflow",
    "description": "Custom flat workflow",
    "level": "project",
    "path": "/Users/user/my-project/.claude/workflows/my-workflow.yml",
    "steps": ["analyze", "fix"]
  }
]
```

### 2. MCP Server

**Tools**:
```python
execute_workflow(
    workflow_name: str,
    input_text: str,
    project_path: str
) -> dict

get_workflow_status(
    run_id: str
) -> dict

list_workflows(
    project_path: str
) -> list
```

**Usage Example** (voice assistant):
```
User: "Execute the develop-feature workflow to add dark mode"
  ↓
AI calls: execute_workflow(
    workflow_name="develop-feature",
    input_text="Add dark mode toggle",
    project_path=cwd
)
  ↓
AI receives: {"run_id": "wfr_abc123", "status": "pending"}
  ↓
User: "What's the status?"
  ↓
AI calls: get_workflow_status(run_id="wfr_abc123")
  ↓
AI receives: {"status": "running", "current_step_id": "build", ...}
  ↓
AI responds: "The workflow is running. Currently on the build step..."
```

### 3. Web Dashboard

**Views**:
1. **Workflows List**: Browse available workflows (project + global)
2. **Execute Form**: Input workflow name and prompt
3. **Status View**: Real-time progress with auto-refresh
4. **History**: Past workflow runs

**Auto-Refresh Logic**:
```python
# Streamlit dashboard
if workflow_status in ['pending', 'running']:
    time.sleep(5)  # Wait 5 seconds
    st.rerun()     # Auto-refresh page
```

## Service Manager Integration

**File**: `apps/run.py`

**Process Startup**:
```
1. Start Observability Watcher (PID: 12345)
2. Start Workflow Executor (PID: 12346)  ← NEW
3. Start API Server (PID: 12347)
4. Start Dashboard (PID: 12348)

All services running
Press Ctrl+C to stop
```

**Graceful Shutdown**:
```python
signal.SIGINT received
  ↓
Terminate all child processes
  ↓
Wait for clean exit
  ↓
Close database connections
  ↓
Exit
```

## Error Handling

### Step Failure

```
Step execution fails
  ↓
Capture error message
  ↓
Update step: status = "failed", error_message = "..."
  ↓
Update workflow: status = "failed", error_message = "Step X failed: ..."
  ↓
Stop execution (don't proceed to next step)
```

### Timeout Handling

```
subprocess.run(timeout=1800)  # 30 min timeout
  ↓
If timeout exceeded:
  ↓
Raise TimeoutExpired
  ↓
Captured as error: "Step timeout (30 minutes)"
  ↓
Workflow marked as "failed"
```

### Observability Timeout

```
Wait for observability (max 5 minutes)
  ↓
Poll every 2 seconds
  ↓
If not ready after 5 minutes:
  ↓
Step marked as "failed"
  ↓
Error: "Observability timeout for session X"
```

### Executor Crash Recovery

```
Executor crashes mid-workflow
  ↓
Workflow run left in "running" state
  ↓
On executor restart:
  ↓
Query: SELECT * FROM workflow_runs WHERE status = 'running'
  ↓
For each stale run:
  ↓
Check: started_at > 2 hours ago?
  ↓
If yes: Mark as "failed", error = "Executor crash"
  ↓
Resume processing new pending workflows
```

## Common Workflow Patterns

### 1. Feature Development

```yaml
name: develop-feature
description: Full feature development cycle

steps:
  - id: plan
    run: /agent-orc:plan "{input}"

  - id: build
    run: /agent-orc:build "Implement: {plan.files[0]}"

  - id: test
    run: /agent-orc:test

  - id: review
    run: /agent-orc:review

  - id: pr
    run: /agent-orc:pr
```

### 2. Bug Fix

```yaml
name: fix-bug
description: Quick bug fix workflow

steps:
  - id: plan
    run: /agent-orc:plan "{input}"

  - id: build
    run: /agent-orc:build "Fix: {plan.summary}"

  - id: test
    run: /agent-orc:test

  - id: pr
    run: /agent-orc:pr
```

### 3. Documentation

```yaml
name: write-docs
description: Generate documentation for code

steps:
  - id: analyze
    run: /analyze-code "{input}"

  - id: write
    run: /write-docs "Document: {analyze.files}"

  - id: review
    run: /review-docs "Review: {write.files}"
```

### 4. Project-Specific Override

**Global** (`~/.claude/workflows/deploy.yml`):
```yaml
name: deploy
steps:
  - id: build
    run: /build
  - id: deploy
    run: /deploy
```

**Project** (`./.claude/workflows/deploy.yml`):
```yaml
name: deploy
steps:
  - id: build
    run: /custom-build  # Different build process
  - id: test
    run: /e2e-test      # Extra step
  - id: deploy
    run: /deploy-docker # Different deploy
```

## Design Principles

### 1. Native Integration
- Mirrors Claude Code's file-based conventions
- Project → global precedence (same as commands)
- Discoverable via filesystem
- No complex configuration

### 2. Async by Default
- API never blocks on execution
- Background executor handles long-running tasks
- Status polling for real-time updates
- Fault-tolerant design

### 3. Observability-Driven
- Every step tracked in database
- Sessions linked to workflows
- Full audit trail
- State rebuilt from observability data

### 4. Simplicity
- Three concepts: Steps, State, Variables
- Minimal abstraction
- Explicit over implicit
- Easy to debug

### 5. Composability
- Workflows compose commands
- Commands can be overridden per-project
- Steps are independent
- State flows naturally

## Implementation Checklist

### ✅ Phase 3A: Core Infrastructure (COMPLETE)
- [x] Add workflow tables to database schema
- [x] Implement workflow discovery (project → global)
- [x] Create workflow YAML parser
- [x] Build workflow executor service
- [x] Add executor to service manager

### ✅ Phase 3B: API Integration (COMPLETE)
- [x] Add `POST /api/workflows/execute` endpoint
- [x] Add `GET /api/workflows/{run_id}` endpoint
- [x] Add `POST /api/workflows/{run_id}/cancel` endpoint
- [x] Add `GET /api/workflows` list endpoint
- [x] Create MCP tools for workflows

### ✅ Phase 3C: Dashboard Integration (COMPLETE)
- [x] Add workflows list view
- [x] Add workflow execution form
- [x] Add real-time status view with auto-refresh
- [x] Add workflow history view
- [x] Add session → workflow linkage display

### ✅ Phase 3D: Installation & Distribution (COMPLETE)
- [x] Create workflow templates directory (`workflows/`)
- [x] Create `scripts/setup-global-workflows.py` installer
- [x] Create `scripts/remove-global-workflows.py` removal tool
- [x] Add workflow marker system for safe updates
- [x] Update `/setup` command to include workflows
- [x] Update README and documentation

### Phase 3E: Testing (Next)
- [ ] Test project → global precedence
- [ ] Test long-running workflows (30+ min)
- [ ] Test error handling and recovery
- [ ] Test cancellation
- [ ] Test observability integration

## Future Enhancements

**Not in MVP, but considered for future**:

- Parallel step execution
- Conditional steps (`if: {plan.files.length} > 0`)
- Step retries (`retry: 3`)
- Human approval gates (`approval: required`)
- Workflow composition (workflows calling workflows)
- Event triggers (git push → workflow)
- Scheduled workflows (cron-like)
- Workflow templates with variables

**For now**: Keep it simple. Prove the concept. Ship the MVP.

## Summary

**Workflows = Native + Async + Observability**

**Native**:
- `.claude/workflows/` (project → global)
- Mirrors commands and hooks
- Discoverable, customizable, composable

**Async**:
- API returns immediately (201 + run_id)
- ThreadPoolExecutor with 5 workers for concurrent execution
- Each thread owns workflow until completion (no abandonment)
- Status polling for progress
- Thread isolation for reliability (subprocess.run() releases GIL)

**Observability**:
- Every step tracked in database
- Sessions linked to workflows
- State from observability data
- Full audit trail

This creates a workflow system that feels like a native Claude Code feature while handling the complexity of long-running, multi-step AI processes.

Clean. Powerful. Native.
