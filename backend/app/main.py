from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

import os
import logging

# ── Logging MUST be configured before any other app import ───────────────────
from app.logging_config import setup_logging
setup_logging(level=os.getenv("LOG_LEVEL", "INFO"))

from app.routers import review

logger = logging.getLogger(__name__)

# ── Lifecycle hooks ───────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.config import settings
    logger.info(
        "Server starting — provider=%s  model=%s",
        settings.llm_provider,
        {
            "anthropic": settings.anthropic_model,
            "openai":    settings.openai_model,
            "ollama":    settings.ollama_model,
        }.get(settings.llm_provider, "?"),
    )
    yield
    logger.info("Server shutting down")

app = FastAPI(
    title="Code Review Agent",
    description="Multi-agent LLM-powered code reviewer",
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_methods=['*'],
    allow_headers=['*'],
)

app.include_router(review.router)

@app.get("/health")
async def health():
    return {"status": "ok"}