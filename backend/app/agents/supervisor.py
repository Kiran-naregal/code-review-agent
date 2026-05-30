"""
Supervisor node.
 
Receives findings from all three specialist agents and synthesises them
into a single, structured markdown code-review report.
"""

from __future__ import annotations

import logging 
from datetime import datetime, timezone

from app.agents.state import CodeReviewState, AgentFinding
from app.agents.llm import call_llm

logger = logging.getLogger(__name__)

_SYSTEM = """
You are a lead engineer writing a code review report.
 
You will receive structured findings from three specialist reviewers
(logic, security, style).  Your task is to synthesise them into a single,
well-organised markdown report.
 
## Report structure (use exactly these sections)
 
# Code Review Report
 
## Summary
2-4 sentence executive summary of overall code quality and main concerns.
 
## 🔴 High Severity
List each High finding from any agent.
 
## 🟠 Medium Severity
List each Medium finding from any agent.
 
## 🟡 Low Severity / Info
List each Low / Info finding from any agent.
 
## ✅ Recommendations
3-5 concrete, prioritised action items for the developer.
 
---
 
Rules:
- Each finding entry: **[AGENT] Title** (line hint if available) → description
- Omit a severity section entirely if no findings exist for it.
- Do not invent findings not present in the input.
- Keep language constructive and professional.
- Return markdown only — no JSON, no preamble.
""".strip()

def _format_findings(finding: list[AgentFinding]) ->str:
    if not finding:
        return "(none)"
    
    lines = []
    for f in finding:
        loc =  f" ({f["line_hint"]})" if f["line_hint"] else ""
        lines.append(f"- **[{f["severity"]}] {f["title"]}**{loc}  \n  {f["description"]}\n")

    return "".join(lines)

def supervisor_node(state: CodeReviewState) -> CodeReviewState:
    """LangGraph node: synthesise findings → final markdown report."""
    logger.info("Supervisor node starting")

    logic_findings = state.get('logic_findings') or []
    security_findings = state.get("security_findings") or []
    style_findings = state.get("style_findings") or []
    errors = state.get("errors") or []

    usr_msg = f"""
## Logic findings
{_format_findings(logic_findings)}
 
## Security findings
{_format_findings(security_findings)}
 
## Style findings
{_format_findings(style_findings)}
 
## Metadata
- Filename : {state.get('filename') or 'unknown'}
- Language : {state.get('language') or 'unknown'}
- Reviewed : {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}
- Agent errors (if any): {'; '.join(errors) if errors else 'none'}
""".strip()
    
    try:
        report = call_llm(system=_SYSTEM, user=usr_msg)
        logger.info(f"Supervisor produced report {len(report)} chars.\nReport: {report[:20]}")
        return {"final_report": report}
    except Exception as e:
        logger.error(f"Supervisor error: {e}")
        fallback = _build_fallback_report(logic=logic_findings, security=security_findings, style=style_findings)
        errors.append(f"supervisor: {e}")
        return {"final_report": fallback, "errors": errors}
    
# ── Fallback ──────────────────────────────────────────────────────────────────
 
def _build_fallback_report(
        logic: list[AgentFinding],
        security: list[AgentFinding],
        style: list[AgentFinding]
 ) -> str:
    """Plain markdown report built without an LLM call (used on supervisor failure)."""
    sections: list[str] = ["# Code Review Report\n\n_Supervisor LLM call failed; raw findings below._\n"]

    for label, finding in [("Logic", logic), ("Security", security), ("Style", style)]:
        if finding:
            sections.append(f"\n## {label} Finding")
            for f in finding:
                loc =  f" ({f["line_hint"]})" if f["line_hint"] else ""
                sections.append(f"- **[{f["severity"]}] {f["title"]}**{loc}  \n  {f["description"]}\n")
    
    return "".join(sections)