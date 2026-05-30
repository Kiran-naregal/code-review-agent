"""
LangGraph graph for the multi-agent code review pipeline.
 
Graph topology
--------------
 
    START
      │
   [ingest]          ← normalise input, detect language
      │
   [fan_out] ────────────────────────┐
      │                              │                    │
 [logic_agent]              [security_agent]        [style_agent]
      │                              │                    │
   [fan_in] ─────────────────────────┘────────────────────┘
      │
 [supervisor]         ← synthesise findings → markdown report
      │
     END
"""
from __future__ import annotations

import logging
from typing import Any

from langgraph.graph import StateGraph, END

from app.agents.state import CodeReviewState
from app.agents.logic_agent import logic_agent
from app.agents.security_agent import security_agent
from app.agents.style_agent import style_agent
from app.agents.supervisor import supervisor_node

logger = logging.getLogger(__name__)

# ── Language detection (lightweight, no LLM call) ─────────────────────────────

_EXTENSION_MAP: dict[str, str] = {
    "py": "Python", "js": "JavaScript", "ts": "TypeScript",
    "jsx": "JavaScript", "tsx": "TypeScript", "java": "Java",
    "go": "Go", "rs": "Rust", "c": "C", "cpp": "C++",
    "cs": "C#", "rb": "Ruby", "php": "PHP", "swift": "Swift",
    "kt": "Kotlin", "sh": "Shell", "sql": "SQL", "html": "HTML",
    "css": "CSS", "yaml": "YAML", "yml": "YAML", "json": "JSON",
}

_SHEBANG_MAP: dict[str, str] = {
    "python": "Python", "node": "JavaScript", "ruby": "Ruby",
    "bash": "Shell", "sh": "Shell",
}

def _detect_language(code: str, filename: str | None) -> str:
    # 1. Try filename extension
    if filename:
        ext = filename.split(".", 1)[-1].lower()
        if ext in _EXTENSION_MAP:
            return _EXTENSION_MAP[ext]
        
    # 2. Try shebang line
    first_line = code.lstrip().splitlines()[0] if code.strip() else ""
    if first_line.startswith("#!"):
        for key, lang in _SHEBANG_MAP.items():
            if key in first_line:
                return lang
    
    return None

# ── Graph nodes ───────────────────────────────────────────────────────────────

def ingest_node(state: CodeReviewState) -> CodeReviewState:
    """Normalise input and detect language if not already set."""
    language = state.get('language') or _detect_language(state["code"], state["filename"])

    return {
        "language": language,
        "logic_findings": None,
        "security_findings": None,
        "style_findings": None,
        "final_report": None,
        "errors": [],
    }

# ── Build the compiled graph (module-level singleton) ─────────────────────────

def _build_graph() -> Any:
    builder = StateGraph(CodeReviewState)

    # Nodes
    builder.add_node("ingest", ingest_node)
    builder.add_node("logic_agent", logic_agent)
    builder.add_node("security_agent", security_agent)
    builder.add_node("style_agent", style_agent)
    builder.add_node("supervisor", supervisor_node)

    # Entry point
    builder.set_entry_point("ingest")

    # ingest → parallel agents (fan-out via conditional edges to all three)
    builder.add_edge("ingest", "logic_agent")
    builder.add_edge("ingest", "security_agent")
    builder.add_edge("ingest", "style_agent")

    # parallel agents → supervisor (fan-in: all three must finish first)
    builder.add_edge("logic_agent", "supervisor")
    builder.add_edge("security_agent", "supervisor")
    builder.add_edge("style_agent", "supervisor")
    
    # supervisor → END
    builder.add_edge("supervisor", END)

    return builder.compile()


# Compiled graph — import and call `.invoke()` on this
review_graph = _build_graph()

# ── Public helper ─────────────────────────────────────────────────────────────


def run_review(
    code: str,
    *,
    language: str | None = None,
    filename: str | None = None,
) -> CodeReviewState:
    """
    Run the full multi-agent review and return the final state.
 
    Usage::
 
        state = run_review(code, filename="app.py")
        print(state["final_report"])
    """
    initial_state: CodeReviewState = {
        "code": code,
        "language": language,
        "filename": filename,
        "logic_findings": None,
        "security_findings": None,
        "style_findings": None,
        "final_report": None,
        "errors": None,
    }
    return review_graph.invoke(initial_state)