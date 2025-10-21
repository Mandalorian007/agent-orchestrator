#!/usr/bin/env python3
"""
PreToolUse hook - fires before any tool runs (can block)

Protections:
- Block dangerous rm -rf commands (smart about workspace vs system paths)
- Block credential file access (.env*, client_secret.json, etc.)
- Block dangerous git operations (force push, hard reset, etc.)
- Block dangerous permission changes (allow chmod +x, block chmod 777)
- Block unauthorized brew commands

Exit codes:
- 0: Allow tool execution
- 2: Block tool execution (shows error to Claude)
"""
import sys
import json
import re
import os


def extract_rm_targets(command):
    """
    Extract target paths from rm command.
    Returns list of paths being deleted.
    """
    # Remove the rm command and flags
    # Handle various forms: rm -rf path, rm -r -f path, rm path -rf, etc.
    parts = command.split()
    targets = []

    skip_next = False
    for i, part in enumerate(parts):
        if skip_next:
            skip_next = False
            continue

        # Skip the rm command itself
        if part in ['rm', 'sudo']:
            continue

        # Skip flags
        if part.startswith('-'):
            continue

        # This is a target path
        targets.append(part)

    return targets


def is_dangerous_rm_target(target):
    """
    Check if an rm target is dangerous.

    SAFE: Relative paths within workspace (e.g., scripts/old-file, build/, node_modules/)
    DANGEROUS: Absolute system paths (/, /usr, /home, ~, $HOME, etc.)
    """
    target_lower = target.lower()

    # Dangerous absolute paths
    dangerous_absolute_patterns = [
        r'^/$',                          # Exactly root
        r'^/\s*$',                       # Root with trailing space
        r'^/\*',                         # Root with wildcard
        r'^~/?$',                        # Home directory
        r'^~/\*',                        # Home with wildcard
        r'^\$HOME',                      # $HOME variable
        r'^\${HOME}',                    # ${HOME} variable
        r'^/usr',                        # System directories
        r'^/bin',
        r'^/sbin',
        r'^/lib',
        r'^/etc',
        r'^/var',
        r'^/boot',
        r'^/sys',
        r'^/proc',
        r'^/dev',
        r'^/opt',
        r'^/Applications',               # macOS apps
        r'^/System',                     # macOS system
        r'^/Library',                    # macOS library (system level)
        r'^/Volumes',                    # macOS volumes
    ]

    for pattern in dangerous_absolute_patterns:
        if re.match(pattern, target_lower):
            return True

    # Check for wildcards in current directory patterns (dangerous)
    wildcard_patterns = [
        r'^\*$',                         # Just *
        r'^\.\*',                        # .*
        r'^\*\.',                        # *.
    ]

    for pattern in wildcard_patterns:
        if re.match(pattern, target_lower):
            return True

    # Check for parent directory traversal that goes too far up
    # e.g., ../../../ (going up more than 2 levels is suspicious)
    parent_traversal_count = target.count('../')
    if parent_traversal_count > 2:
        return True

    # If we got here, it's likely a safe relative path within the workspace
    return False


def is_dangerous_rm_command(command):
    """
    Smart detection of dangerous rm commands.
    Allows workspace cleanup, blocks system path deletion.
    """
    normalized = ' '.join(command.lower().split())

    # Check if this is an rm command with recursive flag
    has_recursive = False
    if re.search(r'\brm\s+.*-[a-z]*r', normalized):
        has_recursive = True
    elif re.search(r'\brm\s+.*--recursive', normalized):
        has_recursive = True

    # If not recursive rm, allow it (single file deletions are generally safe)
    if not has_recursive:
        return False

    # Extract target paths
    targets = extract_rm_targets(command)

    # If no targets found, allow (might be a complex command we can't parse)
    if not targets:
        return False

    # Check each target
    for target in targets:
        if is_dangerous_rm_target(target):
            return True

    # All targets are safe relative paths
    return False


def is_dangerous_chained_command(command):
    """
    Detect dangerous commands that use chaining to bypass protections.
    Only block if the chained rm targets dangerous paths.
    """
    normalized = ' '.join(command.lower().split())

    # Check for chained commands with rm
    chain_patterns = [
        r'&&\s*rm\s+.*-[a-z]*r',  # && rm -r
        r'\|\|\s*rm\s+.*-[a-z]*r',  # || rm -r
        r';\s*rm\s+.*-[a-z]*r',  # ; rm -r
    ]

    for pattern in chain_patterns:
        if re.search(pattern, normalized):
            # Found chained rm, check if it's targeting dangerous paths
            # Extract the rm portion and check it
            match = re.search(pattern, normalized)
            if match:
                rm_portion = command[match.start():]
                # Recursively check the rm command
                return is_dangerous_rm_command(rm_portion)

    return False


def is_alternative_deletion_method(command):
    """
    Detect alternative file deletion methods that bypass rm checks.
    """
    normalized = ' '.join(command.lower().split())

    # Alternative deletion patterns
    alt_patterns = [
        r'\bfind\b.*-delete',  # find . -delete
        r'\bfind\b.*-exec\s+rm',  # find . -exec rm
        r'\bxargs\s+rm',  # ... | xargs rm
        r'\bperl\s+-e.*rm\s+.*-r',  # perl -e 'system("rm -rf")'
        r'\bpython\s+-c.*rm\s+.*-r',  # python -c with rm
        r'\bruby\s+-e.*rm\s+.*-r',  # ruby -e with rm
        r'\bnode\s+-e.*rm\s+.*-r',  # node -e with rm
        r'\beval.*rm\s+.*-r',  # eval "rm -rf"
    ]

    for pattern in alt_patterns:
        if re.search(pattern, normalized):
            return True

    return False


def is_dangerous_git_command(command):
    """
    Protect against dangerous git operations that could cause data loss or
    break collaboration workflows.
    """
    normalized = ' '.join(command.lower().split())

    # Dangerous git patterns
    git_patterns = [
        r'\bgit\s+push\s+.*--force',            # Force push (breaks others' work)
        r'\bgit\s+push\s+.*-f\b',               # Force push shorthand
        r'\bgit\s+reset\s+.*--hard',            # Hard reset (loses work)
        r'\bgit\s+clean\s+.*-[dfx]',            # Clean with force (deletes files)
        r'\bgit\s+branch\s+.*-D',               # Force delete branch
        r'\bgit\s+config\s+--global',           # Global config changes (system-wide)
        r'\bgit\s+config\s+--system',           # System config changes
        r'\bgit\s+filter-branch',               # Rewrite history (dangerous)
        r'\bgit\s+filter-repo',                 # Rewrite history (modern)
        r'\bgit\s+rebase\s+.*-i',               # Interactive rebase (requires terminal input)
        r'\bgit\s+reflog\s+expire',             # Expire reflog (loses recovery points)
        r'\bgit\s+gc\s+.*--prune=now',          # Aggressive garbage collection
        r'\bgit\s+remote\s+remove\s+origin',    # Remove origin remote
        r'\bgit\s+remote\s+rm\s+origin',        # Remove origin remote (alias)
    ]

    for pattern in git_patterns:
        if re.search(pattern, normalized):
            return True

    return False


def is_dangerous_permission_change(command):
    """
    Detect dangerous permission changes.
    Allows chmod +x for making scripts executable (common development need).
    Blocks other dangerous permission patterns including setuid/setgid.
    """
    normalized = ' '.join(command.lower().split())

    # Allow chmod +x for making scripts executable (common and safe)
    if re.search(r'\bchmod\s+\+x\b', normalized):
        return False

    # Block dangerous permission patterns (patterns match on normalized lowercase string)
    perm_patterns = [
        r'\bchmod\s+777',                       # World-writable (major security risk)
        r'\bchmod\s+.*-r\s+777',                # Recursive 777 (lowercase since normalized)
        r'\bchmod\s+.*a\+rwx',                  # All read/write/execute
        r'\bchmod\s+.*o\+w',                    # Others can write
        r'\bchmod\s+.*-r.*[67][67][67]',        # Recursive permissive modes (lowercase -r)
        r'\bchmod\s+[0-7]*[4567][0-7]{3}\b',    # Setuid/setgid bit (4000, 6755, etc.)
        r'\bchmod\s+.*[ug]\+s',                 # Setuid/setgid symbolic (u+s, g+s)
        r'\bchown\s+.*-r\s+root',               # Recursive root ownership (lowercase -r)
        r'\bchown\s+.*-r\s+.*:.*',              # Recursive ownership change (lowercase -r)
        r'\bsudo\s+chmod\s+(?!\+x)',            # Sudo chmod (except +x)
        r'\bsudo\s+chown',                      # Sudo chown (system changes)
    ]

    for pattern in perm_patterns:
        if re.search(pattern, normalized):
            return True

    return False


def is_unauthorized_brew_command(command):
    """
    Block Homebrew commands to prevent unauthorized system-level package installation.
    """
    normalized = ' '.join(command.lower().split())

    brew_patterns = [
        r'\bbrew\s+install',                    # Install packages
        r'\bbrew\s+uninstall',                  # Uninstall packages
        r'\bbrew\s+reinstall',                  # Reinstall packages
        r'\bbrew\s+upgrade',                    # Upgrade packages
        r'\bbrew\s+tap',                        # Add repositories
        r'\bbrew\s+untap',                      # Remove repositories
        r'\bbrew\s+link',                       # Link packages
        r'\bbrew\s+unlink',                     # Unlink packages
    ]

    for pattern in brew_patterns:
        if re.search(pattern, normalized):
            return True

    return False


def is_credential_file_access(tool_name, tool_input):
    """
    Check if any tool is trying to access credential files containing sensitive data.

    Protected files:
    - .env* files (all variants except .env.sample/.env.example)
    - client_secret.json (Google OAuth credentials)
    - .credentials.json (alternative credential storage)
    - token.pickle (pickled authentication tokens)

    Enhanced to catch all access methods (editors, encoding tools, streaming, scripting).
    Case-insensitive matching to prevent bypasses.

    Important: Only blocks actual file access, not mentions in strings (e.g., git commit messages).
    """
    if tool_name in ['Read', 'Edit', 'MultiEdit', 'Write', 'Bash']:
        # Check file paths for file-based tools
        if tool_name in ['Read', 'Edit', 'MultiEdit', 'Write']:
            file_path = tool_input.get('file_path', '').lower()

            # Block all .env variants except .env.sample and .env.example (case-insensitive)
            if re.search(r'\.env(?!\.sample|\.example)', file_path):
                return True

            # Block JSON and pickle credential files (case-insensitive)
            credential_files = [
                r'client_secret\.json',
                r'\.credentials\.json',
                r'token\.pickle',
            ]

            for pattern in credential_files:
                if re.search(pattern, file_path):
                    return True

        # Check bash commands for credential file access
        elif tool_name == 'Bash':
            command = tool_input.get('command', '').lower()

            # Skip git commands with -m (commit messages) - don't block .env mentions in messages
            if re.search(r'\bgit\s+\w+\s+-m\s+["\']', command):
                return False

            # Only block actual file access commands, not mentions in strings
            # Enhanced patterns to catch .env file access
            env_patterns = [
                # Read commands - must have command + path pattern
                # Note: grep can have args before filename, so handle separately
                r'(cat|less|more|head|tail|awk|sed)\s+[^\s]*\.env(?!\.sample|\.example)',
                r'\bgrep\s+.*\.env(?!\.sample|\.example)',  # grep with any args

                # Editor commands - must be followed by filename
                r'(vim|vi|nano|emacs|code|subl|atom)\s+[^\s]*\.env(?!\.sample|\.example)',

                # Encoding/streaming commands - must be followed by filename
                r'(base64|xxd|od|strings|hexdump)\s+[^\s]*\.env(?!\.sample|\.example)',

                # Write/modify commands - must be targeting .env file
                r'(echo|printf|tee)\s+.*>\s*[^\s]*\.env(?!\.sample|\.example)',
                r'(touch|cp|mv)\s+[^\s]+\s+[^\s]*\.env(?!\.sample|\.example)',

                # Source command - loads env vars
                r'\bsource\s+[^\s]*\.env(?!\.sample|\.example)',
                r'\.\s+[^\s]*\.env(?!\.sample|\.example)',  # . command (source alias)

                # Scripting languages accessing file
                r'(python|ruby|perl|node|php)\s+[^\s]*\.env(?!\.sample|\.example)',

                # Other file operations
                r'(curl|wget)\s+.*-o\s*[^\s]*\.env(?!\.sample|\.example)',
                r'(zip|tar|gzip|bzip2)\s+[^\s]+\s+[^\s]*\.env(?!\.sample|\.example)',
            ]

            for pattern in env_patterns:
                if re.search(pattern, command):
                    return True

            # Patterns for JSON/pickle credential files (case-insensitive)
            credential_file_patterns = [
                # Direct access
                r'client_secret\.json',
                r'\.credentials\.json',
                r'token\.pickle',

                # With commands
                r'(cat|less|more|head|tail|grep|jq|json_pp)\s+.*client_secret\.json',
                r'(cat|less|more|head|tail|grep)\s+.*\.credentials\.json',
                r'(cat|less|more|head|tail|grep)\s+.*token\.pickle',

                # Editors
                r'(vim|vi|nano|emacs|code)\s+.*client_secret\.json',
                r'(vim|vi|nano|emacs|code)\s+.*\.credentials\.json',

                # Modifications
                r'>\s*client_secret\.json',
                r'>\s*\.credentials\.json',
                r'>\s*token\.pickle',
                r'(rm|mv|cp)\s+.*client_secret\.json',
                r'(rm|mv|cp)\s+.*\.credentials\.json',
                r'(rm|mv|cp)\s+.*token\.pickle',
            ]

            for pattern in credential_file_patterns:
                if re.search(pattern, command):
                    return True

    return False


def main():
    """
    Hook logic with comprehensive safety protections.

    Priority protections (most important):
    1. Block dangerous rm -rf commands (SMART: allows workspace, blocks system paths)
    2. Block credential file access (smart - allows mentions, blocks access)

    Additional protections:
    3. Block dangerous git operations
    4. Block dangerous permission changes
    5. Block unauthorized brew commands
    """
    try:
        # Read JSON input from stdin
        input_data = json.load(sys.stdin)

        tool_name = input_data.get("tool_name", "unknown")
        tool_input = input_data.get("tool_input", {})

        # Protection 1: Block credential file access (HIGH PRIORITY)
        if is_credential_file_access(tool_name, tool_input):
            print("❌ BLOCKED: Access to credential files is prohibited", file=sys.stderr)
            print("Protected files: .env*, client_secret.json, .credentials.json, token.pickle", file=sys.stderr)
            print("Use .env.sample or .env.example for template files.", file=sys.stderr)
            sys.exit(2)

        # Protection 2-6: Block dangerous bash commands
        if tool_name == "Bash":
            command = tool_input.get("command", "")

            # Check direct rm commands (HIGH PRIORITY - now smart about workspace paths)
            if is_dangerous_rm_command(command):
                print("❌ BLOCKED: Dangerous rm command detected", file=sys.stderr)
                print("This command targets system paths like /, /usr, ~, etc.", file=sys.stderr)
                print("Workspace file deletion (e.g., scripts/file, build/) is allowed.", file=sys.stderr)
                sys.exit(2)

            # Check chained commands (HIGH PRIORITY)
            if is_dangerous_chained_command(command):
                print("❌ BLOCKED: Dangerous chained command detected", file=sys.stderr)
                print("Command chaining with dangerous rm targets is not allowed.", file=sys.stderr)
                sys.exit(2)

            # Check alternative deletion methods (HIGH PRIORITY)
            if is_alternative_deletion_method(command):
                print("❌ BLOCKED: Alternative deletion method detected", file=sys.stderr)
                print("Using find -delete, xargs rm, or embedded rm commands is not allowed.", file=sys.stderr)
                sys.exit(2)

            # Check git operations
            if is_dangerous_git_command(command):
                print("❌ BLOCKED: Dangerous git operation detected", file=sys.stderr)
                print("Operations like force push, hard reset, and global config changes are not allowed.", file=sys.stderr)
                print("If you need to perform this operation, run it manually outside of Claude Code.", file=sys.stderr)
                sys.exit(2)

            # Check permission changes
            if is_dangerous_permission_change(command):
                print("❌ BLOCKED: Dangerous permission change detected", file=sys.stderr)
                print("Commands like chmod 777, setuid/setgid, and recursive chown are not allowed.", file=sys.stderr)
                print("Note: chmod +x is allowed for making scripts executable.", file=sys.stderr)
                sys.exit(2)

            # Check brew commands
            if is_unauthorized_brew_command(command):
                print("❌ BLOCKED: Unauthorized brew command detected", file=sys.stderr)
                print("Package installation and system changes via brew are not allowed.", file=sys.stderr)
                print("Please install packages manually or add them to your project dependencies.", file=sys.stderr)
                sys.exit(2)

        # Allow tool execution
        sys.exit(0)

    except json.JSONDecodeError:
        # Handle JSON decode errors gracefully - allow execution
        sys.exit(0)
    except Exception:
        # Handle any other errors gracefully - allow execution
        sys.exit(0)


if __name__ == "__main__":
    main()
