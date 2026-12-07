# App AI configuration: providers, profiles, and tool allowlists.
# defaults fill any profile field left unset. base_url and api_key live on
# the provider. tools map a service to RPC names.
#
# Example (all fields):
#
#   app:
#     ai:
#       default_profile: ops_agent
#       providers:
#         local:
#           base_url: http://127.0.0.1:11434/v1
#           api_key: null
#       defaults:
#         provider: local
#         model: qwen2.5
#         max_tool_calls: 8
#         max_run_seconds: 120
#       profiles:
#         local:
#           provider: local
#           model: qwen2.5
#           tools: {}
#           max_tool_calls: 0
#           max_run_seconds: 60
#         ops_agent:
#           tools:
#             inventory:
#               - get_stock
#             orders:
#               - get_order

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ToolEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    service: str
    rpc: str


class Provider(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    base_url: str | None = None
    api_key: str | None = None


class ProfileDefaults(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    provider: str | None = None
    model: str | None = None
    max_tool_calls: int | None = None
    max_run_seconds: int | None = None


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    provider: str
    model: str
    base_url: str | None = None
    api_key: str | None = None
    tools: list[ToolEntry] = Field(default_factory=list)
    max_tool_calls: int
    max_run_seconds: int


_PROFILE_FIELDS = (
    "provider",
    "model",
    "max_tool_calls",
    "max_run_seconds",
)


class AiConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    default_profile: str
    providers: dict[str, Provider]
    defaults: ProfileDefaults = Field(default_factory=ProfileDefaults)
    profiles: dict[str, Profile]

    @model_validator(mode="before")
    @classmethod
    def _fill_profiles(cls, data):
        def expand_tools(tools):
            return [
                {"service": service, "rpc": rpc}
                for service, rpcs in tools.items()
                for rpc in rpcs
            ]

        raw_profiles = data.get("profiles")
        if not raw_profiles:
            return data
        defaults = data.get("defaults") or {}
        providers = data.get("providers") or {}
        profiles = {}
        for name, profile in raw_profiles.items():
            merged = dict(profile)
            for key in _PROFILE_FIELDS:
                if key not in merged and key in defaults:
                    merged[key] = defaults[key]
            provider_name = merged.get("provider")
            provider = providers.get(provider_name)
            if provider is None:
                raise ValueError("Unknown provider: {}".format(provider_name))
            merged["base_url"] = provider.get("base_url")
            merged["api_key"] = provider.get("api_key")
            merged["tools"] = expand_tools(merged.get("tools") or {})
            profiles[name] = merged
        data["profiles"] = profiles
        return data


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    ai: AiConfig


class ServiceConfig(BaseModel):
    app: AppConfig
