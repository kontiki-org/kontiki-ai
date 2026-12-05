from kontiki.registry.client.proxy import ServiceRegistryProxy


class RegistryInterface:
    def __init__(self, messenger):
        self._proxy = ServiceRegistryProxy(messenger)

    async def find_rpc(self, names):
        services = await self._proxy.get_services()

        def match(service_name, rpc_name):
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

        return {
            (service_name, rpc_name): match(service_name, rpc_name)
            for service_name, rpc_name in names
        }
