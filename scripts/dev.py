"""Development commands for a Kontiki service family.

The Makefile calls one subcommand: service, run, test, image, fmt, lint.
"""

import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKELETON = ROOT / "skeleton"
NAME_RE = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
PIN_RE = re.compile(r'kontiki = "==([0-9][0-9.]*)"')
PATH_PIN_RE = re.compile(r'kontiki = \{ path = "([^"]+)", develop = true \}')
VERSION_RE = re.compile(r'^version = "([0-9][0-9.]*)"', re.MULTILINE)
INCLUDE_RE = re.compile(r'include = "([^"]+)"')

os.environ["POETRY_VIRTUALENVS_CREATE"] = "true"
os.environ["POETRY_VIRTUALENVS_IN_PROJECT"] = "true"


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def baseline():
    return (ROOT / "stack" / "baseline").read_text().strip()


def service_dirs():
    services = ROOT / "services"
    return sorted(
        path
        for path in services.iterdir()
        if path.is_dir() and (path / "pyproject.toml").is_file()
    )


def project_dirs():
    return [SKELETON, *service_dirs()]


def pin_of(pyproject):
    text = pyproject.read_text()
    match = PIN_RE.search(text)
    if match is not None:
        return match.group(1)
    path_match = PATH_PIN_RE.search(text)
    if path_match is None:
        fail(
            f"{pyproject.relative_to(ROOT)} has no kontiki== pin "
            "or path develop dependency"
        )
    kontiki_root = (pyproject.parent / path_match.group(1)).resolve()
    kontiki_pyproject = kontiki_root / "pyproject.toml"
    if not kontiki_pyproject.is_file():
        fail(
            f"{pyproject.relative_to(ROOT)} path {path_match.group(1)} "
            "has no pyproject.toml"
        )
    version_match = VERSION_RE.search(kontiki_pyproject.read_text())
    if version_match is None:
        fail(f"{kontiki_pyproject} has no version")
    return version_match.group(1)


def check_pins():
    expected = baseline()
    files = [SKELETON / "pyproject.toml"]
    files.extend(path / "pyproject.toml" for path in service_dirs())
    for path in files:
        pin = pin_of(path)
        if pin != expected:
            rel = path.relative_to(ROOT)
            fail(f"{rel} pins kontiki=={pin}, stack/baseline is {expected}")


def require_name(name, usage):
    if not name:
        fail(usage)
    return name


def require_service_dir(service):
    path = ROOT / "services" / service
    if not path.is_dir():
        fail(f"No services/{service}. Run make service NAME={service}")
    return path


def poetry(directory, *args):
    subprocess.run(["poetry", "-C", str(directory), *args], cwd=ROOT, check=True)


def rewrite_tree(directory, package, service):
    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        text = path.read_text()
        path.write_text(
            text.replace("__PACKAGE__", package).replace("__SERVICE__", service)
        )


def create_service(name):
    require_name(name, "Usage: make service NAME=<service>")
    if not NAME_RE.match(name):
        fail(f"NAME must be lowercase words separated by single hyphens: {name}")
    destination = ROOT / "services" / name
    if destination.exists():
        fail(f"services/{name} already exists")
    package = name.replace("-", "_")
    shutil.copytree(SKELETON, destination)
    (destination / "__PACKAGE__").rename(destination / package)
    stack = destination / "stack"
    (stack / "service.yaml").rename(stack / f"{name}.yaml")
    rewrite_tree(destination, package, name)
    print(f"Created services/{name} ({package}, {name}-service)")


def run_service(service):
    require_name(service, "Usage: make run SERVICE=<service>")
    check_pins()
    directory = require_service_dir(service)
    (ROOT / "logs").mkdir(exist_ok=True)
    poetry(directory, "install")
    env_path = subprocess.check_output(
        ["poetry", "-C", str(directory), "env", "info", "-p"],
        cwd=ROOT,
        text=True,
    ).strip()
    binary = Path(env_path) / "bin" / service
    subprocess.run(
        [
            str(binary),
            "--config",
            str(ROOT / "stack" / "common.yaml"),
            "--config",
            str(directory / "stack" / f"{service}.yaml"),
        ],
        cwd=ROOT,
        check=True,
    )


def has_features(directory):
    features = directory / "tests" / "integration"
    if not features.is_dir():
        return False
    return any(features.rglob("*.feature"))


def broker_is_up():
    try:
        with socket.create_connection(("127.0.0.1", 5672), 2):
            return
    except OSError:
        fail("Broker is not listening on 127.0.0.1:5672. Run make up.")


def test_services(service):
    check_pins()
    if service:
        dirs = [require_service_dir(service)]
    else:
        dirs = service_dirs()
    if not dirs:
        return
    if any(has_features(directory) for directory in dirs):
        broker_is_up()
    for directory in dirs:
        rel = directory.relative_to(ROOT)
        if not has_features(directory):
            print(f"{rel}: no features")
            continue
        poetry(directory, "install")
        poetry(directory, "run", "behave", "tests/integration")


def package_include(directory):
    match = INCLUDE_RE.search((directory / "pyproject.toml").read_text())
    if match is None:
        rel = directory.relative_to(ROOT)
        fail(f"{rel}/pyproject.toml has no package include")
    return match.group(1)


def format_project(directory):
    poetry(directory, "install")
    poetry(directory, "run", "isort", ".")
    poetry(directory, "run", "black", ".")


def format_sources():
    for directory in project_dirs():
        format_project(directory)
    config = SKELETON / "pyproject.toml"
    poetry(
        SKELETON,
        "run",
        "isort",
        "--settings-path",
        str(SKELETON),
        str(ROOT / "scripts"),
    )
    poetry(SKELETON, "run", "black", "--config", str(config), str(ROOT / "scripts"))


def lint_sources():
    for directory in project_dirs():
        poetry(directory, "install")
        package = package_include(directory)
        poetry(directory, "run", "flake8", package, "tests")
    poetry(
        SKELETON,
        "run",
        "flake8",
        "--config",
        str(SKELETON / "setup.cfg"),
        str(ROOT / "scripts"),
    )


def build_image(service):
    require_name(service, "Usage: make image SERVICE=<service>")
    check_pins()
    require_service_dir(service)
    subprocess.run(
        ["docker", "build", "-t", f"{service}:dev", str(ROOT / "services" / service)],
        cwd=ROOT,
        check=True,
    )


def main():
    if len(sys.argv) < 2:
        fail("Usage: scripts/dev.py <service|run|test|image|fmt|lint> [name]")
    command = sys.argv[1]
    argument = sys.argv[2] if len(sys.argv) > 2 else ""
    if command == "service":
        create_service(argument)
    elif command == "run":
        run_service(argument)
    elif command == "test":
        test_services(argument)
    elif command == "image":
        build_image(argument)
    elif command == "fmt":
        format_sources()
    elif command == "lint":
        lint_sources()
    else:
        fail(f"Unknown command: {command}")


if __name__ == "__main__":
    main()
