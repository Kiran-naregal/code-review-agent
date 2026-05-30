"""
Shared state for the multi-agent code review LangGraph

Every node reads from and writes into CodeReviewState
TypeDict field are intentionally Optional so early nodes
can leave fields blank so that the later nodes can fill in.
"""

from __future__ import annotations

from typing import Optional, Annotated
from typing_extensions import TypedDict

def keep_last(old, new):
    """Reducer: ignore old value, take the new one. Used for scalar fields."""
    return new

def merge_errors(old, new):
    return (old or []) + (new or [])

class AgentFinding(TypedDict):
    """A single finding produced by one specialist agent"""
    agent: str           # "logic" | "security" | "style"
    severity: str        # "High" | "Medium" | "Low" | "Info"
    title: str
    description: str
    line_hint: Optional[str]

class CodeReviewState(TypedDict):
    """
    Mutable state object passed through the LangGraph.

    Populated incrementally:
    1. ingest node       → code, language, filename
    2. parallel agents   → logic_findings, security_findings, style_findings
    3. supervisor node   → final_report
    """
    # ── Input ────────────────────────────────────────────────────────────────
    code: str
    language: Annotated[Optional[str], keep_last]
    filename: Annotated[Optional[str], keep_last]

    # ── Per-agent outputs ─────────────────────────────────────────────────────
    # Each field is owned by exactly one agent.
    # keep_last is safe because only that agent writes the field;
    # the others must return an empty dict (not {**state}).
    logic_findings: Annotated[Optional[list[AgentFinding]], keep_last]
    security_findings: Annotated[Optional[list[AgentFinding]], keep_last]
    style_findings: Annotated[Optional[list[AgentFinding]], keep_last]

    # ── Supervisor output ─────────────────────────────────────────────────────
    final_report: Annotated[Optional[str], keep_last]

    # ── Error propagation ─────────────────────────────────────────────────────
    # `add` concatenates lists — safe for any number of parallel writers.
    errors: Annotated[Optional[list[str]], merge_errors]