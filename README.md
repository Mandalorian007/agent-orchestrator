# Agent Orchestrator

> A framework for managing Claude Code with safety, observability, and workflow automation

**Agent Orchestrator** brings structure and visibility to Claude Code sessions through a global hook system. It provides basic safety protections, comprehensive activity tracking, and automated multi-step workflows—all while preserving your existing Claude Code customizations.

## Vision

Claude Code is powerful, but operating without guardrails or visibility can be risky. Agent Orchestrator solves this by:

- **🛡️ Protecting** your system from dangerous operations
- **📊 Tracking** what Claude does in every session
- **🔄 Automating** complex multi-step development workflows
- **🧠 Learning** from session history to improve future work

All of this runs locally, requires zero infrastructure, and seamlessly integrates with Claude Code's native hook system.

---

## Three Core Pillars

### 1. Safety & Security

Block dangerous operations before they execute.

```python
# Automatically blocks patterns like:
rm -rf /                  # Filesystem destruction
chmod -R 777 .            # Security vulnerabilities
dd if=/dev/random of=/dev/sda  # Disk wiping
```

**Hooks**: `pre-tool-use.py` intercepts and validates all tool calls
**Customizable**: Add your own patterns and validation rules
**Non-intrusive**: Only blocks genuinely dangerous commands

### 2. Observability & Audit Logging

Know exactly what Claude did in every session.

```bash
# Automatic tracking of:
✓ Every tool used (Read, Write, Edit, Bash, etc.)
✓ Files created, modified, or deleted
✓ Session duration and performance metrics
✓ AI-generated summaries of work completed
✓ Project-scoped history (what happened in Project X?)
```

**Hooks**: `stop.py`, `subagent-stop.py`, `session-start.py`
**Format**: JSONL transcripts + SQLite database (`~/.claude/observability.db`)
**Analysis**: Smart AI-powered summaries via background watcher
**Summaries**: Prioritize conversation content, with 2000 char target

**Self-Exclusion**: The `agent-orchestrator` project itself is not observed to prevent infinite loops when generating summaries.

### 3. Workflow Orchestration

Automate complex development workflows with observability-driven state management.

```yaml
# Example: develop-feature workflow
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

**How it works**: Each step's observability data (files changed, summary) becomes available to subsequent steps through simple variable references like `{plan.files}` or `{build.summary}`.

**Commands & Workflows**: Organized using namespaces for clean separation:
- Commands: `/agent-orc:plan`, `/agent-orc:build`, `/agent-orc:test`, etc.
- Workflows: `agent-orc:develop-feature`, `agent-orc:quick-fix`
- Both support project-level overrides

**Namespace Structure**:
```
~/.claude/workflows/
  agent-orc/              # Managed workflows
    develop-feature.yml   → agent-orc:develop-feature
    quick-fix.yml         → agent-orc:quick-fix

  custom/                 # Your custom namespace
    deploy.yml            → custom:deploy

./.claude/workflows/      # Project overrides
  agent-orc/
    develop-feature.yml   → Overrides global
```

---

## Quick Start

### Installation

Run the setup command in any Claude Code session:
```bash
/setup
```

This installs:
- ✅ 8 Python hooks covering all Claude Code lifecycle events
- ✅ 5 global commands for workflow orchestration (`/agent-orc:plan`, `/agent-orc:build`, etc.)
- ✅ 2 global workflow definitions (`develop-feature`, `quick-fix`)
- ✅ Safety protections and audit logging
- ✅ Non-destructive installation (preserves your existing hooks)

### Start Background Services

Start the observability watcher (processes session transcripts):

```bash
uv run apps/run.py
```

Leave this running in a separate terminal. It will:
- Process session transcripts as they become available
- Track all Claude Code activity across projects
- Provide queryable session history

### Verify Installation

Check that hooks are active:
```bash
ls -la ~/.claude/settings.json
```

Check that commands are available:
```bash
ls -la ~/.claude/commands/agent-orc/
```

Check that sessions are being tracked:
```bash
uv run apps/observability/cli.py stats
```

### Uninstallation

If you need to remove Agent Orchestrator:
```bash
uv run scripts/remove-global-hooks.py
uv run scripts/remove-global-commands.py
uv run scripts/remove-global-workflows.py
```

---

## Usage Examples

### Safety Protection

Simply work as normal—dangerous commands are automatically blocked:

```bash
# Claude attempts: rm -rf /
❌ BLOCKED: Dangerous pattern detected: rm\s+-rf\s+/
```

### Session Analysis

After a Claude Code session, analyze what happened:

```bash
uv run scripts/analyze-jsonl-schema.py ~/.claude/transcripts/your-session.jsonl
```

Output includes:
- Session metadata (duration, timestamps)
- All tools used with frequency counts
- Files created/modified
- AI-generated summary of work completed
- Token usage statistics

### Running Background Services

The observability platform requires a background watcher to process session transcripts:

```bash
# Start all services (currently: watcher only; future: server + dashboard)
uv run apps/run.py
```

**Current Output:**
```
============================================================
Agent Orchestrator - Service Manager
============================================================
🚀 Starting Observability Watcher...
✓ Observability Watcher started (PID: 12345)

✓ All services running
Press Ctrl+C to stop
```

**Current (After Phase 1):**
```
============================================================
Agent Orchestrator - Service Manager
============================================================
🚀 Starting Observability Watcher...
✓ Observability Watcher started (PID: 12345)
🚀 Starting API/MCP Server...
✓ API/MCP Server started (PID: 12346)

✓ All services running
Press Ctrl+C to stop

Available at:
  • REST API:    http://localhost:7778/api
  • MCP Server:  http://localhost:7778/mcp (auto-generated from API)
  • Health:      http://localhost:7778/health
  • API Docs:    http://localhost:7778/docs
```

**After Phase 2:**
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

Available at:
• Dashboard:   http://localhost:7779
• REST API:    http://localhost:7778/api
• MCP Server:  http://localhost:7778/mcp
```

See [Server Architecture](spec/server-architecture.md) for implementation details.

---

## Architecture

### Hook System

Agent Orchestrator implements all 8 Claude Code lifecycle hooks:

| Hook Event | Purpose | Can Block? | File |
|------------|---------|------------|------|
| `SessionStart` | Load context on session start | ❌ | `session-start.py` |
| `UserPromptSubmit` | Validate prompts before processing | ✅ | `user-prompt-submit.py` |
| `PreToolUse` | Validate/block tools before execution | ✅ | `pre-tool-use.py` |
| `PostToolUse` | Log tool usage after execution | ❌ | `post-tool-use.py` |
| `Stop` | Capture session metrics on completion | ❌ | `stop.py` |
| `SubagentStop` | Track Task tool completions | ❌ | `subagent-stop.py` |
| `PreCompact` | Backup before transcript compaction | ❌ | `pre-compact.py` |
| `Notification` | Handle Claude notifications | ❌ | `notification.py` |

**Key Design**: Hooks are written in Python for maintainability, use markers (`_agent_orchestrator_managed`) for clean removal, and run alongside your existing hooks without conflicts.

### Project Structure

```
agent-orchestrator/
├── apps/               # Application logic (organized by domain)
│   ├── observability/  # Session tracking and analysis (✅ Complete)
│   │   ├── analyzer.py     # JSONL transcript analyzer
│   │   ├── database.py     # SQLite database client
│   │   ├── watcher.py      # Background transcript processor
│   │   └── cli.py          # CLI for querying sessions
│   │
│   ├── server/         # FastAPI backend (Phase 1)
│   │   └── app.py          # REST API + MCP server (port 7778)
│   │
│   ├── dashboard/      # Streamlit web UI (Phase 2)
│   │   └── app.py          # Web interface (port 7779)
│   │
│   ├── workflow/       # Workflow orchestration (Phase 3)
│   │   ├── engine.py       # Workflow executor
│   │   ├── definitions.py  # Workflow definition loader
│   │   └── state.py        # State management
│   │
│   ├── common/         # Shared utilities (✅ Complete)
│   │   └── utils.py        # Project info, exclusion logic
│   │
│   └── run.py          # Service manager (starts all apps)
│
├── hooks/              # Claude Code lifecycle hooks (✅ Complete)
│   ├── session-start.py    # Record session start
│   ├── stop.py             # Analyze and record session end
│   ├── pre-tool-use.py     # Safety: Block dangerous commands
│   └── ...                 # Other lifecycle hooks
│
├── commands/agent-orc/ # Global workflow commands (✅ Complete)
│   ├── plan.md             # /agent-orc:plan
│   ├── build.md            # /agent-orc:build
│   ├── test.md             # /agent-orc:test
│   ├── review.md           # /agent-orc:review
│   └── pr.md               # /agent-orc:pr
│
├── workflows/          # Global workflow definitions (✅ Complete)
│   └── agent-orc/          # Namespaced workflows
│       ├── develop-feature.yml # Full feature development cycle
│       └── quick-fix.yml       # Quick bug fix workflow
│
├── scripts/            # Setup and utility scripts (✅ Complete)
│   ├── setup-global-hooks.py
│   ├── setup-global-commands.py
│   ├── setup-global-workflows.py
│   ├── remove-global-hooks.py
│   ├── remove-global-commands.py
│   ├── remove-global-workflows.py
│   └── analyze_transcript.py
│
└── spec/               # Design documentation
    ├── project-layout.md
    ├── global-hooks-commands-framework.md
    ├── observability-platform.md
    ├── workflow-orchestration.md
    └── server-architecture.md
```

See [spec/project-layout.md](spec/project-layout.md) for detailed architecture.

### Data Flow

```
Claude Code Session Starts
    ↓
session-start.py → Loads git context
    ↓
User gives prompt → Claude proposes tool use
    ↓
pre-tool-use.py → Validates (blocks if dangerous)
    ↓
Tool executes (if allowed)
    ↓
post-tool-use.py → Logs to audit trail
    ↓
Session completes
    ↓
stop.py → Captures session metadata
    ↓
Observability platform processes transcript
    ↓
AI-generated summary stored for future reference
```

---

## Documentation

### Core Specifications

Detailed design docs in `spec/`:

- **[Global Hooks & Commands Framework](spec/global-hooks-commands-framework.md)** - Complete hook system architecture, installation process, Python implementation details, and testing guidelines
- **[Observability Platform](spec/observability-platform.md)** - Session tracking, JSONL analysis, AI-powered summaries, and project-scoped history
- **[Workflow Orchestration](spec/workflow-orchestration.md)** - Multi-step workflows, state management, variable references, and example patterns
- **[Server Architecture](spec/server-architecture.md)** - Web UI, REST API, MCP server, and real-time dashboard (coming soon)

---

## Roadmap

### ✅ Foundation (Complete)
- [x] Hook system with all 8 lifecycle events
- [x] Safety protections (dangerous command blocking)
- [x] JSONL transcript parser
- [x] AI-powered session summaries
- [x] Global command framework with namespacing
- [x] SQLite database for session history
- [x] Project-scoped session tracking with self-exclusion
- [x] Automated analysis on session completion via background watcher
- [x] Query interface for historical data (CLI)
- [x] Smart AI-powered summaries prioritizing conversation content
- [x] Idempotent hook handling for duplicate session_id events

### ✅ MVP Phase 1: Backend API + MCP (Complete)
**Goal**: Expose observability data via REST API and MCP

- [x] Update `pyproject.toml` with dependencies (`fastapi`, `fastmcp`, `uvicorn`)
- [x] Create `apps/server/app.py` with:
  - REST endpoints: `/api/projects`, `/api/projects/{name}/sessions`, `/api/sessions/{id}`, `/health`
  - Auto-generated MCP tools from REST API using `FastMCP.from_fastapi()`
- [x] Update `apps/run.py` to launch server
- [x] Test with curl and MCP client

**Deliverable**: ✅ Backend exposing observability data via REST API and MCP

### ✅ MVP Phase 2: Dashboard UI (Complete)
**Goal**: Visual interface for browsing data

- [x] Add `streamlit` and `httpx` to dependencies
- [x] Create `apps/dashboard/app.py`:
  - Single-page app with query parameter routing
  - Views: Projects list, project sessions, session details
  - No sidebar clutter (all navigation via buttons)
- [x] Update `apps/run.py` to launch dashboard
- [x] Test UI navigation and data display

**Deliverable**: ✅ Streamlit web UI for browsing projects and sessions

### ✅ MVP Phase 3: Workflows (Complete)
**Goal**: Add workflow orchestration (completes MVP)

**Phase 3A - Core Infrastructure:**
- [x] Add workflow database schema (`workflow_runs`, `workflow_steps` tables)
- [x] Create `apps/workflow/` module (discovery, definitions, executor)
- [x] Implement ThreadPoolExecutor-based workflow engine
- [x] Add workflow executor to service manager

**Phase 3B - API Integration:**
- [x] Add workflow endpoints to `apps/server/app.py`
- [x] Create Pydantic models for workflows
- [x] Auto-generate MCP tools via FastMCP
- [x] Add cancellation support

**Phase 3C - Dashboard Integration:**
- [x] Add workflows list view
- [x] Add workflow execution form
- [x] Add real-time status view with auto-refresh
- [x] Add session ↔ workflow linkage
- [x] Test complete workflow flow

**Deliverable**: ✅ Full MVP with workflow orchestration

**Documentation**: `PHASE_3_COMPLETE.md` for complete summary

---

## Requirements

- **Python 3.8+**
- **uv** (Python package runner) - [Install uv](https://docs.astral.sh/uv/)
- **git** (Version control)
- **gh** (GitHub CLI - for PR workflows) - [Install gh](https://cli.github.com/)
- **Claude Code** (of course!)

---

## Contributing

This is an early-stage project focused on building a solid foundation. Contributions are welcome once core features stabilize.

**Areas of interest**:
- Additional safety patterns for pre-tool-use hook
- Observability analytics and visualization
- Workflow templates for common development patterns
- Integration with other developer tools

---

## Design Philosophy

### Non-Destructive
Never replaces existing hooks or commands. Uses markers for identification and clean removal.

### Composable
Works alongside user hooks and project hooks. Multiple hooks can coexist.

### Local-First
All data stays on your computer. No cloud services, no external dependencies.

### Python-Powered
Hooks are Python scripts for clean JSON handling, testing, and debugging.

### AI-Native
Designed for AI consumption with MCP support and structured observability data.

---

## License

MIT

---

## Acknowledgments

Built on top of [Claude Code](https://docs.claude.com/claude-code) by Anthropic.

Inspired by the need for better visibility and control when working with powerful AI coding assistants.
