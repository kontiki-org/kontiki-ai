import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVICE_ENTRYPOINT = "kontiki_ai.service.Service"
LOG_DIR = Path("logs/integration")


def write_temp_config(config):
    fd, config_path = tempfile.mkstemp(suffix=".yaml")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        yaml.safe_dump(config, handle, sort_keys=False)
    return config_path


def start_kontiki_ai(config, log_path):
    config_path = write_temp_config(config)
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    for path in logging_file_paths(config):
        safe_unlink(path)
    log_handle = open(log_path, "w", encoding="utf-8")
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        os.pathsep.join([str(REPO_ROOT), existing]) if existing else str(REPO_ROOT)
    )
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "kontiki.runner.__main__",
            SERVICE_ENTRYPOINT,
            "--config",
            config_path,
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
