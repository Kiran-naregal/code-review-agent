"""
Logic agent node.

Responsibilities
----------------
- Algorithmic correctness
- Edge case handling (null, empty, off-by-one, overflow)
- Unnecessary complexity / dead code
- Performance anti-pattern
"""

from __future__ import annotations
import logging

from app.agents.state import AgentFinding, CodeReviewState
from app.agents.llm import call_llm_with_tools
from app.tools import compute_cyclomatic_complexity

logger = logging.getLogger(__name__)

_SYSTEM = """
You are a senior software engineer specialising in code correctness and logic.
 
You have access to a tool `compute_cyclomatic_complexity` — use it on the provided code snippet.
After seeing the tool result, identify logic bugs, off-by-one errors, unreachable code, 
incorrect conditionals, and structural complexity issues.

Analyse the supplied code and return a JSON array of findings.
Each finding must be a JSON object with these exact keys:
  - "severity"    : one of "High", "Medium", "Low", "Info"
  - "title"       : short summary (≤10 words)
  - "description" : detailed explanation and suggested fix (1-4 sentences)
  - "line_hint"   : approximate location such as "line 12" or "lines 20-25",
                    or null if not applicable

<expected_output_example>
[
    {
        "severity"    : "High",
        "title"       : "Index overflow",
        "description" : "for loop condition exceed array size",
        "line_hint": "line 35"
    }
]
</expected_output_example>

Focus ONLY on logic issues — correctness, edge cases, algorithmic complexity,
performance, dead code.  Do NOT comment on security or style.
 
Return ONLY the JSON array with no preamble or markdown fences.
If there are no issues, return an empty array [].
""".strip()

def logic_agent(state: CodeReviewState) -> CodeReviewState:
    """LangGraph node: logic review."""
    logger.info("Logic agent starting")
    try:
        usr_msg = f"Language: {state.get('language') or 'unknown'}\n\n```\n{state['code']}\n```"
        raw: list[dict] = call_llm_with_tools(system=_SYSTEM, user=usr_msg, tools=[compute_cyclomatic_complexity], parse_json=True)

        findings: list[AgentFinding] = [
            AgentFinding(
                agent="logic",
                severity=item.get("severity", "INFO"),
                title=item.get("title", "Untitled"),
                description=item.get("description", ""),
                line_hint=item.get("line_hint")
            ) for item in raw if isinstance(item, dict)
        ]

        logger.info("Logic agent found %d issue(s)", len(findings))
        return {"logic_findings": findings}
    
    except Exception as e:
        logger.error(f"Logic agent error: {e}")
        return {"logic_findings": [], "errors": [f"logic_agent: {e}"]}
