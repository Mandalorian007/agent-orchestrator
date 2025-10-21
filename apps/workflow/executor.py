#!/usr/bin/env python3
"""
Workflow Executor - Execute workflows asynchronously using ThreadPoolExecutor
"""
import json
import subprocess
import time
import re
from pathlib import Path
from typing import Dict, Any, Optional, Set
from concurrent.futures import ThreadPoolExecutor, Future
from datetime import datetime
import uuid
import sys

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from apps.observability.database import ObservabilityDB
from apps.workflow.discovery import discover_workflow
from apps.workflow.definitions import load_workflow


class WorkflowExecutor:
    """
    Workflow executor using ThreadPoolExecutor for concurrent execution
    """

    def __init__(self, max_workers: int = 5):
        """
        Initialize workflow executor

        Args:
            max_workers: Maximum number of concurrent workflows (default: 5)
        """
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.db = ObservabilityDB()
        self.submitted: Set[str] = set()  # Track submitted workflow run IDs
        self.running = True

    def run(self):
        """
        Main polling loop - queries for pending workflows and submits to thread pool
        """
        print("🔄 Starting workflow executor...")
        print(f"   Thread pool: {self.executor._max_workers} workers")
        print()

        while self.running:
            try:
                # Query for pending workflows
                pending_runs = self.db.get_pending_workflow_runs()

                # Submit new workflows to thread pool
                for run in pending_runs:
                    run_id = run['run_id']

                    if run_id not in self.submitted:
                        # Submit to thread pool
                        future = self.executor.submit(self._execute_workflow, run)
                        self.submitted.add(run_id)

                        # Clean up on completion
                        future.add_done_callback(
                            lambda f, rid=run_id: self.submitted.discard(rid)
                        )

                        print(f"📋 Submitted workflow: {run['workflow_name']} (run_id: {run_id})")

                # Sleep before next poll
                time.sleep(2)

            except Exception as e:
                print(f"❌ Error in polling loop: {e}")
                time.sleep(5)  # Back off on error

    def _execute_workflow(self, run: Dict[str, Any]):
        """
        Execute a single workflow (runs in worker thread)

        Args:
            run: Workflow run dictionary from database
        """
        run_id = run['run_id']
        workflow_name = run['workflow_name']

        try:
            # Check if workflow was cancelled before starting
            current_run = self.db.get_workflow_run(run_id)
            if current_run and current_run['status'] == 'cancelled':
                print(f"⏭️  Workflow cancelled before execution: {workflow_name} (run_id: {run_id})")
                return

            print(f"🚀 Starting workflow: {workflow_name} (run_id: {run_id})")

            # Mark as running
            self.db.update_workflow_run_status(run_id, 'running')

            # Load workflow definition
            workflow = load_workflow(run['workflow_path'])

            # Initialize state
            state = {"input": run['input_text']}

            # Execute each step sequentially
            for i, step in enumerate(workflow.steps):
                # Check if workflow was cancelled between steps
                current_run = self.db.get_workflow_run(run_id)
                if current_run and current_run['status'] == 'cancelled':
                    print(f"⏭️  Workflow cancelled during execution: {workflow_name} (run_id: {run_id})")
                    return

                print(f"   Step {i+1}/{len(workflow.steps)}: {step.id}")

                # Update workflow and step status
                self.db.update_workflow_run_status(
                    run_id,
                    'running',
                    current_step_id=step.id
                )
                self.db.update_workflow_step(
                    run_id,
                    step.id,
                    'running'
                )

                try:
                    # Expand variables in run command
                    expanded_command = self._expand_variables(step.run, state)

                    # Execute Claude command
                    session_id = self._run_claude_command(
                        expanded_command,
                        run['project_path']
                    )

                    # Link session to workflow
                    self.db.link_session_to_workflow(
                        session_id,
                        run_id,
                        step.id
                    )

                    # Wait for observability to process session
                    session_data = self._wait_for_observability(session_id)

                    # Update step with results
                    files_modified = json.loads(session_data.get('files_modified', '[]')) if session_data.get('files_modified') else []
                    self.db.update_workflow_step(
                        run_id,
                        step.id,
                        'completed',
                        session_id=session_id,
                        files_modified=files_modified,
                        summary=session_data.get('summary'),
                        duration_seconds=session_data.get('duration_seconds')
                    )

                    # Update state for next step
                    state[step.id] = {
                        'session_id': session_id,
                        'files': files_modified,
                        'summary': session_data.get('summary', ''),
                        'duration': session_data.get('duration_seconds', 0),
                        'tools_used': json.loads(session_data.get('tool_calls', '{}')) if session_data.get('tool_calls') else {}
                    }

                    print(f"   ✓ Step {step.id} completed")

                except Exception as step_error:
                    # Step failed
                    error_msg = str(step_error)
                    print(f"   ✗ Step {step.id} failed: {error_msg}")

                    self.db.update_workflow_step(
                        run_id,
                        step.id,
                        'failed',
                        error_message=error_msg
                    )

                    # Mark workflow as failed
                    self.db.update_workflow_run_status(
                        run_id,
                        'failed',
                        error_message=f"Step '{step.id}' failed: {error_msg}",
                        state=json.dumps(state)
                    )

                    print(f"❌ Workflow failed: {workflow_name} (run_id: {run_id})")
                    return

            # All steps completed successfully
            self.db.update_workflow_run_status(
                run_id,
                'completed',
                state=json.dumps(state)
            )

            print(f"✅ Workflow completed: {workflow_name} (run_id: {run_id})")

        except Exception as e:
            # Workflow-level error
            error_msg = str(e)
            print(f"❌ Workflow error: {workflow_name} (run_id: {run_id}): {error_msg}")

            self.db.update_workflow_run_status(
                run_id,
                'failed',
                error_message=f"Workflow error: {error_msg}"
            )

    def _expand_variables(self, template: str, state: Dict[str, Any]) -> str:
        """
        Expand variables in command template

        Args:
            template: Command template with variables like {input}, {plan.files[0]}
            state: Current workflow state

        Returns:
            Expanded command string
        """
        result = template

        # Find all variable references: {var} or {step.field} or {step.field[0]}
        pattern = r'\{([^}]+)\}'
        matches = re.findall(pattern, template)

        for match in matches:
            try:
                # Parse the variable reference
                value = self._resolve_variable(match, state)

                # Replace in template
                result = result.replace(f"{{{match}}}", str(value))

            except KeyError:
                raise ValueError(f"Variable '{match}' not found in workflow state")

        return result

    def _resolve_variable(self, var_path: str, state: Dict[str, Any]) -> Any:
        """
        Resolve a variable path like 'input' or 'plan.files[0]'

        Args:
            var_path: Variable path
            state: Current workflow state

        Returns:
            Resolved value
        """
        # Handle array indexing
        array_match = re.match(r'([^\[]+)\[(\d+)\]', var_path)
        if array_match:
            base_path = array_match.group(1)
            index = int(array_match.group(2))
            value = self._resolve_variable(base_path, state)

            if isinstance(value, list) and 0 <= index < len(value):
                return value[index]
            else:
                raise KeyError(f"Invalid array access: {var_path}")

        # Handle dot notation
        if '.' in var_path:
            parts = var_path.split('.', 1)
            step_id = parts[0]
            field = parts[1]

            if step_id not in state:
                raise KeyError(f"Step '{step_id}' not found in state")

            return self._resolve_variable(field, state[step_id])

        # Simple lookup
        if var_path not in state:
            raise KeyError(f"Variable '{var_path}' not found in state")

        return state[var_path]

    def _run_claude_command(self, command: str, cwd: str, timeout: int = 1800) -> str:
        """
        Execute Claude command and return session ID

        Args:
            command: Claude command to execute (e.g., "/plan Add dark mode")
            cwd: Working directory
            timeout: Timeout in seconds (default: 30 minutes)

        Returns:
            Session ID from Claude output

        Raises:
            RuntimeError: If command fails or times out
        """
        # Build full command
        full_cmd = f'claude -p "{command}" --output-format json'

        print(f"      Executing: {command}")

        # Run command (BLOCKS in this thread - releases GIL)
        result = subprocess.run(
            full_cmd,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout
        )

        if result.returncode != 0:
            raise RuntimeError(f"Claude command failed: {result.stderr}")

        # Parse JSON output
        try:
            output = json.loads(result.stdout)
            session_id = output.get('session_id')

            if not session_id:
                raise RuntimeError("No session_id in Claude output")

            return session_id

        except json.JSONDecodeError as e:
            raise RuntimeError(f"Invalid JSON from Claude: {e}")

    def _wait_for_observability(
        self,
        session_id: str,
        max_wait: int = 300,
        poll_interval: int = 2
    ) -> Dict[str, Any]:
        """
        Wait for observability to process a session

        Args:
            session_id: Session ID to wait for
            max_wait: Maximum wait time in seconds (default: 5 minutes)
            poll_interval: Poll interval in seconds (default: 2 seconds)

        Returns:
            Session data from database

        Raises:
            TimeoutError: If observability doesn't complete in time
        """
        elapsed = 0

        while elapsed < max_wait:
            session = self.db.get_session(session_id)

            if session and session['status'] == 'completed':
                return session

            time.sleep(poll_interval)
            elapsed += poll_interval

        raise TimeoutError(
            f"Observability timeout for session {session_id} after {max_wait}s"
        )

    def stop(self):
        """Stop the executor gracefully"""
        print("\n🛑 Stopping workflow executor...")
        self.running = False
        self.executor.shutdown(wait=True)
        print("✓ Workflow executor stopped")


def main():
    """Main entry point for running executor as standalone service"""
    executor = WorkflowExecutor(max_workers=5)

    try:
        executor.run()
    except KeyboardInterrupt:
        executor.stop()


if __name__ == "__main__":
    main()
