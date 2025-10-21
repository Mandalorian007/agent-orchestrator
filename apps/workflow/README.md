# Workflow App

Multi-step workflow orchestration with observability-driven state management.

## Purpose

Execute workflows (plan → build → test → review → pr) where observability data from each step flows to the next.

## Status

⚠️ **Not yet implemented** - Planned for Phase 3

## Planned Components

### engine.py

Execute workflow steps sequentially, capturing observability data.

```python
from apps.workflow import WorkflowEngine
from apps.observability import ObservabilityDB

db = ObservabilityDB()
engine = WorkflowEngine(db)

# Execute a workflow
run = engine.execute(
    workflow_name="develop-feature",
    user_input="Add dark mode toggle",
    project_path="/path/to/project"
)

# Check status
status = engine.get_status(run.run_id)
```

### definitions.py

Load and validate workflow YAML files.

```python
from apps.workflow import load_workflow

workflow = load_workflow("develop-feature.yml")
# Returns validated workflow definition
```

### state.py

Manage workflow state and variable expansion.

```python
from apps.workflow import WorkflowState

state = WorkflowState(run_id="wfr_123")

# After step completes, add its observability data
state.add_step_result("plan", session_id="ses_001")

# Expand variables for next step
command = state.expand("{plan.files}")  # Returns ["docs/plan.md"]
```

## Workflow Definition Format

```yaml
name: develop-feature

steps:
  - id: plan
    run: /agent-orc:plan "{input}"

  - id: build
    run: /agent-orc:build "Review the plan from {plan.files}"

  - id: test
    run: /agent-orc:test

  - id: review
    run: /agent-orc:review

  - id: pr
    run: /agent-orc:pr
```

## How It Works

1. User provides input: "Add dark mode toggle"
2. Engine executes each step:
   - Expands variables in `run` command
   - Runs Claude Code command
   - Waits for session to complete
   - Queries observability for session data
   - Makes data available to next step
3. State flows naturally through workflow

## Used By

- **apps/server/** - Server provides API/UI to execute workflows
- **commands/** - Future: slash commands to trigger workflows

## Uses

- **apps/observability/** - Queries session data to build workflow state
- **common/utils** - Shared utilities

## Design Principles

1. **Observability-driven** - State comes from session data, not stored separately
2. **Simple variables** - `{input}`, `{step_id.files}`, `{step_id.summary}`
3. **Sequential execution** - Steps run one at a time
4. **Natural flow** - Data passes between steps automatically
5. **Clean separation** - Workflow engine doesn't know about Claude Code internals
