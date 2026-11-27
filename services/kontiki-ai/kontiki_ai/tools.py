import logging

from kontiki.registry.client.proxy import ServiceRegistryProxy

from kontiki_ai.models import RunFailed


def tool_name(service, rpc):
    return f"{service}.{rpc}"


def parse_tool_name(name):
    if not isinstance(name, str) or "." not in name:
        raise RunFailed("TOOL_NOT_ALLOWED", f"Tool not allowed: {name}")
    service, rpc = name.split(".", 1)
    if not service or not rpc:
        raise RunFailed("TOOL_NOT_ALLOWED", f"Tool not allowed: {name}")
    return service, rpc


def openai_parameters(parameters):
    properties = {}
    required = []
    for entry in parameters or []:
        name = entry["name"]
        properties[name] = entry["schema"]
        if entry.get("required", False):
            required.append(name)
    schema = {
        "type": "object",
        "properties": properties,
    }
    if required:
        schema["required"] = required
    return schema


def tool_description(entry, override):
    if override is not None:
        return override
    description = entry.get("description")
    if description:
        return description
    return tool_name(entry["_service"], entry["_rpc"])


async def load_profile_tools(messenger, profile):
    if not profile.tools:
        return [], set()

    registry = ServiceRegistryProxy(messenger)
    services = await registry.get_services()
    openai_tools = []
    allowlist = set()

    for item in profile.tools:
        entry = _find_rpc_entrypoint(services, item.service, item.rpc)
        if entry is None:
            raise RunFailed(
                "TOOL_UNRESOLVED",
                f"Unknown entrypoint: {item.service}.{item.rpc}",
            )
        allowlist.add((item.service, item.rpc))
        entry = dict(entry)
        entry["_service"] = item.service
        entry["_rpc"] = item.rpc
        openai_tools.append(
            {
                "type": "function",
                "function": {
                    "name": tool_name(item.service, item.rpc),
                    "description": tool_description(entry, item.description),
                    "parameters": openai_parameters(entry.get("parameters")),
                },
            }
        )

    logging.info(
        "Loaded %s tools for profile allowlist size=%s",
        len(openai_tools),
        len(allowlist),
    )
    return openai_tools, allowlist


def _find_rpc_entrypoint(services, service_name, rpc_name):
    instances = services.get(service_name)
    if not instances:
        return None
    for data in instances.values():
        status = data.get("status")
        if status not in ("active", "degraded"):
            continue
        metadata = data.get("metadata") or {}
        for entry in metadata.get("entrypoints") or []:
            if entry.get("type") == "rpc" and entry.get("name") == rpc_name:
                return entry
    return None
