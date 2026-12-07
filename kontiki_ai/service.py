from kontiki.messaging import Messenger, on_event, rpc

from kontiki_ai import SERVICE_NAME
from kontiki_ai.config import ServiceConfig
from kontiki_ai.delegate import Delegate
from kontiki_ai.models import AiRunRequested


class Service:
    name = SERVICE_NAME
    config_model = ServiceConfig
    messenger = Messenger()
    delegate = Delegate(messenger)

    @on_event("ai.run.requested", in_session=True)
    async def on_run_requested(self, request: AiRunRequested):
        await self.delegate.run(request, self.messenger)

    @rpc
    async def consumption(self):
        """Return the last provider quotas for each configured profile."""
        return self.delegate.consumption()
