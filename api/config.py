"""POST /api/tailscale/config - Manage plugin config."""
import os
import asyncio
from helpers.api import ApiHandler, Request
from helpers.plugins import get_plugin_config, save_plugin_config
from usr.plugins.tailscale_manager.helpers.tailscale import run_command


async def _copy_ssh_key(username: str, hostname: str, password: str):
    """Try to copy the SSH key to a host using the stored password."""
    key_path = os.path.expanduser("~/.ssh/id_ed25519.pub")
    if not os.path.exists(key_path) or not password:
        return
    try:
        await run_command(
            ["sshpass", "-p", password, "ssh-copy-id", "-i", key_path,
             "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
             "-o", "ConnectTimeout=10", f"{username}@{hostname}"],
            timeout=30
        )
    except Exception:
        pass  # Silently ignore - host might be offline


class Config(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict:
        try:
            config = get_plugin_config("tailscale_manager", None) or {}
            if "config" in input and isinstance(input["config"], dict):
                old_hosts = config.get("hosts", {})
                config.update(input["config"])
                save_plugin_config("tailscale_manager", None, None, config)

                # Auto-copy SSH key to new or updated hosts with passwords
                new_hosts = config.get("hosts", {})
                for ip, creds in new_hosts.items():
                    pw = creds.get("password", "")
                    user = creds.get("username", "root")
                    old_creds = old_hosts.get(ip, {})
                    if pw and (ip not in old_hosts or old_creds.get("password", "") != pw):
                        asyncio.create_task(_copy_ssh_key(user, ip, pw))

            return {"success": True, "config": config}
        except Exception as e:
            return {"success": False, "error": f"Config API Error: {str(e)}"}
