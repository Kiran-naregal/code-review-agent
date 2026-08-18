import ast
from langchain_core.tools import tool
from radon.complexity import cc_visit, ComplexityVisitor
from radon.metrics import mi_visit

@tool
def compute_cyclomatic_complexity(code: str):
    """
    Compute cyclomatic complexity of Python code.
    Returns a summary of complexity per function.
    Complexity guide: 1-5: simple, 6-10: moderate, 11+: complex
    """
    try:
        result = cc_visit(code=code)
        if not result:
            return "No functions or methods found to analyze."
        
        lines = []
        for block in result:
            rating = "simple" if block.complexity <= 5 else ("moderate" if block.complexity <= 5 else "complex")
            lines.append(f" - {block.name} (line {block.lineno}): complexity={block.complexity} [{rating}]")

        mi_score = mi_visit(code=code, multi=True)
        summary = "\n".join(lines)
        return f"Cyclomatic Complexity:\n{summary}\n\nMaintainability Index: {mi_score:.1f}/100"
    except SyntaxError as e:
        return f"Couldn't parse code (SyntaxError): {e}"
    except Exception as e:
        return f"Complexity analysis error: {e}"