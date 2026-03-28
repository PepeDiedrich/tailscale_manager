import { createStore } from "/js/AlpineStore.js";
import { callJsonApi } from "/js/api.js";

const API = "plugins/tailscale_manager";

const model = {
    installing: false, starting: false, loggingIn: false, loadingStatus: false, connecting: false,
    installed: false, daemonRunning: false, connected: false, authUrl: "", devices: [],
    config: { hosts: {} },
    sshHostname: "", sshCommand: "", sshOutput: "",

    _initialized: false,
    init() { if (this._initialized) return; this._initialized = true; },
    async onOpen() {
        await this.loadConfig();
        this.refreshStatus();
    },

    cleanup() {
        if(this.pollInterval) clearInterval(this.pollInterval);
    },

    async loadConfig() {
        try {
            const res = await callJsonApi(`${API}/config`, {});
            if (res.success && res.config) {
                this.config = res.config;
                if (!this.config.hosts) this.config.hosts = {};
            }
        } catch(e) {}
    },
    async saveConfig() {
        try {
            await callJsonApi(`${API}/config`, { config: this.config });
        } catch(e) {}
    },

    async installTailscale() {
        this.installing = true;
        try {
            const result = await callJsonApi(`${API}/install`, {});
            if (result.success) {
                toastFrontendSuccess("Installed successfully.", "Tailscale Manager");
                await this.refreshStatus();
            } else {
                toastFrontendError(result.error || "Installation failed.", "Tailscale Manager");
            }
        } catch (e) { toastFrontendError("Failed.", "Tailscale Manager"); }
        finally { this.installing = false; }
    },

    async startDaemon() {
        this.starting = true;
        try {
            const result = await callJsonApi(`${API}/start`, {});
            if (result.success) {
                toastFrontendSuccess("Daemon started.", "Tailscale Manager");
                await this.refreshStatus();
            } else {
                toastFrontendError(result.error || "Failed to start.", "Tailscale Manager");
            }
        } catch (e) { toastFrontendError("Failed.", "Tailscale Manager"); }
        finally { this.starting = false; }
    },

    async login() {
        this.loggingIn = true; this.authUrl = "";
        try {
            const result = await callJsonApi(`${API}/login`, {});
            if (result.success) {
                if (result.already_connected) {
                    toastFrontendSuccess("Already connected.", "Tailscale Manager");
                    await this.refreshStatus();
                } else if (result.auth_url) {
                    this.authUrl = result.auth_url;
                    if(this.pollInterval) clearInterval(this.pollInterval);
                    this.pollInterval = setInterval(async () => {
                        await this.refreshStatus();
                        if (this.connected) {
                            clearInterval(this.pollInterval);
                            this.authUrl = "";
                            toastFrontendSuccess("Successfully connected!", "Tailscale Manager");
                        }
                    }, 3000);
                }
            } else { toastFrontendError(result.error || "Login failed.", "Tailscale Manager"); }
        } catch (e) { toastFrontendError("Failed.", "Tailscale Manager"); }
        finally { this.loggingIn = false; }
    },

    async refreshStatus() {
        this.loadingStatus = true;
        try {
            const result = await callJsonApi(`${API}/status`, {});
            if (result.success) {
                this.connected = result.connected;
                this.devices = result.devices || [];
                this.daemonRunning = true;
                this.installed = true;
                
                if (!this.config) this.config = {};
                if (!this.config.hosts) this.config.hosts = {};
                
                let changed = false;
                this.devices.forEach(d => {
                    if (!this.config.hosts[d.ip]) {
                        this.config.hosts[d.ip] = { username: "root", password: "" };
                        changed = true;
                    }
                });
                if (changed) {
                    this.saveConfig().catch(e => console.error(e));
                }
            } else {
                this.connected = false;
                this.devices = [];
                if (result.error && result.error.includes("not installed")) { this.installed = false; this.daemonRunning = false; }
                else if (result.error && result.error.includes("not running")) { this.installed = true; this.daemonRunning = false; }
            }
        } catch (e) {
            this.connected = false;
            this.devices = [];
        } finally {
            this.loadingStatus = false;
        }
    },

    selectHost(ip) {
        this.sshHostname = ip;
        const el = document.getElementById('ts-quick-ssh');
        if(el) el.scrollIntoView({behavior: 'smooth'});
    },

    async sshConnect(inlineHost = null) {
        const host = inlineHost || this.sshHostname;
        if (!host) {
            toastFrontendWarning("Select a hostname.", "Tailscale Manager");
            return;
        }
        this.connecting = true; this.sshOutput = "";
        this.sshHostname = host;
        try {
            const payload = { hostname: host, command: this.sshCommand || undefined };
            const result = await callJsonApi(`${API}/ssh`, payload);
            if (result.success) {
                this.sshOutput = result.output || "(no output)";
                toastFrontendSuccess(`SSH to ${host} successful.`, "Tailscale Manager");
            } else {
                toastFrontendError(result.error || "SSH failed.", "Tailscale Manager");
            }
        } catch (e) { toastFrontendError("SSH failed.", "Tailscale Manager"); }
        finally { 
            this.connecting = false; 
            const el = document.getElementById('ts-quick-ssh');
            if(el) el.scrollIntoView({behavior: 'smooth'});
        }
    },

    statusColor(status) {
        if (status === "active") return "#3fb950";
        if (status === "idle") return "#d29922";
        if (status === "offline") return "#ff7b72";
        return "#8b949e";
    }
};

export const store = createStore("tailscaleStore", model);
