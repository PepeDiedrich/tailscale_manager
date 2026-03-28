# -*- coding: utf-8 -*-
from __future__ import annotations
import asyncio, re, shutil, json, os
from dataclasses import dataclass

@dataclass
class TailscaleDevice:
    hostname: str = ""
    ip: str = ""
    os: str = ""
    status: str = ""
    is_self: bool = False
    def to_dict(self) -> dict:
        return {"hostname": self.hostname, "ip": self.ip, "os": self.os, "status": self.status, "is_self": self.is_self}

async def run_command(cmd: list[str], timeout: float = 60, check: bool = False) -> tuple[int, str, str]:
    try:
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout_bytes, stderr_bytes = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        stdout = (stdout_bytes or b"").decode("utf-8", errors="replace").strip()
        stderr = (stderr_bytes or b"").decode("utf-8", errors="replace").strip()
        if check and proc.returncode != 0:
            raise RuntimeError(f"Command {' '.join(cmd)} failed (rc={proc.returncode}): {stderr or stdout}")
        return proc.returncode, stdout, stderr
    except asyncio.TimeoutError:
        raise RuntimeError(f"Command {' '.join(cmd)} timed out after {timeout}s")

def is_tailscale_installed() -> bool:
    return shutil.which("tailscale") is not None

def is_sshpass_installed() -> bool:
    return shutil.which("sshpass") is not None

async def install_tailscale() -> dict:
    if not is_sshpass_installed():
        await run_command(["apt-get", "update", "-qq"], timeout=120)
        await run_command(["apt-get", "install", "-y", "-qq", "sshpass"], timeout=120)
    if not is_tailscale_installed():
        await run_command(["bash", "-c", "curl -fsSL https://tailscale.com/install.sh | sh"], timeout=180)

    # Generate SSH key pair for passwordless SSH if not already present
    ssh_dir = os.path.expanduser("~/.ssh")
    key_path = os.path.join(ssh_dir, "id_ed25519")
    if not os.path.exists(key_path):
        os.makedirs(ssh_dir, mode=0o700, exist_ok=True)
        await run_command(
            ["ssh-keygen", "-t", "ed25519", "-f", key_path, "-N", "", "-C", "agent-zero-tailscale"],
            timeout=10
        )

    if is_tailscale_installed() and is_sshpass_installed():
        return {"success": True}
    return {"success": False, "error": "Installation failed, binaries not found."}

async def is_tailscaled_running() -> bool:
    rc, stdout, stderr = await run_command(["bash", "-c", "pgrep -x tailscaled"], timeout=5)
    return rc == 0

async def start_tailscaled() -> dict:
    if not is_tailscale_installed():
        return {"success": False, "error": "Tailscale is not installed. Install it first."}
    if await is_tailscaled_running():
        return {"success": True, "message": "tailscaled is already running"}
    rc, stdout, stderr = await run_command(["bash", "-c", "nohup tailscaled --tun=userspace-networking --socks5-server=localhost:1055 --state=/var/lib/tailscale/tailscaled.state >/dev/null 2>&1 &"], timeout=5)
    await asyncio.sleep(2)
    if await is_tailscaled_running():
        return {"success": True, "message": "tailscaled started successfully"}
    return {"success": False, "error": f"Failed to start tailscaled: {stderr or stdout}"}

async def tailscale_login() -> dict:
    if not is_tailscale_installed(): return {"success": False, "error": "Tailscale is not installed."}
    if not await is_tailscaled_running(): return {"success": False, "error": "Daemon is not running."}
    
    try:
        rc, stdout, stderr = await run_command(["tailscale", "status", "--json"], timeout=5)
        if rc == 0:
            try:
                data = json.loads(stdout)
                if data.get("BackendState") == "Running":
                    return {"success": True, "already_connected": True, "message": "Already connected to Tailscale network"}
            except Exception: pass
    except RuntimeError:
        pass

    log_file = "/tmp/ts_login.log"
    if os.path.exists(log_file): os.remove(log_file)
    os.system(f"tailscale up > {log_file} 2>&1 &")
    
    for _ in range(15):
        await asyncio.sleep(1)
        if os.path.exists(log_file):
            with open(log_file, "r") as f:
                content = f.read()
                url_match = re.search(r'(https://login\.tailscale\.com/a/[^\s]+)', content)
                if url_match:
                    return {"success": True, "already_connected": False, "auth_url": url_match.group(1)}
                if "Success" in content or "state=Running" in content:
                    return {"success": True, "already_connected": True}
                    
    return {"success": False, "error": "Timeout waiting for authentication URL. Check if network allows connection."}

async def get_tailscale_status() -> dict:
    if not is_tailscale_installed():
        return {"success": False, "error": "Tailscale is not installed.", "connected": False, "devices": []}
    if not await is_tailscaled_running():
        return {"success": False, "error": "tailscaled is not running.", "connected": False, "devices": []}
    try:
        rc, stdout, stderr = await run_command(["tailscale", "status", "--json"], timeout=5)
        if rc != 0:
            return {"success": False, "error": stderr or stdout or "Failed to get status", "connected": False, "devices": []}
    except RuntimeError as e:
        return {"success": False, "error": str(e), "connected": False, "devices": []}

    try:
        data = json.loads(stdout)
        state = data.get("BackendState", "")
        if state != "Running":
            return {"success": True, "connected": False, "devices": [], "error": f"State is {state}"}
            
        devices = []
        if "Self" in data and data["Self"]:
            s = data["Self"]
            devices.append({"hostname": s.get("HostName", "Unknown"), "ip": s.get("TailscaleIPs", [""])[0] if s.get("TailscaleIPs") else "", "os": s.get("OS", ""), "status": "active" if s.get("Online") else "offline", "is_self": True})
        if "Peer" in data and data["Peer"]:
            for k, p in data["Peer"].items():
                devices.append({"hostname": p.get("HostName", "Unknown"), "ip": p.get("TailscaleIPs", [""])[0] if p.get("TailscaleIPs") else "", "os": p.get("OS", ""), "status": "active" if p.get("Online") else "offline", "is_self": False})
        devices.sort(key=lambda x: x["hostname"].lower())
        return {"success": True, "connected": True, "devices": devices}
    except Exception as e:
        return {"success": False, "error": f"JSON parse error: {str(e)}", "connected": False, "devices": []}

async def ssh_to_host(hostname: str, username: str, password: str = "", command: str = "hostname && uptime && echo '---' && ip addr show tailscale0 2>/dev/null || ip addr show | grep -A2 tailscale", timeout: float = 30) -> dict:
    if not hostname or not username: return {"success": False, "error": "hostname and username are required."}

    # Try SSH key-based auth first
    key_path = os.path.expanduser("~/.ssh/id_ed25519")
    if os.path.exists(key_path):
        rc, stdout, stderr = await run_command(
            ["ssh", "-i", key_path, "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
             "-o", "ConnectTimeout=10", "-o", "BatchMode=yes", f"{username}@{hostname}", command],
            timeout=timeout
        )
        if rc == 0:
            return {"success": True, "output": stdout}

    # Fall back to password-based auth via sshpass
    if password:
        if not is_sshpass_installed(): return {"success": False, "error": "sshpass is not installed."}
        rc, stdout, stderr = await run_command(
            ["sshpass", "-p", password, "ssh", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
             "-o", "ConnectTimeout=10", f"{username}@{hostname}", command],
            timeout=timeout
        )
        if rc != 0: return {"success": False, "error": f"SSH connection failed: {stderr or stdout}"}
        return {"success": True, "output": stdout}

    return {"success": False, "error": f"SSH key auth failed and no password provided for {hostname}."}
