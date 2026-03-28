"""POST /api/tailscale/install - Install tailscale and sshpass packages."""
from helpers.api import ApiHandler, Request
from usr.plugins.tailscale_manager.helpers.tailscale import install_tailscale
class Install(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict:
        return await install_tailscale()
