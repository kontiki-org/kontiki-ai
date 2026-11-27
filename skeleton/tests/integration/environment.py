from pathlib import Path

from kontiki.testing import MockServiceManager, MockServiceRunner

LOG_DIR = Path("logs/integration")


def before_all(context):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    context.manager = MockServiceManager(log_file=str(LOG_DIR / "mock_services.log"))
    context.runner = MockServiceRunner(context.manager)
    context.runner.start()
    if not context.runner.ready_event.wait(timeout=10):
        raise RuntimeError("MockServiceRunner failed to start")


def after_all(context):
    context.runner.stop()
