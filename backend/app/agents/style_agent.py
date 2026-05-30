"""
Style agent node.

Responsibilities
----------------
- Naming conventions (variables, functions, classes)
- Code formatting / indentation consistency
- Comment quality (missing, misleading, redundant)
- Idiomatic language patterns
- Maintainability concerns (magic numbers, long functions, duplication)
"""

from __future__ import annotations

import logging

from app.agents.state import CodeReviewState, AgentFinding
from app.agents.llm import call_llm_json

logger = logging.getLogger(__name__)

_SYSTEM =  """
You are a senior engineer focused on code style, readability, and maintainability.
 
Analyse the supplied code and return a JSON array of style findings.
Each finding must be a JSON object with these exact keys:
  - "severity"    : one of "High", "Medium", "Low", "Info"
  - "title"       : short summary (≤10 words)
  - "description" : explanation of the issue and a concrete improvement suggestion
                    (1-3 sentences)
  - "line_hint"   : approximate location such as "line 12" or "lines 20-25",
                    or null if not applicable

<expected_output_example>
[
    {
        "severity"    : "Low",
        "title"       : "Naming inconsistent",
        "description" : "Used different naming styles like sanke and pascel in code",
        "line_hint": "line 35-50"
    }
]
</expected_output_example>

Focus ONLY on style/readability issues — naming, formatting, comments,
idiomatic usage, maintainability.  Do NOT comment on logic or security.
 
Return ONLY the JSON array with no preamble or markdown fences.
If the code style is acceptable, return an empty array [].
"""

def style_agent(state: CodeReviewState) -> CodeReviewState:
    """LangGraph node: style agent."""
    logger.info(f"Style agent starting")

    try:
        usr_msg = f"Language: {state.get('language') or 'unknown'}\n\n```\n{state['code']}\n```"
        raw: list[dict] = call_llm_json(system=_SYSTEM, user=usr_msg)

        findings: list[AgentFinding] = [
            AgentFinding(
                agent="style",
                severity=item.get("severity", "INFO"),
                title=item.get("title", "Unknown"),
                description=item.get("description", ""),
                line_hint=item.get("line_hint")
            ) for item in raw if isinstance(item, dict)
        ]

        logger.info(f"Style agent found {len(findings)} issue(s)")
        return {"style_findings": findings}
    
    except Exception as e:
        logger.error(f"Style agent error: {e}")
        return {**state, "style_findings": [], "errors": [f"style_agent: {e}"]}