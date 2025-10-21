# Global Hooks, Commands & Workflows Framework

## Overview

A framework for managing Claude Code hooks, commands, and workflows globally to enable:
- **Safety & Security**: Block dangerous operations, protect sensitive files
- **Observability**: Audit trails, metrics, performance tracking
- **Orchestration**: Context loading, workflow automation, agent coordination

All components are file-based with markers for clean installation and removal.

## Architecture

### Directory Structure
```
agent-orchestrator/
├── scripts/
│   ├── setup-global-hooks.py        # Install hooks to ~/.claude/settings.json
│   ├── remove-global-hooks.py       # Remove only our hooks
│   ├── setup-global-commands.py     # Install commands to ~/.claude/commands/agent-orc/
│   ├── remove-global-commands.py    # Remove only our commands
│   ├── setup-global-workflows.py    # Install workflows to ~/.claude/workflows/
│   └── remove-global-workflows.py   # Remove only our workflows
├── hooks/
│   ├── user-prompt-submit.py   # Before prompt processing
│   ├── pre-tool-use.py         # Before tool execution (can block)
│   ├── post-tool-use.py        # After tool execution
│   ├── notification.py         # On notifications
│   ├── stop.py                 # When Claude finishes responding
│   ├── subagent-stop.py        # When Task tools complete
│   ├── pre-compact.py          # Before compaction
│   └── session-start.py        # On session start/resume
├── commands/agent-orc/
│   ├── plan.md                 # /agent-orc:plan
│   ├── build.md                # /agent-orc:build
│   ├── test.md                 # /agent-orc:test
│   ├── review.md               # /agent-orc:review
│   └── pr.md                   # /agent-orc:pr
├── workflows/
│   ├── develop-feature.yml     # Full feature development cycle
│   └── quick-fix.yml           # Quick bug fix workflow
└── spec/
    └── global-hooks-commands-framework.md
```

### Design Principles

1. **Non-destructive**: Never replaces existing user hooks
2. **Composable**: Runs alongside user and project hooks
3. **Idempotent**: Safe to run setup/remove multiple times
4. **Path-based identification**: Removal targets only our hooks
5. **Python-powered**: Clean JSON handling, testing, debugging

## Hook Coverage

All 8 Claude Code hook events, even if initially empty:

| Event | Purpose | Can Block? |
|-------|---------|------------|
| `UserPromptSubmit` | Before Claude processes prompt | ✅ Yes |
| `PreToolUse` | Before any tool runs | ✅ Yes |
| `PostToolUse` | After tool completes | ❌ No |
| `Notification` | On Claude notifications | ❌ No |
| `Stop` | When Claude finishes | ❌ No |
| `SubagentStop` | When Task tools complete | ❌ No |
| `PreCompact` | Before compaction | ❌ No |
| `SessionStart` | Session start/resume | ❌ No |

## Setup Script Behavior

**setup-global-hooks.py**:
1. Resolves absolute path to this project's `hooks/` directory
2. Creates `~/.claude/settings.json` if missing
3. Adds specific JSON entry for each hook with `"_agent_orchestrator_managed": true` marker
4. Only adds if not already present (checks by marker + path)
5. Does not modify any other user settings
6. Reports what was added

**remove-global-hooks.py**:
1. Reads `~/.claude/settings.json`
2. Removes only hooks with `"_agent_orchestrator_managed": true` marker
3. Does not clean up empty structures (leaves them for user)
4. Does not modify any other user settings
5. Reports what was removed

## Implementation Details

### Python + uv

**Why Python for hooks?**
- Native JSON parsing (no `jq` needed)
- Better error handling and debugging
- Rich standard library (pathlib, subprocess, re)
- Easy to test and maintain
- Cross-platform compatibility

**Script format**:
```python
#!/usr/bin/env python3
import json
import sys

def main():
    # Read hook input from stdin
    hook_data = json.load(sys.stdin)

    # Hook logic here

    sys.exit(0)  # 0 = allow, non-zero = block (PreToolUse only)

if __name__ == "__main__":
    main()
```

### Example Hook Implementations

**pre-tool-use.py** - Safety + Security:
```python
#!/usr/bin/env python3
import json
import sys
import re

DANGEROUS_PATTERNS = [
    r'rm\s+-rf\s+/',
    r'dd\s+if=.*of=/dev/',
    r'mkfs\.',
    r'chmod\s+-R\s+777',
]

def main():
    hook_data = json.load(sys.stdin)
    if hook_data.get("tool_name") != "Bash":
        sys.exit(0)

    command = hook_data.get("tool_input", {}).get("command", "")

    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, command):
            print(f"❌ BLOCKED: Dangerous pattern: {pattern}")
            sys.exit(1)

    sys.exit(0)

if __name__ == "__main__":
    main()
```

**post-tool-use.py** - Observability:
```python
#!/usr/bin/env python3
import json
import sys
from datetime import datetime
from pathlib import Path

AUDIT_FILE = Path.home() / ".claude" / "audit" / "tool-usage.jsonl"

def main():
    hook_data = json.load(sys.stdin)

    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)

    audit_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "tool": hook_data.get("tool_name"),
        "input": hook_data.get("tool_input"),
        "cwd": str(Path.cwd()),
    }

    with open(AUDIT_FILE, "a") as f:
        f.write(json.dumps(audit_entry) + "\n")

    sys.exit(0)

if __name__ == "__main__":
    main()
```

**session-start.py** - Context Loading:
```python
#!/usr/bin/env python3
import subprocess
import sys
from pathlib import Path

def run_cmd(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True,
                            text=True, timeout=5).stdout.strip()
    except:
        return None

def main():
    if not (Path.cwd() / ".git").exists():
        sys.exit(0)

    print("📊 Context:")
    branch = run_cmd("git rev-parse --abbrev-ref HEAD")
    if branch:
        print(f"   Branch: {branch}")

    status = run_cmd("git status --short")
    if status:
        print(f"   Modified: {len(status.split())}")

    print()
    sys.exit(0)

if __name__ == "__main__":
    main()
```

### Hook Configuration Format

Target `~/.claude/settings.json` structure:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "matcher": "",
        "hooks": [{"type": "command", "command": "/path/to/hooks/user-prompt-submit.py", "_agent_orchestrator_managed": true}]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "",
        "hooks": [{"type": "command", "command": "/path/to/hooks/pre-tool-use.py", "_agent_orchestrator_managed": true}]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "",
        "hooks": [{"type": "command", "command": "/path/to/hooks/post-tool-use.py", "_agent_orchestrator_managed": true}]
      }
    ],
    "Notification": [
      {
        "matcher": "",
        "hooks": [{"type": "command", "command": "/path/to/hooks/notification.py", "_agent_orchestrator_managed": true}]
      }
    ],
    "Stop": [
      {
        "matcher": "",
        "hooks": [{"type": "command", "command": "/path/to/hooks/stop.py", "_agent_orchestrator_managed": true}]
      }
    ],
    "SubagentStop": [
      {
        "matcher": "",
        "hooks": [{"type": "command", "command": "/path/to/hooks/subagent-stop.py", "_agent_orchestrator_managed": true}]
      }
    ],
    "PreCompact": [
      {
        "matcher": "",
        "hooks": [{"type": "command", "command": "/path/to/hooks/pre-compact.py", "_agent_orchestrator_managed": true}]
      }
    ],
    "SessionStart": [
      {
        "matcher": "",
        "hooks": [{"type": "command", "command": "/path/to/hooks/session-start.py", "_agent_orchestrator_managed": true}]
      }
    ]
  }
}
```

## Testing Hooks

```python
# test_hooks.py
import json
import subprocess

def run_hook(hook_path, tool_name, tool_input):
    hook_input = {"tool_name": tool_name, "tool_input": tool_input}
    result = subprocess.run(
        [hook_path],
        input=json.dumps(hook_input),
        text=True,
        capture_output=True
    )
    return result.returncode, result.stdout

def test_pre_tool_blocks_dangerous():
    code, output = run_hook("./hooks/pre-tool-use.py", "Bash", {"command": "rm -rf /"})
    assert code != 0
    assert "BLOCKED" in output

def test_pre_tool_allows_safe():
    code, output = run_hook("./hooks/pre-tool-use.py", "Bash", {"command": "ls"})
    assert code == 0
```

## Use Cases

### Safety & Security
- Block destructive bash commands
- Prevent access to sensitive files (.env, credentials)
- Rate limit expensive operations
- Require approval for certain tools

### Observability
- Audit trail of all tool usage (JSONL logs)
- Track token/cost consumption
- Performance metrics per tool
- Error rate tracking
- Usage analytics

### Orchestration
- Load git context on session start
- Inject project-specific context
- Coordinate multi-agent workflows
- Backup transcripts before compaction
- Auto-format code after edits

## Implementation Phases

### Phase 1: Core Infrastructure
- [x] `setup-global-hooks.py` script
- [x] `remove-global-hooks.py` script
- [x] All 8 hook stub files (with pass-through logic)
- [ ] Test installation/removal workflow

### Phase 2: Safety Hooks
- [x] Implement pre-tool-use.py (security checks)
- [ ] Implement user-prompt-submit.py (input validation)
- [ ] Add unit tests

### Phase 3: Observability
- [ ] Implement post-tool-use.py (audit logging)
- [ ] Implement stop.py (session metrics)
- [ ] Implement subagent-stop.py (task tracking)
- [ ] Add log analysis tools

### Phase 4: Orchestration
- [ ] Implement session-start.py (context loading)
- [ ] Implement pre-compact.py (backup)
- [ ] Add configuration system for hooks
- [ ] Hook profiles (dev/prod/secure)

## Open Questions

1. **Performance**: Benchmark hook overhead (target <100ms per hook)
2. **Configuration**: Should hooks have config files? (e.g., `hooks/config.json`)
3. **Notifications**: What notifications exist? When to use notification hook?
4. **Update mechanism**: Auto-update hooks? Version management?
5. **Sharing**: Hook marketplace/registry for community hooks?

## Success Criteria

✅ Non-destructive installation preserves user customization
✅ Clean removal without artifacts
✅ All 8 hook events covered
✅ Idempotent operations
✅ Clear feedback on changes
✅ Fast execution (<100ms)
✅ Easy to test and debug
✅ Composable with project hooks
