#!/usr/bin/env python3
"""
Workflow Definitions - Parse and validate workflow YAML files
"""
from pathlib import Path
from typing import List, Dict, Any
from dataclasses import dataclass
import yaml


@dataclass
class WorkflowStep:
    """Workflow step definition"""
    id: str
    run: str


@dataclass
class WorkflowDefinition:
    """Workflow definition"""
    name: str
    description: str
    steps: List[WorkflowStep]


class WorkflowValidationError(Exception):
    """Raised when workflow YAML is invalid"""
    pass


def load_workflow(workflow_path: str) -> WorkflowDefinition:
    """
    Load and validate a workflow YAML file

    Args:
        workflow_path: Path to workflow YAML file

    Returns:
        WorkflowDefinition object

    Raises:
        WorkflowValidationError: If YAML is invalid or missing required fields
    """
    path = Path(workflow_path)

    if not path.exists():
        raise WorkflowValidationError(f"Workflow file not found: {workflow_path}")

    try:
        with open(path) as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise WorkflowValidationError(f"Invalid YAML: {e}")

    if not isinstance(data, dict):
        raise WorkflowValidationError("Workflow YAML must be a dictionary")

    # Validate required fields
    if 'name' not in data:
        raise WorkflowValidationError("Workflow must have a 'name' field")

    if 'steps' not in data:
        raise WorkflowValidationError("Workflow must have a 'steps' field")

    if not isinstance(data['steps'], list):
        raise WorkflowValidationError("Workflow 'steps' must be a list")

    if len(data['steps']) == 0:
        raise WorkflowValidationError("Workflow must have at least one step")

    # Parse steps
    steps = []
    seen_ids = set()

    for i, step_data in enumerate(data['steps']):
        if not isinstance(step_data, dict):
            raise WorkflowValidationError(f"Step {i} must be a dictionary")

        if 'id' not in step_data:
            raise WorkflowValidationError(f"Step {i} must have an 'id' field")

        if 'run' not in step_data:
            raise WorkflowValidationError(f"Step {i} must have a 'run' field")

        step_id = step_data['id']
        step_run = step_data['run']

        # Validate step ID is unique
        if step_id in seen_ids:
            raise WorkflowValidationError(f"Duplicate step ID: '{step_id}'")
        seen_ids.add(step_id)

        # Validate step ID format (alphanumeric, dash, underscore)
        if not step_id.replace('-', '').replace('_', '').isalnum():
            raise WorkflowValidationError(
                f"Step ID '{step_id}' must be alphanumeric (dash and underscore allowed)"
            )

        # Validate run command is not empty
        if not step_run or not step_run.strip():
            raise WorkflowValidationError(f"Step '{step_id}' has empty 'run' command")

        steps.append(WorkflowStep(id=step_id, run=step_run))

    # Create workflow definition
    return WorkflowDefinition(
        name=data['name'],
        description=data.get('description', ''),
        steps=steps
    )


def validate_workflow(workflow_path: str) -> Dict[str, Any]:
    """
    Validate a workflow YAML file and return validation results

    Args:
        workflow_path: Path to workflow YAML file

    Returns:
        Dictionary with validation results:
        {
            "valid": bool,
            "errors": List[str],
            "workflow": WorkflowDefinition (if valid)
        }
    """
    try:
        workflow = load_workflow(workflow_path)
        return {
            "valid": True,
            "errors": [],
            "workflow": workflow
        }
    except WorkflowValidationError as e:
        return {
            "valid": False,
            "errors": [str(e)],
            "workflow": None
        }
    except Exception as e:
        return {
            "valid": False,
            "errors": [f"Unexpected error: {e}"],
            "workflow": None
        }
