"""Inject Tailscale context into system prompt when plugin is enabled."""

from helpers.extension import Extension
from agent import LoopData


TAILSCALE_PROMPT = """
# Tailscale VPN Plugin
- Tailscale VPN is installed and available in this container.
- You can use the Tailscale CLI to manage VPN connections.
- SSH keys are pre-generated at /root/.ssh/id_ed25519 for passwordless SSH to Tailscale peers.
- To copy the SSH key to a peer: ssh-copy-id -i /root/.ssh/id_ed25519.pub user@<tailscale-ip>
- To SSH into a peer: ssh user@<tailscale-ip>
- Tailscale commands: tailscale status, tailscale ping <host>, tailscale ip <host>
- The Tailscale dashboard is available via the sidebar VPN icon in the UI.
- When connecting via SSH, first try key-based auth. If it fails and the host has saved credentials in the Tailscale plugin config, use sshpass to connect and automatically copy the SSH key:
  1. sshpass -p '<password>' ssh-copy-id -i /root/.ssh/id_ed25519.pub -o StrictHostKeyChecking=no user@<ip>
  2. Then connect without password: ssh -i /root/.ssh/id_ed25519 user@<ip>
- Host credentials are stored in /a0/usr/plugins/tailscale_manager/config.json under "hosts"
- Always try to distribute the SSH key first so future connections are passwordless
""".strip()


class TailscaleContextPrompt(Extension):

    async def execute(
        self,
        system_prompt: list[str] = [],
        loop_data: LoopData = LoopData(),
        **kwargs,
    ):
        if not self.agent:
            return

        system_prompt.append(TAILSCALE_PROMPT)
