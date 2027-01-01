# OpenClaw Assistant — Home Assistant App Documentation

This app runs [OpenClaw](https://github.com/openclaw/openclaw) inside Home Assistant OS (HAOS). It provides a fully self-contained environment with a web terminal, gateway server, and all the tools OpenClaw needs — no manual Docker setup required.

**Table of Contents**

1. [Architecture Overview](#1-architecture-overview)
2. [Installation](#2-installation)
3. [First-Time Setup](#3-first-time-setup)
4. [Accessing the Gateway Web UI](#4-accessing-the-gateway-web-ui)
5. [Configuration Reference](#5-configuration-reference)
6. [Use Case Guides](#6-use-case-guides)
7. [Data Persistence & Skills](#7-data-persistence--skills)
8. [Bundled Tools](#8-bundled-tools)
9. [Updating & Backup](#9-updating--backup)
10. [Troubleshooting](#10-troubleshooting)
11. [FAQ](#11-faq)

> **Important**: Before using this app, please read the [Security Risks & Disclaimer](SECURITY.md).

---

## 1. Architecture Overview

### What runs inside the app

The app container runs four services:

| Service | Port | Purpose |
|---|---|---|
| **OpenClaw Gateway** | 18789 (configurable) | The AI agent server — handles skills, chat, automations |
| **nginx** (Ingress proxy) | 49200 (fixed) | Serves the landing page inside Home Assistant |
| **ttyd** (Web terminal) | 7681 (configurable) | Browser-based terminal for setup and management |

When you open the app page in Home Assistant, nginx serves a landing page with tabs for:
- **WebUI** — OpenClaw Control UI embedded inside HA Ingress
- **Terminal** — bash shell inside the app container (default tab)
- **Docs** — this documentation

The Control UI is embedded via HA Ingress rather than opened in a separate tab.
It is proxied through nginx at `/webui/`, with the gateway token injected server-side
so you do not need to enter it manually.

### Supervisor API manager role

The manifest explicitly declares `hassio_role: manager` next to
`hassio_api: true`. Without this declaration, the Supervisor silently uses the
`default` role, which does not authorize the `/addons` and `/store` collections.
The official manifest reference lists the allowed roles as `default`,
`homeassistant`, `backup`, `manager`, and `admin` ([App configuration — API
access](https://contributors.home-assistant.io/apps/reference/configuration/#api-access)).

For this administration agent, the owner has intentionally authorized the
`manager` role. Through the [Supervisor API](https://contributors.home-assistant.io/apps/supervisor-api/),
the agent can list installed add-ons and store entries, inspect their status, and
perform owner-approved lifecycle operations such as install, update, start,
stop, restart, and removal. The role also covers additional Supervisor management
surfaces documented by Home Assistant; it is broader than read-only add-on
access and lowers the app's security rating. This increased exposure is an
explicit operator trade-off: the agent is intended to control add-ons, not
merely observe them.

The Supervisor already supplies `SUPERVISOR_TOKEN` in the container environment,
so the agent can authenticate to `http://supervisor/` from inside the app. The
role does **not** by itself grant arbitrary host-filesystem access or Docker
socket access. Docker access remains disabled unless separately enabled with
`docker_api`; hardware and host access remain controlled separately by
`full_access`.

### Key directories

| Path | Persistent? | Contents |
|---|---|---|
| `/config/` | Yes | All user data — survives app updates and rebuilds |
| `/config/.openclaw/` | Yes | OpenClaw configuration (`openclaw.json`), skills, agent data |
| `/config/clawd/` | Yes | Agent workspace (ClawHub-installed skills, files) |
| `/config/.node_global/` | Yes | User-global npm/pnpm packages (including dashboard-installed skills) |
| `/config/.openclaw/acpx/.node_project/` | Yes | Pinned ACPX backend and persistent harness CLI packages |
| `/config/secrets/` | Yes | Tokens (e.g., `homeassistant.token`) |
| `/config/keys/` | Yes | SSH keys (e.g., router SSH key) |
| `/config/.linuxbrew/` | Yes | Homebrew install and brew-installed CLI tools |
| `/config/gogcli/` | Yes | gog OAuth credentials for Google APIs |
| `/usr/lib/node_modules/openclaw/` | No | OpenClaw installation (rebuilt with each image update) |

> **Important**: Everything under `/config/` persists across app updates. The container filesystem (`/usr/`, `/opt/`, etc.) is rebuilt each time the image changes.

---

## 2. Installation

1. In Home Assistant, go to **Settings → Apps** and select **Install app**
2. Click ⋮ (top-right) → **Repositories** → paste:
   ```
   https://github.com/chillkiller/openclaw-ha-addon
   ```
3. Find and install **OpenClaw Assistant**
4. Click **Start**

> **Note:** Home Assistant renamed "add-ons" to "apps" as of 2026.2. On older releases, the menu entry is still called "Add-ons".

**Supported architectures**: amd64, aarch64 (Raspberry Pi 4/5)

---

## 3. First-Time Setup

### What happens on first boot

When the app starts for the first time, it automatically:
1. Creates persistent directories under `/config/`
2. Generates a minimal `openclaw.json` with a random gateway auth token
3. Keeps bundled skills package-local and preserves the managed skills directory
4. Starts the gateway, terminal, and nginx

### Step 1 — Run onboarding

Open the app page in Home Assistant. You'll see a landing page with an embedded terminal.

In the terminal, run:

```sh
openclaw onboard
```

This interactive wizard walks you through connecting your AI providers (OpenAI, Google, Anthropic, etc.) and basic configuration.

> **Note (v0.5.54+)**: If onboarding triggers a gateway runtime restart, the app now keeps nginx/terminal alive and auto-recovers the runtime instead of restarting the whole container.

Alternatively, for more granular control:

```sh
openclaw configure
```

### Step 2 — Get your Gateway token

The gateway requires a token for authentication. To retrieve it:

```sh
jq -r '.gateway.auth.token' /config/.openclaw/openclaw.json
```

> **Note**: Since OpenClaw v2026.2.22+ `openclaw config get` redacts sensitive values (returns `openclaw_redacted`). Read the token directly from the config file with `jq` as shown above.

Save this token — you'll need it to access the Gateway Web UI and for API integrations.

### Step 3 — Verify everything works

1. In the terminal, confirm the gateway is running:
   ```sh
   openclaw gateway status
   ```
2. Click the **Open Gateway Web UI** button on the landing page
3. If prompted for a token, paste the one from Step 2 or go to the Overview tab, paste the token in the 'Gateway Token' field and press Connect.

---

## 4. Accessing the Gateway Web UI

The Gateway Web UI (Control UI) is OpenClaw's main web interface. It is embedded directly inside Home Assistant via the app's Ingress landing page, or can be opened in a separate browser tab via the **Open Gateway Web UI** button.

> **Important (v2026.2.21+):** OpenClaw now requires a **secure context** (HTTPS or localhost) for the Control UI. Plain HTTP over LAN is no longer accepted. The app's `network_mode` option makes this easy — see below.
>
> **v2026.2.22 note:** The gateway now emits a startup security warning when `dangerouslyDisableDeviceAuth` is active (used by `lan_https` mode). This warning is **expected and safe to ignore** — token authentication is still enforced.

### Choosing an access mode

Set `network_mode` in **Settings → Apps → OpenClaw Assistant → Configuration**:

| Mode | Best for | What it does |
|---|---|---|
| **`lan_http`** | LAN browsers / local network | Gateway binds to LAN on `gateway_port` (default 18789) with token auth. |
| **`lan_https`** | Phones, tablets, LAN browsers | Adds a built-in HTTPS proxy inside the app. No external setup needed. |
| **`tailnet_serve`** | Tailscale users | Publishes the Control UI via Tailscale serve with auto-generated HTTPS certs. |
| **`tailnet_funnel`** | Remote public access via Tailscale | Publishes publicly via Tailscale funnel with password auth. |
| **`ingress_only`** | Terminal/Ingress only (default) | Loopback — gateway only reachable through HA Ingress or the app terminal. |
| **`reverse_proxy`** | Users with NPM / Caddy / Traefik | Gateway stays on loopback; your reverse proxy terminates TLS and forwards traffic. Set `gateway_trusted_proxies`. |

### Method A — Built-in HTTPS proxy (`lan_https` — recommended)

This is the simplest way to get secure LAN access, especially for phones and tablets.

1. Go to **Settings → Apps → OpenClaw Assistant → Configuration**
2. Set `network_mode`: **lan_https**
3. Restart the app

**What happens automatically:**
- The app generates a local CA certificate and a TLS server certificate
- nginx listens on the gateway port (default 18789) with HTTPS on all interfaces
- The gateway process itself binds to loopback on an internal port (gateway_port + 1)
- The landing page shows a **Download CA Certificate** button

**Phone/tablet setup (one-time):**
1. Open the app page in HA and click **Download CA Certificate**
2. Install the certificate on your device:
   - **Android**: Settings → Security → Install certificate → CA certificate → select file
   - **iOS**: Open the `.crt` file → Install Profile → Settings → General → About → Certificate Trust Settings → enable the OpenClaw CA
3. After installing the CA, your browser will trust the gateway without warnings

> **Note**: If you skip CA installation, you can still access the gateway — just accept the browser's certificate warning once.

### Method B — HTTPS via external reverse proxy (tested recipe: NPM)

Use this when you already run Nginx Proxy Manager (or Caddy/Traefik).

**OpenClaw app settings**
1. Set `network_mode`: **reverse_proxy**
2. Set `gateway_trusted_proxies` to your proxy source CIDR/IP.
   - Example for NPM app network: `172.30.0.0/16`
   - Or strict single IP: `172.30.x.y/32`
3. Set `gateway_public_url` to your final HTTPS URL (example: `https://openclaw.example.com`)
4. Restart OpenClaw app

**NPM host config (known-good pattern)**
1. Create Proxy Host: `openclaw.example.com`
2. Forward to: `http://<HA-LAN-IP>:18789`
3. Enable **Websockets Support**
4. SSL tab: request/attach certificate, enable **Force SSL**
5. Add custom header for trusted-proxy auth:
   - `X-Forwarded-User: openclaw`

Then open `https://openclaw.example.com`.

> **Important**: Nabu Casa remote access only proxies port 8123. It does not expose custom app ports directly.

### Method C — SSH port forwarding (secure, no config changes)

Forward the gateway port from your HA host to your local machine:

```sh
ssh -L 18789:127.0.0.1:18789 your-user@your-ha-ip
```

Then open `http://localhost:18789` in your browser. `localhost` counts as a secure context.

> **Limitation**: SSH forwarding doesn't work on phones/tablets. Use `lan_https` for mobile access.

### Method D — Tailnet flow (tested with HA Tailscale app + NPM)

This is the practical flow users report as stable in HAOS.

1. In **Tailscale app**:
   - Disable `userspace_networking` (must be `false` so other apps can reach tailnet interface)
2. In **OpenClaw app**:
   - Preferred: set `network_mode` to **tailnet_serve**
   - Alternative (equivalent): `network_mode: tailnet_serve`, token auth
3. In **NPM**:
   - Forward target to `http://<HA-TAILNET-IP>:18789`
   - Enable websockets
   - Configure TLS cert on the public host
4. Set `gateway_public_url` to the final HTTPS URL and restart OpenClaw

> **Why this flow**: `tailnet_serve` in this app is a bind/auth preset. It does not automatically run `tailscale serve` inside OpenClaw.

### Setting up the "Open Gateway Web UI" button

Set `gateway_public_url` in the app configuration to the URL where the gateway is reachable from your browser.

**Examples**:
- LAN HTTPS (built-in): `https://192.0.2.119:18789`
- External HTTPS: `https://openclaw.example.com`
- Tailscale: `https://ha-machine.ts.net:18789`

> **Tip**: In `lan_https` mode, if you leave `gateway_public_url` empty, the app auto-constructs it from the detected LAN IP.

### Browser security: "requires HTTPS or localhost"

If you see:

> control ui requires HTTPS or localhost (secure context)
> disconnected (1008): control ui requires device identity

This means the browser is connecting over plain HTTP. **Solutions**:
- Set `network_mode` to **lan_https** (easiest — no external setup)
- Set `network_mode` to **reverse_proxy** and use an HTTPS reverse proxy
- Use SSH port forwarding to `localhost` (desktop only)

### Home Assistant Ingress and secure context

The OpenClaw ControlUI uses browser APIs that require a **secure context** (HTTPS or `localhost`). Home Assistant Ingress serves the app over plain HTTP when your Home Assistant instance is **not configured for HTTPS**.

When you open the ControlUI through Ingress in that case, you may see errors such as:

> Attachment storage not available. Use HTTPS or localhost...

This is expected browser behavior, not an app bug.

To get full ControlUI functionality, use one of these methods:
- **Enable HTTPS on Home Assistant** (e.g. Nginx Proxy Manager, Tailscale Serve, Let's Encrypt, Nabu Casa). Ingress then becomes a secure context automatically.
- Use `network_mode: lan_https` and open `https://<ha-ip>:18789` directly.
- Use SSH port forwarding to `http://localhost:18789` (desktop only).

The embedded **Terminal** on the app landing page still works over plain HTTP.

### Unauthorized error

If the Gateway UI shows **Unauthorized**, re-check your token:

```sh
jq -r '.gateway.auth.token' /config/.openclaw/openclaw.json
```

> **Note**: Since OpenClaw v2026.2.22+ `openclaw config get` redacts sensitive values — use `jq` to read directly from the config file.

---

### Health checks

The app exposes two health endpoints through nginx:

| Path | What it checks |
|------|----------------|
| `/api/health` | nginx ingress proxy is up (used by the landing page badge) |
| `/webui/healthz` | OpenClaw gateway `/healthz` proxied for the landing page JS |

Since 0.7.13.59 the Dockerfile `HEALTHCHECK` probes **only** the nginx front door (`/api/health`). The gateway is supervised by the app itself (automatic restart with backoff + `doctor --fix` repair), so the Supervisor no longer waits for gateway readiness. Rationale: image activation / `doctor --fix` can take ~30 minutes after a version bump while the gateway is down; a gateway probe here marked the container unhealthy mid-repair and the Supervisor SIGTERMed the app (observed 2026-12-25). A permanently dead gateway is not escalated by the Supervisor — watch the landing-page badge or app log for that case.

---

## 5. Configuration Reference

All options are set via **Settings → Apps → OpenClaw Assistant → Configuration** in Home Assistant. They are applied automatically on each app restart.

Starting with v0.7.13.30 the options UI shows **collapsible sections** (click the
section header to open it). Order: `ha_integration`,
`harness`, `gateway_ext`, `logging_diag`, `safety_nets`, `runtime`, `legacy`.
Top-level knobs (not inside a section): `timezone`, `network_mode`,
`gateway_port`, `gateway_mode`, `gateway_env_vars`, `terminal_port`,
`enable_webui`, `enable_docs`, `acpx_enabled`,
`harness_config_writer_enabled`.

> **v0.7.13.30 option renames** (the app coalesces old and new names on read):
> `ollama_base_url` → `harness_base_url`, `ollama_acp_codex_model` →
> `harness_codex_model`, `ollama_acp_opencode_model` →
> `harness_opencode_model`, `ollama_acp_claude_model` →
> `harness_claude_model`, `acp_additional_allowed_agents` →
> `additional_agents`. The old `terminal_ui` section is dissolved and
> `enable_terminal` is **retired**: the web terminal is always on (it is the
> Ingress maintenance/repair surface); only `terminal_port` remains
> configurable.

> **Update note (pre-0.7.13.30 configs):** installs whose stored options still
> use the flat layout (or the previous section layout) must have those options
> migrated once **after the container update has been installed but before/at
> first start** — see DEPLOYMENT.md "Options sections migration" for the
> verified sequence (update → Supervisor API options POST → start; a premature
> options POST against the old installed schema is silently destructive). The
> app keeps reading both layouts (`run.sh` "Options layout normalization"), but
> the new schema requires the sectioned shape in the stored options, and the
> Supervisor rewrites options.json from its stored, schema-validated copy on
> every start.

### General

| Option | Type | Default | Description |
|---|---|---|---|
| `timezone` | string | `Europe/Berlin` | Timezone for the app (e.g., `America/New_York`, `Europe/London`) |

### Gateway / Network

| Option | Type | Default | Description |
|---|---|---|---|
| `gateway_mode` | `local` / `remote` | `local` | **local**: run gateway in this app. **remote**: connect to an external gateway |
| `gateway_remote_url` | string | _(empty)_ | Remote gateway WebSocket URL used when `gateway_mode: remote` (example: `ws://192.0.2.20:18789` or `wss://gateway.example.com:443`) |
| `gateway_port` | int | `18789` | Port for the gateway. Only applies when `gateway_mode` is `local` |
| `network_mode` | `ingress_only` / `lan_http` / `lan_https` / `reverse_proxy` / `tailnet_serve` / `tailnet_funnel` | `ingress_only` | **Single source of truth** for gateway bind/auth/TLS presets. See [Accessing the Gateway Web UI](#4-accessing-the-gateway-web-ui) |
| `gateway_public_url` | string | _(empty)_ | Public URL for the "Open Gateway Web UI" button. Auto-constructed in `lan_https` mode if empty. Example: `https://192.0.2.119:18789`. In newer versions this origin is also merged into `gateway.controlUi.allowedOrigins` to reduce reverse-proxy origin errors. |
| `enable_openai_api` | bool | `false` | Enable the OpenAI-compatible `/v1/chat/completions` endpoint. Required for [Assist pipeline integration](#6c-assist-pipeline-integration-openai-api) |
| `gateway_trusted_proxies` | string | _(empty)_ | Comma-separated trusted proxy IP/CIDR list used with `network_mode: reverse_proxy`. Independently of this, the app always ensures the loopback pair (`127.0.0.1`, `::1`) and the Home Assistant supervisor range (`172.30.32.0/23`) are present, because the bundled nginx ingress is the proxy in front of the gateway and must be attributable (otherwise every gateway-authenticated route answers `403 proxy_attribution_required` once forwarding headers are present). Operator entries are preserved, never removed. |
| `mdns_mode` | `off` / `minimal` / `full` | `minimal` | mDNS/Bonjour advertisement for the gateway. When enabled, the mDNS hostname is always also bound to the TLS certificate (DNS SAN, valid for IPv4 and IPv6, plus stable global IPv6 addresses as IP SANs) and added to `gateway.controlUi.allowedOrigins` as `https://<host>.local:<port>`. Set to `off` to disable advertisement entirely. |
| `mdns_host_name` | string | `openclaw` | Hostname to advertise (without `.local`) and to bind certificate and allowed origins to. Example: `openclaw` → reachable as `https://openclaw.local:18789`. |
| `mdns_backend` | `avahi` / `bonjour` | `avahi` | **v0.7.13.57.** Which advertiser publishes `<mdns_host_name>.local`. `avahi`: avahi-daemon advertises the host and the `_openclaw-gw._tcp` service on the interface holding the IPv4 default route only, IPv4 only — LAN clients receive exactly one usable answer. `bonjour`: the previous behaviour (OpenClaw's bundled ciao advertiser on all interfaces, incl. Docker bridges and IPv6). Ignored when `mdns_mode` is `off`. |
| `gateway_additional_allowed_origins` | string | _(empty)_ | Comma-separated additional origins merged into `gateway.controlUi.allowedOrigins` in `lan_https` mode (example: `https://ha.example.com:8443,capacitor://localhost`). |
| `controlui_disable_device_auth` | bool | `true` | Controls `gateway.controlUi.dangerouslyDisableDeviceAuth` in `lan_https` mode. **ON (recommended):** skip per-device pairing approval, avoid error 1008 on LAN HTTPS, token auth still required. **OFF:** enforce per-device pairing prompts (stricter, but more friction). |
| `gateway_env_vars` | list of `{name, value}` | `[]` | Environment variables exported to the gateway process at startup. UI format: list entries with `name` and `value` (example: `name=OPENAI_API_KEY`, `value=sk-...`). Limits: max 50 vars, key length 255, value length 10000. Reserved runtime keys are blocked (for example `PATH`, `HOME`, `NODE_OPTIONS`, `NODE_PATH`, `OPENCLAW_*`, proxy vars). Legacy string/object formats are still accepted for backward compatibility. |
| `nginx_log_level` | `full` / `minimal` | `minimal` | Nginx access log verbosity. `minimal` suppresses repetitive Home Assistant health-check and polling requests (`GET /`, `GET /v1/models`). `full` logs everything. |

### Terminal

| Option | Type | Default | Description |
|---|---|---|---|
| `terminal_port` | int | `7681` | External port for the terminal (ttyd). Change if 7681 conflicts. Range: 1024-65535 |

> **The web terminal is not optional (v0.7.13.30):** it is always present and
> working via the Ingress — the maintenance/repair surface and the operator CLI
> escape hatch. There is no `enable_terminal` switch anymore; only the external
> port is configurable. (Still true: the terminal is the default tab and starts
> before the gateway, so it stays reachable during slow startup.)

### UI surfaces

| Option | Type | Default | Description |
|---|---|---|---|
| `enable_webui` | bool | `true` | Show the WebUI tab on the app landing page |
| `enable_docs` | bool | `true` | Show the Docs tab on the app landing page |

> The OpenClaw TUI tab was removed in v0.7.12.1. The bash terminal replaces it as the fallback surface.

### Security & Tokens

| Option | Type | Default | Description |
|---|---|---|---|
| `homeassistant_token` | string | _(empty)_ | **Way 1:** HA long-lived access token for the Home Assistant API, Assist-related API access and scripts/skills. Saved to `/config/secrets/homeassistant.token`. **Not used for MCP.** |
| `ha_official_mcp_url` | string | _(empty)_ | **Way 2:** official Home Assistant MCP URL ending in `/api/mcp` or `/api/mcp/<api_id>`. Uses OpenClaw OAuth 2.0/PKCE and one interactive consent in the Control UI. An empty value uses the default `http://homeassistant.local:8123/api/mcp`. |
| `ha_official_mcp_enabled` | bool | `false` | **Way 2:** switch for the official Home Assistant MCP server. Independent of way 3; while it is off no official entry is written. |
| `mcp_urls` | string | _(empty)_ | **Way 3:** comma-separated list of community/custom MCP connect URLs. The secret is part of each URL, so treat the whole field as a secret. Every URL becomes its own MCP server, named `ha-mcp-<host>`. |
| `mcp_enabled` | bool | `true` | **Way 3:** switch for the community/custom MCP servers. Without a URL in `mcp_urls` the way does nothing. |
| `http_proxy` | string | _(empty)_ | Optional outbound proxy URL for HTTP/HTTPS requests from OpenClaw and Node tools. Example: `http://198.51.100.1:3128` |

### Maintenance

| Option | Type | Default | Description |
|---|---|---|---|
| `gateway_log_to_console` | bool | `false` | Mirror gateway stdout/stderr to the HA app log window (default: gateway logs go to `/config/clawd/logs/gateway_startup.log` only) |
| `gateway_log_level` | `off` / `info` / `debug` | `info` | Gateway log verbosity |
| `trace_log_to_console` | bool | `false` | Mirror trace output to the HA app log window (default: trace logs go to `/config/clawd/logs/trace_startup.log` only) |
| `runtime_apt_packages` | string | _(empty)_ | Space-separated apt packages installed at container startup (reinstalled each restart; example: `ffmpeg postgresql-client`) |
| `custom_init_script` | string | _(empty)_ | Path to an executable, idempotent init script that runs before OpenClaw starts (mounted via `/config/` or `/share/`; example: `/share/scripts/my-init.sh`) |

### OpenClaw 2026.9.x controls

| Option | Type | Default | Description |
|---|---|---|---|
| `blocked_hostnames` | string | _(empty)_ | Comma-separated hostnames blocked from outbound SSRP. Empty allows all (example: `router.lan,198.51.100.254`) |

### Discovery & coding agents

| Option | Type | Default | Description |
|---|---|---|---|
| `mdns_mode` | `off` / `minimal` / `full` | `minimal` | **Moved to the Gateway / Network section above** (the legacy keys under `logging_diag` still work but are ignored when the `gateway_ext` values are set). |
| `mdns_host_name` | string | `openclaw` | **Moved to the Gateway / Network section above.** |
| `mdns_backend` | `avahi` / `bonjour` | `avahi` | New in v0.7.13.57 — see the Gateway / Network section above. |

### Harness group (coding backends, v0.7.13.30 — renamed & re-grouped)

All of these live in the collapsible `harness` section (top-level switches
`acpx_enabled` / `harness_config_writer_enabled` sit above it). The backend is
any OpenAI-compatible API — not just Ollama. Old names still coalesce on read.

The two ACP switches — `acpx_enabled` and `harness_config_writer_enabled` —
default OFF. `acpx_enabled` is the MASTER gate: with it off, no writer deploy or
config transfer happens and the ACPX npm project is not initialized. With it on,
the writer still requires its own opt-in.
Without `harness_base_url` every value in
this group is INERT — only the switches apply.

| Option | Type | Default | Description |
|---|---|---|---|
| `acpx_enabled` | bool | `false` | Top level. MASTER gate for the ACP surface: `false` = no writer deploy/config transfer or ACPX initialization; `true` = installs the persistent, pinned ACPX/harness npm project and enables the reference-worker allowlist (`codex`, `claude`, `opencode`, `pi`). Existing operator agents are preserved; no coordinator or `openclaw` entry is generated |
| `harness_config_writer_enabled` | bool | `false` | Top level. Deploy + register the bundled harness-config-writer plugin. Fine switch within the `acpx_enabled` master gate; needs `harness_base_url` to generate anything (empty base URL = complete no-op). Generated entries are refreshed on every boot; since v0.7.13.60 **add-on options win over hand edits** (previous hand-set values are logged on overwrite) |
| `harness_base_url` | string | _(empty)_ | Backend endpoint for all local-provider harnesses (any OpenAI-compatible API, e.g. `http://198.51.100.20:11434`). Used by the ACPX wrappers when no real `ANTHROPIC_API_KEY`/`OPENAI_API_KEY` is set (ignored per provider once real keys exist in `gateway_env_vars`). Doubles as the harness-config-writer ACTIVATOR: empty = nothing generated. Built-in fallback when unset: `http://localhost:11434` |
| `harness_api_key` | string | _(empty)_ | API key handed to generated harness entries (shared writer default) |
| `harness_model` | string | _(empty)_ | Compatibility input for writer-generated entries. Per-harness option > this shared value > gateway default. Canonical model ownership is the HCW harness entry; see the one-release deprecation shim below |
| `utility_model` | string | _(empty)_ | Override for `agents.defaults.utilityModel` in `openclaw.json` (internal gateway utility callouts, e.g. the session observer). UNSET = no write (operator owns the value) |
| `harness_opencode_model` | string | *(empty)* | Compatibility model override for OpenCode. Empty = shared model, then gateway default; no hidden add-on model default |
| `harness_claude_model` | string | *(empty)* | Compatibility model override for Claude Code. Feeds the writer and ambient `ANTHROPIC_MODEL` fallback; the ambient no-key fallback remains `glm-5.3-flash:cloud` |
| `harness_codex_model` | string | *(empty)* | Compatibility model override for Codex. Empty = shared model, then gateway default; no hidden add-on model default |
| `harness_pi_model` | string | *(empty)* | Compatibility model override for Pi. Empty = shared model, then gateway default; no hidden add-on model default |
| `harness_excluded_agents` | string | *(empty)* | Comma-separated harness ids excluded from the shared defaults above (e.g. `codex,opencode`) |
| `additional_agents` | string | *(empty)* | Comma-separated extra ACP harness names to allow besides the reference workers `claude`/`codex`/`opencode`/`pi` (see [Custom ACP harnesses](#6f-custom-acp-harnesses-advanced)) |

---

## 6. Use Case Guides

### How harness env config reaches the agent (since v0.7.13.60)

The add-on writes each harness's env to `/config/.openclaw/acpx/harness-env/<id>.env`. Since v0.7.13.60 the add-on also generates a tiny POSIX wrapper `/config/.openclaw/acpx/harness-env/<id>.sh` per harness and points
`plugins.entries.acpx.config.agents.<id>.command` at it (only if the harness binary is installed). The wrapper sources the `.env` file and execs the real CLI — so per-harness environment (model, base URL, API key) actually reaches the process. Disabling `harness_config_writer_enabled` removes the wrappers and restores the previous acpx command entries. Harnesses without an installed binary are skipped with an INFO log.

### 6a. LAN Access Setup

This is the most common setup — accessing the Gateway Web UI from a browser on your local network (including phones and tablets).

> **Since OpenClaw v2026.2.21**, the Control UI requires a secure context (HTTPS or localhost). Use the `network_mode` option for easy setup.

#### Option 1 — Built-in HTTPS proxy (recommended)

1. Go to **Settings → Apps → OpenClaw Assistant → Configuration**
2. Set `network_mode`: **lan_https**
3. Restart the app
4. Click the **Open Gateway Web UI** button — it uses HTTPS automatically

**Phone/tablet (one-time):** Click **Download CA Certificate** on the landing page, then install it on your device for trusted access without browser warnings.

#### Option 2 — External reverse proxy

1. Go to **Settings → Apps → OpenClaw Assistant → Configuration**
2. Set these options:

| Option | Value |
|---|---|
| `network_mode` | **reverse_proxy** |
| `gateway_trusted_proxies` | **127.0.0.1,198.51.100.0/24** |
| `gateway_public_url` | `https://<your-domain>` |

3. Configure your reverse proxy to forward HTTPS to `<HA-IP>:18789`
4. Restart the app

**Security note**: Always use HTTPS for Control UI access. The `lan_https` mode handles this automatically; for reverse proxy setups, ensure your proxy terminates TLS.

#### Using `openclaw.local` (mDNS)

When `mdns_mode` is not `off`, the app advertises itself on the LAN as `<mdns_host_name>.local` (default `openclaw.local`).
Clients with a built-in mDNS resolver (Windows 10+, macOS, iOS, Android, most Linux desktops) can then use `https://openclaw.local:18789`
in `lan_https`/`lan_http` mode without knowing the IP address.

**Since v0.7.13.57** the advertisement is published by `avahi-daemon` (`mdns_backend: avahi`) and limited to the primary LAN interface
with IPv4 addresses only. Earlier releases advertised through OpenClaw's bundled Bonjour responder, which published every address of the
host (Docker bridge networks and IPv6 addresses included); clients that picked one of those addresses got "not found" or a timeout.
See [Troubleshooting: `openclaw.local` does not resolve](#openclawlocal-does-not-resolve-or-connect).

### 6b. Remote Gateway Mode

If you have an OpenClaw gateway running on a different machine (e.g., a more powerful server), you can configure this app to connect to it instead of running its own.

1. Set `gateway_mode`: **remote**
2. Set `gateway_remote_url` in app configuration (example: `wss://gateway.example.com:443`)
3. Restart the app

When `gateway_mode` is `remote`:
- The app does **not** start a local gateway process
- The app writes `gateway.remote.url` from `gateway_remote_url` on startup
- `gateway_port` is ignored
- The terminal and landing page still work normally
- You still need the remote gateway's auth token

### 6c. Assist Pipeline Integration (OpenAI API)

OpenClaw's Gateway exposes an **OpenAI-compatible Chat Completions endpoint** (`POST /v1/chat/completions`). This lets you use OpenClaw as a **conversation agent** in Home Assistant's Assist pipeline — enabling voice control, automations, and smart home commands.

There are two ways to connect it to Home Assistant:

---

#### Option 1 — OpenClaw Integration (recommended)

The **native OpenClaw integration** provides auto-discovery, a Lovelace chat card, voice mode, tool invocation services, and status sensors — all in one package.

> **Note:** The integration is a **third-party companion project** by [@techartdev](https://github.com/techartdev). It is not part of this app repository — install it from its own repository.

**Step 1 — Enable the endpoint**

In the app configuration, set `enable_openai_api`: **true**, then restart.

Or via terminal:
```sh
openclaw config set gateway.http.endpoints.chatCompletions.enabled true
```

**Step 2 — Install the OpenClaw integration**

Via HACS:
1. In HACS, add as a custom repository:
   - Repository: `https://github.com/techartdev/OpenClawHomeAssistantIntegration`
   - Category: **Integration**

**Step 3 — Add the integration**

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **OpenClaw**
3. If the app is running locally, it will be **auto-discovered** — just click Submit
4. If connecting to a remote instance, fill in host, port, token, and SSL settings manually

> **`lan_https` mode**: The integration auto-detects this and connects to the internal gateway port on loopback — no certificate setup needed for local apps.

**Step 4 — Set as conversation agent**

1. Go to **Settings → Voice Assistants**
2. Edit your assistant (or create a new one)
3. Under **Conversation agent**, select **OpenClaw**

**Step 5 — Expose entities**

Go to **Settings → Voice Assistants → Expose** and toggle on the entities you want OpenClaw to control.

**Step 6 — Add the chat card (optional)**

The integration auto-registers a Lovelace card. Add it to any dashboard:
```yaml
type: custom:openclaw-chat-card
```

The card includes message history, typing indicator, voice input, wake-word support, and TTS responses.

> **Works with standalone OpenClaw too.** The integration doesn't require the HA app — it connects to any reachable OpenClaw gateway over HTTP/HTTPS. See the [integration repository](https://github.com/techartdev/OpenClawHomeAssistantIntegration) for remote connection details.

---

#### Option 2 — Extended OpenAI Conversation (alternative)

If you prefer to use the [Extended OpenAI Conversation](https://github.com/jekalmin/extended_openai_conversation) integration instead:

**Prerequisites:**
- [HACS](https://hacs.xyz/) installed on your Home Assistant

**Step 1 — Enable the endpoint**

In the app configuration, set `enable_openai_api`: **true**, then restart.

Or via terminal:
```sh
openclaw config set gateway.http.endpoints.chatCompletions.enabled true
```

**Step 2 — Install Extended OpenAI Conversation**

1. In HACS, add as a custom repository:
   - Repository: `https://github.com/jekalmin/extended_openai_conversation`
   - Category: **Integration**
2. Install and restart Home Assistant

**Step 3 — Configure the integration**

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Extended OpenAI Conversation**
3. Configure:
   - **API Key**: your gateway token — run `jq -r '.gateway.auth.token' /config/.openclaw/openclaw.json` in the terminal
   - **Base URL**: `http://127.0.0.1:18789/v1`
   - **API Version**: leave empty
   - **Organization**: leave empty
   - **Skip Authentication**: **true**

> If using `network_mode: lan_http` or `network_mode: lan_https`, you can also use `http://<your-ha-ip>:18789/v1` — this allows other HA instances on your network to connect too.

**Step 4 — Set as conversation agent**

1. Go to **Settings → Voice Assistants**
2. Edit your assistant (or create a new one)
3. Under **Conversation agent**, select **Extended OpenAI Conversation**

**Step 5 — Expose entities**

Go to **Settings → Voice Assistants → Expose** and toggle on the entities you want OpenClaw to control.

You can now use Assist (voice or text) and OpenClaw will handle conversations, control devices, answer questions, and create automations.

### 6d. Browser Automation (Chromium)

The app includes **Chromium** for browser-based automation tasks. OpenClaw can use it for web scraping, form filling, website testing, and other browser automation skills.

### 6d-mcp. Home Assistant connections (API and MCP)

The app connects to Home Assistant through its API for scripts/Assist or through the **Model Context Protocol (MCP)** for entity, service and automation tools. Choose the independent connection ways you need below.

#### Three ways to connect to Home Assistant

The add-on configuration supports three independent connection ways. An empty option disables only its own way and produces no status line for it. **There is no silent fallback between the ways:** a failed OAuth login never selects the community server, the long-lived API token, a Supervisor token, LLMAT, or another credential.

| Way | Option | Credential | What it enables | Verification |
|---|---|---|---|---|
| **1 — Home Assistant API** | `homeassistant_token` | Home Assistant long-lived access token, stored with mode `0600` | HA API, Assist-related API access and scripts/skills; **not MCP** | Token file exists and an HA API/Assist call succeeds |
| **2 — official MCP** | `ha_official_mcp_enabled` plus `ha_official_mcp_url` (empty uses the default `http://homeassistant.local:8123/api/mcp`) | OAuth 2.0/PKCE after one interactive consent; OpenClaw owns the stored OAuth credentials | Official Home Assistant MCP server as `mcp.servers.ha-official` | `openclaw mcp status --verbose` and the server's tools in the catalog |
| **3 — community/custom MCP** | `mcp_enabled` plus `mcp_urls` (comma-separated list of connect URLs) | The secret inside each URL; the whole field is a secret | One native MCP server per URL, named `ha-mcp-<host>` | `openclaw mcp status --verbose` and the servers' tools in the catalog |

**A Home Assistant long-lived access token is not an MCP credential for way 2 and returns HTTP 401 at the official MCP endpoint.** `homeassistant_token` remains dedicated to way 1. Neither it nor the Supervisor token is copied into either MCP definition.

##### Way 1 — Home Assistant API (long-lived token)

- Create a long-lived access token in the Home Assistant profile and paste it into `homeassistant_token`; no MCP switch is needed.
- At startup the app writes it to `/config/secrets/homeassistant.token` under a local `umask 077` and emits one secret-free way-1 status line; an empty token writes neither file nor status.
- The app deliberately does not probe this token during startup, because repeated authentication failures can trigger Home Assistant IP bans.
- Verify with `test -s /config/secrets/homeassistant.token` and an actual HA API/Assist operation; the token value must not be printed or pasted into logs.

##### Way 2 — official Home Assistant MCP (OAuth 2.0/PKCE)

- Enable Home Assistant's `mcp_server` integration and use `http://<ha>:8123/api/mcp` or an individual `/api/mcp/<api_id>` URL whose base exactly matches HA's reachable internal/external URL; `/api/mcp` normally needs an administrator, while `/api/mcp/assist` is the admin-free device-control API.
- Switch way 2 on with `ha_official_mcp_enabled` and set `ha_official_mcp_url` to that URL; an empty value uses the default `http://homeassistant.local:8123/api/mcp`. Restart the app afterwards.
- The app writes `ha-official` with Streamable HTTP, `auth: "oauth"` and bounded timeouts. It never sends a long-lived-token initialize probe to this endpoint.
- **OAuth client identity:** Home Assistant validates the OAuth client the IndieAuth way — the redirect URI has to share scheme and netloc with the client ID, or the client ID URL has to advertise the redirect. OpenClaw's published client points at loopback addresses a browser on the LAN cannot reach, so the app serves its own **client ID metadata document** at `/oauth/client-metadata.json` on the gateway's own HTTPS origin and points `oauth.clientMetadataUrl` and `oauth.redirectUrl` at that origin. The document is regenerated on every boot because it carries the origin. The gateway fetches it over its own HTTPS origin, which uses the locally generated certificate — the app therefore trusts the local CA (`NODE_EXTRA_CA_CERTS`). The local CA is generated once and persists in `/config/certs`, so this stays valid across restarts and updates.
- Complete the one-time interactive consent in the **Control UI**: **Settings → MCP → Sign in** for `ha-official`, approve access in the browser, then return to Settings. The terminal command `openclaw mcp login ha-official` exists but is an **offline-only** operation: it requires exclusive state ownership and therefore a stopped Gateway, so it cannot run inside the running app. The startup status line points at the Control UI page instead.
- OpenClaw stores OAuth and refresh state in `state/openclaw.sqlite` (`mcp_oauth_stores`), not in the server definition. Startup emits only the way-2 result class and the Control UI hint when needed, never raw CLI output, token values or URLs.
- Verify with `openclaw mcp status --verbose`; repeat the same consent after revoked or expired authorization. The probe command `openclaw mcp doctor --probe` is offline-only as well and is not part of the startup path.

##### Way 3 — community/custom MCP servers (URL list)

- Install a community or custom MCP server (for example [`homeassistant-ai/ha-mcp`](https://github.com/homeassistant-ai/ha-mcp)) and copy its exact client connect URL into `mcp_urls`. Several servers are separated by **commas**; treat the whole field like a password, because the secret is part of each URL.
- Leave `mcp_enabled` on (it is on by default). It has no effect without a URL in the list.
- At startup the app sends a bounded MCP `initialize` request to each URL in turn. Only HTTP 200 permits registration; a URL that does not answer is reported without printing the URL or the secret, is not registered, and leaves every existing OpenClaw MCP entry unchanged.
- After a successful probe the app writes one native entry per URL. The name is derived from the host: `ha-mcp-<host>` with dots replaced by dashes (for example `ha-mcp-192-168-178-68`); a second URL on the same host continues as `ha-mcp-<host>-2`.
- Verify with `openclaw mcp status --verbose` and the servers' HA tools in the agent catalog.

#### Registry safety and automatic setup

Ways 2 and 3 have separate switches and share neither credentials nor registration state. Each empty URL is a complete no-op for its own way. The app writes only its named entries in `/config/.openclaw/openclaw.json` under `mcp.servers`; foreign entries and their original bytes remain untouched. Identical definitions cause no write. A different same-named entry without the app's ownership marker is user-managed and is not replaced. Startup performs no separate MCP client installation or repair and writes no secondary registry.

#### Manual setup

If you prefer to configure MCP manually (or a way is switched off), use OpenClaw **Settings → MCP**:

1. For way 2, add a Streamable HTTP server named `ha-official` with the official `/api/mcp` or `/api/mcp/<api_id>` URL and OAuth authentication. Complete the consent there with **Sign in**.
2. For way 3, add one Streamable HTTP server per community server, named `ha-mcp-<host>`, with the complete connect URL including its secret path.
3. Save the definition, then verify it with `openclaw mcp status --verbose`.

After successful discovery, the Home Assistant tools appear directly in the agent's tool catalog. No secondary client registry or manual entity-refresh command is required.

#### Verifying MCP works

After setup, ask OpenClaw something like:
- _"Turn off the living room lights"_
- _"What’s the temperature of the bedroom sensor?"_
- _"List all entities in the kitchen"_

If OpenClaw can execute HA actions, MCP is working. Check registration, authorization and live tool discovery with `openclaw mcp status --verbose` and the way-specific doctor command above. Once the selected server is connected, restart the agent session if it has an older tool snapshot.

The image also bundles `mcporter` for OpenClaw's `mcporter` skill. That skill can still use arbitrary MCP servers ad hoc, including by complete server URL. This is an OpenClaw capability, not an add-on Home Assistant registration feature; MCP auto-configuration never writes mcporter's registry.

#### Troubleshooting MCP

| Symptom | Fix |
|---|---|
| A configured way-3 URL is not registered because the initialize probe failed | Check the complete community-server URL and connectivity. The URL list is comma-separated; every entry is probed on its own. Every existing registry entry remains unchanged after failure. |
| `ha_official` reports `authorization-required` | Run `openclaw mcp login ha_official` in the app terminal and complete browser consent. Repeat after revoked/expired authorization; no other credential or server is substituted. If the CLI requests exclusive/stopped Gateway state, follow its stop-and-retry guidance during a maintenance window. |
| Way-2 OAuth discovery fails or Home Assistant bans repeated attempts | Use the exact reachable HA internal/external base URL and correct proxy/issuer mismatch before retrying. Do not loop login/probe attempts; check Home Assistant's `ip_bans.yaml` only if HA reports a ban. |
| `/api/mcp` denies access after login | Use an administrator account, or deliberately choose `/api/mcp/assist` for the admin-free device-control API. Other individual APIs may still require an administrator. |
| An existing `ha` or `ha_official` entry is reported as unowned | It is user-managed and is not replaced. Review or rename it manually before asking the app to manage that exact name. |
| Way-3 MCP registration fails with an auth error | Confirm the community-server secret URL in `mcp_urls`. Do not use a Home Assistant long-lived token for official `/api/mcp`; that way requires OAuth. |
| OpenClaw doesn’t see HA entities | Run `openclaw mcp status --verbose` and `openclaw mcp doctor ha --probe` (or `ha_official`). Complete `openclaw mcp login ha_official` if requested, then confirm that the server's HA tools appear in the agent's tool catalog. |
| Model says “what’s MCP?” | Switch to a more capable model for the initial session (see below) |

#### Model requirements

MCP setup requires an AI model that understands tool/skill invocation. Budget models (e.g. Gemini 2.5 Flash) may struggle with the initial MCP discovery. For the **first-time setup**, use a capable model (e.g. Gemini 3.1 Pro, Claude Sonnet 4, GPT-4.1). After MCP is configured, you can switch back to a cheaper model for daily use.

To enable it, add to `/config/.openclaw/openclaw.json`:

```json
{
  "browser": {
    "enabled": true,
    "headless": true,
    "noSandbox": true
  }
}
```

> **Note**: `noSandbox` is required inside Docker containers due to security namespace restrictions.

### 6e. Google Sheets / Google APIs (gog OAuth)

Some OpenClaw skills use [gog](https://github.com/deftdawg/gog) to interact with Google APIs (Sheets, Drive, etc.). Because the app runs inside a container, the standard browser-based OAuth flow won't work — the localhost redirect can't reach your PC. Use the **manual** flow instead.

#### Step 1 — Prepare OAuth credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/) → **APIs & Services → Credentials**
2. Create an **OAuth 2.0 Client ID** (type: **Web application**) or use an existing one
3. In the client's **Authorized redirect URIs**, add: `http://localhost:1`
4. Download the client JSON file and copy it into the app:
   ```sh
   # From your PC, copy the file to the HA config directory
   # Then in the app terminal:
   mkdir -p /config/secrets
   # Place the downloaded JSON as:
   /config/secrets/gmail_oauth_client.json
   ```

#### Step 2 — Register credentials with gog

```sh
gog auth credentials /config/secrets/gmail_oauth_client.json
```

This tells gog where to find your OAuth client configuration.

#### Step 3 — Authorize with `--manual`

```sh
gog auth add your-email@gmail.com --services sheets --manual
```

The `--manual` flag avoids the localhost redirect problem. gog will:

1. Print an authorization URL — **open it in your PC's browser**
2. Sign in with your Google account and grant access
3. You'll be redirected to a URL starting with `http://localhost:1?...` — the page will fail to load, **that's expected**
4. **Copy the full URL** from your browser's address bar
5. Paste it back into the app terminal when prompted
6. If prompted for a **passphrase**, enter one to encrypt the stored token (remember it — you'll need it if gog asks again)

#### Step 4 — Verify

```sh
gog auth list
```

You should see your account listed with the `sheets` service.

> **Why `--manual`?** The default OAuth flow starts a temporary HTTP server on localhost to receive the callback. Since the app runs on your HA device (not your PC), the browser redirect to `localhost` can't reach the app's server. The `--manual` flag skips the local server and lets you paste the redirect URL directly.



### 6f. Memory & Embeddings Configuration

The "Memory Search" feature allows OpenClaw to perform semantic searches over its knowledge base. This requires an **Embedding Provider** to convert text into vectors.

#### 1. Local Embeddings (Recommended for HAOS)
The Home Assistant App comes pre-bundled with `node-llama-cpp`. This allows the assistant to generate embeddings locally on your hardware without any external API calls.

- **Requirement:** No additional installation needed (included in the image).
- **Configuration:** In your `openclaw.json`, set the provider to:
  ```json
  "memorySearch": {
    "provider": "local",
    "model": "nomic-embed-text:latest",
    "enabled": true
  }
  ```
- **Pros:** 100% private, no external latency, works offline.

#### 2. Remote Ollama (Hybrid Approach)
If you have a dedicated server running Ollama (e.g., a powerful PC in your network), you can offload the embedding work to that server.

- **Requirement:** A running Ollama instance with the `nomic-embed-text` model.
- **Configuration:**
  ```json
  "memorySearch": {
    "provider": "ollama",
    "model": "nomic-embed-text:latest",
    "baseUrl": "http://<your-ollama-ip>:11434",
    "enabled": true
  }
  ```
- **Pros:** Better performance on weak hardware (Raspberry Pi), shared model across multiple services.

#### 3. Cloud Providers (External APIs)
For users who prefer not to host their own models, commercial APIs (like OpenAI) can be used.

- **Requirement:** Valid API Key.
- **Configuration:**
  ```json
  "memorySearch": {
    "provider": "openai",
    "model": "text-embedding-3-small",
    "apiKey": "***",
    "enabled": true
  }
  ```
- **Pros:** Highest quality embeddings, zero local resource usage.

---

### 6f. Custom ACP harnesses (advanced)

The add-on contributes exactly four reference workers to `acp.allowedAgents`:
`codex`, `claude`, `opencode` and `pi`. It does not add `openclaw` and never
creates a coordinator agent. A coordinator created by onboarding remains
operator-owned; when one already exists, the same four workers are unioned into
its `subagents.allowAgents` list.

#### Model overrides

For writer-generated harness entries, model precedence is:

1. the per-harness option (`harness_codex_model`, `harness_claude_model`,
   `harness_opencode_model` or `harness_pi_model`);
2. the shared `harness_model`;
3. `agents.defaults.model.primary` from `openclaw.json`.

Codex, OpenCode and Pi have no hidden add-on model default. Claude additionally
has the ambient `ANTHROPIC_MODEL` compatibility fallback in `run.sh` when no
real Anthropic credential is configured. Options are used only with a configured
`harness_base_url`; an existing operator-owned HCW harness entry always wins.

#### Additional allowed agents

`additional_agents` accepts a comma-separated list of additional harness names
(e.g. `gemini,qwen`). These names are unioned into `acp.allowedAgents` and, if
onboarding already created a coordinator, its `subagents.allowAgents`.

Both lists are **operator-owned**: the app appends missing values and never
truncates an existing list. An operator-created `openclaw` or other entry is
therefore preserved even though the add-on does not contribute it.

Each allowed custom agent also needs a matching agent in the OpenClaw roster
with `runtime.type: "acp"` in `agents.entries`. Set `runtime.acp.agent` to the
harness name, for example:

```json
"agents": {
  "entries": {
    "gemini-review": {
      "runtime": { "type": "acp", "acp": { "agent": "gemini", "mode": "persistent" } }
    }
  }
}
```

#### Persistent harness CLI installation

With `acpx_enabled` on, the helper maintains the npm project at
`/config/.openclaw/acpx/.node_project`. Installs are idempotent and the package
pins are explicit. Verified executables are symlinked into
`/config/.node_global/bin`, which `run.sh` already places on `PATH`; existing
operator binaries or symlinks there are never overwritten. In addition to ACPX
and OpenCode, the project carries these vendor-verified CLI packages. The
separate native Codex plugin is not installed: Codex keeps running through the
ACP harness, whose dependency tree supplies the Codex adapter and CLI, and the
add-on still writes native Codex configuration for clients that read
`CODEX_HOME`, notably direct Codex CLI use:

| Harness | npm package | Pin |
|---|---|---|
| Pi | `@mariozechner/pi-coding-agent` | `0.73.1` |
| Copilot | `@github/copilot` | `1.0.129` |
| Kilo | `@kilocode/cli` | `7.11.3` |
| Qwen | `@qwen-code/qwen-code` | `0.35.1` |
| Gemini | `@google/gemini-cli` | `0.74.1` |
| Droid | `@factory/cli` | `1.44.1` |
| iFlow | `@iflow-ai/iflow-cli` | `0.5.19` |

#### Codex configuration ownership

The harness-config-writer is the single add-on-owned writer of the native Codex
configuration. It writes `config.toml`, `model-catalog.json` and an
install-if-missing `auth.json` to `CODEX_HOME`, or to `$HOME/.codex` when
`CODEX_HOME` is unset (`/config/.codex` in the add-on). The standard TOML
includes direct-CLI profiles, the model-catalog reference and the Codex native
post-turn compaction threshold.

That configuration is what the Codex client uses when it reads the Codex home
at process start: the provider endpoint and the credentials come from there,
and the model line is the client default. For an ACP session the adapter
passes the model selected in the picker into the turn, so the picker selection
is what runs; the provider endpoint comes from the written home and the adapter
can override it through the ACP provider surface. The Gateway agent entry
supplies the model label of an ACP session and its fallback chain, and ACPX
starts the Codex adapter, hands over the credentials through the environment and
owns the compaction of ACP sessions.

Ordering matters: the Codex client reads its home when it starts and ACPX
prepares itself when the plugin loads, so a changed Codex configuration
reaches Codex clients after a Gateway restart.

ACPX's auth bridge reads `CODEX_API_KEY` or `OPENAI_API_KEY` when the adapter
starts and writes the isolated `auth.json`. For a writer-managed Codex entry,
the plugin supplies its configured API key (or the local-provider placeholder)
as `CODEX_API_KEY` only when neither operator variable is already present.

OpenClaw 2026.11.6 (the release that was live when this was last verified) has no
safe plugin-initiated ACPX reload API. The same was not re-verified for the
pinned OpenClaw 2026.11.10, so treat a gateway restart as mandatory until it is.
After changing the harness entry or Gateway provider mapping, restart the gateway so the ACP
session is rebuilt with the updated selection. A native-TOML-only edit does not
change the model of an ACP session, because that comes from the picker; the
provider endpoint of the Codex client does come from this file, and the adapter
may override it through the ACP provider surface. For Codex over ACP, compaction is
governed by ACPX and the native OpenClaw ACP compaction path. The threshold in
the standard Codex TOML is for direct Codex CLI use; OpenClaw 2026.11.6 exposes
compaction API types, but no native OpenClaw configuration key for an ACP
compaction threshold.

Kiro is different: ACPX expects the vendor executable `kiro-cli`, but the public
npm artifact with that name is only a placeholder exposing `kirox`. The helper
therefore never guesses a Kiro package. It detects `kiro-cli` on `PATH` (or in
the project bin directory) and logs a loud warning with the required executable
name when it is absent. Install Kiro only through the vendor-supported channel.

#### One-release model-option deprecation shim (0.7.13.39)

For this compatibility release, the shared and four per-harness model options
remain readable with the precedence above. `harness_base_url`,
`harness_api_key`, `harness_excluded_agents` and `additional_agents` retain their
existing roles. To avoid two competing model authorities, treat
`plugins.entries['harness-config-writer'].config.harnesses.<id>.model` as the
canonical model source and migrate model overrides there now.

In this release, the old options are read only when the add-on generates or
refreshes its own harness writer entry. Operator-owned entries are never
overwritten, the per-harness > shared > gateway-default precedence is retained,
and existing allowlist entries are preserved.

The five model options remain available for compatibility. Use the harness
writer's model settings for new configurations; the legacy options may be
removed together in a later release.

---

## 7. Data Persistence & Skills

### What persists across app updates

| Data | Location | Persists across updates | Included in HA app backup |
|---|---|---|---|
| OpenClaw config | `/config/.openclaw/openclaw.json` | Yes | Yes |
| Managed/operator skills | `/config/.openclaw/skills/` | Yes | Yes |
| Bundled OpenClaw skills | Inside the pinned OpenClaw package | Replaced with the app image | Not a state-directory copy |
| Agent sessions & data | `/config/.openclaw/agents/` | Yes | Yes |
| ClawHub workspace | `/config/clawd/` | Yes | Yes |
| User-global npm/pnpm packages | `/config/.node_global/` | Yes | Yes |
| Pinned ACPX and harness CLIs | `/config/.openclaw/acpx/.node_project/` | Yes | Yes |
| Homebrew & brew-installed tools | `/config/.linuxbrew/` | Yes (synced on startup) | Yes |
| SSH keys | `/config/keys/` | Yes | Yes |
| Tokens | `/config/secrets/` | Yes | Yes |
| gog OAuth credentials | `/config/gogcli/` | Yes | Yes |
| TLS certificates (lan_https) | `/config/certs/` | Yes | Yes (CA persists; server cert regenerated if IP changes) |
| OpenClaw binary | `/usr/lib/node_modules/openclaw/` | **No** — reinstalled from image | No |

### How built-in and managed skills work

Bundled skills stay inside the pinned OpenClaw package and load directly from
that package. The startup does **not** copy them into the state directory and
does **not** replace the package skills directory with a symlink. Package-local
bundles therefore follow the app image and do not shadow later updates.

OpenClaw additionally loads managed skills from `/config/.openclaw/skills/` with
higher precedence. Existing operator-added or operator-edited files there are
preserved. If an old installation contains a copied bundled skill in that managed
directory, remove the copy when it should follow the bundled update again.

### How user-installed skills work

When you install a skill via the OpenClaw dashboard or `npm install -g`, the app
redirects global npm installs to `/config/.node_global/`. The pnpm global
directory is `/config/.node_global/pnpm/`. Both persist across updates and are
included in the HA app backup.

### How Homebrew persistence works

The startup syncs the image's Homebrew installation to `/config/.linuxbrew/` and
links `/home/linuxbrew/.linuxbrew/` to that persistent copy. User-installed brew
packages therefore survive image rebuilds and are included in the HA app backup.
Only Homebrew's regenerable caches under the separate `.cache` exclusion are
omitted.

## 8. Bundled Tools

The app image includes these tools, available in the terminal:

| Tool | Command | Notes |
|---|---|---|
| Git | `git` | Version control |
| Vim | `vim` | Text editor |
| Nano | `nano` | Text editor (beginner-friendly) |
| bat | `bat` (alias for `batcat`) | Syntax-highlighted `cat` |
| fd | `fd` (alias for `fdfind`) | Fast file finder |
| ripgrep | `rg` | Fast text search |
| curl | `curl` | HTTP client |
| jq | `jq` | JSON processor |
| Python 3 | `python3` | Scripting |
| Node.js 22 | `node` | JavaScript runtime |
| npm | `npm` | Node package manager |
| pnpm | `pnpm` | Fast Node package manager |
| Homebrew | `brew` | Package manager (optional — may not be available on all CPUs) |
| Chromium | `chromium` | Headless browser for automation |
| crawl4ai | `python3 -c 'import crawl4ai'` | Web crawling framework (Basis, ohne ML-Deps: kein torch/transformers/scipy). Shared Playwright Chromium. |
| CUPS | `cups` | Printing stack (AirPrint/IPP) |
| SANE | `scanimage` | Scanner stack (eSCL/AirScan/WSD) |
| SSH | `ssh` | Remote access |
| oc-cleanup | `oc-cleanup` | Interactive disk space monitor & cache cleanup helper |

### oc-cleanup

Run `oc-cleanup` from the app terminal to see an overview of disk usage and
selectively clear caches that accumulate over time:

```
$ oc-cleanup
```

The tool displays:

- **Disk usage** — total, used, available, and percentage for the overlay filesystem.
- **Cache sizes** — npm global cache, pnpm content store, OpenClaw data, Homebrew cellar, workspace, Python `__pycache__`, and `/tmp`.
- **Cleanup menu** — choose which caches to purge (npm, pnpm, pycache, tmp, all at once).

> **Note:** The app cannot prune Docker images directly. If disk space is
> critically low due to old Docker layers, SSH into the host and run
> `docker image prune -a` or `docker system prune`.

---

## 9. Updating & Backup

### Updating the app

Home Assistant checks for app updates automatically. When an update is available:

1. Go to **Settings → Apps → OpenClaw Assistant**
2. Click **Update**
3. The app will rebuild with the new image

**What happens during an update**:
- The container is destroyed and recreated from the new image
- Everything under `/config/` is preserved (config, skills, workspace, keys)
- Homebrew and brew-installed packages are preserved (synced to `/config/.linuxbrew/`)
- The OpenClaw binary is updated to the version in the new image
- Bundled skills stay package-local; managed skills in `/config/.openclaw/skills`
  are operator-owned and keep precedence over bundled skills
- **Since v0.7.13.57:** the Ingress listener (nginx on port 49200) is bound right after the app options are
  read, before certificate handling, terminal start and gateway boot. The Supervisor watchdog (`tcp://[HOST]:49200`)
  therefore sees a listening port within the first seconds, including on the first boot after an update. The app log
  shows the moment as `INFO: nginx front door bound to :49200 after Ns of boot`. The gateway token is added to the landing
  page afterwards by a background re-render (no restart).

**A normal upgrade from an earlier release needs no manual doctor run.** Before the
gateway starts, the app checks for the retired `agents.defaults.heartbeat`
configuration key. If present, it writes a timestamped configuration snapshot,
removes only that key, and logs the migration. OpenClaw removed this heartbeat
feature; use an editable automation for a custom heartbeat workflow. A later
restart finds nothing to migrate and does not create another snapshot.

**Migration failure is deliberately fail-closed.** If the snapshot or atomic
write fails, the app stops startup before the gateway and does not enter the
automatic repair loop. The original configuration is preserved. The error log
names `agents.defaults.heartbeat`; remove only that key from `openclaw.json`
and restart the app, or schedule the same one-key removal for a maintenance
window. This avoids starting with a configuration key the runtime refuses.

If repeated gateway start failures trigger an automatic repair, the app now
atomically creates the same maintenance latch as `oc-gateway stop`, but only
when no latch exists. A pre-existing operator hold is left unchanged, repair
is skipped, and the gateway remains down. Only an automatically created latch
is released after repair or add-on shutdown.
The gateway therefore cannot restart and read its state while doctor owns the
database for offline maintenance. After the repair, the app removes only state
or agent-database lease rows whose recorded owner process is dead, preserves
live owners, and releases its own hold after both successful and failed repairs.
Each repair invocation logs its measured duration, including any kill grace.
The default timeout is 7200 seconds per invocation, sized for a full set of
large agent databases. A doctor process that ignores SIGTERM is killed after a
further 30 seconds, so the budget is a hard bound. If the option cannot be
read, the app logs a warning and uses the default instead of aborting startup;
`gateway_doctor_repair_timeout` remains available as an operator override.

**Important — do not run OpenClaw's own update inside the container**

The OpenClaw runtime inside this add-on is pinned by the image. Never run
`openclaw update` (or accept an in-container update prompt) inside the web
terminal: the container is replaced on every app update, so an in-container
runtime update is always temporary, and package-swap operations can fail
against the container filesystem. The supported update path for the bundled
runtime is an app update — every app release carries its pinned OpenClaw
version (see the release notes and `DEPLOYMENT.md`). To check what your
running container holds, use `openclaw --version` in the web terminal.

Before tagging a release, maintainers run `python3 openclaw_ha_addon/oc_pin_freshness.py` from the repository root. The gate checks every bundled pin across ecosystems: npm (OpenClaw, ACPX, all managed harness CLIs, and the image tools `node-llama-cpp`, `mcporter` and `pnpm`), PyPI (every `uv pip install` requirement in the Dockerfile, checked against `pypi.org` and the curated security-floor table `PYPI_SECURITY_RELEASE_FLOORS`: crawl4ai 0.9.7, playwright 1.64.1, patchright 1.64.2, brotli 1.2.1), the Go `GO_VERSION` toolchain pin against the current stable Go release, and every pinned GitHub release download (bun, uv, ttyd) against the repository's latest release. Homebrew is installed from HEAD and is reported for information only. The release must not be tagged while OpenClaw or ACPX lags behind the npm registry `latest` dist-tag or while a curated PyPI security floor is violated; unpinned GitHub `releases/latest/download` URLs fail the gate outright. Other harness/image-tool drift warns by default, and `--strict` makes it fatal. Semantics to note: PyPI `>=` floor pins never fail on drift (the build resolves the newest compatible release at build time); exact `==` pins drift-warn like npm image pins; a floor package disappearing from the Dockerfile fails the gate (fail-closed); environment-marker requirements and `-r` requirement files are rejected outright. The gate is fail-closed on registry errors (exit 2) — in a network-restricted or offline release environment it cannot pass, so run it with network access or an explicit `--timeout`. The unauthenticated GitHub API allows 60 requests/hour (~4 are used per run); CI matrices should pass `GITHUB_TOKEN` through or accept exit 2 when exhausted. The gate currently detects the curated `RUN`-instruction pins only; pins moved into `ENV`/`ARG` or multi-asset GitHub releases are not tracked yet. The check is run manually at release time; no workflow enforces it, so do not tag without a fresh exit-0 run.

### Checking your version

The app version is shown on the app page in Home Assistant. To check the OpenClaw version:

```sh
openclaw --version
```

### Backup

Home Assistant's built-in backup system includes the app configuration data
under `/config/`, subject to the explicit `backup_exclude` list. The backup
includes OpenClaw configuration, managed skills, workspaces, keys, tokens,
`/config/.node_global/`, `/config/.linuxbrew/`, and the pinned harness project
`/config/.openclaw/acpx/.node_project/`. Restoring therefore restores the
installed harness CLIs as well as their configuration.

The backup does **not** include every byte under `/config/`: regenerable npm and
compile caches (`.npm`, `.cache`, `.node-compile-cache`), `__pycache__`, and
`*.jsonl.lock` files are excluded. Package/tool directories can make backups
large; they are retained intentionally because user-installed tools and the
harness installation are not treated as disposable caches. `/share` and
`/media` are separate mounts, not part of the app-config directory.

**To create a backup**: Go to **Settings → System → Backups → Create Backup**

**Manual backup** (from the terminal):
```sh
# Key paths to back up:
# /config/.openclaw/     - OpenClaw config, skills, agent data
# /config/clawd/         - ClawHub workspace
# /config/.node_global/                    - User-global npm/pnpm packages
# /config/.linuxbrew/                      - Homebrew and brew-installed tools
# /config/.openclaw/acpx/.node_project/    - Pinned ACPX/harness CLIs
# /config/keys/          - SSH keys
# /config/secrets/       - Tokens
```

### Factory reset

To reset the app to a clean state, remove the persistent data:

```sh
rm -rf /config/.openclaw /config/clawd /config/.node_global
```

Then restart the app. It will re-bootstrap a fresh configuration.

> **Warning**: This deletes all your OpenClaw configuration, skills, and workspace data. Back up first if needed.

---

## 10. Troubleshooting

### How to read app logs

Go to **Settings → Apps → OpenClaw Assistant → Log** tab. Logs show startup messages, errors, and service status.

### App is killed on the first start after an update (watchdog)

The Supervisor checks the app through `tcp://[HOST]:49200` (the Ingress listener, nginx). Before v0.7.13.57 nginx was started late in the
boot sequence; on the first boot after an image update (cold caches, certificate generation, version detection, terminal start) the
check could run before the port was listening, and the Supervisor restarted the app. Since v0.7.13.57 the listener is bound right
after the app options are read. The app log proves it with `INFO: nginx front door bound to :49200 after Ns of boot`.
If that line is missing or nginx reports a start failure, check the lines above it in the log.

### `openclaw.local` does not resolve or connect

**Symptom (before v0.7.13.57):** `ping openclaw.local`, `https://openclaw.local:18789` or a browser tab work only sometimes, from some
devices, or not at all, while the IP address (for example `192.168.178.68`) works.

**Cause:** the app runs in host network mode, so the host has several addresses beyond the LAN interface: the Docker bridge
networks and IPv6 addresses. OpenClaw's built-in Bonjour responder published all of them for `openclaw.local`. Clients that
prefer IPv6 or pick a bridge address could not reach the app.

**What changed in v0.7.13.57:** with the default `mdns_backend: avahi`, `avahi-daemon` publishes `openclaw.local` on the interface
that holds the IPv4 default route only, with the IPv4 address only. OpenClaw's built-in advertiser is switched off in this mode so the
LAN never receives two different answers. Set `mdns_backend: bonjour` to return to the previous behaviour.

**Verify from a device in your LAN:**

- `ping openclaw.local` — must answer with the LAN IPv4 address of the host.
- `https://openclaw.local:18789` in a browser (needs `network_mode: lan_https` or `lan_http`).
- Windows: `ping openclaw.local`; macOS: `dns-sd -B _openclaw-gw._tcp local` or `dns-sd -G v4 openclaw.local.`; Linux with Avahi: `avahi-browse -rt _openclaw-gw._tcp`.

**Verify in the app terminal (or app log):**

```bash
avahi-browse -rt _openclaw-gw._tcp        # one entry: OpenClaw, IPv4 address, port 18789
avahi-resolve -n -4 openclaw.local        # openclaw.local 192.168.x.y
cat /etc/avahi/avahi-daemon.conf          # allow-interfaces=<LAN interface>, use-ipv6=no
```

The app log contains `INFO: mDNS: Avahi restricted to primary LAN interface ...`, `INFO: mDNS: Avahi advertises ...` and
`Avahi mDNS daemon started`. If you see `WARN: mdns_backend=avahi but avahi-daemon is not installed`, the image was built without
Avahi and the app fell back to the built-in advertiser.

**Notes:** devices without an mDNS resolver (some corporate Windows clients, DNS-only setups) cannot resolve `.local` names —
use the IP address there. IPv6-only clients no longer receive an IPv6 answer; clients that need IPv6 must use the IP address.

### Port 49200 conflict (app page won't load)

**Symptom**: `bind() to 0.0.0.0:49200 failed (98: Address already in use)` in logs.

**Cause**: A stale nginx process from a previous run is still holding the port. This can happen after a crash or unclean restart.

**Fix**: Restart the app. The startup script automatically cleans up stale processes. If the problem persists, stop the app, wait 10 seconds, then start it again.

### Port 7681 conflict (terminal won't load)

**Symptom**: `lws_socket_bind: ERROR on binding fd to port 7681` in logs.

**Fix**: Either restart the app (stale process cleanup), or change `terminal_port` to a different value (e.g., `7682`).

**Note**: A ttyd that dies at runtime is restarted automatically by the app's
internal supervision (≤ 30 s) — a terminal failure does not need (and never
triggers) a full add-on restart. Only a persistent "port in use" situation
needs operator action (free the port or change `terminal_port`).

### ERR_CONNECTION_REFUSED

**Symptom**: Browser shows connection refused when opening the Gateway Web UI.

**Checks**:
1. Is the gateway running? In the terminal: `openclaw gateway status`
2. Is the bind mode correct? `openclaw config get gateway.bind` — must be `lan` for direct LAN access, or `loopback` if using `lan_https` mode
3. Is the port correct? `openclaw config get gateway.port`
4. Is the firewall blocking the port? Check your HA host firewall rules

### "disconnected (1008): control ui requires device identity" / "requires HTTPS or localhost"

**Symptom**: Gateway UI shows error 1008 or "requires secure context / device identity".

**Cause**: OpenClaw v2026.2.21+ requires HTTPS or localhost. Plain HTTP over LAN is blocked. (v2026.2.22 further hardens this by defaulting remote onboarding to `wss://` and rejecting insecure non-loopback targets.)

**Fix** (pick one):
1. **Easiest**: Set `network_mode` to **lan_https** in app Configuration → restart. This adds a built-in HTTPS proxy with zero external setup.
2. **External proxy**: Set `network_mode` to **reverse_proxy** and configure NPM/Caddy/Traefik with TLS.
3. **SSH tunnel** (desktop only): `ssh -L 18789:127.0.0.1:18789 user@ha-ip` then open `http://localhost:18789`.

### "attachment storage not available" inside Home Assistant Ingress

**Symptom**: When opening the ControlUI via the app's **Open Web UI** button inside Home Assistant, the browser shows an error like "attachment storage not available" or "Use HTTPS or localhost".

**Cause**: The ControlUI uses browser APIs (IndexedDB, CacheStorage, Clipboard, etc.) that require a **secure context** (HTTPS or `localhost`). Home Assistant Ingress is served over plain HTTP whenever Home Assistant itself is not configured for HTTPS. The browser therefore blocks those APIs inside the Ingress iframe.

**Fix**: Enable HTTPS for your Home Assistant instance. Once HA is on HTTPS, Ingress is also a secure context and the ControlUI works fully. Alternative workarounds:
- Use `network_mode: lan_https` and open `https://<ha-ip>:18789` directly.
- Use SSH port forwarding to `http://localhost:18789` (desktop only).

The embedded **Terminal** on the app landing page still works over plain HTTP.

### "disconnected (1008): origin not allowed"

**Symptom**: Gateway UI shows `origin not allowed (open the Control UI from the gateway host or allow it in gateway.controlUi.allowedOrigins)`.

**Cause**: OpenClaw v2026.2.21+ checks the browser's `Origin` header against an allow-list. When using the built-in HTTPS proxy (`lan_https`), the origin (`https://<ip>:<port>`) must be registered in `gateway.controlUi.allowedOrigins`.

**Fix**: In **v0.5.50+** defaults are configured automatically on startup. In **v0.5.54+**, the app now merges defaults with existing values and user extras.
1. Restart the app (the startup script detects LAN IP and updates origins).
2. If needed, set `gateway_additional_allowed_origins` in app configuration (comma-separated), then restart.
3. If the IP has changed since you last started, restart again — the cert and defaults are refreshed.
4. **Manual override** (advanced, from the app terminal):
   ```sh
   openclaw config set gateway.controlUi.allowedOrigins '["https://192.0.2.10:18789"]'
   ```
   Then restart the app to re-merge defaults + extras.

### "disconnected (1008): pairing required"

**Symptom**: Gateway UI loads over HTTPS but shows `pairing required` and the status is Offline.

**Cause**: OpenClaw v2026.2.21+ requires new devices to complete a pairing handshake before the Control UI WebSocket is accepted. Loopback connections are auto-approved (v2026.2.22 further improves this with loopback scope-upgrade auto-approval), but LAN connections (including those through the HTTPS proxy) require explicit approval.

**Fix**: In **v0.5.50+** the app configures `gateway.controlUi.dangerouslyDisableDeviceAuth` in `lan_https` mode. By default it is enabled (`controlui_disable_device_auth: true`) to bypass per-device pairing while still enforcing token auth. If you prefer stricter behavior, set `controlui_disable_device_auth: false` and approve new devices manually.

> **v2026.2.22 note:** The gateway now logs a security warning on startup when this flag is active. The warning is expected and harmless — run `openclaw security audit` for details.

1. **Restart the app** — the startup script writes the config before launching the gateway.
2. If the error persists, set it manually:
   ```sh
   nano /config/.openclaw/openclaw.json
   ```
   Ensure `gateway.controlUi` contains:
   ```json
   "controlUi": {
     "dangerouslyDisableDeviceAuth": true,
     "allowedOrigins": ["https://YOUR_IP:18789"]
   }
   ```
   Then restart the gateway: `openclaw gateway restart`
3. Alternatively, approve devices individually without disabling auth:
   ```sh
   openclaw devices list       # show pending pairing requests
   openclaw devices approve <requestId>
   ```

### Gateway UI shows "Unauthorized"

**Fix**: Get the correct token and use it:

```sh
jq -r '.gateway.auth.token' /config/.openclaw/openclaw.json
```

> **Note**: Since OpenClaw v2026.2.22+ `openclaw config get` redacts sensitive values (returns `openclaw_redacted`). Use `jq` to read the token directly from the config file.

Paste this token when the UI prompts for authentication, or append it to the URL: `http://<ip>:18789/?token=<your-token>`

### CLI shows unauthorized with `trusted_proxy_user_missing`

**Symptom**: In app terminal, commands that open direct gateway WebSocket (for example some `openclaw status`/gateway probes) fail with unauthorized and logs mention `trusted_proxy_user_missing`.

**Cause**: With `network_mode: reverse_proxy`, the gateway expects identity headers from your reverse proxy. Direct local CLI connections are not proxied, so they may be rejected.

**What to do**:
- Keep `reverse_proxy` mode for browser traffic via your reverse proxy.
- For local terminal workflows that require direct gateway auth, temporarily switch `network_mode` to `ingress_only` or `lan_https` (or run via proxy path that injects trusted headers), then switch back if needed.

### Terminal not visible

The terminal is always on since v0.7.13.30 (there is no `enable_terminal` switch anymore).

1. Check logs for `Starting web terminal (ttyd)` and the ttyd supervisor warnings
2. If you see a "port already in use" warning or the boot-log line about a missing
   binding, change `terminal_port` to a different value
3. Restart the app and confirm the new `terminal_port` value

### `web_fetch failed: fetch failed` / HTTP tool calls time out

**Symptom**: OpenClaw's `web_fetch` tool (or any outbound HTTP call from a skill) fails with `fetch failed`.

**Cause**: Node 22 uses `autoSelectFamily` which tries IPv6 first. Most HAOS VMs have IPv6 DNS resolution but no IPv6 egress, so connections time out before falling back to IPv4.

**Fix**: IPv4-first DNS ordering is enforced by default (`--dns-result-order=ipv4first` is applied at startup when the option is unset). If your installation predates the default and outbound fetches time out, verify that startup logs show `Enabled IPv4-first DNS ordering`, or restart the app to re-apply defaults.

### Telegram network errors (`TypeError: fetch failed` / `getUpdates` fails)

If Telegram is configured but polling fails with network fetch errors:

1. In app terminal, test IPv4 vs IPv6 explicitly:
   ```sh
   curl -4 https://api.telegram.org/bot<token>/getMe
   curl -6 https://api.telegram.org/bot<token>/getMe
   ```
2. If IPv4 works but default/IPv6 fails, ensure IPv4-first DNS ordering is active (see above) and restart.
3. Keep `channels.telegram.network.autoSelectFamily: false` (default on Node 22).
4. If still failing, check host/VM IPv6 routing and DNS configuration.

### Outbound proxy not applied

**Symptom**: External API/network calls still fail in restricted networks even after setting proxy.

**Checks**:
1. Set app option `http_proxy` with full URL format: `http://host:port` (example: `http://198.51.100.1:3128`).
2. Restart the app after changing configuration.
3. Check logs for `INFO: Outbound HTTP/HTTPS proxy enabled from app configuration.`
4. If you see `WARN: Invalid http_proxy value`, fix the URL format and restart.

When proxy is enabled, app startup also applies default bypass ranges via `NO_PROXY`/`no_proxy` for localhost and private network ranges.

### Skills missing or unexpectedly overriding an update

Bundled skills remain package-local and follow the app image. If a skill is
missing, check the startup log for `Bundled skills remain package-local` or the
warning that the package skills directory was not found. A missing package
directory can indicate a corrupted OpenClaw installation; reinstall the app if
restarting does not repair it.

Managed skills in `/config/.openclaw/skills/` have precedence. An old copied
bundle there can shadow a newer bundled skill; remove that copy when it should
track the image again. User-global npm/pnpm packages in `/config/.node_global/`
survive updates and are included in HA app backups.

### Homebrew errors / CPU compatibility

**Symptom**: `Homebrew's x86_64 support on Linux requires a CPU with SSSE3 support!`

**Cause**: Your CPU doesn't support SSSE3 instructions (required by Homebrew). Affects older Intel Atom, Celeron, or pre-2006 processors.

**Impact**: Skills that depend on Homebrew-installed CLI tools (e.g., `gemini`, `aider`) won't work. Core OpenClaw functionality is unaffected.

**Workarounds**:
- Use a machine with a newer CPU (Intel Core 2 or newer, ~2006+)
- Install the required CLI tools manually if possible
- Use alternative skills that don't require Homebrew dependencies

### "openclaw: command not found"

The OpenClaw binary should be installed at `/usr/lib/node_modules/openclaw/`. If this error appears:

1. Check the app logs for npm installation errors during build
2. Try restarting the app
3. If the problem persists, uninstall and reinstall the app

### Gateway won't start / config errors

**Symptom**: `ERROR: Failed to apply gateway settings` in logs.

**Fix**: The `openclaw.json` config file may be corrupted. To reset it:

```sh
rm /config/.openclaw/openclaw.json
```

Restart the app — it will generate a fresh config. You'll need to run `openclaw onboard` again.

### Disk space running low / "no space left on device"

**Symptom**: Build or startup fails, or the landing page shows a red disk-usage indicator.

**Cause**: Old Docker images and container layers accumulate on the host. Each app rebuild (~1–2 GB) keeps the previous image until pruned.

**Fix (from inside the app)**:
1. Open the terminal and run `oc-cleanup` to clear npm/pnpm caches, pycache, and temp files.

**Fix (from the host)** — you need a **root shell on the HAOS host**, not the `ha` CLI
(the `ha docker` command does **not** support `prune`):

*Option A — Advanced SSH & Web Terminal app (easiest):*
1. Install the **Advanced SSH & Web Terminal** app from the HA store.
2. In its Configuration, **disable Protection Mode** (required for host-level access).
3. Open the terminal and run:
   ```sh
   docker image prune -a       # remove all unused images
   docker builder prune -a      # remove build cache
   ```

*Option B — HAOS debug console (VirtualBox / physical):*
1. On the HAOS console (keyboard/VirtualBox window), type `login` to get a root shell.
2. Run the same `docker image prune -a` and `docker builder prune -a` commands.

> **Note:** The `ha docker` CLI (shown by `ha docker --help`) only exposes `info`,
> `options`, and `registries` — it cannot prune images. You must use the raw `docker`
> command from a host root shell.

**Prevention**: If running HAOS in VirtualBox, resize the VDI to at least 64 GB:
```
VBoxManage modifymedium disk haos.vdi --resize 64000
```

### Taking the gateway DOWN for maintenance (doctor, repairs)

**Background**: HA supervises the whole add-on container — but the OpenClaw gateway
itself is only watched by the add-on's internal supervision loop (the gateway binds
to loopback, invisible to HA's `tcp://[HOST]:49200` watchdog). That means the plain
`openclaw gateway stop` from the terminal is futile: the loop respawns the daemon
within seconds. This matters for `openclaw doctor` / `openclaw doctor --fix`, which
must never run against a live gateway.

**Fix**: the add-on ships an operator helper, `oc-gateway` (installed in
`/usr/local/bin` on every start, available in the web terminal):

```
oc-gateway status      # gateway status (probe capped at 10 s)
oc-gateway health      # quick health check
oc-gateway stop        # touch the maintenance latch, stop the gateway, HOLD it
                       # down (supervision loop will not respawn; no auto-doctor)
oc-gateway resume      # remove the latch; gateway respawns within ~5 s
oc-gateway restart     # restart the whole add-on (HA Supervisor API)
oc-gateway update      # update hint (updates go through the HA UI)
```

`oc-gateway stop` writes a latch flag at `/config/.openclaw/.gateway-maintenance`
and stops the daemon. While the flag exists the gateway stays down, nginx and the
web terminal stay reachable, and the automatic doctor-repair gate is held back so
you can run doctor manually. The latch deliberately survives an add-on restart
(an explicit operator hold is not undone by a supervisor bounce) — always pair a
`stop` with a `resume`.

The automatic repair uses this same latch only when it can create it atomically.
If your operator hold already exists, automatic repair is skipped and the latch
and its contents are preserved. Otherwise, the app holds the gateway down
throughout doctor's offline database maintenance and logs when it releases the
latch it created.

**Full add-on restart without the HA UI** (e.g. from the terminal):
`oc-gateway restart`.

---

## 11. FAQ

**Does this work on Raspberry Pi?**
Yes. The app supports aarch64 (Raspberry Pi 4/5). Note that Homebrew may not work on all ARM devices, but core functionality is unaffected.

**Can I run multiple agents?**
OpenClaw supports multiple agent profiles. Configure them via `openclaw configure` or by editing `/config/.openclaw/openclaw.json`. The gateway serves all configured agents.

**Can I use a remote gateway?**
Yes. Set `gateway_mode` to `remote` and set `gateway_remote_url` in app configuration. The app syncs it into OpenClaw config automatically. See [Remote Gateway Mode](#6b-remote-gateway-mode).

**How do I change the AI model or provider?**
Run `openclaw configure` in the terminal to reconfigure your AI providers, or edit `/config/.openclaw/openclaw.json` directly. You can use OpenAI, Google (Gemini), Anthropic (Claude), local models, and more.

**Can other devices on my network use the OpenClaw API?**
Yes. Set `network_mode` to **lan_https** (recommended) or **reverse_proxy**. Any device on your network can connect to `https://<ha-ip>:18789`. Use the gateway token for authentication. This also enables the [Assist pipeline integration](#6c-assist-pipeline-integration-openai-api) from other HA instances or standalone OpenClaw integrations.

**Where is my data stored on the host?**
The app's `/config/` directory maps to `/addon_configs/<slug>/` on the Home Assistant host. HA app backups include it except for the documented cache and stale-lock exclusions; user-global packages, Homebrew tools and the persistent ACPX harness project are included.

The app also mounts Home Assistant `/share` and `/media` as writable paths inside the container (`/share`, `/media`) for file access workflows. These are separate from OpenClaw's default persistent workspace under `/config`.
