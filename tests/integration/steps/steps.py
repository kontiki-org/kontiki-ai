import json
import time

import yaml
from behave import given, then, when
from helpers import LOG_DIR, logging_file_paths, start_kontiki_ai, wait_service_ready
from mocks import (
    AI_EVENT_CATCHER_NAME,
    INVENTORY_NAME,
    LLM_HTTP_MOCK_NAME,
    ORDERS_NAME,
    SERVICE_REGISTRY_NAME,
)

from kontiki_ai import SERVICE_NAME


def _values_match(expected, actual):
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key, expected_value in expected.items():
            if key not in actual:
                return False
            if expected_value is None:
                if actual[key] is not None:
                    return False
                continue
            if not _values_match(expected_value, actual[key]):
                return False
        return True
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return False
        for expected_item, actual_item in zip(expected, actual):
            if not _values_match(expected_item, actual_item):
                return False
        return True
    return expected == actual


def _http_requests(context):
    return context.manager.get_http_requests(LLM_HTTP_MOCK_NAME) or []


def _normalize_url(url):
    return str(url).rstrip("/")


def _build_registry_catalog(contracts):
    catalog = {}
    for entry in contracts:
        service = entry["service"]
        rpc_name = entry["rpc"]
        instances = catalog.setdefault(service, {})
        if not instances:
            instances["mock-1"] = {
                "status": "active",
                "metadata": {"entrypoints": []},
            }
        metadata = instances["mock-1"]["metadata"]
        item = {
            "type": "rpc",
            "name": rpc_name,
            "handler": rpc_name,
        }
        if entry.get("description") is not None:
            item["description"] = entry["description"]
        if entry.get("parameters") is not None:
            item["parameters"] = entry["parameters"]
        metadata["entrypoints"].append(item)
    return catalog


@given("the following mesh RPC contracts are available")
def step_mesh_contracts(context):
    contracts = json.loads(context.text.strip())
    context.manager.get_service(
        SERVICE_REGISTRY_NAME
    ).catalog_store.data = _build_registry_catalog(contracts)


@given("the kontiki-ai service is running with the following configuration")
def step_service_running(context):
    config = yaml.safe_load(context.text.strip()) or {}
    context.service_config = config
    log_path = LOG_DIR / "kontiki-ai-{}.log".format(int(time.time() * 1000))
    proc, config_path, log_handle = start_kontiki_ai(config, log_path)
    context.service_process = proc
    context.service_config_path = config_path
    context.service_log_handle = log_handle
    context.service_log_path = str(log_path)
    wait_service_ready(
        proc,
        log_path,
        timeout=30,
        extra_log_paths=logging_file_paths(config),
    )


@when(
    "I open a session to the service and publish the {event_type} event "
    "with the following payload"
)
def step_publish_on_session(context, event_type):
    payload = json.loads(context.text.strip()) if context.text else {}
    context.runner.call(
        AI_EVENT_CATCHER_NAME,
        "publish_on_session",
        event_type=event_type,
        payload=payload,
    )


@when(
    "the external HTTP API returns status {status:d} for {method} {url} "
    "with the following response"
)
def step_external_returns(context, status, method, url):
    _ = method
    _ = url
    _ = context.text
    assert context.expected_http_steps, "No planned HTTP response left."
    planned = context.expected_http_steps.pop(0)
    assert planned.get("kind", "status") == "status", planned
    assert int(planned["status"]) == int(status), planned


@when("the external HTTP API exceeds the run time budget for {method} {url}")
def step_external_exceeds_budget(context, method, url):
    _ = method
    _ = url
    assert context.expected_http_steps, "No planned HTTP response left."
    planned = context.expected_http_steps.pop(0)
    assert planned.get("kind") == "unreachable", planned


@when("the {service} service returns the following result for {rpc}")
def step_service_returns(context, service, rpc):
    _ = service
    _ = rpc
    _ = context.text
    # Return values are preloaded by scenario tags (before_tag).


@when("the {service} service returns the following client error for {rpc}")
def step_service_client_error(context, service, rpc):
    _ = service
    _ = rpc
    _ = context.text
    # RpcClientError is preloaded by scenario tags (before_tag).


@when("the {service} service returns the following server error for {rpc}")
def step_service_server_error(context, service, rpc):
    _ = service
    _ = rpc
    _ = context.text
    # RpcServerError is preloaded by scenario tags (before_tag).


@then("the service sends a {method} request to {url} with the following request")
def step_service_sends_request(context, method, url):
    expected_url = _normalize_url(url)
    expected_body = json.loads(context.text.strip()) if context.text else {}
    deadline = time.time() + 15
    while time.time() < deadline:
        requests = _http_requests(context)
        for index in range(context.asserted_http_requests, len(requests)):
            actual = requests[index]
            if actual["method"].upper() != method.upper():
                continue
            if _normalize_url(actual["url"]) != expected_url:
                continue
            if not _values_match(expected_body, actual["body"]):
                continue
            context.asserted_http_requests = index + 1
            return
        time.sleep(0.1)
    raise AssertionError(
        "No matching HTTP request for {} {}. asserted={} requests={}".format(
            method,
            expected_url,
            context.asserted_http_requests,
            _http_requests(context),
        )
    )


@then("the service calls the {rpc} method on {service} with the following parameters")
def step_service_calls_rpc(context, rpc, service):
    expected = json.loads(context.text.strip()) if context.text else {}
    deadline = time.time() + 15
    while time.time() < deadline:
        calls = context.manager.get_remote_calls(service) or []
        index = context.asserted_remote_calls.get(service, 0)
        if len(calls) > index:
            args, kwargs = calls[index]
            actual = dict(kwargs)
            if args and isinstance(args[0], dict) and not actual:
                actual = args[0]
            assert _values_match(
                expected, actual
            ), "RPC args mismatch for {}.{}.\nExpected: {}\nActual: {}".format(
                service, rpc, expected, actual
            )
            context.asserted_remote_calls[service] = index + 1
            return
        time.sleep(0.1)
    raise AssertionError(
        "No RPC call for {}.{} within timeout. calls={}".format(
            service, rpc, context.manager.get_remote_calls(service)
        )
    )


@when("I call the consumption RPC")
def step_call_consumption(context):
    context.rpc_response = context.runner.call(SERVICE_NAME, "consumption")


@then("the RPC response is")
def step_rpc_response(context):
    expected = json.loads(context.text.strip()) if context.text else {}
    actual = context.rpc_response
    assert _values_match(
        expected, actual
    ), "RPC response mismatch.\nExpected: {}\nActual: {}".format(expected, actual)


@then("the service does not call any RPC")
def step_no_rpc(context):
    time.sleep(0.3)
    for service in (INVENTORY_NAME, ORDERS_NAME):
        calls = context.manager.get_remote_calls(service) or []
        index = context.asserted_remote_calls.get(service, 0)
        leftover = calls[index:]
        assert not leftover, "Unexpected RPC calls on {}: {}".format(service, leftover)


@then(
    "the service publishes the {event_type} event on the session "
    "with the following payload"
)
def step_publishes_event(context, event_type):
    expected = json.loads(context.text.strip()) if context.text else {}
    deadline = time.time() + 20
    last = []
    while time.time() < deadline:
        last = (
            context.manager.get_events(
                AI_EVENT_CATCHER_NAME, wait_for_events=0, timeout=0.2
            )
            or []
        )
        for event in last:
            if event.get("event_type") != event_type:
                continue
            payload = event.get("payload") or {}
            if _values_match(expected, payload):
                return
        time.sleep(0.1)
    raise AssertionError(
        "Event {} with payload {} not found. seen={}".format(event_type, expected, last)
    )
