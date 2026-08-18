# Code Review Agent

A multi-agent LLM-powered code review service that analyzes code for logic, security, and style issues.

## Features

- **Multi-agent architecture**: Three specialized agents (logic, security, style) analyze code in parallel
- **Multiple input formats**: Code snippets, GitHub URLs, or file uploads
- **Structured findings**: Severity-classified issues with line hints and descriptions
- **LLM provider agnostic**: Support for Anthropic, OpenAI, or local Ollama

## Architecture

```
┌─────────┐
│  Ingest │  (detect language from code/filename)
└────┬────┘
     │
     ├─────> Logic Agent ──┐
     ├─────> Security Agent ├─> Supervisor ──> Markdown Report
     └─────> Style Agent ──┘
```

### Agents

| Agent | Focus |
|-------|-------|
| Logic | Algorithmic correctness, edge cases, performance |
| Security | Vulnerabilities, secrets, OWASP patterns |
| Style | Naming, formatting, maintainability |

#### Tool integration

The **Logic** and **Security** agents can call external tools via LangChain's tool‑calling feature.

- `compute_cyclomatic_complexity` (used by the Logic agent) – computes cyclomatic complexity and a maintainability index for Python code.
- `lookup_cve` (used by the Security agent) – queries OSV.dev for known CVEs of a package (`package_name`, optional `ecosystem`). Returns a short summary of any findings.

These tools are defined in `backend/app/tools/`. The agents automatically invoke them when appropriate, and the results are incorporated into the JSON findings returned by the API. You can extend this set by adding new functions decorated with `@tool` in that package and referencing them from an agent's system prompt.## Quick Start

## Quick Start

```bash
cd backend/app

# Install dependencies
pip install -r requirements.txt

# Start the server (requires Ollama running locally)
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`.

## API Endpoints

### Health Check
```
GET /health
```

### Review Code
```
POST /api/review
Content-Type: application/json

{
  "code": "def foo(): pass"
}
```

### Review File
```
POST /api/review/file
Content-Type: multipart/form-data

file: <uploaded file>  # Max 100KB
```

### Response Format
```json
{
  "status": "ok",
  "input_type": "snippet",
  "language": "Python",
  "findings": [
    {
      "agent": "security",
      "severity": "High",
      "title": "Hardcoded password",
      "description": "...",
      "line_hint": "line 5"
    }
  ],
  "report": "# Code Review Report\n...",
  "errors": [],
  "filename": ""
}
```

## Configuration

Create a `backend/.env` file:

```env
# LLM Provider (anthropic | openai | ollama)
llm_provider=ollama

# Anthropic
anthropic_api_key=sk-...

# OpenAI
openai_api_key=sk-...

# Ollama (local)
ollama_base_url=http://localhost:11434
ollama_model=llama3.1

# GitHub (optional, for private repos)
github_token=ghp_...
```

## Running Tests

```bash
pytest backend/test/
```

## Development

```bash
# With auto-reload
uvicorn app.main:app --reload

# Custom host/port
uvicorn app.main:app --host 0.0.0.0 --port 9000
```

## Future Work

- [ ] Response streaming
