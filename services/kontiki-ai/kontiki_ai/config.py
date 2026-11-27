from pydantic import BaseModel, ConfigDict, Field


class ToolEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    service: str
    rpc: str
    description: str | None = None


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    model: str
    base_url: str | None = None
    api_key: str | None = None
    tools: list[ToolEntry] = Field(default_factory=list)
    max_tool_calls: int
    max_run_seconds: int


class AiConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    default_profile: str
    profiles: dict[str, Profile]


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    ai: AiConfig


class ServiceConfig(BaseModel):
    app: AppConfig
