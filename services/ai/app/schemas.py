from typing import Any, Literal

from pydantic import BaseModel, Field


class SuggestionRequest(BaseModel):
    book_id: str
    chapter_id: str
    language: Literal["fa", "en"] = "en"
    instruction: str = Field(min_length=3, max_length=4000)
    document: dict[str, Any]
    knowledge_query: str | None = Field(default=None, max_length=1000)


class SuggestionItem(BaseModel):
    title: str
    rationale: str
    target_block_id: str | None = None
    proposed_text: str | None = None


class SuggestionResult(BaseModel):
    summary: str
    suggestions: list[SuggestionItem] = Field(default_factory=list)
    proposed_document: dict[str, Any] | None = None


class AnalysisRequest(BaseModel):
    book_id: str
    chapter_id: str | None = None
    scope: Literal["chapter", "book", "section"] = "chapter"
    language: Literal["fa", "en"] = "en"
    document: dict[str, Any]
    knowledge_query: str | None = Field(default=None, max_length=1000)


class AnalysisResult(BaseModel):
    scope: str
    summary: str
    strengths: list[str] = Field(default_factory=list)
    issues: list[dict[str, Any]] = Field(default_factory=list)
    continuity_flags: list[dict[str, Any]] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1, default=0.5)


class KnowledgeResult(BaseModel):
    query: str
    sources: list[dict[str, Any]] = Field(default_factory=list)
