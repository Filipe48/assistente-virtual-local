from __future__ import annotations

from pydantic import BaseModel, Field


class SessionStartRequest(BaseModel):
    title: str = "Nova conversa"


class ChatMessageRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(min_length=1)


class TurnFeedbackRequest(BaseModel):
    reaction: str = Field(min_length=1)
    note_text: str = ""
    improved_answer_text: str = ""


class ExplainRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(min_length=1)


class PluginToggleRequest(BaseModel):
    enabled: bool


class PerformanceModeRequest(BaseModel):
    mode: str = Field(min_length=1)


class DiagnosticErrorRequest(BaseModel):
    source: str = "client"
    message: str = Field(min_length=1)
    context: dict = Field(default_factory=dict)


class PersonalityRequest(BaseModel):
    active_style: str = Field(min_length=1)
    custom_instructions: str = ""


class TrainingExampleRequest(BaseModel):
    query: str = Field(min_length=1)
    ideal_answer: str = ""
    expected_action: str = "direct_answer"
    expected_plugins: list[str] = Field(default_factory=list)
    expected_flags: list[str] = Field(default_factory=list)
    style_tags: list[str] = Field(default_factory=list)
    risk_tags: list[str] = Field(default_factory=list)
    quality_tags: list[str] = Field(default_factory=list)
    status: str = "curated"


class MusicCommandRequest(BaseModel):
    command: str = Field(min_length=1)


class MusicQueueReorderRequest(BaseModel):
    ordered_ids: list[str]


class MusicItemRequest(BaseModel):
    item_id: str = Field(min_length=1)


class MusicDownloadJobRequest(BaseModel):
    job_id: str = Field(min_length=1)


class MusicVolumeRequest(BaseModel):
    percent: int = Field(ge=0, le=100)


class MusicSeekRequest(BaseModel):
    position_ms: int = Field(ge=0)


class MusicLibraryEnqueueRequest(BaseModel):
    path: str = Field(min_length=1)
    play_now: bool = False
