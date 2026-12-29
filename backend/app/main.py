from collections import defaultdict
from time import monotonic
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import Cache
from .facts import build_fact_explanation
from .gemini import GeminiError, answer_question, explain, interview
from .github import RepositoryError, load_repository
from .hotspots import find_hotspots
from .models import AnalyzeRequest, AnalyzeResponse, InterviewRequest, QuestionRequest
from .security import parse_public_github_url


settings = get_settings()
cache = Cache(settings.database_path)
app = FastAPI(title="CodeAtlas API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_methods=["GET", "POST"], allow_headers=["*"])
_requests: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def api_rate_limit(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        now = monotonic()
        key = request.client.host if request.client else "unknown"
        _requests[key] = [stamp for stamp in _requests[key] if now - stamp < 60]
        if len(_requests[key]) >= 30:
            return JSONResponse(status_code=429, content={"detail": "Too many requests. Please try again later."})
        _requests[key].append(now)
    return await call_next(request)


@app.get("/api/health")
def health():
    return {"status": "ok", "gemini_configured": bool(settings.gemini_api_key), "gemini_model": settings.gemini_model, "gemini_transport": "interactions-with-generate-content-fallback"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    try:
        owner, repo = parse_public_github_url(request.url)
        snapshot = load_repository(owner, repo, settings)
        cache_key = f"{request.mode}:v4-large-repo-fast-path"
        cached = cache.get(snapshot.commit_id, cache_key)
        if cached:
            return AnalyzeResponse(repository=f"{owner}/{repo}", commit_id=snapshot.commit_id, cached=True, explanation=cached, files=snapshot.files, metadata=snapshot.metadata)
        try:
            result = explain(snapshot, request.mode, settings)
            snapshot.metadata["ai_status"] = "Gemini Free Tier explanation"
            cache.put(snapshot.commit_id, cache_key, result)
        except GeminiError as exc:
            result = build_fact_explanation(snapshot)
            snapshot.metadata["ai_status"] = "Repository-facts fallback"
            snapshot.metadata["ai_message"] = str(exc)
        return AnalyzeResponse(repository=f"{owner}/{repo}", commit_id=snapshot.commit_id, cached=False, explanation=result, files=snapshot.files, metadata=snapshot.metadata)
    except (ValueError, RepositoryError, GeminiError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/map")
def code_map(request: AnalyzeRequest):
    try:
        from .code_map import build_python_map
        owner, repo = parse_public_github_url(request.url)
        snapshot = load_repository(owner, repo, settings)
        if not any(path.endswith(".py") for path in snapshot.files):
            return {"language": snapshot.metadata.get("language", "Not found"), "supported": False, "message": "The code map is not supported for this language yet.", "nodes": [], "edges": []}
        return {"supported": True, **build_python_map(snapshot.source_text)}
    except (ValueError, RepositoryError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/question")
def question(request: QuestionRequest):
    try:
        owner, repo = parse_public_github_url(request.url)
        snapshot = load_repository(owner, repo, settings)
        return answer_question(snapshot, request.question, settings)
    except (ValueError, RepositoryError, GeminiError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/interview")
def interview_mode(request: InterviewRequest):
    try:
        owner, repo = parse_public_github_url(request.url)
        snapshot = load_repository(owner, repo, settings)
        return interview(snapshot, settings)
    except (ValueError, RepositoryError, GeminiError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/hotspots")
def hotspots(request: AnalyzeRequest):
    try:
        owner, repo = parse_public_github_url(request.url)
        snapshot = load_repository(owner, repo, settings)
        return find_hotspots(owner, repo, snapshot.source_text)
    except (ValueError, RepositoryError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

