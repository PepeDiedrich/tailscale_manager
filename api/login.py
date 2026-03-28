"""POST /api/tailscale/login - Run tailscale up and return auth URL."""
from helpers.api import ApiHandler, Request
from usr.plugins.tailscale_manager.helpers.tailscale import tailscale_login
class Login(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict:
        return await tailscale_login()
