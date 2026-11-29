import shutil
import subprocess
import tempfile
import time

from helpers import LOG_DIR, close_log_handle, safe_unlink
from kontiki.testing import MockServiceManager, MockServiceRunner
from mocks import (
    AI_EVENT_CATCHER_NAME,
    INVENTORY_NAME,
    LLM_HTTP_MOCK_NAME,
    LLM_HTTP_MOCK_PORT,
    ORDERS_NAME,
    SERVICE_REGISTRY_NAME,
    AiRunEventCatcher,
    InventoryMock,
    LlmHttpApi,
    OrdersMock,
    ServiceRegistryMock,
)
from tag_responses import fixture_for_tag


def before_all(context):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    context.manager = MockServiceManager(log_file=str(LOG_DIR / "mock_services.log"))
    amqp = {"url": "amqp://guest:guest@localhost/"}
    llm_config = {
        "kontiki": {
            "amqp": amqp,
            "http": {"address": "127.0.0.1", "port": LLM_HTTP_MOCK_PORT},
            "registration": {"disable": True},
        }
    }
    bus_config = {
        "kontiki": {
            "amqp": amqp,
            "registration": {"disable": True},
        }
    }
    context.manager.add(LlmHttpApi, llm_config)
    context.manager.add(AiRunEventCatcher, bus_config)
    context.manager.add(ServiceRegistryMock, bus_config)
    context.manager.add(InventoryMock, bus_config)
    context.manager.add(OrdersMock, bus_config)
    context.runner = MockServiceRunner(context.manager)
    context.runner.start()
    if not context.runner.ready_event.wait(timeout=15):
        raise RuntimeError("MockServiceRunner failed to start")
    context.expected_http_steps = []


def before_tag(context, tag):
    fixture = fixture_for_tag(tag)
    if not fixture:
        return
    for response in fixture.get("http") or []:
        item = dict(response)
        context.manager.add_http_response(LLM_HTTP_MOCK_NAME, item)
        context.expected_http_steps.append(item)
    for service, value in fixture.get("rpc") or []:
        context.manager.add_remote_return_value(service, value)


def before_scenario(context, scenario):
    _ = scenario
    context.manager.get_service(SERVICE_REGISTRY_NAME).catalog_store.data = {}
    context.current_dir = tempfile.mkdtemp(prefix="kontiki-ai-")
    context.service_process = None
    context.service_config_path = None
    context.service_log_handle = None
    context.service_log_path = None
    context.service_config = None
    context.asserted_http_requests = 0
    context.asserted_remote_calls = {
        INVENTORY_NAME: 0,
        ORDERS_NAME: 0,
    }


def after_scenario(context, scenario):
    _ = scenario
    if context.service_process is not None:
        context.service_process.terminate()
        try:
            context.service_process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            context.service_process.kill()
            context.service_process.wait(timeout=5)
        context.service_process = None
    close_log_handle(context.service_log_handle)
    context.service_log_handle = None
    safe_unlink(context.service_config_path)
    context.service_config_path = None
    context.service_config = None
    context.manager.clean_http_requests(LLM_HTTP_MOCK_NAME)
    context.manager.clean_events(AI_EVENT_CATCHER_NAME)
    context.manager.clean_remote_calls(INVENTORY_NAME)
    context.manager.clean_remote_calls(ORDERS_NAME)
    context.expected_http_steps = []
    if context.current_dir is not None:
        shutil.rmtree(context.current_dir, ignore_errors=True)
        context.current_dir = None
    # Let in-flight unreachable/HTTP from a killed process finish before
    # the next scenario.
    time.sleep(2)


def after_all(context):
    context.runner.stop()
