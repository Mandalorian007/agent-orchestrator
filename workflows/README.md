# Workflow Templates

This directory contains workflow templates for Agent Orchestrator. These workflows are installed globally via the setup script.

## Installation

```bash
# Install workflows to ~/.claude/workflows/
uv run scripts/setup-global-workflows.py

# Remove agent-orchestrator managed workflows
uv run scripts/remove-global-workflows.py
```

## Available Workflows

### develop-feature.yml
**Description:** Full feature development cycle

**Steps:**
1. `plan` - Create implementation plan using `/agent-orc:plan`
2. `build` - Implement feature based on plan using `/agent-orc:build`
3. `test` - Run tests using `/agent-orc:test`
4. `review` - Code review using `/agent-orc:review`
5. `pr` - Create pull request using `/agent-orc:pr`

**Usage:**
```yaml
# Via API
POST /api/workflows/execute
{
  "workflow_name": "develop-feature",
  "input_text": "Add dark mode toggle",
  "project_path": "/path/to/project"
}

# Via Dashboard
Navigate to project → Workflows → develop-feature → Execute

# Via MCP
Use agent-orchestrator MCP tool: execute_workflow()
```

### quick-fix.yml
**Description:** Quick bug fix workflow

**Steps:**
1. `plan` - Analyze and plan the fix using `/agent-orc:plan`
2. `fix` - Implement the fix using `/agent-orc:build`
3. `test` - Run tests using `/agent-orc:test`
4. `pr` - Create pull request using `/agent-orc:pr`

**Usage:**
```yaml
# Via API
POST /api/workflows/execute
{
  "workflow_name": "quick-fix",
  "input_text": "Fix authentication timeout bug",
  "project_path": "/path/to/project"
}
```

## Creating Custom Workflows

### Global Workflows (All Projects)

1. Create workflow in this directory:
```bash
vim workflows/my-workflow.yml
```

2. Add workflow marker (first line):
```yaml
# Agent Orchestrator Managed Workflow
# This workflow is installed from: agent-orchestrator/workflows/my-workflow.yml
name: my-workflow
description: Your workflow description

steps:
  - id: step1
    run: /agent-orc:plan "{input}"

  - id: step2
    run: /agent-orc:build "Implement {step1.summary}"
```

3. Install to global location:
```bash
uv run scripts/setup-global-workflows.py
```

4. Workflow is now available in all projects!

### Project-Specific Workflows

Create workflows in project `.claude/workflows/` directory:

```bash
mkdir -p .claude/workflows
vim .claude/workflows/custom-workflow.yml
```

**Project workflows override global workflows with the same name.**

## Workflow Format

```yaml
# Workflow marker (required for global workflows)
# Agent Orchestrator Managed Workflow
# This workflow is installed from: agent-orchestrator/workflows/workflow-name.yml

# Workflow metadata
name: workflow-name          # Required: workflow identifier
description: What it does    # Required: human-readable description

# Workflow steps
steps:
  - id: step_id              # Required: unique step identifier
    run: /command "{input}"  # Required: command to execute

  - id: step2
    run: /command "Use {step_id.field}"  # Can reference previous steps
```

## Variable Expansion

Steps can reference previous step outputs:

- `{input}` - User's initial input text
- `{step_id.session_id}` - Session ID from previous step
- `{step_id.files}` - Array of files from previous step
- `{step_id.files[0]}` - First file from previous step
- `{step_id.summary}` - AI summary from previous step
- `{step_id.duration}` - Duration in seconds

**Example:**
```yaml
steps:
  - id: plan
    run: /agent-orc:plan "{input}"

  - id: build
    run: /agent-orc:build "Review plan from {plan.files[0]}"

  - id: test
    run: /agent-orc:test "Test changes: {build.summary}"
```

## Discovery & Precedence

Workflows follow **project → global precedence**:

1. **Project-level**: `./.claude/workflows/workflow-name.yml` (highest priority)
2. **Global-level**: `~/.claude/workflows/workflow-name.yml` (fallback)

Project workflows override global workflows with the same name.

## Testing Workflows

```bash
# List available workflows
curl "http://localhost:7778/api/workflows?project_path=$(pwd)"

# Execute workflow
curl -X POST http://localhost:7778/api/workflows/execute \
  -H "Content-Type: application/json" \
  -d '{
    "workflow_name": "develop-feature",
    "input_text": "Add feature X",
    "project_path": "'"$(pwd)"'"
  }'

# Check status
curl http://localhost:7778/api/workflows/{run_id}
```

## Marker System

Workflows in this directory include a marker comment:
```yaml
# Agent Orchestrator Managed Workflow
# This workflow is installed from: agent-orchestrator/workflows/workflow-name.yml
```

This marker:
- Identifies workflows managed by Agent Orchestrator
- Enables safe updates (reinstalling updates the workflow)
- Enables clean removal (only marked workflows are removed)
- Preserves user-created workflows (no marker = user-created)

**User-created workflows in `~/.claude/workflows/` without this marker are never modified or removed.**

## Contributing

To add a new workflow template:

1. Create workflow YAML in this directory
2. Include the marker comment (see above)
3. Test installation: `uv run scripts/setup-global-workflows.py`
4. Test execution via API/Dashboard/MCP
5. Commit to repository

## See Also

- [Workflow Orchestration Spec](../spec/workflow-orchestration.md) - Complete workflow architecture
- [Global Hooks & Commands Framework](../spec/global-hooks-commands-framework.md) - Installation patterns
- [Project Layout](../spec/project-layout.md) - Directory structure
