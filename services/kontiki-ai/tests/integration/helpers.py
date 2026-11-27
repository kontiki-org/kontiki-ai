import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import aio_pika
import yaml

SERVICE_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = SERVICE_DIR.parents[1]
LOG_DIR = Path("logs/integration")
AMQP_URL = "amqp://guest:guest@localhost/"
AI_REQUEST_QUEUE = "kontiki-ai-service.ai.run.requested.queue"


def plan_from_scenario(scenario):
    http_responses = []
    rpc_returns = []
    for step in scenario.steps:
        name = step.name
        text = step.text.strip() if step.text else ""
        if "external HTTP API returns status" in name:
            match = re.search(r"status (\d+)", name)
            doc = json.loads(text) if text else {}
            http_responses.append(
                {
                    "kind": "status",
                    "status": int(match.group(1)),
                    "headers": doc.get("headers") or {},
                    "body": doc.get("body"),
                }
            )
        elif "exceeds the run time budget" in name:
            http_responses.append({"kind": "unreachable", "sleep_seconds": 3})
        elif "service returns the following result for" in name:
            match = re.search(r"the (\S+) service returns", name)
            rpc_returns.append((match.group(1), json.loads(text) if text else {}))
    return http_responses, rpc_returns


def write_temp_config(config):
    fd, config_path = tempfile.mkstemp(suffix=".yaml")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        yaml.safe_dump(config, handle, sort_keys=False)
    return config_path


def purge_ai_request_queue(amqp_url=AMQP_URL):
    async def _purge():
        connection = await aio_pika.connect_robust(amqp_url)
        try:
            channel = await connection.channel()
            try:
                queue = await channel.declare_queue(
                    AI_REQUEST_QUEUE, durable=True, passive=True
                )
            except Exception:
                return
            await queue.purge()
        finally:
            await connection.close()

    asyncio.run(_purge())


def start_kontiki_ai(config, log_path):
    config_path = write_temp_config(config)
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_handle = open(log_path, "w", encoding="utf-8")
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = os.pathsep.join(
        [str(SERVICE_DIR), str(REPO_ROOT), existing]
        if existing
        else [str(SERVICE_DIR), str(REPO_ROOT)]
    )
    proc = subprocess.Popen(
        [
            sys.executable,
            "-c",
            (
                "import sys; "
                "sys.argv = ['kontiki-ai', '--config', %r]; "
                "from kontiki_ai.main import run; run()"
            )
            % config_path,
        ],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
    )
    return proc, config_path, log_handle


def logging_file_paths(config):
    handlers = (config.get("logging") or {}).get("handlers") or {}
    paths = []
    for handler in handlers.values():
        if handler.get("class") != "logging.FileHandler":
            continue
        filename = handler.get("filename")
        if filename:
            paths.append(filename)
    return paths


def wait_service_ready(proc, log_path, timeout=30, extra_log_paths=None):
    deadline = time.time() + timeout
    paths = [log_path] + list(extra_log_paths or [])
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(
                "service exited before ready. log:\n{}".format(_combined_logs(paths))
            )
        content = _combined_logs(paths)
        if "Error running service:" in content:
            raise RuntimeError("service failed to start. log:\n{}".format(content))
        if "Service setup completed" in content:
            time.sleep(0.5)
            if proc.poll() is not None:
                raise RuntimeError("service died after setup. log:\n{}".format(content))
            return
        time.sleep(0.1)
    raise RuntimeError(
        "timed out waiting for service ready. log:\n{}".format(_combined_logs(paths))
    )


def safe_unlink(path):
    if not path:
        return
    if not os.path.isfile(path):
        return
    try:
        os.unlink(path)
    except OSError:
        pass


def close_log_handle(handle):
    if handle is None:
        return
    try:
        handle.close()
    except OSError:
        pass


def _combined_logs(paths):
    chunks = []
    for path in paths:
        chunks.append(_read_log(path))
    return "\n".join(chunks)


def _read_log(log_path):
    if not Path(log_path).is_file():
        return "(empty)"
    return Path(log_path).read_text(encoding="utf-8", errors="replace")
