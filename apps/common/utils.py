#!/usr/bin/env python3
"""
Utility functions for agent orchestrator
"""
from pathlib import Path
from typing import Tuple


def get_project_info(cwd: str) -> Tuple[str, str]:
    """
    Extract project name and path from working directory

    Args:
        cwd: Current working directory path

    Returns:
        Tuple of (project_name, project_path)
    """
    project_path = Path(cwd).resolve()
    project_name = project_path.name
    return project_name, str(project_path)


def should_exclude_project(project_name: str) -> bool:
    """
    Check if a project should be excluded from observation

    Projects are excluded to prevent infinite loops (e.g., observing the observer).

    Args:
        project_name: Name of the project

    Returns:
        True if project should be excluded, False otherwise
    """
    # List of projects to exclude
    EXCLUDED_PROJECTS = {
        'agent-orchestrator',  # Don't observe ourselves
    }

    return project_name in EXCLUDED_PROJECTS


def is_session_observable(cwd: str) -> bool:
    """
    Determine if a session should be observed

    Args:
        cwd: Current working directory path

    Returns:
        True if session should be observed, False otherwise
    """
    project_name, _ = get_project_info(cwd)
    return not should_exclude_project(project_name)
