import json
import logging
from datetime import datetime, timezone

import aiohttp
import litellm

from kontiki_ai.models import RunFailed

# --------------------------------------------------------
# Model access for one AI run.
#
# LLMInterface.request sends the dialogue and returns a ChatReply:
# the assistant message, the tokens reported in the body, and the quotas
# read from the response headers. profile.base_url selects the backend:
# - set  → HTTP POST to an OpenAI-compatible endpoint (Ollama, local proxy…)
# - null → LiteLLM, which routes cloud providers by model id (gpt-4o, …)
# --------------------------------------------------------


class ChatReply:
    def __init__(self, assistant_message, tokens, quotas):
        self.assistant_message = assistant_message
        self.tokens = tokens
        self.quotas = quotas


class LLMInterface:
    async def request(self, profile, messages, tools, response_schema, timeout):
        # Send one turn and return the assistant reply with what it reported.
        body = self._request_body(profile, messages, tools, response_schema)
        if profile.base_url:
            response, headers = await self._http_request(profile, body, timeout)
        else:
            response, headers = await self._litellm_request(profile, body, timeout)
        tokens = self._tokens(response)
        quotas = self._quotas(headers)
        try:
            assistant_message = self._read_assistant_message(response)
        except RunFailed as exc:
            raise RunFailed(exc.code, exc.message, quotas, tokens) from exc
        return ChatReply(assistant_message, tokens, quotas)

    def _request_body(self, profile, messages, tools, response_schema):
        body = {
            "model": profile.model,
            "messages": messages,
        }
        if tools:
            body["tools"] = tools
        if response_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "result",
                    "strict": True,
                    "schema": response_schema,
                },
            }
        return body

    async def _http_request(self, profile, body, timeout):
        # POST /chat/completions to profile.base_url.
        api_base = profile.base_url.rstrip("/")
        url = "{}/chat/completions".format(api_base)
        headers = {
            "Authorization": "Bearer {}".format(
                profile.api_key if profile.api_key is not None else "nokey"
            ),
            "Content-Type": "application/json",
        }
        logging.info("LLM request model=%s api_base=%s", body["model"], api_base)
        try:
            timeout_cfg = aiohttp.ClientTimeout(total=timeout)
            async with aiohttp.ClientSession(timeout=timeout_cfg) as session:
                async with session.post(url, json=body, headers=headers) as resp:
                    response_headers = self._header_map(resp.headers)
                    quotas = self._quotas(response_headers)
                    raw = await resp.text()
                    if not raw.strip():
                        raise RunFailed(
                            "LLM_EMPTY_RESPONSE",
                            "Empty LLM response (HTTP {})".format(resp.status),
                            quotas,
                        )
                    try:
                        data = json.loads(raw)
                    except json.JSONDecodeError as exc:
                        raise RunFailed(
                            "LLM_INVALID_RESPONSE",
                            "Non-JSON LLM response (HTTP {})".format(resp.status),
                            quotas,
                        ) from exc
                    if resp.status >= 400:
                        raise RunFailed(
                            "LLM_HTTP_ERROR",
                            "HTTP {}: {}".format(
                                resp.status, self._failure_message(data)
                            ),
                            quotas,
                        )
        except TimeoutError:
            raise
        except RunFailed:
            raise
        except Exception as exc:
            self._raise_transport_error(exc)
        return data, response_headers

    async def _litellm_request(self, profile, body, timeout):
        # Call LiteLLM acompletion.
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
            self._raise_transport_error(exc)
        headers = self._litellm_headers(response)
        return self._response_dict(response), headers

    def _raise_transport_error(self, exc):
        if type(exc).__name__ in _TIMEOUT_NAMES:
            raise TimeoutError() from exc
        raise RunFailed("RUN_FAILED", self._failure_message(exc)) from exc

    def _read_assistant_message(self, response):
        # First assistant message, as role / content / tool_calls.
        choices = response.get("choices") or []
        if not choices:
            raise RunFailed("RUN_FAILED", "LLM response has no choices")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise RunFailed("RUN_FAILED", "LLM response has no message")
        normalized = {
            "role": message.get("role") or "assistant",
            "content": self._text_content(message.get("content")),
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

    def _text_content(self, content):
        # String or None unchanged. Text blocks are joined. Thinking is dropped.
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

    def _tokens(self, response):
        # OpenAI-shaped usage. A missing key stays None. A reported zero stays zero.
        usage = response.get("usage") if isinstance(response, dict) else None
        if not isinstance(usage, dict):
            return {key: None for key in _TOKEN_KEYS}
        details = usage.get("prompt_tokens_details")
        cached = None
        if isinstance(details, dict) and "cached_tokens" in details:
            cached = self._integer(details.get("cached_tokens"))
        return {
            "input": self._usage_int(usage, "prompt_tokens"),
            "output": self._usage_int(usage, "completion_tokens"),
            "total": self._usage_int(usage, "total_tokens"),
            "cached": cached,
        }

    def _quotas(self, headers):
        # Recognized rate-limit headers. An empty list means nothing was read.
        observed_at = datetime.now(timezone.utc).isoformat()
        buckets = {}
        order = []
        for key, value in headers.items():
            parsed = self._quota_header(str(key).lower())
            if parsed is None:
                continue
            metric, window, field = parsed
            slot = (metric, window)
            if slot not in buckets:
                buckets[slot] = {
                    "metric": metric,
                    "window": window,
                    "limit": None,
                    "remaining": None,
                    "reset_at": None,
                    "observed_at": observed_at,
                }
                order.append(slot)
            if field == "reset":
                buckets[slot]["reset_at"] = self._reset_at(value)
            else:
                buckets[slot][field] = self._integer(value)
        return [buckets[slot] for slot in order]

    def _failure_message(self, exc):
        # Short stable text for RunFailed, from an error body or an exception.
        if isinstance(exc, dict):
            error = exc.get("error")
            if isinstance(error, dict) and error.get("message"):
                return self._failure_message(error["message"])
            if isinstance(error, str) and error:
                return self._failure_message(error)
            return "upstream failed"
        message = str(exc)
        if not message:
            if isinstance(exc, str):
                return "upstream failed"
            return type(exc).__name__
        if "upstream failed" in message:
            return "upstream failed"
        return message

    def _header_map(self, headers):
        return {str(key).lower(): value for key, value in headers.items()}

    def _litellm_headers(self, response):
        raw = response._response_headers
        if not raw:
            raw = response._hidden_params.get("additional_headers") or {}
        return self._header_map(raw)

    def _response_dict(self, response):
        if isinstance(response, dict):
            return response
        return response.model_dump()

    def _usage_int(self, usage, key):
        if key not in usage:
            return None
        return self._integer(usage.get(key))

    def _integer(self, value):
        if isinstance(value, bool) or (isinstance(value, str) and not value.strip()):
            return None
        if isinstance(value, int):
            return value
        text = str(value).strip()
        digits = text[1:] if text.startswith("-") else text
        if not digits.isdigit():
            return None
        return int(text)

    def _reset_at(self, value):
        text = str(value).strip()
        try:
            datetime.fromisoformat(text)
        except ValueError:
            return None
        return text

    def _quota_header(self, name):
        if name.startswith("anthropic-ratelimit-"):
            rest = name[len("anthropic-ratelimit-") :]
            for suffix, field in _ANTHROPIC_FIELDS:
                if not rest.endswith(suffix):
                    continue
                metric, _window = self._split_metric(rest[: -len(suffix)])
                if metric is None:
                    return None
                return metric, None, field
            return None
        for prefix, field in _HEADER_FIELDS:
            if not name.startswith(prefix):
                continue
            metric, window = self._split_metric(name[len(prefix) :])
            if metric is None:
                return None
            return metric, window, field
        return None

    def _split_metric(self, rest):
        for prefix, metric in _METRICS:
            if rest == prefix:
                return metric, None
            head = prefix + "-"
            if rest.startswith(head) and rest[len(head) :]:
                return metric, rest[len(head) :]
        return None, None


# -----
# Internal
# -----


_TIMEOUT_NAMES = frozenset(
    {"Timeout", "APITimeoutError", "ReadTimeout", "ConnectTimeout"}
)

_TOKEN_KEYS = ("input", "output", "total", "cached")

_METRICS = (
    ("input-tokens", "input_tokens"),
    ("output-tokens", "output_tokens"),
    ("requests", "requests"),
    ("tokens", "tokens"),
    ("req", "requests"),
)

_HEADER_FIELDS = (
    ("x-ratelimit-limit-", "limit"),
    ("x-ratelimit-remaining-", "remaining"),
    ("x-ratelimit-reset-", "reset"),
)

_ANTHROPIC_FIELDS = (
    ("-limit", "limit"),
    ("-remaining", "remaining"),
    ("-reset", "reset"),
)
