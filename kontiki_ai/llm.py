import logging

import aiohttp
import litellm

from kontiki_ai.models import RunFailed

# --------------------------------------------------------
# LLM chat completions for AI agent runs.
# --------------------------------------------------------


async def chat_completions(profile, body, timeout):
    if profile.base_url:
        return await _openai_compatible_chat(profile, body, timeout)
    return await _litellm_chat(profile, body, timeout)


def assistant_message(completion):
    choices = completion.get("choices") or []
    if not choices:
        raise RunFailed("RUN_FAILED", "LLM response has no choices")
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise RunFailed("RUN_FAILED", "LLM response has no message")
    return _normalize_assistant_message(message)


# --------------------------------------------------------
# Internal
# --------------------------------------------------------


_TIMEOUT_ERRORS = frozenset(
    {"Timeout", "APITimeoutError", "ReadTimeout", "ConnectTimeout"}
)


async def _openai_compatible_chat(profile, body, timeout):
    api_base = profile.base_url.rstrip("/")
    url = "{}/chat/completions".format(api_base)
    headers = {
        "Authorization": "Bearer {}".format(
            profile.api_key if profile.api_key is not None else "nokey"
        ),
        "Content-Type": "application/json",
    }
    payload = {
        "model": body["model"],
        "messages": body["messages"],
    }
    if body.get("tools"):
        payload["tools"] = body["tools"]
    if body.get("response_format") is not None:
        payload["response_format"] = body["response_format"]

    logging.info("LLM request model=%s api_base=%s", payload["model"], api_base)
    try:
        timeout_cfg = aiohttp.ClientTimeout(total=timeout)
        async with aiohttp.ClientSession(timeout=timeout_cfg) as session:
            async with session.post(url, json=payload, headers=headers) as resp:
                data = await resp.json(content_type=None)
                if resp.status >= 400:
                    raise RunFailed("RUN_FAILED", _upstream_error_message(data))
    except TimeoutError:
        raise
    except RunFailed:
        raise
    except Exception as exc:
        if type(exc).__name__ in _TIMEOUT_ERRORS:
            raise TimeoutError() from exc
        raise RunFailed("RUN_FAILED", _error_message(exc)) from exc
    _flatten_choice_contents(data)
    return data


async def _litellm_chat(profile, body, timeout):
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
    if profile.api_key is not None:
        kwargs["api_key"] = profile.api_key

    logging.info("LLM request model=%s api_base=%s", kwargs["model"], None)
    try:
        response = await litellm.acompletion(**kwargs)
    except TimeoutError:
        raise
    except Exception as exc:
        if type(exc).__name__ in _TIMEOUT_ERRORS:
            raise TimeoutError() from exc
        raise RunFailed("RUN_FAILED", _error_message(exc)) from exc
    data = _as_dict(response)
    _flatten_choice_contents(data)
    return data


def _flatten_choice_contents(completion):
    for choice in completion.get("choices") or []:
        message = choice.get("message")
        if not isinstance(message, dict):
            continue
        if "content" in message:
            message["content"] = _normalize_content(message.get("content"))


def _normalize_assistant_message(message):
    normalized = {
        "role": message.get("role") or "assistant",
        "content": _normalize_content(message.get("content")),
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


def _normalize_content(content):
    if content is None or isinstance(content, str):
        return content
    if not isinstance(content, list):
        return content
    parts = []
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "thinking":
            continue
        text = block.get("text")
        if text is None:
            continue
        parts.append(str(text))
    return "".join(parts)


def _as_dict(response):
    if isinstance(response, dict):
        return response
    return response.model_dump()


def _upstream_error_message(data):
    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict) and error.get("message"):
            return _error_message(error["message"])
        if isinstance(error, str) and error:
            return _error_message(error)
    return "upstream failed"


def _error_message(exc):
    message = str(exc)
    if not message:
        return type(exc).__name__ if not isinstance(exc, str) else "upstream failed"
    if "upstream failed" in message:
        return "upstream failed"
    return message
