# Event payloads for AI runs, plus the internal RunFailed exception.
#
# Examples (all fields):
#
#   ai.run.requested
#   {
#     "ref": "stock-1",
#     "profile": "ops_agent",
#     "instructions": "Look up stock and answer briefly.",
#     "input": {"sku": "ABC-1"},
#     "response_schema": {
#       "type": "object",
#       "properties": {"answer": {"type": "string"}},
#       "required": ["answer"]
#     }
#   }
#
#   ai.run.completed
#   {
#     "ref": "stock-1",
#     "result": {"answer": "12 units in stock"}
#   }
#
#   ai.run.failed
#   {
#     "ref": "stock-1",
#     "code": "LLM_EMPTY_RESPONSE",
#     "message": "Empty LLM response (HTTP 200)"
#   }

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
    def __init__(self, code, message, quotas=None, tokens=None):
        self.code = code
        self.message = message
        self.quotas = quotas or []
        self.tokens = tokens
        super().__init__(message)
