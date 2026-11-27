from kontiki.runner import cli

from kontiki_ai.service import Service


def run():
    cli.run(
        Service,
        "Kontiki service kontiki-ai.",
        version="0.1.0",
    )


if __name__ == "__main__":
    run()
