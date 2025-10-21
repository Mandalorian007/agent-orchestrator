#!/usr/bin/env python3
"""
Safely stop all Agent Orchestrator services

Finds the running service manager process and sends a graceful
shutdown signal (SIGTERM), which triggers the cleanup handlers.

Usage:
    python scripts/kill-services.py
    # or
    uv run scripts/kill-services.py
"""
import os
import psutil
import signal
import sys
import time


def find_service_manager():
    """Find the running apps/run.py process"""
    current_pid = os.getpid()

    for proc in psutil.process_iter(['pid', 'cmdline']):
        try:
            cmdline = proc.info['cmdline']
            if not cmdline:
                continue

            # Look for the service manager process
            cmdline_str = ' '.join(cmdline)
            if 'apps/run.py' in cmdline_str and proc.info['pid'] != current_pid:
                return proc

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    return None


def kill_by_port(port):
    """Kill process listening on a specific port using lsof"""
    import subprocess
    killed = []

    try:
        # Use lsof to find process on port (works without elevated privileges)
        result = subprocess.run(
            ['lsof', '-ti', f':{port}'],
            capture_output=True,
            text=True,
            timeout=5
        )

        if result.returncode == 0 and result.stdout.strip():
            pids = [int(pid) for pid in result.stdout.strip().split('\n')]
            for pid in pids:
                try:
                    proc = psutil.Process(pid)
                    proc_name = proc.name()
                    proc.terminate()
                    killed.append(f"{proc_name} (PID {pid}) on port {port}")
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
    except (subprocess.TimeoutExpired, FileNotFoundError, ValueError):
        pass

    return killed


def main():
    print("🔍 Looking for Agent Orchestrator services...")

    # Try to find the service manager first
    manager = find_service_manager()

    if manager:
        print(f"✓ Found Service Manager (PID: {manager.pid})")
        print("⏹️  Sending shutdown signal...")

        try:
            # Send SIGTERM for graceful shutdown
            manager.terminate()

            # Wait for graceful shutdown (max 10 seconds)
            try:
                manager.wait(timeout=10)
                print("✓ Service Manager stopped gracefully")
            except psutil.TimeoutExpired:
                print("⚠️  Graceful shutdown timed out, forcing kill...")
                manager.kill()
                print("✓ Service Manager force-killed")

        except psutil.NoSuchProcess:
            print("ℹ️  Process already stopped")
        except psutil.AccessDenied:
            print("❌ Permission denied. Try running with sudo:")
            print(f"   sudo kill {manager.pid}")
            sys.exit(1)
    else:
        print("⚠️  Service Manager not found")
        print("🔍 Checking for services on known ports...")

        # Try to kill services on known ports
        killed = []
        killed.extend(kill_by_port(7778))  # API/MCP Server
        killed.extend(kill_by_port(7779))  # Dashboard

        if killed:
            print("✓ Stopped services:")
            for service in killed:
                print(f"  - {service}")
        else:
            print("ℹ️  No services found running")

    print("\n✓ Done")


if __name__ == "__main__":
    main()
