"""Resolve the release for the publish workflow.

A tag x.y.z (GITHUB_REF_NAME) publishes
ghcr.io/<owner>/<poetry-name>:<version> and the PyPI package of that name.

workflow_dispatch sets INPUT_VERSION instead of a tag. The checkout is that
tag, so pyproject.toml still has to carry the same version.

GITHUB_REPOSITORY_OWNER and GITHUB_OUTPUT are set by Actions.
"""

import os
import re
import sys

TAG_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
NAME_RE = re.compile(r'^name = "([^"]+)"', re.M)
VERSION_RE = re.compile(r'^version = "([^"]+)"', re.M)


def main():
    version = os.environ.get("INPUT_VERSION") or os.environ["GITHUB_REF_NAME"]
    if not TAG_RE.match(version):
        print(f"Version must be x.y.z, got: {version}", file=sys.stderr)
        sys.exit(1)
    text = open("pyproject.toml", encoding="utf-8").read()
    match = NAME_RE.search(text)
    if match is None:
        print("pyproject.toml has no package name", file=sys.stderr)
        sys.exit(1)
    name = match.group(1)
    pkg_version = VERSION_RE.search(text)
    if pkg_version is None:
        print("pyproject.toml has no package version", file=sys.stderr)
        sys.exit(1)
    if pkg_version.group(1) != version:
        print(
            f"pyproject.toml version {pkg_version.group(1)!r} != git tag {version!r}",
            file=sys.stderr,
        )
        sys.exit(1)
    # Entrypoint is the Poetry console script; a typo must not publish a dead image.
    command = f"{name} ="
    if not any(line.startswith(command) for line in text.splitlines()):
        print(f"No {name} console script in pyproject.toml", file=sys.stderr)
        sys.exit(1)
    owner = os.environ["GITHUB_REPOSITORY_OWNER"].lower()
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        handle.write(f"name={name}\n")
        handle.write(f"version={version}\n")
        handle.write(f"image=ghcr.io/{owner}/{name}:{version}\n")


if __name__ == "__main__":
    main()
