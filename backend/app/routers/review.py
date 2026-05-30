from fastapi import APIRouter, HTTPException, UploadFile, File
from app.models import ReviewRequest, ReviewResponse, AgentFindingModel
from app.services.github import fetch_github_file, GitHubServiceError
from app.agents.graph import run_review
from app.agents.state import CodeReviewState, AgentFinding

router = APIRouter(prefix="/api", tags=["review"])

def _finding_to_model(finding: AgentFinding):
    return AgentFindingModel(**finding)

def _build_response(state: CodeReviewState, input_type: str) -> ReviewResponse:
    finding: list[AgentFinding] = [
        *state.get("logic_findings"),
        *state.get("security_findings"),
        *state.get("style_findings"),
    ]

    return ReviewResponse(
        status="ok",
        input_type=input_type,
        language=state.get("language", None),
        findings=[_finding_to_model(f) for f in finding],
        report=state.get("final_report") or "",
        errors=state.get("errors", []),
        filename=state["filename"] if state["filename"] is not None else ""
    )

@router.post("/review", response_model=ReviewResponse)
async def review_code(req: ReviewRequest):
    """"Review Code snippet or GitHub URL"""
    if not req.code and not req.github_url:
        raise HTTPException(
            status_code=422,
            detail="Provide either 'code' or 'github_url'.",
        )
    
    if req.github_url:
        try:
            code, filename = await fetch_github_file(req.github_url.unicode_string())
        except GitHubServiceError as e:
            raise HTTPException(status_code=422, detail=str(e))
    else:
        code = req.code
        filename = None

    try:
        state = run_review(code=code, filename=filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
    return _build_response(state=state, input_type="github_url" if req.github_url else "snippet")

@router.post("/review/file", response_model=ReviewResponse)
async def review_file(file: UploadFile = File(...)):
    """"Review an uploaded file."""
    if file.size and file.size > 100_000:
        raise HTTPException(status_code=413, detail="File too large. Max 100KB")

    try:
        content = await file.read()
        code = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=422, detail="File must be valid UTF-8 text")
    
    try:
        state = run_review(code=code, filename=file.filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
    return _build_response(state=state, input_type="file")