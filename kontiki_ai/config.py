# App AI configuration: profiles, LLM backends, and tool allowlists.
#
# Example (all fields):
#
#   app:
#     ai:
#       default_profile: ops_agent
#       profiles:
#         local:
#           model: qwen2.5
#           base_url: http://127.0.0.1:11434/v1
#           api_key: null
#           tools: []
#           max_tool_calls: 0
#           max_run_seconds: 60
#         ops_agent:
#           model: gpt-4o
#           base_url: null
#           api_key: sk-...
#           max_tool_calls: 8
#           max_run_seconds: 120
#           tools:
#             - service: inventory
#               rpc: get_stock
#               description: Agent-facing stock lookup
#             - service: orders
#               rpc: get_order
#               description: null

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
