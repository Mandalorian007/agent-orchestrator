#!/usr/bin/env python3
"""
Service Manager for Agent Orchestrator

Starts and manages all background services:
- Observability Watcher (✅ active)
- Workflow Executor (✅ active - Phase 3A)
- API/MCP Server (✅ active - Phase 1)
- Dashboard UI (✅ active - Phase 2)

Usage:
    uv run apps/run.py

Stop with Ctrl+C or kill signal
"""
import signal
import subprocess
import sys
import time
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent


class ServiceManager:
    """Manages multiple services with graceful shutdown"""

    def __init__(self):
        self.processes = []
        self.running = True

    def start_service(self, name, command, cwd=None):
        """Start a service and track it"""
        print(f"🚀 Starting {name}...")
        
        # TEMPORARY: Enable new OpenAPI parser for MCP Server
        env = os.environ.copy()
        if name == "API/MCP Server":
            env["FASTMCP_EXPERIMENTAL_ENABLE_NEW_OPENAPI_PARSER"] = "true"

        # Start the service
        proc = subprocess.Popen(
            command,
            cwd=cwd or PROJECT_ROOT,
            stdout=sys.stdout,
            stderr=sys.stderr,
            env=env
        )
        self.processes.append((name, proc))
        print(f"✓ {name} started (PID: {proc.pid})")

    def shutdown(self, signum=None, frame=None):
        """Gracefully terminate all services"""
        print("\n⏹️  Shutting down services...")
        self.running = False

        for name, proc in self.processes:
            if proc.poll() is None:  # Still running
                print(f"  Stopping {name}...")
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                    print(f"  ✓ {name} stopped")
                except subprocess.TimeoutExpired:
                    print(f"  ⚠️  Force killing {name}")
                    proc.kill()

        print("✓ All services stopped")
        sys.exit(0)

    def monitor(self):
        """Monitor services and handle crashes"""
        while self.running:
            for name, proc in self.processes:
                if proc.poll() is not None:  # Process ended
                    returncode = proc.returncode
                    if returncode != 0:
                        print(f"⚠️  {name} crashed with exit code {returncode}")
                    else:
                        print(f"ℹ️  {name} stopped")
                    self.shutdown()
                    return
            time.sleep(1)

    def run(self):
        """Start all services and monitor"""
        # Register signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self.shutdown)   # Ctrl+C
        signal.signal(signal.SIGTERM, self.shutdown)  # kill command

        print("=" * 60)
        print("Agent Orchestrator - Service Manager")
        print("=" * 60)

        # Start Observability Watcher
        self.start_service(
            "Observability Watcher",
            ["uv", "run", "apps/observability/watcher.py"]
        )

        # Start Workflow Executor (Phase 3A)
        self.start_service(
            "Workflow Executor",
            ["uv", "run", "apps/workflow/executor.py"]
        )

        # Start API/MCP Server (Phase 1)
        self.start_service(
            "API/MCP Server",
            ["uv", "run", "apps/server/app.py"]
        )

        # Start Dashboard UI (Phase 2 - Streamlit)
        self.start_service(
            "Dashboard UI",
            ["uv", "run", "streamlit", "run", "app.py", "--server.port", "7779", "--server.headless", "true"],
            cwd=PROJECT_ROOT / "apps" / "dashboard"
        )

        print("\n✓ All services running")
        print("Press Ctrl+C to stop")
        print("\nAvailable at:")
        print("  • Dashboard:   http://localhost:7779")
        print("  • REST API:    http://localhost:7778/api")
        print("  • MCP Server:  http://localhost:7778/mcp (auto-generated from API)")
        print("  • Health:      http://localhost:7778/health")
        print("  • API Docs:    http://localhost:7778/docs")
        print()

        # Monitor services
        self.monitor()


def main():
    manager = ServiceManager()
    manager.run()


if __name__ == "__main__":
    main()
