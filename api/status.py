"""POST /api/tailscale/status - Get tailscale status and connected devices."""
from helpers.api import ApiHandler, Request
from usr.plugins.tailscale_manager.helpers.tailscale import get_tailscale_status
class Status(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict:
        return await get_tailscale_status()
