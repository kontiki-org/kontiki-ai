import asyncio
import json
import logging
import time

import jsonschema
from kontiki.delegate import ServiceDelegate
from kontiki.messaging import RpcClientError

from kontiki_ai.llm import assistant_message, chat_completions
from kontiki_ai.models import AiRunCompleted, AiRunFailed, RunFailed
from kontiki_ai.registry import RegistryInterface
from kontiki_ai.tools import Tool

_LOG_PREVIEW_MAX = 400


class Delegate(ServiceDelegate):
    def __init__(self, messenger):
        super().__init__()
        self.registry = RegistryInterface(messenger)

    async def run(self, request, messenger):
        # Drive one AI run end-to-end: profile → agent loop → terminal event.
        # The terminal goes back to the instance that opened the session.
        session = messenger.get_session()
        ref = request.ref
        profile = None
        try:
            await self.add_context(
                {
                    "instructions": request.instructions or "",
                    "input": request.input,
                }
            )
            profile = self._resolve_profile(request.profile)
            tools = await self._load_profile_tools(profile)

            result = await asyncio.wait_for(
                self._agent_loop(request, profile, tools, messenger),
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

    async def _load_profile_tools(self, profile):
        if not profile.tools:
            return {}
        entries = await self.registry.find_rpc(
            (item.service, item.rpc) for item in profile.tools
        )
        tools = {}
        for item in profile.tools:
            entry = entries[(item.service, item.rpc)]
            if entry is None:
                raise RunFailed(
                    "TOOL_UNRESOLVED",
                    f"Unknown entrypoint: {item.service}.{item.rpc}",
                )
            tool = Tool(item.service, item.rpc, entry, item.description)
            tools[tool.name] = tool
        logging.info("Loaded %s tools for profile", len(tools))
        return tools

    def _resolve_profile(self, profile_name):
        ai = self.container.settings.app.ai
        name = profile_name or ai.default_profile
        profile = ai.profiles.get(name)
        if profile is None:
            raise RunFailed("PROFILE_UNKNOWN", f"Unknown profile: {name}")
        return profile

    async def _agent_loop(self, request, profile, tools, messenger):
        # One model turn, then zero or more tool turns, until the model
        # answers without tool_calls. The first messages are the system
        # instructions and the user input. Each completion is capped by the
        # time still left in the run; a turn that would start after
        # max_run_seconds raises the run timeout. A reply with no tool_calls
        # is the result, checked against response_schema when one was
        # requested. Otherwise each tool_call is executed, its output is
        # appended, and the model is called again. max_tool_calls stops
        # the loop.
        logging.info(
            "AI prompt received instructions=%s input=%s",
            self._log_preview_text(request.instructions or ""),
            self._log_preview_json(request.input),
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
            # History so far, plus the profile tools and schema when set.
            body = {
                "model": profile.model,
                "messages": messages,
            }
            if tools:
                body["tools"] = [tool.openai_tool() for tool in tools.values()]
            if request.response_schema is not None:
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "result",
                        "strict": True,
                        "schema": request.response_schema,
                    },
                }

            # This call cannot outlive the time still left in the run.
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise asyncio.TimeoutError()
            completion = await chat_completions(profile, body, timeout=remaining)
            message = assistant_message(completion)
            self._log_assistant_message(message)
            tool_calls = message.get("tool_calls") or []
            # No tool_calls: this reply is the final result.
            if not tool_calls:
                return self._final_result(
                    message.get("content"), request.response_schema
                )

            # Keep the assistant turn, then append each tool result.
            messages.append(message)
            for call in tool_calls:
                # Stop once the counted tool budget is exhausted.
                if tool_calls_used >= profile.max_tool_calls:
                    raise RunFailed(
                        "MAX_TOOL_CALLS",
                        f"Tool call limit exceeded: {profile.max_tool_calls}",
                    )
                content, counted = await self._execute_tool_call(call, tools, messenger)
                # A refused tool does not consume a slot.
                if counted:
                    tool_calls_used += 1
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": content,
                    }
                )

    async def _execute_tool_call(self, call, tools, messenger):
        # Returns (tool message content, whether this call counts toward the budget).
        function = call.get("function") or {}
        name = function.get("name")
        try:
            if name not in tools:
                raise RunFailed("TOOL_NOT_ALLOWED", f"Tool not allowed: {name}")
            tool = tools[name]
            arguments = function.get("arguments") or "{}"
            if isinstance(arguments, str):
                kwargs = json.loads(arguments)
            else:
                kwargs = arguments
            if not isinstance(kwargs, dict):
                raise RunFailed("RUN_FAILED", f"Invalid tool arguments for {name}")
            tool.validate(kwargs)
            logging.info("Tool call allowed service=%s rpc=%s", tool.service, tool.rpc)
            result = await messenger.call(tool.service, tool.rpc, **kwargs)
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
                self._log_preview_text(message.get("content")),
            )
            return
        call_summaries = []
        for call in tool_calls:
            function = call.get("function") or {}
            call_summaries.append(
                {
                    "name": function.get("name"),
                    "arguments": self._log_preview_text(function.get("arguments")),
                }
            )
        logging.info(
            "Assistant message tool_calls=%s content=%s",
            self._log_preview_json(call_summaries),
            self._log_preview_text(message.get("content")),
        )

    def _log_preview_text(self, value):
        text = "" if value is None else str(value)
        if len(text) <= _LOG_PREVIEW_MAX:
            return text
        return "{}...(+{} chars)".format(
            text[:_LOG_PREVIEW_MAX], len(text) - _LOG_PREVIEW_MAX
        )

    def _log_preview_json(self, value):
        raw = json.dumps(value, ensure_ascii=False)
        return self._log_preview_text(raw)
