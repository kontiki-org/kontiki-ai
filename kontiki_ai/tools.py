from kontiki_ai.models import RunFailed

# --------------------------------------------------------
# Tools resolved from the Registry for one profile.
# --------------------------------------------------------


class Tool:
    def __init__(self, service, rpc, entry, description_override):
        self.service = service
        self.rpc = rpc
        self.name = f"{service}.{rpc}"
        self.description = self._description(entry, description_override)
        self.parameters = self._parameters(entry.get("parameters"))

    def _description(self, entry, override):
        if override is not None:
            return override
        description = entry.get("description")
        if description:
            return description
        return self.name

    @staticmethod
    def _parameters(parameters):
        properties = {}
        required = []
        for parameter in parameters or []:
            name = parameter["name"]
            properties[name] = parameter["schema"]
            if parameter.get("required", False):
                required.append(name)
        schema = {
            "type": "object",
            "properties": properties,
        }
        if required:
            schema["required"] = required
        return schema

    def openai_tool(self):
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def validate(self, kwargs):
        required = self.parameters.get("required") or []
        for name in required:
            if name not in kwargs:
                raise RunFailed(
                    "INVALID_ARGUMENT", f"Missing required argument: {name}"
                )
        properties = self.parameters.get("properties") or {}
        for name in kwargs:
            if name not in properties:
                raise RunFailed("INVALID_ARGUMENT", f"Unknown argument: {name}")
