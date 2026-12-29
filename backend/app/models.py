from typing import Any
from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    url: str = Field(min_length=1, max_length=300)
    mode: str = Field(default="simple", pattern="^(simple|technical)$")


class AnalyzeResponse(BaseModel):
    repository: str
    commit_id: str
    cached: bool
    explanation: dict[str, Any]
    files: list[str]
    metadata: dict[str, Any]


class QuestionRequest(AnalyzeRequest):
    question: str = Field(min_length=3, max_length=500)


class InterviewRequest(AnalyzeRequest):
    pass

