from pydantic import BaseModel, Field
from typing import Any, Optional


class TranscribeResp(BaseModel):
    segments: list[dict]
    text: str


class AnalyzeReq(BaseModel):
    text: str


class AIAnalysis(BaseModel):
    positioning: str
    user_persona: str
    scenarios: str
    market: str
    pain_points: str
    business_model: str
    mvp: str
    tech_stack: str
    risks: str
    optimization: str


class GenerateContentReq(BaseModel):
    text: str
    kind: str
    analysis: Optional[dict] = None


class GenerateContentResp(BaseModel):
    kind: str
    title: str
    markdown: str
    created_at: int


class GenerateImagesReq(BaseModel):
    text: str
    count: int = 4
    style: str = 'cinematic neon tech'


class ChatMessage(BaseModel):
    role: str
    content: str
    ts: int


class ChatReq(BaseModel):
    project_id: Optional[str] = None
    history: list[ChatMessage] = Field(default_factory=list)
    message: str


class Project(BaseModel):
    id: str
    title: str
    cover: Optional[str] = None
    summary: str = ''
    tags: list[str] = Field(default_factory=list)
    transcript: list[dict] = Field(default_factory=list)
    analysis: Optional[dict] = None
    contents: list[dict] = Field(default_factory=list)
    images: list[dict] = Field(default_factory=list)
    videos: list[dict] = Field(default_factory=list)
    ppts: list[dict] = Field(default_factory=list)
    audios: list[dict] = Field(default_factory=list)
    conversation: list[dict] = Field(default_factory=list)
    created_at: int
    updated_at: int


class Envelope(BaseModel):
    ok: bool = True
    data: Any | None = None
    error: str | None = None
    elapsed_ms: int = 0
