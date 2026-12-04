import asyncio
import json
import logging
import time

import jsonschema
from kontiki.delegate import ServiceDelegate
from kontiki.messaging import RpcClientError

from kontiki_ai.llm import assistant_message, chat_completions
from kontiki_ai.models import AiRunCompleted, AiRunFailed, RunFailed
from kontiki_ai.tools import (
    load_profile_tools,
    parse_tool_name,
    validate_tool_arguments,
)

_LOG_PREVIEW_MAX = 400


class Delegate(ServiceDelegate):
    async def run(self, request, messenger):
        # Drive one AI run end-to-end: profile → agent loop → terminal event.
        # The terminal goes back to the instance that opened the session.
        session = messenger.get_session()
        ref = request.ref
        profile = None
        try:
            profile = self._resolve_profile(request.profile)
            tools, allowlist, argument_schemas = await load_profile_tools(
                messenger, profile
            )
            result = await asyncio.wait_for(
                self._agent_loop(
                    request, profile, tools, allowlist, argument_schemas, messenger
                ),
                timeout=profile.max_run_seconds,
            )
            await self._publish_completed(session, ref, result)
        except asyncio.TimeoutError:
            seconds = profile.max_run_seconds if profile is not None else 0
            await self._publish_failed(
                session,
                ref,
                "MAX_RUN_SECONDS",
                f"Run time limit exceeded: {seconds}s",
            )
        except RunFailed as exc:
            await self._publish_failed(session, ref, exc.code, exc.message)
        except Exception as exc:
            # Unexpected failures still emit ai.run.failed, then re-raise for ops.
            await self._publish_failed(session, ref, "RUN_FAILED", str(exc))
            raise

    def _resolve_profile(self, profile_name):
        ai = self.container.settings.app.ai
        name = profile_name or ai.default_profile
        profile = ai.profiles.get(name)
        if profile is None:
            raise RunFailed("PROFILE_UNKNOWN", f"Unknown profile: {name}")
        return profile

    async def _agent_loop(
        self, request, profile, tools, allowlist, argument_schemas, messenger
    ):
        # LLM turns until a final answer (no tool_calls) or a hard limit trips.
        logging.info(
            "AI prompt received instructions=%s input=%s",
            _log_preview_text(request.instructions or ""),
            _log_preview_json(request.input),
        )
        messages = [
            {
                "role": "system",
                "content": request.instructions or "",
            },
            {
                "role": "user",
                "content": json.dumps(request.input),
            },
        ]
        tool_calls_used = 0
        deadline = time.monotonic() + profile.max_run_seconds

        while True:
            body = {
                "model": profile.model,
                "messages": messages,
            }
            if tools:
                body["tools"] = tools
            if request.response_schema is not None:
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "result",
                        "strict": True,
                        "schema": request.response_schema,
                    },
                }

            # Cap each completion by the run's remaining wall-clock budget.
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise asyncio.TimeoutError()
            completion = await chat_completions(profile, body, timeout=remaining)
            message = assistant_message(completion)
            self._log_assistant_message(message)
            tool_calls = message.get("tool_calls") or []
            if not tool_calls:
                return self._final_result(
                    message.get("content"), request.response_schema
                )

            messages.append(message)
            for call in tool_calls:
                if tool_calls_used >= profile.max_tool_calls:
                    raise RunFailed(
                        "MAX_TOOL_CALLS",
                        f"Tool call limit exceeded: {profile.max_tool_calls}",
                    )
                content, counted = await self._execute_tool_call(
                    call, allowlist, argument_schemas, messenger
                )
                if counted:
                    tool_calls_used += 1
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": content,
                    }
                )

    async def _execute_tool_call(self, call, allowlist, argument_schemas, messenger):
        # Returns (tool message content, whether this call counts toward the budget).
        function = call.get("function") or {}
        name = function.get("name")
        try:
            service, rpc = parse_tool_name(name)
            if (service, rpc) not in allowlist:
                raise RunFailed("TOOL_NOT_ALLOWED", f"Tool not allowed: {name}")
            arguments = function.get("arguments") or "{}"
            if isinstance(arguments, str):
                kwargs = json.loads(arguments)
            else:
                kwargs = arguments
            if not isinstance(kwargs, dict):
                raise RunFailed("RUN_FAILED", f"Invalid tool arguments for {name}")
            validate_tool_arguments(argument_schemas[(service, rpc)], kwargs)
            logging.info("Tool call allowed service=%s rpc=%s", service, rpc)
            result = await messenger.call(service, rpc, **kwargs)
            return json.dumps(result), True
        except RunFailed as exc:
            if exc.code == "TOOL_NOT_ALLOWED":
                # Refuse quietly to the model; do not spend a tool-call slot.
                logging.warning("Tool call refused name=%s", name)
                return (
                    json.dumps(
                        {
                            "error": "TOOL_NOT_ALLOWED",
                            "message": exc.message,
                        }
                    ),
                    False,
                )
            if exc.code == "INVALID_ARGUMENT":
                logging.warning(
                    "Tool call rejected invalid arguments name=%s message=%s",
                    name,
                    exc.message,
                )
                return (
                    json.dumps(
                        {
                            "error": "INVALID_ARGUMENT",
                            "message": exc.message,
                        }
                    ),
                    True,
                )
            raise
        except RpcClientError as exc:
            # Peer RPC errors are fed back as tool output and still count.
            logging.warning("Tool call client error name=%s code=%s", name, exc.code)
            return (
                json.dumps({"error": exc.code, "message": exc.message}),
                True,
            )

    def _final_result(self, content, response_schema):
        # When a schema is set, parse and validate before treating the run as done.
        if response_schema is None:
            return content
        try:
            data = json.loads(content)
            jsonschema.validate(data, response_schema)
        except (
            TypeError,
            ValueError,
            json.JSONDecodeError,
            jsonschema.ValidationError,
        ) as exc:
            raise RunFailed(
                "RESPONSE_SCHEMA_INVALID",
                "Model output does not match response_schema",
            ) from exc
        return data

    async def _publish_completed(self, session, ref, result):
        payload = AiRunCompleted(ref=ref, result=result)
        body = payload.model_dump(exclude_none=True)
        logging.info("AI run completed ref=%s", ref)
        await session.publish("ai.run.completed", body)

    async def _publish_failed(self, session, ref, code, message):
        payload = AiRunFailed(ref=ref, code=code, message=message)
        body = payload.model_dump(exclude_none=True)
        logging.warning("AI run failed ref=%s code=%s message=%s", ref, code, message)
        await session.publish("ai.run.failed", body)

    def _log_assistant_message(self, message):
        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            logging.info(
                "Assistant message content=%s",
                _log_preview_text(message.get("content")),
            )
            return
        call_summaries = []
        for call in tool_calls:
            function = call.get("function") or {}
            call_summaries.append(
                {
                    "name": function.get("name"),
                    "arguments": _log_preview_text(function.get("arguments")),
                }
            )
        logging.info(
            "Assistant message tool_calls=%s content=%s",
            _log_preview_json(call_summaries),
            _log_preview_text(message.get("content")),
        )


def _log_preview_text(value):
    text = "" if value is None else str(value)
    if len(text) <= _LOG_PREVIEW_MAX:
        return text
    return "{}...(+{} chars)".format(
        text[:_LOG_PREVIEW_MAX], len(text) - _LOG_PREVIEW_MAX
    )


def _log_preview_json(value):
    raw = json.dumps(value, ensure_ascii=False)
    return _log_preview_text(raw)
