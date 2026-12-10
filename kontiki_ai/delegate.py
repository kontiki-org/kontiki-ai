import asyncio
import json
import logging
import time

import jsonschema
from kontiki.delegate import ServiceDelegate
from kontiki.messaging import RpcClientError, RpcServerError, RpcTimeoutError

from kontiki_ai.llm import LLMInterface
from kontiki_ai.models import AiRunCompleted, AiRunFailed, RunFailed
from kontiki_ai.registry import RegistryInterface
from kontiki_ai.tools import Tool

_LOG_PREVIEW_MAX = 400


class Delegate(ServiceDelegate):
    def __init__(self, messenger):
        super().__init__()
        self.registry = RegistryInterface(messenger)
        self.llm = LLMInterface()
        self._quotas = {}

    async def run(self, request, messenger):
        # Drive one AI run end-to-end: profile → agent loop → terminal event.
        # The terminal goes back to the instance that opened the session.
        session = messenger.get_session()
        ref = request.ref
        profile = None
        usage = RunTotals()
        try:
            await self.add_context(
                {
                    "instructions": request.instructions or ""
                }
            )
            profile = self._resolve_profile(request.profile)
            usage.provider = profile.provider
            usage.model = profile.model
            tools = await self._load_profile_tools(profile)

            result = await asyncio.wait_for(
                self._agent_loop(request, profile, tools, messenger, usage),
                timeout=profile.max_run_seconds,
            )
            await self._publish_completed(session, ref, result, usage)
        except asyncio.TimeoutError:
            seconds = profile.max_run_seconds if profile is not None else 0
            await self._publish_failed(
                session,
                ref,
                "MAX_RUN_SECONDS",
                f"Run time limit exceeded: {seconds}s",
                usage,
            )
        except RunFailed as exc:
            if profile is not None:
                self._observe(profile, exc.quotas)
            if exc.tokens is not None:
                usage.add(exc.tokens)
            await self._publish_failed(session, ref, exc.code, exc.message, usage)
        except Exception as exc:
            # Unexpected failures still emit ai.run.failed, then re-raise for ops.
            await self._publish_failed(session, ref, "RUN_FAILED", str(exc), usage)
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
            tool = Tool(item.service, item.rpc, entry)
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

    def consumption(self):
        # Last quotas for every configured provider and model.
        grouped = {}
        for name, profile in self.container.settings.app.ai.profiles.items():
            models = grouped.setdefault(profile.provider, {})
            bucket = models.setdefault(profile.model, {"profiles": []})
            bucket["profiles"].append(name)
        result = {}
        for provider, models in grouped.items():
            result[provider] = {}
            for model, bucket in models.items():
                result[provider][model] = {
                    "quotas": self._quotas.get((provider, model)),
                    "profiles": bucket["profiles"],
                }
        return result

    async def _agent_loop(self, request, profile, tools, messenger, usage):
        # One model turn, then zero or more tool turns, until the model
        # answers without tool_calls. The first messages are the system
        # instructions and the user input. Each completion is capped by the
        # time still left in the run; a turn that would start after
        # max_run_seconds raises the run timeout. A reply with no tool_calls
        # is the result, checked against response_schema when one was
        # requested. Otherwise each tool_call is executed, its output is
        # appended, and the model is called again. When max_tool_calls is
        # spent, one last completion runs without tools (forced finalization).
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
        force_finalize = False
        deadline = time.monotonic() + profile.max_run_seconds

        while True:
            # This call cannot outlive the time still left in the run.
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise asyncio.TimeoutError()
            tool_defs = None
            if tools and not force_finalize:
                tool_defs = [tool.openai_tool() for tool in tools.values()]
            reply = await self.llm.request(
                profile,
                messages,
                tool_defs,
                request.response_schema,
                remaining,
            )
            usage.add(reply.tokens)
            self._observe(profile, reply.quotas)
            message = reply.assistant_message
            self._log_assistant_message(message)
            tool_calls = message.get("tool_calls") or []
            if force_finalize:
                if tool_calls:
                    raise RunFailed(
                        "RUN_FAILED",
                        "Model requested tools after tool budget was exhausted",
                    )
                return self._final_result(
                    message.get("content"), request.response_schema
                )
            # No tool_calls: this reply is the final result.
            if not tool_calls:
                return self._final_result(
                    message.get("content"), request.response_schema
                )
            if tool_calls_used >= profile.max_tool_calls:
                logging.info(
                    "Tool budget exhausted max_tool_calls=%s; forcing finalization",
                    profile.max_tool_calls,
                )
                usage.forced_finalization = True
                force_finalize = True
                continue

            # Keep the assistant turn, then append each tool result.
            messages.append(message)
            for call in tool_calls:
                if tool_calls_used >= profile.max_tool_calls:
                    usage.tool_calls += 1
                    usage.forced_finalization = True
                    force_finalize = True
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "content": json.dumps(
                                {
                                    "error": "MAX_TOOL_CALLS",
                                    "message": (
                                        "Tool call limit exceeded: "
                                        "{}".format(profile.max_tool_calls)
                                    ),
                                }
                            ),
                        }
                    )
                    continue
                content, counted = await self._execute_tool_call(call, tools, messenger)
                usage.tool_calls += 1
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
        except (RpcClientError, RpcServerError, RpcTimeoutError) as exc:
            # Mesh call failures are tool output; the run continues.
            logging.warning(
                "Tool call rpc error name=%s code=%s", name, exc.code
            )
            return (
                json.dumps({"error": exc.code, "message": exc.message}),
                True,
            )

    def _final_result(self, content, response_schema):
        # When a schema is set, parse and validate before treating the run as done.
        if response_schema is None:
            return content
        if content is None or content == "":
            raise RunFailed("LLM_EMPTY_RESPONSE", "Model returned empty content")
        try:
            data = json.loads(content)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise RunFailed(
                "LLM_INVALID_RESPONSE",
                "Model content is not JSON",
            ) from exc
        try:
            jsonschema.validate(data, response_schema)
        except jsonschema.ValidationError as exc:
            raise RunFailed(
                "RESPONSE_SCHEMA_INVALID",
                "Model output does not match response_schema",
            ) from exc
        return data

    def _observe(self, profile, quotas):
        if not quotas:
            return
        self._quotas[(profile.provider, profile.model)] = quotas

    async def _context_usage(self, usage):
        # Same figures on the flow context and on the terminal event.
        reported = usage.payload()
        await self.add_context({"usage": reported})
        return reported

    async def _publish_completed(self, session, ref, result, usage):
        payload = AiRunCompleted(ref=ref, result=result)
        body = payload.model_dump(exclude_none=True)
        body["usage"] = await self._context_usage(usage)
        logging.info(
            "AI run completed ref=%s model_calls=%s tool_calls=%s",
            ref,
            usage.model_calls,
            usage.tool_calls,
        )
        await session.publish("ai.run.completed", body)

    async def _publish_failed(self, session, ref, code, message, usage):
        payload = AiRunFailed(ref=ref, code=code, message=message)
        body = payload.model_dump(exclude_none=True)
        body["usage"] = await self._context_usage(usage)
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


# -----
# Internal
# -----


_TOKEN_KEYS = ("input", "output", "total", "cached")


class RunTotals:
    # Totals of one run: reported tokens, call counts, and duration.

    def __init__(self):
        self.provider = None
        self.model = None
        self.model_calls = 0
        self.tool_calls = 0
        self.forced_finalization = False
        self._tokens = {key: None for key in _TOKEN_KEYS}
        self._missing = {key: False for key in _TOKEN_KEYS}
        self._started = time.monotonic()

    def add(self, tokens):
        self.model_calls += 1
        for key in _TOKEN_KEYS:
            value = tokens[key]
            if self._missing[key] or value is None:
                self._missing[key] = True
                self._tokens[key] = None
            elif self._tokens[key] is None:
                self._tokens[key] = value
            else:
                self._tokens[key] += value

    def payload(self):
        body = {
            "provider": self.provider,
            "model": self.model,
            "model_calls": self.model_calls,
            "tool_calls": self.tool_calls,
            "duration_ms": int((time.monotonic() - self._started) * 1000),
            "tokens": dict(self._tokens),
        }
        if self.forced_finalization:
            body["forced_finalization"] = True
        return body
