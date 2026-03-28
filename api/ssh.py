"""POST /api/tailscale/ssh - SSH into a Tailscale host."""
from helpers.api import ApiHandler, Request
from helpers.plugins import get_plugin_config
from usr.plugins.tailscale_manager.helpers.tailscale import ssh_to_host
class Ssh(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict:
        hostname = input.get("hostname", "").strip()
        command = input.get("command", "").strip()
        if not hostname:
            return {"success": False, "error": "hostname (IP) is required."}
        config = get_plugin_config("tailscale_manager", None) or {}
        hosts = config.get("hosts", {})
        host_creds = hosts.get(hostname, {})
        username = host_creds.get("username", "").strip() or "root"
        password = host_creds.get("password", "")
        kwargs = {"hostname": hostname, "username": username, "password": password}
        if command: kwargs["command"] = command
        return await ssh_to_host(**kwargs)
