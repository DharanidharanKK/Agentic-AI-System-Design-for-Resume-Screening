from __future__ import annotations


class PipelineError(Exception):
    """Base exception for pipeline failures."""


class GuardrailViolation(PipelineError):
    """Raised when a non-negotiable guardrail is violated."""


class StepExecutionError(PipelineError):
    """Raised when an agent step fails unexpectedly."""
