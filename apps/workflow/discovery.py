#!/usr/bin/env python3
"""
Workflow Discovery - Find workflows following project → global precedence
"""
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import yaml


@dataclass
class WorkflowInfo:
    """Workflow metadata"""
    name: str  # Just the workflow name (e.g., "develop-feature")
    namespace: Optional[str]  # Namespace if present (e.g., "agent-orc")
    full_name: str  # Full reference (e.g., "agent-orc:develop-feature" or "my-workflow")
    path: str
    level: str  # "project" or "global"
    description: str


class WorkflowNotFoundError(Exception):
    """Raised when a workflow cannot be found"""
    pass


def discover_workflow(workflow_name: str, project_path: str) -> WorkflowInfo:
    """
    Discover a workflow file following project → global precedence

    Supports namespaced workflows using "namespace:name" format (e.g., "agent-orc:develop-feature")

    Args:
        workflow_name: Name of the workflow (can be "name" or "namespace:name")
        project_path: Absolute path to the project directory

    Returns:
        WorkflowInfo with path and level

    Raises:
        WorkflowNotFoundError: If workflow not found in either location
        ValueError: If namespace format is invalid
    """
    # Parse namespace from workflow_name
    if ":" in workflow_name:
        # Validate namespace depth (only 1 level allowed)
        if workflow_name.count(":") > 1:
            raise ValueError("Workflows only support 1 level of namespacing (namespace:name)")

        namespace, name = workflow_name.split(":", 1)

        # Validate namespace doesn't contain path separators
        if "/" in namespace or "\\" in namespace:
            raise ValueError("Invalid namespace: contains path separators")

        # Validate namespace isn't reserved
        if namespace in {".", "..", "~", "workflows"} or namespace.startswith("."):
            raise ValueError(f"'{namespace}' is a reserved or invalid namespace")

        filename = f"{name}.yml"
        subdir = namespace
    else:
        namespace = None
        name = workflow_name
        filename = f"{workflow_name}.yml"
        subdir = None

    project_path_obj = Path(project_path)

    # Check project-level workflow first
    if subdir:
        project_workflow = project_path_obj / ".claude" / "workflows" / subdir / filename
    else:
        project_workflow = project_path_obj / ".claude" / "workflows" / filename

    if project_workflow.exists():
        description = _get_workflow_description(project_workflow)
        return WorkflowInfo(
            name=name,
            namespace=namespace,
            full_name=workflow_name,
            path=str(project_workflow),
            level="project",
            description=description
        )

    # Check global workflow
    if subdir:
        global_workflow = Path.home() / ".claude" / "workflows" / subdir / filename
    else:
        global_workflow = Path.home() / ".claude" / "workflows" / filename

    if global_workflow.exists():
        description = _get_workflow_description(global_workflow)
        return WorkflowInfo(
            name=name,
            namespace=namespace,
            full_name=workflow_name,
            path=str(global_workflow),
            level="global",
            description=description
        )

    # Not found in either location
    raise WorkflowNotFoundError(
        f"Workflow '{workflow_name}' not found in project or global workflows.\n"
        f"Searched:\n"
        f"  - {project_workflow}\n"
        f"  - {global_workflow}"
    )


def list_workflows(project_path: str) -> List[WorkflowInfo]:
    """
    List all available workflows (global + project overrides)

    Scans both flat and namespaced workflows (1 level deep)

    Args:
        project_path: Absolute path to the project directory

    Returns:
        List of WorkflowInfo objects (project workflows override global)
    """
    workflows: Dict[str, WorkflowInfo] = {}

    # First, scan global workflows
    global_dir = Path.home() / ".claude" / "workflows"
    if global_dir.exists():
        # Root level workflows (no namespace)
        for workflow_file in global_dir.glob("*.yml"):
            name = workflow_file.stem
            description = _get_workflow_description(workflow_file)
            workflows[name] = WorkflowInfo(
                name=name,
                namespace=None,
                full_name=name,
                path=str(workflow_file),
                level="global",
                description=description
            )

        # Namespaced workflows (1 level deep only)
        for subdir in global_dir.iterdir():
            if subdir.is_dir() and not subdir.name.startswith("."):
                namespace = subdir.name
                for workflow_file in subdir.glob("*.yml"):
                    name = workflow_file.stem
                    full_name = f"{namespace}:{name}"
                    description = _get_workflow_description(workflow_file)
                    workflows[full_name] = WorkflowInfo(
                        name=name,
                        namespace=namespace,
                        full_name=full_name,
                        path=str(workflow_file),
                        level="global",
                        description=description
                    )

    # Then, scan project workflows (overrides global)
    project_dir = Path(project_path) / ".claude" / "workflows"
    if project_dir.exists():
        # Root level workflows
        for workflow_file in project_dir.glob("*.yml"):
            name = workflow_file.stem
            description = _get_workflow_description(workflow_file)
            workflows[name] = WorkflowInfo(
                name=name,
                namespace=None,
                full_name=name,
                path=str(workflow_file),
                level="project",
                description=description
            )

        # Namespaced workflows (1 level deep)
        for subdir in project_dir.iterdir():
            if subdir.is_dir() and not subdir.name.startswith("."):
                namespace = subdir.name
                for workflow_file in subdir.glob("*.yml"):
                    name = workflow_file.stem
                    full_name = f"{namespace}:{name}"
                    description = _get_workflow_description(workflow_file)
                    workflows[full_name] = WorkflowInfo(
                        name=name,
                        namespace=namespace,
                        full_name=full_name,
                        path=str(workflow_file),
                        level="project",
                        description=description
                    )

    # Return sorted by full_name
    return sorted(workflows.values(), key=lambda w: w.full_name)


def _get_workflow_description(workflow_path: Path) -> str:
    """
    Extract description from workflow YAML file

    Args:
        workflow_path: Path to workflow YAML file

    Returns:
        Workflow description, or empty string if not found
    """
    try:
        with open(workflow_path) as f:
            data = yaml.safe_load(f)
            return data.get('description', '')
    except Exception:
        return ''
