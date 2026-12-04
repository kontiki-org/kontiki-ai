import asyncio

from aiohttp import web
from kontiki.delegate import ServiceDelegate
from kontiki.messaging import Messenger, on_event, rpc, rpc_error
from kontiki.testing import MockService
from kontiki.testing.delegates.event_manager import EventManager
from kontiki.testing.delegates.http_manager import HttpManager
from kontiki.testing.delegates.rpc_manager import RpcManager
from kontiki.web import http

from kontiki_ai import SERVICE_NAME

LLM_HTTP_MOCK_NAME = "llm-http-api"
LLM_HTTP_MOCK_PORT = 11434
AI_EVENT_CATCHER_NAME = "ai-run-event-catcher"
SERVICE_REGISTRY_NAME = "ServiceRegistry"
INVENTORY_NAME = "inventory"
ORDERS_NAME = "orders"


class LlmHttpApi(MockService):
    name = LLM_HTTP_MOCK_NAME
    http_manager = HttpManager()

    @http("/v1/chat/completions", "POST")
    async def chat_completions(self, request):
        try:
            body = await request.json()
        except Exception:
            raw = await request.read()
            body = raw.decode("utf-8") if raw else None
        self.http_manager.store_request(
            {
                "method": request.method,
                "url": str(request.url).rstrip("/"),
                "path": request.path,
                "headers": {k: v for k, v in request.headers.items()},
                "body": body,
            }
        )
        response = self.http_manager.get_response()
        kind = response.get("kind", "status")
        if kind == "unreachable":
            await asyncio.sleep(float(response.get("sleep_seconds", 3)))
            return web.Response(status=204)
        status = int(response["status"])
        resp_headers = dict(response.get("headers") or {})
        body = response.get("body")
        if body is None:
            return web.Response(status=status, headers=resp_headers)
        if type(body) in (dict, list):
            resp_headers = {
                key: value
                for key, value in resp_headers.items()
                if key.lower() != "content-type"
            }
            return web.json_response(body, status=status, headers=resp_headers)
        return web.Response(text=str(body), status=status, headers=resp_headers)


class AiRunEventCatcher(MockService):
    name = AI_EVENT_CATCHER_NAME
    event_manager = EventManager()
    messenger = Messenger()

    @rpc
    async def publish_on_session(self, event_type, payload):
        session = await self.messenger.open_session(SERVICE_NAME)
        await session.publish(event_type, payload)

    @on_event("ai.run.completed", in_session=True)
    async def on_completed(self, payload):
        self.event_manager.store_event(
            {"event_type": "ai.run.completed", "payload": payload}
        )

    @on_event("ai.run.failed", in_session=True)
    async def on_failed(self, payload):
        self.event_manager.store_event(
            {"event_type": "ai.run.failed", "payload": payload}
        )


class CatalogStore(ServiceDelegate):
    def __init__(self):
        super().__init__()
        self.data = {}


class ServiceRegistryMock(MockService):
    name = SERVICE_REGISTRY_NAME
    catalog_store = CatalogStore()

    @rpc
    async def get_services(self, status=None):
        _ = status
        return self.catalog_store.data


def _rpc_result(manager):
    value = manager.get_return_value()
    if isinstance(value, BaseException):
        raise value
    if isinstance(value, dict) and value.get("__rpc_client_error__"):
        return rpc_error(value["code"], value["message"])
    return value


class InventoryMock(MockService):
    name = INVENTORY_NAME
    remote_call_manager = RpcManager()

    @rpc
    async def get_stock(self, sku: str):
        """Return stock quantity for a SKU"""
        self.remote_call_manager.store_call_args(sku=sku)
        return _rpc_result(self.remote_call_manager)


class OrdersMock(MockService):
    name = ORDERS_NAME
    remote_call_manager = RpcManager()

    @rpc
    async def get_order(self, order_id: str):
        """Return an order by id"""
        self.remote_call_manager.store_call_args(order_id=order_id)
        return _rpc_result(self.remote_call_manager)

    @rpc
    async def cancel(self, order_id: str):
        self.remote_call_manager.store_call_args(order_id=order_id)
        return _rpc_result(self.remote_call_manager)
