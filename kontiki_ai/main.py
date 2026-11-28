from kontiki.runner import cli

from kontiki_ai import __version__
from kontiki_ai.service import Service


def run():
    cli.run(
        Service,
        "Kontiki service: LLM runs for the mesh.",
        version=__version__,
    )


if __name__ == "__main__":
    run()
