import logging

import litellm

from kontiki_ai.models import RunFailed

_TIMEOUT_ERRORS = frozenset(
    {"Timeout", "APITimeoutError", "ReadTimeout", "ConnectTimeout"}
)


async def chat_completions(profile, body, timeout):
    kwargs = {
        "model": body["model"],
        "messages": body["messages"],
        "timeout": timeout,
        "num_retries": 0,
    }
    if body.get("tools"):
        kwargs["tools"] = body["tools"]
    if body.get("response_format") is not None:
        kwargs["response_format"] = body["response_format"]

    if profile.base_url:
        kwargs["api_base"] = profile.base_url.rstrip("/")
        kwargs["custom_llm_provider"] = "openai"
        kwargs["api_key"] = profile.api_key if profile.api_key is not None else "nokey"
    elif profile.api_key is not None:
        kwargs["api_key"] = profile.api_key

    logging.info(
        "LLM request model=%s api_base=%s",
        kwargs["model"],
        kwargs.get("api_base"),
    )
    try:
        response = await litellm.acompletion(**kwargs)
    except TimeoutError:
        raise
    except Exception as exc:
        if type(exc).__name__ in _TIMEOUT_ERRORS:
            raise TimeoutError() from exc
        raise RunFailed("RUN_FAILED", _error_message(exc)) from exc
    return _as_dict(response)


def assistant_message(completion):
    choices = completion.get("choices") or []
    if not choices:
        raise RunFailed("RUN_FAILED", "LLM response has no choices")
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise RunFailed("RUN_FAILED", "LLM response has no message")
    return _normalize_assistant_message(message)


def _normalize_assistant_message(message):
    normalized = {
        "role": message.get("role") or "assistant",
        "content": message.get("content"),
    }
    tool_calls = message.get("tool_calls") or []
    if not tool_calls:
        return normalized
    normalized["tool_calls"] = [
        {
            "id": call.get("id"),
            "type": call.get("type") or "function",
            "function": {
                "name": (call.get("function") or {}).get("name"),
                "arguments": (call.get("function") or {}).get("arguments"),
            },
        }
        for call in tool_calls
    ]
    return normalized


def _as_dict(response):
    if isinstance(response, dict):
        return response
    return response.model_dump()


def _error_message(exc):
    message = str(exc)
    if not message:
        return type(exc).__name__
    if "upstream failed" in message:
        return "upstream failed"
    return message
