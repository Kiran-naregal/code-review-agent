from pydantic import BaseModel, HttpUrl
from enum import Enum
from typing import Optional

class ReviewRequest(BaseModel):
    github_url: Optional[HttpUrl] = None
    code: Optional[str] = None
    language: Optional[str] = None

class AgentFindingModel(BaseModel):
    agent: str           # "logic" | "security" | "style"
    severity: str        # "High" | "Medium" | "Low" | "Info"
    title: str
    description: str
    line_hint: Optional[str]

class ReviewResponse(BaseModel):
    status: str
    input_type: str
    language: str | None = None
    findings: list[AgentFindingModel] = []
    report: str = ""
    errors: list[str] = []
    filename: str = ""