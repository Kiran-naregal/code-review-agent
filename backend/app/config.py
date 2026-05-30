from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional, Literal

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    github_token: str = ""

    # ── LLM provider ──────────────────────────────────────────────────────────
    # Choose one of: "anthropic" | "openai" | "ollama"
    llm_provider: Literal["anthropic", "openai", "ollama"] = "ollama"

    # ── Anthropic ─────────────────────────────────────────────────────────────
    anthropic_api_key: Optional[str] = ""
    anthropic_model: str = "claude-sonnet-4-20250514"

    # ── OpenAI ────────────────────────────────────────────────────────────────
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o"
 
    # ── Ollama (local) ────────────────────────────────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"

    # ── Shared LLM params ─────────────────────────────────────────────────────
    llm_temperature: float = 0.2
    llm_max_tokens: int = 2048

    Environment: str = "development"

settings = Settings()