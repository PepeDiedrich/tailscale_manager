"""POST /api/tailscale/start - Start tailscaled daemon."""
from helpers.api import ApiHandler, Request
from usr.plugins.tailscale_manager.helpers.tailscale import start_tailscaled
class Start(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict:
        return await start_tailscaled()
