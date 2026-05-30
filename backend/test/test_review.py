"""
Unified test suite for the Multi-Agent Code Review Assistant.
 
Covers:
  - GitHub URL parser (unit)
  - Language detection (unit)
  - Ingest node (unit)
  - Agent nodes — logic, security, style (unit, LLM mocked)
  - Supervisor node (unit, LLM mocked)
  - Full LangGraph integration (LLM mocked)
  - LLM provider config validation (unit)
  - API endpoints — health, snippet review, file review (integration)
 
All LLM calls are mocked — no real API key needed.
 
Run with:
    pytest tests/test_review.py -v
"""

import io
import json
from unittest.mock import MagicMock, patch

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.agents.state import CodeReviewState
from app.agents.graph import _detect_language, ingest_node, run_review
from app.services.github import parse_github_url, GitHubServiceError


# ══════════════════════════════════════════════════════════════════════════════
# Shared helpers
# ══════════════════════════════════════════════════════════════════════════════
_ONE_FINDING = [
    {"severity": "High", "title": "Test issue", "description": "Desc", "line_hint": "line 1"}
]

def _state(**kwargs) -> CodeReviewState:
    default = dict(
        code="password = 'hunter2'",
        language="Python",
        filename="app.py",
        logic_findings=None,
        security_findings=None,
        style_findings=None,
        final_report=None,
        errors=[],
    )
    default.update(kwargs)
    return CodeReviewState(**default)

def _mock_llm_returning(text: str):
    """Return a mock get_llm() whose .invoke() return the given text."""
    fake_response = MagicMock()
    fake_response.content = text
    fake_llm = MagicMock()
    fake_llm.invoke.return_value = fake_response
    return fake_llm

def _mock_llm_full_graph():
    """
    Mock LLM for a full graph run.
    First 3 calls (agents) return JSON findings; 4th (supervisor) returns markdown.
    """
    finding_json = json.dumps(_ONE_FINDING)
    report_text = "# Code Review Report\nAll findings synthesised."
    call_count = 0

    def fake_invoke(messages):
        nonlocal call_count
        call_count += 1
        fake = MagicMock()
        fake.content = finding_json if call_count <= 3 else report_text
        return fake
    
    fake_llm = MagicMock()
    fake_llm.invoke.side_effect = fake_invoke
    return fake_llm

# ══════════════════════════════════════════════════════════════════════════════
# GitHub URL parser
# ══════════════════════════════════════════════════════════════════════════════

class TestParseGithubUrl:
    def test_valid_url(self):
        owner, repo, branch, file = parse_github_url(
            "https://github.com/fastapi/fastapi/blob/main/fastapi/applications.py"
        )
        assert owner == "fastapi"
        assert repo == "fastapi"
        assert branch == "main"
        assert file == "fastapi/applications.py"

    def test_master_branch(self):
        _, _, branch, file = parse_github_url(
            "https://github.com/python/cpython/blob/master/Lib/json/__init__.py"
        )
        assert branch == "master"
        assert file == "Lib/json/__init__.py"

    def test_nested_path(self):
        _, _, _, path = parse_github_url(
            "https://github.com/owner/repo/blob/main/a/b/c/file.py"
        )
        assert path == 'a/b/c/file.py'
    
    def test_missing_blob_raises(self):
        with pytest.raises(GitHubServiceError):
            parse_github_url("https://github.com/fastapi/fastapi")

    def test_github_url_no_blob_raises(self):
        with pytest.raises(GitHubServiceError):
            parse_github_url("https://github.com/owner/repo/tree/main/somefile.py")

    def test_non_github_url_raises(self):
        with pytest.raises(GitHubServiceError):
            parse_github_url("https://gitlab.com/owner/repo/blob/main/file.py")


    def test_empty_string_raises(self):
        with pytest.raises(GitHubServiceError):
            parse_github_url("")

# ══════════════════════════════════════════════════════════════════════════════
# Language detection
# ══════════════════════════════════════════════════════════════════════════════

class TestDetectLanguage:
    def test_python_extension(self):
        assert _detect_language("x=1", "main.py") == "Python"
    
    def test_typescript_extension(self):
        assert _detect_language("var a=1", "app.tsx") == "TypeScript"
    
    def test_shebang_python(self):
        assert _detect_language("#!/usr/bin/env python3\nprint('hi')", None) == "Python"
    
    def test_shebang_bash(self):
        assert _detect_language("#!/bin/bash\necho hi", None) == "Shell"
    
    def test_unknown_returns_none(self):
        assert _detect_language("hello", None) is None


# ══════════════════════════════════════════════════════════════════════════════
# Ingest node
# ══════════════════════════════════════════════════════════════════════════════

class TestIngestNode:
    def test_detects_language_from_filename(self):
        s = ingest_node(_state(language=None, filename="app.py"))
        assert s["language"] == "Python"
    
    def test_preserves_explicit_language(self):
        s = ingest_node(_state(language="Rust"))
        assert s["language"] == "Rust"
    
    def test_resets_all_findings(self):
        s = ingest_node(_state())
        assert s["logic_findings"] is None
        assert s["security_findings"] is None
        assert s["style_findings"] is None
        assert s["errors"] == []

# ══════════════════════════════════════════════════════════════════════════════
# Agent nodes
# ══════════════════════════════════════════════════════════════════════════════

@patch("app.agents.llm.get_llm", return_value=_mock_llm_returning(json.dumps(_ONE_FINDING)))
def test_logic_agent_happy_path(_):
    from app.agents.logic_agent import logic_agent
    result = logic_agent(_state())
    assert len(result["logic_findings"]) == 1
    assert result["logic_findings"][0]["agent"] == "logic"
    assert result["logic_findings"][0]["severity"] == "High"

@patch("app.agents.llm.get_llm", return_value=_mock_llm_returning(json.dumps(_ONE_FINDING)))
def test_security_agent_happy_path(_):
    from app.agents.security_agent import security_agent
    result = security_agent(_state())
    assert len(result["security_findings"]) == 1
    assert result["security_findings"][0]["agent"] == "security"
 
@patch("app.agents.llm.get_llm", return_value=_mock_llm_returning(json.dumps(_ONE_FINDING)))
def test_style_agent_happy_path(_):
    from app.agents.style_agent import style_agent
    result = style_agent(_state())
    assert len(result["style_findings"]) == 1
    assert result["style_findings"][0]["agent"] == "style"

@patch("app.agents.llm.get_llm", side_effect=RuntimeError("network failure"))
def test_agent_records_error_on_failure(_):
    from app.agents.logic_agent import logic_agent
    result = logic_agent(_state())
    assert result["logic_findings"] == []
    assert any("logic_agent" in e for e in result["errors"])

# ══════════════════════════════════════════════════════════════════════════════
# Supervisor node
# ══════════════════════════════════════════════════════════════════════════════
 
@patch("app.agents.llm.get_llm", return_value=_mock_llm_returning("# Code Review Report\n\nAll good."))
def test_supervisor_produces_report(_):
    from app.agents.supervisor import supervisor_node
    s = _state()
    s["logic_findings"] = []
    s["security_findings"] = []
    s["style_findings"] = []
    result = supervisor_node(s)
    assert "Code Review Report" in result["final_report"]


# ══════════════════════════════════════════════════════════════════════════════
# Full graph integration
# ══════════════════════════════════════════════════════════════════════════════
 
def test_full_graph_run():
    with patch("app.agents.llm.get_llm", return_value=_mock_llm_full_graph()):
        state = run_review(
            "SELECT * FROM users WHERE id = '1' OR 1=1",
            filename="query.py",
        )
    assert state["final_report"] is not None
    assert len(state["logic_findings"]) == 1
    assert len(state["security_findings"]) == 1
    assert len(state["style_findings"]) == 1

# ══════════════════════════════════════════════════════════════════════════════
# LLM provider config validation
# ══════════════════════════════════════════════════════════════════════════════
 
def test_get_llm_raises_on_missing_anthropic_key():
    from app.agents.llm import get_llm
    get_llm.cache_clear()
    with patch("app.agents.llm.settings") as mock_settings:
        mock_settings.llm_provider = "anthropic"
        mock_settings.anthropic_api_key = None
        with pytest.raises(ValueError, match="anthropic_api_key is required when llm_provider=anthropic"):
            get_llm()
    get_llm.cache_clear()
 
 
def test_get_llm_raises_on_unknown_provider():
    from app.agents.llm import get_llm
    get_llm.cache_clear()
    with patch("app.agents.llm.settings") as mock_settings:
        mock_settings.llm_provider = "groq"
        with pytest.raises(ValueError, match="Unknown llm_provider: groq. Choose anthropic | openai | ollama"):
            get_llm()
    get_llm.cache_clear()

# ─── API endpoint tests (spins up the actual FastAPI app) ──────────────────

@pytest.mark.asyncio
async def test_health():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    )as client:
        reponse = await client.get("/health")
    assert reponse.status_code == 200
    assert reponse.json() == {"status": "ok"}

@pytest.mark.asyncio
async def test_review_snippet():
    with patch("app.agents.llm.get_llm", return_value=_mock_llm_full_graph()):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/review", json={
                "code": "def add(a, b):\n    return a + b"
            })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "report" in data
    assert "findings" in data
    assert isinstance(data["findings"], list)


@pytest.mark.asyncio
async def test_review_file_upload():
    file_content = b"def divide(a, b):\n    return a / b\n"
    with patch("app.agents.llm.get_llm", return_value=_mock_llm_full_graph()):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/review/file",
                files={"file": ("sample.py", io.BytesIO(file_content), "text/plain")},
            )
    assert response.status_code == 200
    data = response.json()
    assert "report" in data
    assert data["language"] == "Python"
    assert data["filename"] == "sample.py"

@pytest.mark.asyncio
async def test_review_empty_snippet_returns_422():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/api/review", json={
            "language": "Python"
        })
    assert response.status_code == 422

@pytest.mark.asyncio
async def test_review_missing_fields_returns_422():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/api/review", json={})
    assert response.status_code == 422

