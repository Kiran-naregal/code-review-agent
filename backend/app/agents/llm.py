"""
LangChain-based LLM layer — provider-agnostic.
 
The active provider is read from settings.llm_provider at import time.
Supported values: "anthropic" | "openai" | "ollama"
 
Callers only ever use:
    call_llm(system, user)       → str
    call_llm_json(system, user)  → Any  (parsed JSON)
"""

from __future__ import annotations

import json
import logging
import re
from functools import lru_cache
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.language_models.chat_models import BaseChatModel

from app.config import settings

logger = logging.getLogger(__name__)

# ── Provider factory ──────────────────────────────────────────────────────────
@lru_cache(maxsize=1)
def get_llm() -> BaseChatModel:
    """
    Build and cache the LangChain chat model for the configured provider.

    Called once; subsequent calls return the cached instance.
    Raises ValueError immediately if required config is missing.
    """
    provider = settings.llm_provider
    temperature = settings.llm_temperature
    max_token = settings.llm_temperature

    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError("anthropic_api_key is required when llm_provider=anthropic")
        from langchain_anthropic import ChatAnthropic
        logger.info(f"LLM provider: Anthropic ({settings.anthropic_model})")

        return ChatAnthropic(
            model=settings.anthropic_model,
            api_key=settings.anthropic_api_key,
            temperature=temperature,
            max_token=max_token
        )
    
    if provider == "openai":
        if not settings.openai_api_key:
            raise ValueError("openai_api_key is required when llm_provider=openai")
        from langchain_openai import ChatOpenAI
        logger.info(f"LLM provider: OpenAI ({settings.openai_model})")

        return ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            temperature=temperature,
            max_token=max_token
        )
    
    if provider == "ollama":
        from langchain_ollama import ChatOllama
        logger.info(f"LLM provider: Ollama {settings.ollama_model} @ {settings.ollama_base_url}")

        return ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=temperature,
            # format='json'
        )
    
    raise ValueError(f"Unknown llm_provider: {provider!r}. Choose anthropic | openai | ollama")


# ── Public helpers ────────────────────────────────────────────────────────────
 
def call_llm(system: str, user: str) -> str:
    """
    Send a system + user message to the configured LLM.
    Returns the assistant's text response.
    Raises on API / network errors (callers store these in state.errors).
    """
    llm = get_llm()
    messages = [SystemMessage(content=system), HumanMessage(content=user)]
    response = llm.invoke(messages)
    return response.content

def call_llm_json(system:str, user:str):
    """
    Like call_llm() but parse the output as JSON.

    The system prompt must instruct model to return only JSON.
    Strips markdown fences if the model adds them anyway.
    """
    raw = call_llm(system=system, user=user)

    cleaned = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned.strip())

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        logger.warning(f"JSON parse failed: {e}\nRaw response: {raw}")
        raise ValueError(f"LLM didn't return valid JSON: {e}") from e