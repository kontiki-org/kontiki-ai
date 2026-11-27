from kontiki.runner import cli

from __PACKAGE__.service import Service


def run():
    cli.run(
        Service,
        "Kontiki service __SERVICE__.",
        version="0.1.0",
    )


if __name__ == "__main__":
    run()
