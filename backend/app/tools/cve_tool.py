import httpx
from langchain_core.tools import tool

OSV_API = "https://api.osv.dev/v1/query"

def _extract_severity(vuln: dict) -> str:
    """Best-effort severity extraction form OSV vuln record."""
    for severity in vuln.get("severity", []):
        score = severity.get("score", "")
        if score:
            return f"CVSS:{score}"
    db = vuln.get("database_specific", {})
    if "severity" in db:
        return db["severity"].upper()
    return "UNKNOWN severity"

@tool
def lookup_cve(package_name: str, ecosystem: str = "PyPI") -> str:
    """
    Look up known CVEs and security advisories for a package using OSV.dev.
    Use this when you spot an import or dependency that might have known vulnerabilities.
    Supported ecosystems: PyPI, npm, Go, Maven, RubyGems, crates.io, NuGet.
    """
    if not package_name or not package_name.strip():
        return "No package name provided."
    
    package_name = package_name.strip().lower()

    try:
        payload = {
            "package": {
                "name": package_name,
                "ecosystem": ecosystem
            }
        }
        response = httpx.post(OSV_API, json=payload, timeout=10.0)
        response.raise_for_status()
        data = response.json()

        vulns = data.get("vulns", [])
        if not vulns:
            return f"No known CVEs found for '{package_name}' ({ecosystem})"
        
        lines = [f"Found {len(vulns)} known vulnerability(s) for '{package_name}' ({ecosystem})"]
        for v in vulns[:5]:
            vuln_id = v.get("id", "unknown")
            summary = v.get("summary", "No Summary available.")
            severity = _extract_severity(v)
            lines.append(f"   - [{vuln_id}] {severity} - {summary}")
        
        if len(vulns) > 5:
            lines.append(f"    .... and {len(vulns) - 5} more. See https://osv.dev/list?q={package_name}")

        return "\n".join(lines)
    
    except httpx.HTTPStatusError as e:
        return f"OSV API error (HTTP {e.response.status_code}): {e}"
    except httpx.RequestError as e:
        return f"OSV API request failed: {e}"
    except Exception as e:
        return f"CVE lookup error: {e}"