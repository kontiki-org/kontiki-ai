from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AiRunRequested(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: str | None = None
    profile: str | None = None
    instructions: str | None = None
    input: Any
    response_schema: dict[str, Any] | None = None


class AiRunCompleted(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: str | None = None
    result: Any


class AiRunFailed(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: str | None = None
    code: str
    message: str = Field(min_length=1)


class RunFailed(Exception):
    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__(message)
