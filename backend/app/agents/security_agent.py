"""
Security agent node.

Responsibilities
----------------
- Injection vulnerabilities (SQL, command, SSTI, …)
- Hardcoded secrets / credentials
- Insecure deserialization
- Weak cryptography
- Path traversal / SSRF
- OWASP Top-10 pattern
"""

from __future__ import annotations

import logging

from app.agents.state import CodeReviewState, AgentFinding
from app.agents.llm import call_llm_with_tools
from app.tools import lookup_cve

logger = logging.getLogger(__name__)

_SYSTEM = """
You are an application security engineer performing a static code review.
 
Analyse the supplied code and return a JSON array of security findings.
You have access to a `lookup_cve` tool. When you spot an imported package or dependency 
that could have known CVEs, call lookup_cve with the package name.

After checking, identify: injection vulnerabilities, hardcoded secrets, insecure crypto,
path traversal, SSRF, XSS, insecure deserialization, and other OWASP Top 10 issues.

Each finding must be a JSON object with these exact keys:
  - "severity"    : one of "High", "Medium", "Low", "Info"
  - "title"       : short summary (≤10 words)
  - "description" : explanation of the vulnerability, its impact,
                    and a concrete remediation suggestion (1-5 sentences)
  - "line_hint"   : approximate location such as "line 12" or "lines 20-25",
                    or null if not applicable

<expected_output_example>
[
    {
        "severity"    : "High",
        "title"       : "DB password hard coded",
        "description" : "DB password hard coded in file .....",
        "line_hint": "line 12"
    }
]
</expected_output_example>

Focus ONLY on security issues — vulnerabilities, insecure patterns, hardcoded
secrets, OWASP Top-10, etc.  Do NOT comment on logic correctness or code style.
 
Return ONLY the JSON array with no preamble or markdown fences.
If there are no security issues, return an empty array [].
""".strip()

def security_agent(state: CodeReviewState) -> CodeReviewState:
    """LangGraph node: security review."""
    logger.info("Security agent starting")
    try:
        usr_msg = f"Language: {state.get('language', "unknown")}\n\n```\n{state['code']}\n```"
        raw: list[dict] = call_llm_with_tools(system=_SYSTEM, user=usr_msg, tools=[lookup_cve], parse_json=True)

        findings: list[AgentFinding] = [
            AgentFinding(
                agent="security",
                severity=item.get("severity", "INFO"),
                title=item.get("title", "Unknown"),
                description=item.get("description", ""),
                line_hint=item.get("line_hint")
            ) for item in raw if isinstance(item, dict)
        ]

        logger.info(f"Security agent found {len(findings)} issue(s).")
        return {"security_findings": findings}
    
    except Exception as e:
        logger.error(f"Security agent error: {e}")
        return {**state, "security_findings": [], "errors": [f"security_agent: {e}"]}